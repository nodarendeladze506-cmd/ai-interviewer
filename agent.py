"""LiveKit voice agent: a live interview you can interrupt (VAD -> STT -> LLM -> TTS).

Run next to the web app (second terminal):  python agent.py dev
The parts live in voice_agent/; this file only wires them together.
"""

from livekit.agents import AgentServer, AgentSession, AutoSubscribe, JobContext, JobProcess, cli, room_io
from livekit.plugins import silero

from voice_agent.app_client import AppClient
from voice_agent.app_llm import make_llm
from voice_agent.app_stt import AppSTT
from voice_agent.app_tts import AppTTS
from voice_agent.call import InterviewCall
from voice_agent.interviewer import Interviewer
from voice_agent.logs import log_error, log_warnings_to_file
from voice_agent.settings import AGENT_NAME


def prewarm(proc: JobProcess) -> None:
    """Load the VAD once per process so a call starts quickly."""
    proc.userdata["vad"] = silero.VAD.load()


server = AgentServer(setup_fnc=prewarm)


@server.rtc_session(agent_name=AGENT_NAME)
async def entrypoint(ctx: JobContext) -> None:
    """Every new call starts here."""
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
    ears = AppSTT(app)
    session = AgentSession(
        vad=ctx.proc.userdata["vad"],
        stt=ears,
        llm=make_llm(app),
        tts=voice,
        turn_handling={"turn_detection": "vad", "endpointing": {"min_delay": 0.8}},
    )
    agent = Interviewer(info["instruction"])
    InterviewCall(ctx, app, session, agent, voice, ears, voice_consent=info.get("voice_consent", False))
    await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)
    await session.start(
        agent=agent,
        room=ctx.room,
        record=False,
        room_options=room_io.RoomOptions(participant_identity=info["candidate_identity"]),
    )


if __name__ == "__main__":
    cli.run_app(server)
