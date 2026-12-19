"""LLM adapter: LiveKit's LLM through our /live/agent/reply endpoint."""

from livekit.agents import DEFAULT_API_CONNECT_OPTIONS, llm, utils
from livekit.plugins import google

from .app_client import AppClient
from .settings import GEMINI_API_KEY, LIVE_LLM, LLM_MODELS


class AppLLM(llm.LLM):
    """LLM through our app: the same Gemini call (retries, fallback) as the chat."""

    def __init__(self, app: AppClient):
        super().__init__()
        self.app = app

    @property
    def model(self) -> str:
        return "gemini-app"

    @property
    def provider(self) -> str:
        return "ai-interviewer"

    def chat(self, *, chat_ctx, tools=None, conn_options=DEFAULT_API_CONNECT_OPTIONS, **kwargs):
        return AppLLMStream(self, chat_ctx=chat_ctx, tools=tools or [], conn_options=conn_options)


class AppLLMStream(llm.LLMStream):
    """Send the history to the app and return the reply as one chunk."""

    async def _run(self) -> None:
        app = self._llm.app
        messages = [
            {"role": item.role, "text": (item.text_content or "")[:5000]}
            for item in self._chat_ctx.items
            if getattr(item, "type", "") == "message"
            and item.role in ("user", "assistant")
            and item.text_content
        ][-400:]
        data = await app.post_json("/live/agent/reply", {"session_id": app.session_id, "messages": messages})
        self._event_ch.send_nowait(llm.ChatChunk(
            id=utils.shortuuid(),
            delta=llm.ChoiceDelta(role="assistant", content=data.get("text", "")),
        ))


def make_llm(app: AppClient) -> llm.LLM:
    """LIVE_LLM=app (default): through our app. LIVE_LLM=google: streaming Gemini plugin (lower TTFT)."""
    if LIVE_LLM == "google":
        return llm.FallbackAdapter([
            google.LLM(model=m, api_key=GEMINI_API_KEY, temperature=0.7) for m in LLM_MODELS
        ])
    return AppLLM(app)
