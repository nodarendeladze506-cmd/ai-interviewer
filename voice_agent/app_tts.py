"""TTS adapter: text to speech through our /speak endpoint (LiveKit sends it sentence by sentence)."""

import asyncio

from livekit.agents import DEFAULT_API_CONNECT_OPTIONS, APIConnectOptions, tts, utils

from .app_client import AppClient
from .audio import silent_wav
from .logs import log_error
from .settings import TTS_PAUSE_SECONDS, TTS_SAMPLE_RATE


class AppTTS(tts.TTS):
    """On failure: stays muted for TTS_PAUSE_SECONDS and calls on_fail."""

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
    """Speech for one piece of text."""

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
