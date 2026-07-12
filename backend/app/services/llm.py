from __future__ import annotations

from google import genai
from google.genai import types

from app.core.config import settings

SYSTEM_INSTRUCTION = """You are YouTube Brain, a chat interface over the user's watched YouTube videos.
Answer only from the supplied retrieved evidence. Do not use model memory for factual claims about
the user's watch history. Be concise, mention the relevant videos, and include timestamp links when
they are available. If the evidence is insufficient, say what is missing."""


class GeminiAnswerGenerator:
    def __init__(self, *, api_key: str | None = None, model: str | None = None):
        self._client = genai.Client(api_key=api_key or settings.gemini_api_key)
        self._model = model or settings.gemini_model

    def answer(self, *, question: str, context: str) -> str:
        response = self._client.models.generate_content(
            model=self._model,
            contents=f"Question:\n{question}\n\nRetrieved evidence:\n{context}\n\nAnswer with citations.",
            config=types.GenerateContentConfig(system_instruction=SYSTEM_INSTRUCTION),
        )
        return response.text or "I could not produce an answer from the retrieved evidence."
