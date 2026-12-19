"""STT adapter: speech to text through our /transcribe endpoint (Gemini, good with Georgian)."""

import asyncio
import base64

from livekit import rtc
from livekit.agents import APIConnectOptions, stt, utils
from livekit.agents.types import NOT_GIVEN, NotGivenOr

from .app_client import AppClient
from .audio import compress_audio
from .logs import log_error
from .settings import MIN_SPEECH_SECONDS


def _text_event(text: str) -> stt.SpeechEvent:
    """A final transcript event with the given text."""
    return stt.SpeechEvent(
        type=stt.SpeechEventType.FINAL_TRANSCRIPT,
        alternatives=[stt.SpeechData(language="ka", text=text)],
    )


class AppSTT(stt.STT):
    """Sends each whole utterance at once (no streaming)."""

    def __init__(self, app: AppClient):
        super().__init__(capabilities=stt.STTCapabilities(streaming=False, interim_results=False))
        self.app = app
        self.on_audio = None
        self.on_fail = None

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
            return _text_event("")
        if self.on_audio:
            self.on_audio(frame)
        try:
            audio, mime_type = await asyncio.to_thread(compress_audio, frame)
            data = await self.app.post_json("/transcribe", {
                "session_id": self.app.session_id,
                "audio": base64.b64encode(audio).decode("ascii"),
                "mime_type": mime_type,
            })
        except Exception as exc:
            text = log_error("STT", exc)
            if self.on_fail:
                self.on_fail(text)
            return _text_event("")
        return _text_event(data.get("text", ""))
