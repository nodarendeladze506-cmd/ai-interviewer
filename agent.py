"""LiveKit ხმოვანი აგენტი: ცოცხალი გასაუბრება (VAD -> STT -> LLM -> TTS).

გაშვება (მეორე ტერმინალში, ვებ-აპის გვერდით):  python agent.py dev
ნაწილები voice_agent/ საქაღალდეშია; აქ მხოლოდ "აწყობაა".
"""

from livekit.agents import AgentServer, AgentSession, JobContext, JobProcess, cli  # LiveKit-ის სერვერი
from livekit.plugins import silero  # Silero VAD (ხმის აღმომჩენი)

from voice_agent.app_client import AppClient  # აპთან კავშირი
from voice_agent.app_llm import make_llm  # LLM-ის არჩევა
from voice_agent.app_stt import AppSTT  # ხმა → ტექსტი
from voice_agent.app_tts import AppTTS  # ტექსტი → ხმა
from voice_agent.call import InterviewCall  # ზარის ლოგიკა
from voice_agent.interviewer import Interviewer  # AI ინტერვიუერი
from voice_agent.logs import log_error, log_warnings_to_file  # ლოგები
from voice_agent.settings import AGENT_NAME  # აგენტის სახელი


def prewarm(proc: JobProcess) -> None:
    """VAD-ს წინასწარ ვტვირთავთ, რომ ზარი სწრაფად დაიწყოს."""
    proc.userdata["vad"] = silero.VAD.load()  # მოდელი პროცესის მეხსიერებაში


server = AgentServer(setup_fnc=prewarm)  # აგენტის სერვერი


@server.rtc_session(agent_name=AGENT_NAME)  # ამ სახელით გამოიძახებს LiveKit
async def entrypoint(ctx: JobContext) -> None:
    """ყოველი ახალი ზარი აქედან იწყება."""
    log_warnings_to_file()  # გაფრთხილებები ფაილში
    session_id = ctx.room.name  # ოთახის სახელი = სესიის id
    print(f"[Agent] ზარი დაიწყო: {session_id}")  # ტერმინალში ბეჭდვა
    app = AppClient(session_id)  # აპის კლიენტი
    ctx.add_shutdown_callback(app.close)  # ბოლოს კავშირს დავხურავთ

    try:  # სესიის ინფორმაციის წამოღება
        info = await app.get_json(f"/live/agent/session/{session_id}")  # ინსტრუქცია + სტატუსი
    except Exception as exc:  # ვერ წამოვიღეთ
        log_error("სესიის წაკითხვა", exc)  # ვწერთ შეცდომას
        raise  # ზარს ვწყვეტთ
    if info.get("finished"):  # უკვე დასრულებულია?
        return  # არაფერს ვაკეთებთ

    voice = AppTTS(app)  # ხმის ძრავა
    session = AgentSession(  # ხმოვანი სესია: VAD + STT + LLM + TTS
        vad=ctx.proc.userdata["vad"],  # წინასწარ ჩატვირთული VAD
        stt=AppSTT(app),  # ჩვენი STT
        llm=make_llm(app),  # ჩვენი LLM
        tts=voice,  # ჩვენი TTS
        turn_handling={"turn_detection": "vad", "endpointing": {"min_delay": 0.8}},  # 0.8 წმ სიჩუმე = რიგის დასრულება
    )
    agent = Interviewer(info["instruction"])  # ინტერვიუერი აპის ინსტრუქციით
    InterviewCall(ctx, app, session, agent, voice)  # მოვლენების მიერთება
    await session.start(agent=agent, room=ctx.room, record=False)  # ზარის დაწყება


if __name__ == "__main__":  # თუ ფაილი პირდაპირ გაიშვა
    cli.run_app(server)  # LiveKit-ის CLI (dev / start)
