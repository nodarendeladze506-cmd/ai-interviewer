"""STT ადაპტერი: ხმა → ტექსტი ჩვენი /transcribe-ით (Gemini კარგად იცის ქართული)."""

import asyncio  # შეკუმშვა ცალკე ნაკადში
import base64  # ბაიტები → ტექსტი JSON-ისთვის

from livekit import rtc  # აუდიო ფრეიმები
from livekit.agents import APIConnectOptions, stt, utils  # LiveKit-ის STT ნაწილები
from livekit.agents.types import NOT_GIVEN, NotGivenOr  # "არ მოცემულა" ტიპები

from .app_client import AppClient  # აპთან კავშირი
from .audio import compress_audio  # Opus/WAV შეკუმშვა
from .settings import MIN_SPEECH_SECONDS  # მინიმალური ხანგრძლივობა


def _text_event(text: str) -> stt.SpeechEvent:
    """საბოლოო ტრანსკრიფციის მოვლენა მოცემული ტექსტით."""
    return stt.SpeechEvent(  # LiveKit-ის ფორმატი
        type=stt.SpeechEventType.FINAL_TRANSCRIPT,  # საბოლოო შედეგი
        alternatives=[stt.SpeechData(language="ka", text=text)],  # ქართული ტექსტი
    )


class AppSTT(stt.STT):
    """მთლიანი ფრაზა ერთად იგზავნება (არა სტრიმინგი)."""

    def __init__(self, app: AppClient):
        super().__init__(capabilities=stt.STTCapabilities(streaming=False, interim_results=False))  # სტრიმინგის გარეშე
        self.app = app  # აპის კლიენტი

    @property
    def model(self) -> str:
        return "gemini-stt"  # სახელი მეტრიკებისთვის

    @property
    def provider(self) -> str:
        return "ai-interviewer"  # პროვაიდერის სახელი

    async def _recognize_impl(
        self,
        buffer: utils.AudioBuffer,  # ჩაწერილი ხმა
        *,
        language: NotGivenOr[str] = NOT_GIVEN,  # ენა (არ ვიყენებთ)
        conn_options: APIConnectOptions,  # კავშირის პარამეტრები
    ) -> stt.SpeechEvent:
        frame = rtc.combine_audio_frames(buffer)  # ერთ ფრეიმად გაერთიანება
        if frame.duration < MIN_SPEECH_SECONDS:  # ძალიან მოკლეა (ხველა, ხმაური)?
            return _text_event("")  # ცარიელი ტექსტი
        audio, mime_type = await asyncio.to_thread(compress_audio, frame)  # შეკუმშვა (ლუპს არ ბლოკავს)
        data = await self.app.post_json("/transcribe", {  # აპზე გაგზავნა
            "session_id": self.app.session_id,  # სესია
            "audio": base64.b64encode(audio).decode("ascii"),  # ხმა base64-ით
            "mime_type": mime_type,  # ფორმატი
        })
        return _text_event(data.get("text", ""))  # ამოცნობილი ტექსტი
