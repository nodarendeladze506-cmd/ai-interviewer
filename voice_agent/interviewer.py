"""Interviewer: AI ინტერვიუერი — მისალმება, END_MARKER-ის შემჩნევა, ტექსტის გასუფთავება."""

from livekit.agents import Agent, llm  # LiveKit-ის Agent კლასი

from .settings import END_MARKER, GREETING  # მუდმივები
from .text import clean_text  # გამწმენდი


class Interviewer(Agent):
    """ჩვენი აგენტი: LiveKit-ის Agent + ჩვენი წესები."""

    def __init__(self, instructions: str):
        super().__init__(instructions=instructions)  # სისტემური ინსტრუქცია აპიდან
        self.said_goodbye = False  # AI-მ უკვე თქვა დასრულება?

    async def on_enter(self) -> None:
        self.session.generate_reply(user_input=GREETING)  # ზარის დასაწყისში AI იწყებს

    async def llm_node(self, chat_ctx, tools, model_settings):
        """LLM-ის ტექსტს ატარებს და END_MARKER-ს ამჩნევს."""
        seen = ""  # აქამდე მიღებული ტექსტი
        async for chunk in Agent.default.llm_node(self, chat_ctx, tools, model_settings):  # სტანდარტული LLM
            if isinstance(chunk, str):  # უბრალო ტექსტი
                seen += chunk  # ვამატებთ
            elif isinstance(chunk, llm.ChatChunk) and chunk.delta and chunk.delta.content:  # ChatChunk
                seen += chunk.delta.content  # მისი ტექსტი
            if END_MARKER in seen:  # ნიშანი გამოჩნდა?
                self.said_goodbye = True  # გასაუბრება მთავრდება
            yield chunk  # ნაჭერს უცვლელად ვატარებთ

    async def tts_node(self, text, model_settings):
        return Agent.default.tts_node(self, clean_text(text), model_settings)  # ხმამდე ვასუფთავებთ

    async def transcription_node(self, text, model_settings):
        return Agent.default.transcription_node(self, clean_text(text), model_settings)  # ჩატამდე ვასუფთავებთ
