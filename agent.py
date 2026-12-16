"""LiveKit voice agent: a live interview you can interrupt (VAD -> STT -> LLM -> TTS).

Run next to the web app (second terminal):  python agent.py dev
"""

import asyncio
import base64
import io
import logging
import os
import re
import traceback
import wave
from datetime import datetime
from pathlib import Path

import aiohttp
import av
import numpy as np
from dotenv import load_dotenv
from livekit import rtc
from livekit.agents import (
    DEFAULT_API_CONNECT_OPTIONS,
    Agent,
    AgentServer,
    AgentSession,
    APIConnectOptions,
    ConversationItemAddedEvent,
    JobContext,
    JobProcess,
    cli,
    llm,
    stt,
    tts,
    utils,
)
from livekit.agents.types import NOT_GIVEN, NotGivenOr
from livekit.plugins import google, silero

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
ERROR_LOG = BASE_DIR / "agent_errors.log"

APP_URL = (os.getenv("APP_URL") or "http://127.0.0.1:8000").strip().rstrip("/")
AGENT_SECRET = (os.getenv("LIVEKIT_API_SECRET") or "").strip()
GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip()
LIVE_LLM = (os.getenv("LIVE_LLM") or "app").strip().lower()
LLM_MODELS = [m.strip() for m in (os.getenv("LIVE_LLM_MODELS") or "gemini-flash-lite-latest,gemini-flash-latest").split(",") if m.strip()]

AGENT_NAME = "interviewer"
END_MARKER = "[[INTERVIEW_FINISHED]]"
GREETING = "გამარჯობა, მზად ვარ გასაუბრების დასაწყებად."
TTS_SAMPLE_RATE = 24000
STT_SAMPLE_RATE = 16000
MIN_SPEECH_SECONDS = 0.6
TTS_PAUSE_SECONDS = 120
READ_CHARS_PER_SECOND = 18
MARKDOWN = re.compile(r"[*#_`>]")

USER_METRICS = {"end_of_turn_delay": "lk_eou", "transcription_delay": "lk_asr"}
AGENT_METRICS = {"llm_node_ttft": "lk_ttft", "tts_node_ttfb": "lk_tts", "e2e_latency": "lk_e2e"}


def log_error(where: str, error) -> str:
    """Print the error and append it to agent_errors.log (easy to open in VS Code)."""
    error = getattr(error, "error", error)
    is_exc = isinstance(error, BaseException)
    text = f"{type(error).__name__}: {error}" if is_exc else str(error)
    detail = "".join(traceback.format_exception(error)) if is_exc else ""
    print(f"[Agent] {where}: {text}")
    try:
        with ERROR_LOG.open("a", encoding="utf-8") as f:
            f.write(f"\n=== {datetime.now():%Y-%m-%d %H:%M:%S} | {where} ===\n{text}\n{detail}")
    except OSError:
        pass
    return text


class _Quiet(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        return "event loop blocked" not in record.getMessage()


def log_warnings_to_file() -> None:
    """Also write LiveKit warnings and errors (with the real cause) to agent_errors.log."""
    root = logging.getLogger()
    if any(getattr(h, "_ai_interviewer", False) for h in root.handlers):
        return
    handler = logging.FileHandler(ERROR_LOG, encoding="utf-8")
    handler._ai_interviewer = True
    handler.setLevel(logging.WARNING)
    handler.addFilter(_Quiet())
    handler.setFormatter(logging.Formatter("\n=== %(asctime)s | %(levelname)s %(name)s ===\n%(message)s"))
    root.addHandler(handler)


def to_wav_16k(buffer: utils.AudioBuffer) -> bytes:
    """Mono 16 kHz WAV: about 3 times smaller than 48 kHz, so it uploads to Gemini faster."""
    frame = rtc.combine_audio_frames(buffer)
    if frame.sample_rate == STT_SAMPLE_RATE:
        return frame.to_wav_bytes()
    resampler = rtc.AudioResampler(frame.sample_rate, STT_SAMPLE_RATE, num_channels=frame.num_channels)
    frames = resampler.push(frame) + resampler.flush()
    return rtc.combine_audio_frames(frames).to_wav_bytes() if frames else frame.to_wav_bytes()


def to_ogg_opus(frame: rtc.AudioFrame) -> bytes:
    """Mono 16 kHz Opus (24 kbit/s): about 8 times smaller than WAV, so a slow upload still makes it."""
    pcm = np.frombuffer(to_wav_16k(frame)[44:], dtype=np.int16)
    out_buf = io.BytesIO()
    with av.open(out_buf, "w", format="ogg") as out:
        stream = out.add_stream("libopus", rate=STT_SAMPLE_RATE)
        stream.codec_context.bit_rate = 24000
        stream.codec_context.layout = "mono"
        audio = av.AudioFrame.from_ndarray(pcm.reshape(1, -1), format="s16", layout="mono")
        audio.sample_rate = STT_SAMPLE_RATE
        for packet in stream.encode(audio):
            out.mux(packet)
        for packet in stream.encode(None):
            out.mux(packet)
    return out_buf.getvalue()


def compress_audio(frame: rtc.AudioFrame) -> tuple[bytes, str]:
    """Opus if possible, otherwise WAV."""
    try:
        return to_ogg_opus(frame), "audio/ogg"
    except Exception as exc:
        log_error("Opus", exc)
        return to_wav_16k(frame), "audio/wav"


class AppClient:
    """Talks to our FastAPI app: session instruction, STT, TTS, evaluation and metrics."""

    def __init__(self, session_id: str):
        self.session_id = session_id
        self.http = aiohttp.ClientSession(
            headers={"X-Agent-Secret": AGENT_SECRET},
            timeout=aiohttp.ClientTimeout(total=120),
        )

    async def _check(self, resp: aiohttp.ClientResponse) -> None:
        if resp.status >= 400:
            raise RuntimeError(f"{resp.url.path}: {resp.status} {await resp.text()}")

    async def get_json(self, path: str) -> dict:
        async with self.http.get(APP_URL + path) as resp:
            await self._check(resp)
            return await resp.json()

    async def post_json(self, path: str, body: dict) -> dict:
        async with self.http.post(APP_URL + path, json=body) as resp:
            await self._check(resp)
            return await resp.json()

    async def post_bytes(self, path: str, body: dict) -> bytes:
        async with self.http.post(APP_URL + path, json=body) as resp:
            await self._check(resp)
            return await resp.read()

    async def close(self) -> None:
        await self.http.close()


class AppLLM(llm.LLM):
    """LLM through our /live/agent/reply endpoint: the same Gemini call (retries, fallback) as the chat."""

    def __init__(self, app: AppClient):
        super().__init__()
        self.app = app

    @property
    def model(self) -> str:
        return "gemini-app"

    @property
    def provider(self) -> str:
        return "ai-interviewer"

    def chat(self, *, chat_ctx, tools=None, conn_options=DEFAULT_API_CONNECT_OPTIONS, **kwargs):
        return AppLLMStream(self, chat_ctx=chat_ctx, tools=tools or [], conn_options=conn_options)


class AppLLMStream(llm.LLMStream):
    async def _run(self) -> None:
        app = self._llm.app
        messages = [
            {"role": item.role, "text": (item.text_content or "")[:5000]}
            for item in self._chat_ctx.items
            if getattr(item, "type", "") == "message" and item.role in ("user", "assistant") and item.text_content
        ][-400:]
        data = await app.post_json("/live/agent/reply", {"session_id": app.session_id, "messages": messages})
        self._event_ch.send_nowait(llm.ChatChunk(
            id=utils.shortuuid(),
            delta=llm.ChoiceDelta(role="assistant", content=data.get("text", "")),
        ))


def make_llm(app: AppClient) -> llm.LLM:
    """LIVE_LLM=app (default): through our FastAPI app. LIVE_LLM=google: streaming Gemini plugin (lower TTFT)."""
    if LIVE_LLM == "google":
        return llm.FallbackAdapter([google.LLM(model=m, api_key=GEMINI_API_KEY, temperature=0.7) for m in LLM_MODELS])
    return AppLLM(app)


class AppSTT(stt.STT):
    """Speech-to-text through our /transcribe endpoint (Gemini, good with Georgian)."""

    def __init__(self, app: AppClient):
        super().__init__(capabilities=stt.STTCapabilities(streaming=False, interim_results=False))
        self.app = app

    @property
    def model(self) -> str:
        return "gemini-stt"

    @property
    def provider(self) -> str:
        return "ai-interviewer"

    async def _recognize_impl(
        self,
        buffer: utils.AudioBuffer,
        *,
        language: NotGivenOr[str] = NOT_GIVEN,
        conn_options: APIConnectOptions,
    ) -> stt.SpeechEvent:
        frame = rtc.combine_audio_frames(buffer)
        if frame.duration < MIN_SPEECH_SECONDS:
            return stt.SpeechEvent(
                type=stt.SpeechEventType.FINAL_TRANSCRIPT,
                alternatives=[stt.SpeechData(language="ka", text="")],
            )
        audio, mime_type = await asyncio.to_thread(compress_audio, frame)
        data = await self.app.post_json("/transcribe", {
            "session_id": self.app.session_id,
            "audio": base64.b64encode(audio).decode("ascii"),
            "mime_type": mime_type,
        })
        return stt.SpeechEvent(
            type=stt.SpeechEventType.FINAL_TRANSCRIPT,
            alternatives=[stt.SpeechData(language="ka", text=data.get("text", ""))],
        )


class AppTTS(tts.TTS):
    """Text-to-speech through our /speak endpoint (Gemini TTS); LiveKit sends it sentence by sentence."""

    def __init__(self, app: AppClient):
        super().__init__(
            capabilities=tts.TTSCapabilities(streaming=False),
            sample_rate=TTS_SAMPLE_RATE,
            num_channels=1,
        )
        self.app = app
        self.muted_until = 0.0
        self.on_fail = None

    @property
    def model(self) -> str:
        return "gemini-tts"

    @property
    def provider(self) -> str:
        return "ai-interviewer"

    def synthesize(self, text: str, *, conn_options: APIConnectOptions = DEFAULT_API_CONNECT_OPTIONS) -> tts.ChunkedStream:
        return AppChunkedStream(tts=self, input_text=text, conn_options=conn_options)


class AppChunkedStream(tts.ChunkedStream):
    async def _run(self, output_emitter: tts.AudioEmitter) -> None:
        engine = self._tts
        wav = None
        loop = asyncio.get_running_loop()
        if loop.time() >= engine.muted_until:
            try:
                wav = await engine.app.post_bytes("/speak", {"session_id": engine.app.session_id, "text": self.input_text})
            except Exception as exc:
                text = log_error("ხმა (TTS)", exc)
                engine.muted_until = loop.time() + TTS_PAUSE_SECONDS
                if engine.on_fail:
                    engine.on_fail(text)
        if wav is None:
            wav = silent_wav(self.input_text)
        output_emitter.initialize(
            request_id=utils.shortuuid(),
            sample_rate=TTS_SAMPLE_RATE,
            num_channels=1,
            mime_type="audio/wav",
        )
        output_emitter.push(wav)
        output_emitter.flush()


def silent_wav(text: str) -> bytes:
    """Silence long enough to read the text: used when Gemini TTS fails, so the text still shows in the chat."""
    seconds = min(max(len(text) / READ_CHARS_PER_SECOND, 1.0), 15.0)
    pcm = np.zeros(int(seconds * TTS_SAMPLE_RATE), dtype=np.int16)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(TTS_SAMPLE_RATE)
        out.writeframes(pcm.tobytes())
    return buffer.getvalue()


def _hold_back(pending: str) -> tuple[str, str]:
    """Split text into (ready, kept): keep a possible start of END_MARKER until the next chunk."""
    pending = pending.replace(END_MARKER, "")
    for size in range(len(END_MARKER) - 1, 0, -1):
        if pending.endswith(END_MARKER[:size]):
            return pending[:-size], pending[-size:]
    return pending, ""


async def clean_text(text):
    """Remove END_MARKER and Markdown symbols from the LLM text before it is spoken or shown."""
    pending = ""
    async for chunk in text:
        pending += str(chunk)
        ready, pending = _hold_back(pending)
        if ready:
            yield MARKDOWN.sub("", ready)
    rest = pending.replace(END_MARKER, "")
    if rest:
        yield MARKDOWN.sub("", rest)


class Interviewer(Agent):
    def __init__(self, instructions: str):
        super().__init__(instructions=instructions)
        self.said_goodbye = False

    async def on_enter(self) -> None:
        self.session.generate_reply(user_input=GREETING)

    async def llm_node(self, chat_ctx, tools, model_settings):
        """Pass the LLM text through and notice END_MARKER (the interview is over)."""
        seen = ""
        async for chunk in Agent.default.llm_node(self, chat_ctx, tools, model_settings):
            if isinstance(chunk, str):
                seen += chunk
            elif isinstance(chunk, llm.ChatChunk) and chunk.delta and chunk.delta.content:
                seen += chunk.delta.content
            if END_MARKER in seen:
                self.said_goodbye = True
            yield chunk

    async def tts_node(self, text, model_settings):
        return Agent.default.tts_node(self, clean_text(text), model_settings)

    async def transcription_node(self, text, model_settings):
        return Agent.default.transcription_node(self, clean_text(text), model_settings)


def prewarm(proc: JobProcess) -> None:
    proc.userdata["vad"] = silero.VAD.load()


server = AgentServer(setup_fnc=prewarm)


@server.rtc_session(agent_name=AGENT_NAME)
async def entrypoint(ctx: JobContext) -> None:
    log_warnings_to_file()
    session_id = ctx.room.name
    print(f"[Agent] ზარი დაიწყო: {session_id}")
    app = AppClient(session_id)
    ctx.add_shutdown_callback(app.close)

    try:
        info = await app.get_json(f"/live/agent/session/{session_id}")
    except Exception as exc:
        log_error("სესიის წაკითხვა", exc)
        raise
    if info.get("finished"):
        return

    voice = AppTTS(app)
    session = AgentSession(
        vad=ctx.proc.userdata["vad"],
        stt=AppSTT(app),
        llm=make_llm(app),
        tts=voice,
        turn_handling={"turn_detection": "vad", "endpointing": {"min_delay": 0.8}},
    )
    agent = Interviewer(info["instruction"])
    transcript: list[dict] = []
    tasks: set[asyncio.Task] = set()
    finishing = False

    def run(coro) -> None:
        task = asyncio.create_task(coro)
        tasks.add(task)
        task.add_done_callback(tasks.discard)

    async def send(topic: str, text: str) -> None:
        try:
            await ctx.room.local_participant.send_text(text, topic=topic)
        except Exception as exc:
            log_error(f"{topic} გაგზავნა", exc)

    async def post_metrics(items: list[dict]) -> None:
        try:
            await app.post_json("/live/agent/metrics", {"items": items})
        except Exception as exc:
            log_error("მეტრიკა", exc)

    async def finish() -> None:
        session.input.set_audio_enabled(False)
        for _ in range(300):
            if session.agent_state != "speaking":
                break
            await asyncio.sleep(0.2)
        await send("interview.status", "შეფასება მზადდება...")
        try:
            data = await app.post_json("/live/agent/finish", {"session_id": session_id, "transcript": transcript})
            await send("interview.evaluation", data["evaluation"])
        except Exception as exc:
            log_error("შეფასება", exc)
            await send("interview.error", "შეფასება ვერ მოხერხდა. სცადეთ თავიდან.")
        await asyncio.sleep(2)
        ctx.shutdown("interview finished")

    def on_voice_fail(text: str) -> None:
        run(send("interview.warning", "🔇 AI-ს ხმა ვერ ამოვიდა (Gemini TTS): " + text[:200] + " — პასუხს ჩატში წაიკითხავთ, გასაუბრება გრძელდება."))

    voice.on_fail = on_voice_fail

    @session.on("error")
    def on_error(event) -> None:
        text = log_error(f"შეცდომა ({type(event.source).__name__})", event.error)
        run(send("interview.warning", f"⚠️ აგენტის შეცდომა: {text[:300]}"))

    @session.on("conversation_item_added")
    def on_item(event: ConversationItemAddedEvent) -> None:
        nonlocal finishing
        item = event.item
        if getattr(item, "type", "") != "message" or item.role not in ("user", "assistant"):
            return
        text = (item.text_content or "").replace(END_MARKER, "").strip()
        if item.role == "user" and text == GREETING and not transcript:
            return
        if text:
            transcript.append({"role": item.role, "text": text[:5000]})

        names = USER_METRICS if item.role == "user" else AGENT_METRICS
        report = item.metrics or {}
        items = [{"stage": stage, "ms": round(report[key] * 1000)} for key, stage in names.items() if report.get(key) is not None and report[key] >= 0]
        if items:
            run(post_metrics(items))

        if item.role == "assistant" and agent.said_goodbye and not finishing:
            finishing = True
            run(finish())

    await session.start(agent=agent, room=ctx.room, record=False)


if __name__ == "__main__":
    cli.run_app(server)
