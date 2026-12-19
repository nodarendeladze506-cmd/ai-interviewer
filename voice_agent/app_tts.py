"""TTS ადაპტერი: ტექსტი → ხმა ჩვენი /speak-ით (LiveKit წინადადება-წინადადება აგზავნის)."""

import asyncio  # ლუპის დროისთვის

from livekit.agents import DEFAULT_API_CONNECT_OPTIONS, APIConnectOptions, tts, utils  # LiveKit-ის TTS ნაწილები

from .app_client import AppClient  # აპთან კავშირი
from .audio import silent_wav  # სიჩუმე, თუ TTS ჩავარდა
from .logs import log_error  # შეცდომის ჩაწერა
from .settings import TTS_PAUSE_SECONDS, TTS_SAMPLE_RATE  # პარამეტრები


class AppTTS(tts.TTS):
    """ხმის ძრავა: შეცდომისას 120 წამით "დუმს" და on_fail-ს იძახებს."""

    def __init__(self, app: AppClient):
        super().__init__(  # მშობლის ინიციალიზაცია
            capabilities=tts.TTSCapabilities(streaming=False),  # სტრიმინგის გარეშე
            sample_rate=TTS_SAMPLE_RATE,  # 24k
            num_channels=1,  # მონო
        )
        self.app = app  # აპის კლიენტი
        self.muted_until = 0.0  # ამ დრომდე TTS-ს არ ვიძახებთ
        self.on_fail = None  # ფუნქცია, რომელიც შეცდომისას გამოიძახება

    @property
    def model(self) -> str:
        return "gemini-tts"  # სახელი მეტრიკებისთვის

    @property
    def provider(self) -> str:
        return "ai-interviewer"  # პროვაიდერის სახელი

    def synthesize(self, text: str, *, conn_options: APIConnectOptions = DEFAULT_API_CONNECT_OPTIONS) -> tts.ChunkedStream:
        return AppChunkedStream(tts=self, input_text=text, conn_options=conn_options)  # ერთი წინადადების ხმა


class AppChunkedStream(tts.ChunkedStream):
    """ერთი ტექსტის ნაჭრის ხმოვანება."""

    async def _run(self, output_emitter: tts.AudioEmitter) -> None:
        engine = self._tts  # ჩვენი AppTTS
        wav = None  # ჯერ ხმა არ გვაქვს
        loop = asyncio.get_running_loop()  # მიმდინარე ლუპი (დროისთვის)
        if loop.time() >= engine.muted_until:  # "დუმილის" დრო გავიდა?
            try:  # /speak-ის მცდელობა
                wav = await engine.app.post_bytes("/speak", {"session_id": engine.app.session_id, "text": self.input_text})  # ხმა აპიდან
            except Exception as exc:  # TTS ჩავარდა
                text = log_error("ხმა (TTS)", exc)  # ვწერთ შეცდომას
                engine.muted_until = loop.time() + TTS_PAUSE_SECONDS  # 120 წამით ვდუმვართ
                if engine.on_fail:  # თუ ვინმე ელოდება
                    engine.on_fail(text)  # ვატყობინებთ (ჩატში გაფრთხილება)
        if wav is None:  # ხმა არ გვაქვს
            wav = silent_wav(self.input_text)  # სიჩუმე, ტექსტი მაინც გამოჩნდება
        output_emitter.initialize(  # გამომტანის მომზადება
            request_id=utils.shortuuid(),  # უნიკალური id
            sample_rate=TTS_SAMPLE_RATE,  # 24k
            num_channels=1,  # მონო
            mime_type="audio/wav",  # ფორმატი
        )
        output_emitter.push(wav)  # ხმის გადაცემა
        output_emitter.flush()  # დასრულება
