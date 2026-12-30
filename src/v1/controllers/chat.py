from collections.abc import AsyncIterator

from fastapi import HTTPException

from src.v1.core.llm_provider import (
    LLMProvider,
    NoProviderConfigured,
    ProviderUnavailable,
)


class ChatController:
    def __init__(self, provider: LLMProvider):
        self.provider = provider

    async def stream(self, message: str) -> AsyncIterator[str]:
        try:
            return await self.provider.stream(message)
        except NoProviderConfigured as exc:
            raise HTTPException(503, str(exc)) from exc
        except ProviderUnavailable as exc:
            raise HTTPException(502, str(exc)) from exc
