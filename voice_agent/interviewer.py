"""Interviewer: greets, notices END_MARKER and cleans the text before it is spoken."""

from livekit.agents import Agent, llm

from .settings import END_MARKER, GREETING
from .text import clean_text


class Interviewer(Agent):
    """Our agent: LiveKit's Agent plus our rules."""

    def __init__(self, instructions: str):
        super().__init__(instructions=instructions)
        self.said_goodbye = False

    async def on_enter(self) -> None:
        self.session.generate_reply(user_input=GREETING)

    async def llm_node(self, chat_ctx, tools, model_settings):
        """Pass the LLM text through and notice END_MARKER (the interview is over)."""
        seen = ""
        async for chunk in Agent.default.llm_node(self, chat_ctx, tools, model_settings):
            if isinstance(chunk, str):
                seen += chunk
            elif isinstance(chunk, llm.ChatChunk) and chunk.delta and chunk.delta.content:
                seen += chunk.delta.content
            if END_MARKER in seen:
                self.said_goodbye = True
            yield chunk

    async def tts_node(self, text, model_settings):
        return Agent.default.tts_node(self, clean_text(text), model_settings)

    async def transcription_node(self, text, model_settings):
        return Agent.default.transcription_node(self, clean_text(text), model_settings)
