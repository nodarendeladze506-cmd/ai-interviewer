"""InterviewCall: one call's logic: transcript, metrics, messages, voice check and finishing."""

import asyncio

from livekit import rtc
from livekit.agents import AgentSession, ConversationItemAddedEvent, JobContext

from . import emotion, prosody, voiceprint
from .app_client import AppClient
from .app_stt import AppSTT
from .app_tts import AppTTS
from .audio import to_pcm_16k
from .interviewer import Interviewer
from .logs import log_error
from .settings import AGENT_METRICS, END_MARKER, GREETING, USER_METRICS, VOICE_MIN_SECONDS, VOICE_THRESHOLD


class InterviewCall:
    """Connects the session events to our handlers."""

    def __init__(self, ctx: JobContext, app: AppClient, session: AgentSession, agent: Interviewer, voice: AppTTS, ears: AppSTT, voice_consent: bool = False):
        self.ctx = ctx
        self.app = app
        self.session = session
        self.agent = agent
        self.session_id = ctx.room.name
        self.transcript: list[dict] = []
        self.tasks: set[asyncio.Task] = set()
        self.finishing = False
        self.voice_ref: list[float] | None = None
        self.voice_turn = 0
        self.voice_lock = asyncio.Lock()
        voice.on_fail = self.on_voice_fail
        ears.on_fail = self.on_ears_fail
        if voiceprint.enabled() and voice_consent:
            ears.on_audio = self.on_audio
            self.run(self.preload_models())
        elif voiceprint.enabled():
            print("[Agent] voice check OFF (no consent)")
        session.on("error", self.on_error)
        session.on("conversation_item_added", self.on_item)

    def run(self, coro) -> None:
        """Start a background task and keep a reference so it is not garbage collected."""
        task = asyncio.create_task(coro)
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    async def send(self, topic: str, text: str) -> None:
        """Send text to the browser on a topic (status, warning, evaluation...)."""
        try:
            await self.ctx.room.local_participant.send_text(text, topic=topic)
        except Exception as exc:
            log_error(f"{topic} გაგზავნა", exc)

    async def post_metrics(self, items: list[dict]) -> None:
        """Send LiveKit metrics to the app (metrics.jsonl)."""
        try:
            await self.app.post_json("/live/agent/metrics", {"items": items})
        except Exception as exc:
            log_error("მეტრიკა", exc)

    async def finish(self) -> None:
        """Finish: stop listening, get the evaluation, send it and leave the room."""
        self.session.input.set_audio_enabled(False)
        for _ in range(300):
            if self.session.agent_state != "speaking":
                break
            await asyncio.sleep(0.2)
        await self.send("interview.status", "შეფასება მზადდება...")
        try:
            data = await self.app.post_json("/live/agent/finish", {"session_id": self.session_id, "transcript": self.transcript})
            await self.send("interview.evaluation", data["evaluation"])
        except Exception as exc:
            log_error("შეფასება", exc)
            await self.send("interview.error", "შეფასება ვერ მოხერხდა. სცადეთ თავიდან.")
        await asyncio.sleep(2)
        self.ctx.shutdown("interview finished")

    async def preload_models(self) -> None:
        """Load the models one after another: loading two at once deadlocks the speechbrain import."""
        await self.preload_voice_model()
        if emotion.enabled():
            await self.preload_emotion_model()

    async def preload_voice_model(self) -> None:
        """Load the ECAPA model in the background (the first run downloads it)."""
        try:
            await asyncio.to_thread(voiceprint.load_model)
        except Exception as exc:
            log_error("voice model", exc)
            voiceprint.disable()

    async def preload_emotion_model(self) -> None:
        """Load the emotion model in the background (research test only)."""
        try:
            await asyncio.to_thread(emotion.load_model)
            print("[Agent] emotion test ON (terminal only)")
        except Exception as exc:
            log_error("emotion model", exc)
            emotion.disable()

    async def print_emotion(self, pcm) -> None:
        """Research test: print the emotion of the answer in the terminal; nothing is saved."""
        try:
            scores = await asyncio.to_thread(emotion.classify, pcm)
        except Exception as exc:
            log_error("emotion", exc)
            emotion.disable()
            return
        best = max(scores, key=scores.get)
        print(f"[Agent] emotion (answer {self.voice_turn}): {best.upper()} {scores}")

    def on_audio(self, frame: rtc.AudioFrame) -> None:
        """STT handed us the candidate's answer: check the voice in the background."""
        if voiceprint.enabled() and frame.duration >= VOICE_MIN_SECONDS:
            self.run(self.check_voice(frame))

    async def check_voice(self, frame: rtc.AudioFrame) -> None:
        """The first long answer is the reference (enrollment); every later one is compared with it."""
        async with self.voice_lock:
            try:
                pcm = await asyncio.to_thread(to_pcm_16k, frame)
                vector = await asyncio.to_thread(voiceprint.embed, pcm)
            except Exception as exc:
                log_error("voiceprint", exc)
                voiceprint.disable()
                return
            sound = await self.measure(pcm)
            self.voice_turn += 1
            extra = f"pitch {sound['pitch']} Hz, {sound['db']} dB"
            if emotion.enabled():
                await self.print_emotion(pcm)
            if self.voice_ref is None:
                self.voice_ref = vector
                print(f"[Agent] voiceprint saved (answer {self.voice_turn}), {extra}")
                await self.save_voiceprint(vector, None, sound)
                return
            score = voiceprint.similarity(self.voice_ref, vector)
            same = score >= VOICE_THRESHOLD
            print(f"[Agent] voice similarity (answer {self.voice_turn}): {score:.2f} {'OK' if same else 'DIFFERENT VOICE?'}, {extra}")
            await self.save_voiceprint(vector, score, sound)

    async def measure(self, pcm) -> dict:
        """Pitch and loudness of the answer; on any error the call goes on without them."""
        try:
            return await asyncio.to_thread(prosody.analyze, pcm)
        except Exception as exc:
            log_error("prosody", exc)
            return {"pitch": None, "db": None}

    async def save_voiceprint(self, vector: list[float], score: float | None, sound: dict) -> None:
        """Send the 192 numbers, the similarity, pitch and dB to the app (raw audio is never sent)."""
        try:
            await self.app.post_json("/live/agent/voiceprint", {
                "session_id": self.session_id,
                "turn": self.voice_turn,
                "similarity": score,
                "pitch": sound["pitch"],
                "db": sound["db"],
                "embedding": vector,
            })
        except Exception as exc:
            log_error("voiceprint save", exc)

    def on_voice_fail(self, text: str) -> None:
        """TTS failed: show a warning in the chat."""
        self.run(self.send(
            "interview.warning",
            "🔇 AI-ს ხმა ვერ ამოვიდა (Gemini TTS): " + text[:200] + " — პასუხს ჩატში წაიკითხავთ, გასაუბრება გრძელდება.",
        ))

    def on_ears_fail(self, text: str) -> None:
        """STT failed for one answer: ask the candidate to repeat; the call goes on."""
        self.run(self.send(
            "interview.warning",
            "🎤 პასუხი ვერ გავიგე (Gemini STT): " + text[:200] + " — გთხოვთ, გაიმეოროთ.",
        ))

    def on_error(self, event) -> None:
        """Any session error: log it and show it in the chat."""
        text = log_error(f"შეცდომა ({type(event.source).__name__})", event.error)
        self.run(self.send("interview.warning", f"⚠️ აგენტის შეცდომა: {text[:300]}"))

    def on_item(self, event: ConversationItemAddedEvent) -> None:
        """New message: add it to the transcript, send metrics, finish when needed."""
        item = event.item
        if getattr(item, "type", "") != "message" or item.role not in ("user", "assistant"):
            return
        text = (item.text_content or "").replace(END_MARKER, "").strip()
        if item.role == "user" and text == GREETING and not self.transcript:
            return
        if text:
            self.transcript.append({"role": item.role, "text": text[:5000]})

        names = USER_METRICS if item.role == "user" else AGENT_METRICS
        report = item.metrics or {}
        items = [
            {"stage": stage, "ms": round(report[key] * 1000)}
            for key, stage in names.items()
            if report.get(key) is not None and report[key] >= 0
        ]
        if items:
            self.run(self.post_metrics(items))

        if item.role == "assistant" and self.agent.said_goodbye and not self.finishing:
            self.finishing = True
            self.run(self.finish())
