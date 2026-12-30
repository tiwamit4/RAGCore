from typing import Annotated

from fastapi import Depends

from src.dependencies import AppDependencies
from src.settings import Settings
from src.v1.controllers.chat import ChatController
from src.v1.core.gemini_service import GeminiService
from src.v1.core.groq_service import GroqService
from src.v1.core.llm_provider import LLMProvider


class ChatDependencies:
    @staticmethod
    def controller(
        settings: Annotated[Settings, Depends(AppDependencies.settings)],
    ) -> ChatController:
        primary = GroqService(settings) if settings.groq_key else None
        backup = GeminiService(settings) if settings.gemini_key else None
        return ChatController(LLMProvider(primary, backup))
