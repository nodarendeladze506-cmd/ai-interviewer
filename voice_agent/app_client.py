"""AppClient: აგენტი ამით ელაპარაკება ჩვენს FastAPI აპს (HTTP)."""

import aiohttp  # ასინქრონული HTTP კლიენტი

from .settings import AGENT_SECRET, APP_URL  # აპის მისამართი და საიდუმლო


class AppClient:
    """სესიის ინსტრუქცია, STT, TTS, შეფასება და მეტრიკები — ყველა აპიდან."""

    def __init__(self, session_id: str):
        self.session_id = session_id  # რომელი გასაუბრებაა
        self.http = aiohttp.ClientSession(  # ერთი HTTP სესია მთელი ზარისთვის
            headers={"X-Agent-Secret": AGENT_SECRET},  # ყველა მოთხოვნას საიდუმლო მიჰყვება
            timeout=aiohttp.ClientTimeout(total=120),  # მაქსიმუმ 120 წამი
        )

    async def _check(self, resp: aiohttp.ClientResponse) -> None:
        if resp.status >= 400:  # შეცდომის კოდია?
            raise RuntimeError(f"{resp.url.path}: {resp.status} {await resp.text()}")  # ვაგდებთ შეცდომას

    async def get_json(self, path: str) -> dict:
        async with self.http.get(APP_URL + path) as resp:  # GET მოთხოვნა
            await self._check(resp)  # შემოწმება
            return await resp.json()  # JSON პასუხი

    async def post_json(self, path: str, body: dict) -> dict:
        async with self.http.post(APP_URL + path, json=body) as resp:  # POST JSON-ით
            await self._check(resp)  # შემოწმება
            return await resp.json()  # JSON პასუხი

    async def post_bytes(self, path: str, body: dict) -> bytes:
        async with self.http.post(APP_URL + path, json=body) as resp:  # POST (მაგ. /speak)
            await self._check(resp)  # შემოწმება
            return await resp.read()  # ნედლი ბაიტები (WAV)

    async def close(self) -> None:
        await self.http.close()  # კავშირის დახურვა ზარის ბოლოს
