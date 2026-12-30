from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import aclosing

import httpx
from groq import GroqError

from src.logger import log
from src.v1.core.gemini_service import GeminiService
from src.v1.core.groq_service import GroqService


class NoProviderConfigured(Exception):
    pass


class ProviderUnavailable(Exception):
    pass


class LLMProvider:
    def __init__(self, primary: GroqService | None, backup: GeminiService | None):
        self.primary = primary
        self.backup = backup

    async def stream(self, message: str) -> AsyncIterator[str]:
        if self.primary is None and self.backup is None:
            log.error("No chat provider configured")
            raise NoProviderConfigured("No chat provider configured.")

        # Select the provider before sending headers. Never mix two answers.
        for name, provider in (("groq", self.primary), ("gemini", self.backup)):
            if provider is None:
                continue
            if provider is self.backup and self.primary is not None:
                log.info("Falling back to Gemini")
            stream = provider.stream(message)
            try:
                first = await anext(stream)
            except (GroqError, httpx.HTTPError, ValueError, StopAsyncIteration) as exc:
                log.warning("provider=%s failed reason=%s", name, type(exc).__name__)
                continue
            log.info("provider=%s stream started", name)
            return self._with_first(first, stream)

        if self.backup is None:
            raise ProviderUnavailable("Groq unavailable and Gemini is not configured.")
        raise ProviderUnavailable("Chat providers unavailable.")

    @staticmethod
    async def _with_first(
        first: str, rest: AsyncGenerator[str, None]
    ) -> AsyncIterator[str]:
        async with aclosing(rest):
            yield first
            async for text in rest:
                yield text
