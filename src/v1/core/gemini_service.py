import json
from collections.abc import AsyncGenerator

import httpx

from src.settings import Settings


class GeminiService:
    URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"

    def __init__(self, settings: Settings):
        self.settings = settings

    async def stream(self, message: str) -> AsyncGenerator[str, None]:
        payload = {
            "model": self.settings.gemini_model,
            "messages": [{"role": "user", "content": message}],
            "max_tokens": self.settings.max_tokens,
            "stream": True,
        }
        async with (
            httpx.AsyncClient(timeout=self.settings.timeout) as client,
            client.stream(
                "POST",
                self.URL,
                headers={"Authorization": f"Bearer {self.settings.gemini_key}"},
                json=payload,
            ) as response,
        ):
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    return
                event = json.loads(data)
                if "error" in event:
                    raise ValueError("Gemini stream error")
                choices = event.get("choices")
                if choices and (text := choices[0].get("delta", {}).get("content")):
                    yield text
