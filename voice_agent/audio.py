"""ხმის დამუშავება: WAV 16k, Opus შეკუმშვა, სიჩუმის WAV."""

import io  # მეხსიერებაში "ფაილისთვის"
import wave  # WAV ფორმატის ჩასაწერად

import av  # Opus/OGG კოდირებისთვის (FFmpeg)
import numpy as np  # ხმის მასივებისთვის
from livekit import rtc  # LiveKit-ის აუდიო ფრეიმები
from livekit.agents import utils  # AudioBuffer ტიპი

from .logs import log_error  # შეცდომის ჩასაწერად
from .settings import READ_CHARS_PER_SECOND, STT_SAMPLE_RATE, TTS_SAMPLE_RATE  # სიხშირეები


def to_wav_16k(buffer: utils.AudioBuffer) -> bytes:
    """მონო 16 kHz WAV: 48k-ზე ~3-ჯერ პატარაა, Gemini-ზე სწრაფად იტვირთება."""
    frame = rtc.combine_audio_frames(buffer)  # ნაწილებს ერთ ფრეიმად ვაერთებთ
    if frame.sample_rate == STT_SAMPLE_RATE:  # უკვე 16k-ია?
        return frame.to_wav_bytes()  # პირდაპირ WAV
    resampler = rtc.AudioResampler(frame.sample_rate, STT_SAMPLE_RATE, num_channels=frame.num_channels)  # სიხშირის შემცვლელი
    frames = resampler.push(frame) + resampler.flush()  # გადაყვანა 16k-ზე
    return rtc.combine_audio_frames(frames).to_wav_bytes() if frames else frame.to_wav_bytes()  # შედეგი WAV-ად


def to_ogg_opus(frame: rtc.AudioFrame) -> bytes:
    """მონო 16 kHz Opus (24 kbit/s): WAV-ზე ~8-ჯერ პატარა."""
    pcm = np.frombuffer(to_wav_16k(frame)[44:], dtype=np.int16)  # WAV-ის 44-ბაიტიან თავს ვაშორებთ
    out_buf = io.BytesIO()  # შედეგის "ფაილი" მეხსიერებაში
    with av.open(out_buf, "w", format="ogg") as out:  # OGG კონტეინერის გახსნა
        stream = out.add_stream("libopus", rate=STT_SAMPLE_RATE)  # Opus ნაკადი
        stream.codec_context.bit_rate = 24000  # ხარისხი: 24 kbit/s
        stream.codec_context.layout = "mono"  # ერთი არხი
        audio = av.AudioFrame.from_ndarray(pcm.reshape(1, -1), format="s16", layout="mono")  # მასივი → ფრეიმი
        audio.sample_rate = STT_SAMPLE_RATE  # ფრეიმის სიხშირე
        for packet in stream.encode(audio):  # კოდირება
            out.mux(packet)  # პაკეტის ჩაწერა
        for packet in stream.encode(None):  # დარჩენილის "გამორეცხვა"
            out.mux(packet)  # ბოლო პაკეტები
    return out_buf.getvalue()  # მზა ბაიტები


def compress_audio(frame: rtc.AudioFrame) -> tuple[bytes, str]:
    """Opus თუ გამოვიდა, თორემ WAV; აბრუნებს (ბაიტები, mime_type)."""
    try:  # ჯერ Opus-ს ვცდით
        return to_ogg_opus(frame), "audio/ogg"  # წარმატება
    except Exception as exc:  # Opus ვერ შედგა
        log_error("Opus", exc)  # ვწერთ შეცდომას
        return to_wav_16k(frame), "audio/wav"  # სარეზერვო: WAV


def silent_wav(text: str) -> bytes:
    """სიჩუმე ტექსტის წასაკითხი ხანგრძლივობით (როცა TTS ჩავარდა)."""
    seconds = min(max(len(text) / READ_CHARS_PER_SECOND, 1.0), 15.0)  # 1-დან 15 წამამდე
    pcm = np.zeros(int(seconds * TTS_SAMPLE_RATE), dtype=np.int16)  # ნულები = სიჩუმე
    buffer = io.BytesIO()  # მეხსიერების "ფაილი"
    with wave.open(buffer, "wb") as out:  # WAV-ის ჩაწერა
        out.setnchannels(1)  # მონო
        out.setsampwidth(2)  # 16-ბიტი (2 ბაიტი)
        out.setframerate(TTS_SAMPLE_RATE)  # 24k
        out.writeframes(pcm.tobytes())  # მონაცემები
    return buffer.getvalue()  # WAV ბაიტები
