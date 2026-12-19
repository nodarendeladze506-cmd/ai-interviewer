"""AppClient: how the agent talks to our FastAPI app over HTTP."""

import aiohttp

from .settings import AGENT_SECRET, APP_URL


class AppClient:
    """Session instruction, STT, TTS, evaluation and metrics, all through the app."""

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
