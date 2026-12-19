"""InterviewCall: ერთი ზარის ლოგიკა — ტრანსკრიპტი, მეტრიკები, შეტყობინებები, დასრულება."""

import asyncio  # ფონური ამოცანებისთვის

from livekit.agents import AgentSession, ConversationItemAddedEvent, JobContext  # LiveKit ტიპები

from .app_client import AppClient  # აპთან კავშირი
from .app_tts import AppTTS  # ხმის ძრავა
from .interviewer import Interviewer  # ჩვენი აგენტი
from .logs import log_error  # შეცდომის ჩაწერა
from .settings import AGENT_METRICS, END_MARKER, GREETING, USER_METRICS  # მუდმივები


class InterviewCall:
    """აკავშირებს სესიის მოვლენებს ჩვენს ფუნქციებთან."""

    def __init__(self, ctx: JobContext, app: AppClient, session: AgentSession, agent: Interviewer, voice: AppTTS):
        self.ctx = ctx  # LiveKit-ის სამუშაო კონტექსტი (ოთახი)
        self.app = app  # აპის კლიენტი
        self.session = session  # ხმოვანი სესია
        self.agent = agent  # ინტერვიუერი
        self.session_id = ctx.room.name  # ოთახის სახელი = სესიის id
        self.transcript: list[dict] = []  # საუბრის ჩანაწერი შეფასებისთვის
        self.tasks: set[asyncio.Task] = set()  # გაშვებული ფონური ამოცანები
        self.finishing = False  # დასრულება უკვე დაიწყო?
        voice.on_fail = self.on_voice_fail  # TTS-ის შეცდომისას ეს გამოიძახება
        session.on("error", self.on_error)  # სესიის შეცდომა → on_error
        session.on("conversation_item_added", self.on_item)  # ახალი რეპლიკა → on_item

    def run(self, coro) -> None:
        """ფონური ამოცანის გაშვება (ისე, რომ Python-მა არ "დაკარგოს")."""
        task = asyncio.create_task(coro)  # ამოცანის შექმნა
        self.tasks.add(task)  # ვინახავთ მიმართვას
        task.add_done_callback(self.tasks.discard)  # დასრულებისას ვშლით

    async def send(self, topic: str, text: str) -> None:
        """ტექსტის გაგზავნა ბრაუზერში (topic-ით: status, warning, evaluation...)."""
        try:  # გაგზავნის მცდელობა
            await self.ctx.room.local_participant.send_text(text, topic=topic)  # ოთახში გაგზავნა
        except Exception as exc:  # ვერ გაიგზავნა
            log_error(f"{topic} გაგზავნა", exc)  # ვწერთ შეცდომას

    async def post_metrics(self, items: list[dict]) -> None:
        """LiveKit-ის მეტრიკების გაგზავნა აპში (metrics.jsonl)."""
        try:  # გაგზავნის მცდელობა
            await self.app.post_json("/live/agent/metrics", {"items": items})  # აპზე POST
        except Exception as exc:  # ვერ გაიგზავნა
            log_error("მეტრიკა", exc)  # ვწერთ შეცდომას

    async def finish(self) -> None:
        """დასრულება: ვჩერდებით, ვიღებთ შეფასებას, ვაგზავნით და ვთიშავთ."""
        self.session.input.set_audio_enabled(False)  # კანდიდატის მიკროფონს აღარ ვუსმენთ
        for _ in range(300):  # მაქსიმუმ 60 წამი (300 × 0.2)
            if self.session.agent_state != "speaking":  # AI ლაპარაკს მორჩა?
                break  # ციკლიდან გამოსვლა
            await asyncio.sleep(0.2)  # ცოტა ვიცდით
        await self.send("interview.status", "შეფასება მზადდება...")  # სტატუსი ბრაუზერში
        try:  # შეფასების მოთხოვნა
            data = await self.app.post_json("/live/agent/finish", {"session_id": self.session_id, "transcript": self.transcript})  # აპი აფასებს
            await self.send("interview.evaluation", data["evaluation"])  # შეფასება ბრაუზერში
        except Exception as exc:  # შეფასება ჩავარდა
            log_error("შეფასება", exc)  # ვწერთ შეცდომას
            await self.send("interview.error", "შეფასება ვერ მოხერხდა. სცადეთ თავიდან.")  # ვატყობინებთ
        await asyncio.sleep(2)  # შეტყობინებას დრო მივცეთ
        self.ctx.shutdown("interview finished")  # აგენტი ტოვებს ოთახს

    def on_voice_fail(self, text: str) -> None:
        """TTS ჩავარდა: ჩატში გაფრთხილება."""
        self.run(self.send(  # ფონურად ვაგზავნით
            "interview.warning",  # გაფრთხილების თემა
            "🔇 AI-ს ხმა ვერ ამოვიდა (Gemini TTS): " + text[:200] + " — პასუხს ჩატში წაიკითხავთ, გასაუბრება გრძელდება.",  # ტექსტი
        ))

    def on_error(self, event) -> None:
        """სესიის ნებისმიერი შეცდომა: ვწერთ და ჩატში ვაჩვენებთ."""
        text = log_error(f"შეცდომა ({type(event.source).__name__})", event.error)  # ჩაწერა
        self.run(self.send("interview.warning", f"⚠️ აგენტის შეცდომა: {text[:300]}"))  # ჩატში გაფრთხილება

    def on_item(self, event: ConversationItemAddedEvent) -> None:
        """ახალი რეპლიკა: ტრანსკრიპტში ჩაწერა, მეტრიკები, საჭიროებისას დასრულება."""
        item = event.item  # ახალი ჩანაწერი
        if getattr(item, "type", "") != "message" or item.role not in ("user", "assistant"):  # შეტყობინება არაა?
            return  # გამოვტოვებთ
        text = (item.text_content or "").replace(END_MARKER, "").strip()  # სუფთა ტექსტი
        if item.role == "user" and text == GREETING and not self.transcript:  # ეს ჩვენი ხელოვნური მისალმებაა?
            return  # ტრანსკრიპტში არ ვწერთ
        if text:  # ტექსტი არის?
            self.transcript.append({"role": item.role, "text": text[:5000]})  # ვამატებთ ტრანსკრიპტს

        names = USER_METRICS if item.role == "user" else AGENT_METRICS  # რომელი მეტრიკები გვჭირდება
        report = item.metrics or {}  # LiveKit-ის გაზომვები
        items = [  # ჩვენს ფორმატში
            {"stage": stage, "ms": round(report[key] * 1000)}  # წამები → მილიწამები
            for key, stage in names.items()  # თითოეული მეტრიკა
            if report.get(key) is not None and report[key] >= 0  # მხოლოდ ნამდვილი მნიშვნელობები
        ]
        if items:  # რამე გაიზომა?
            self.run(self.post_metrics(items))  # ფონურად ვაგზავნით

        if item.role == "assistant" and self.agent.said_goodbye and not self.finishing:  # AI დაემშვიდობა?
            self.finishing = True  # მეორედ აღარ დავიწყოთ
            self.run(self.finish())  # დასრულება
