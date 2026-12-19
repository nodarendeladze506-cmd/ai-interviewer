"""LLM ადაპტერი: LiveKit-ის "ტვინი" ჩვენი /live/agent/reply-ით."""

from livekit.agents import DEFAULT_API_CONNECT_OPTIONS, llm, utils  # LiveKit-ის LLM ნაწილები
from livekit.plugins import google  # Google-ის მზა LLM (google რეჟიმისთვის)

from .app_client import AppClient  # აპთან კავშირი
from .settings import GEMINI_API_KEY, LIVE_LLM, LLM_MODELS  # პარამეტრები


class AppLLM(llm.LLM):
    """LLM ჩვენი აპით: იგივე Gemini გამოძახება (retry, fallback), რაც ჩატში."""

    def __init__(self, app: AppClient):
        super().__init__()  # მშობლის ინიციალიზაცია
        self.app = app  # აპის კლიენტი

    @property
    def model(self) -> str:
        return "gemini-app"  # სახელი მეტრიკებისთვის

    @property
    def provider(self) -> str:
        return "ai-interviewer"  # პროვაიდერის სახელი

    def chat(self, *, chat_ctx, tools=None, conn_options=DEFAULT_API_CONNECT_OPTIONS, **kwargs):
        return AppLLMStream(self, chat_ctx=chat_ctx, tools=tools or [], conn_options=conn_options)  # პასუხის ნაკადი


class AppLLMStream(llm.LLMStream):
    """ისტორიას აპს უგზავნის და პასუხს ერთ ნაჭრად აბრუნებს."""

    async def _run(self) -> None:
        app = self._llm.app  # აპის კლიენტი
        messages = [  # ისტორია აპის ფორმატში
            {"role": item.role, "text": (item.text_content or "")[:5000]}  # როლი + ტექსტი (მაქს. 5000)
            for item in self._chat_ctx.items  # ყველა ჩანაწერი
            if getattr(item, "type", "") == "message"  # მხოლოდ შეტყობინებები
            and item.role in ("user", "assistant")  # მხოლოდ კანდიდატი და AI
            and item.text_content  # ცარიელები არა
        ][-400:]  # ბოლო 400
        data = await app.post_json("/live/agent/reply", {"session_id": app.session_id, "messages": messages})  # აპს ვეკითხებით
        self._event_ch.send_nowait(llm.ChatChunk(  # პასუხს LiveKit-ს ვაწვდით
            id=utils.shortuuid(),  # უნიკალური id
            delta=llm.ChoiceDelta(role="assistant", content=data.get("text", "")),  # AI-ს ტექსტი
        ))


def make_llm(app: AppClient) -> llm.LLM:
    """LIVE_LLM=app → ჩვენი აპი; LIVE_LLM=google → სტრიმინგი (ნაკლები TTFT)."""
    if LIVE_LLM == "google":  # პირდაპირი რეჟიმი
        return llm.FallbackAdapter([  # თუ ერთი მოდელი ჩავარდა, შემდეგს ცდის
            google.LLM(model=m, api_key=GEMINI_API_KEY, temperature=0.7) for m in LLM_MODELS  # მოდელი სიიდან
        ])
    return AppLLM(app)  # ნაგულისხმევი: ჩვენი აპი
