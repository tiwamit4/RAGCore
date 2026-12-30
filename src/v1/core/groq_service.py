from collections.abc import AsyncGenerator

from groq import AsyncGroq

from src.settings import Settings


class GroqService:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def stream(self, message: str) -> AsyncGenerator[str, None]:
        async with AsyncGroq(
            api_key=self.settings.groq_key, timeout=self.settings.timeout, max_retries=0
        ) as client:
            stream = await client.chat.completions.create(
                model=self.settings.groq_model,
                messages=[{"role": "user", "content": message}],
                temperature=self.settings.temperature,
                max_completion_tokens=self.settings.max_tokens,
                top_p=self.settings.top_p,
                reasoning_effort=self.settings.reasoning_effort,
                stream=True,
                stop=None,
            )
            async with stream:
                async for chunk in stream:
                    if chunk.choices and (content := chunk.choices[0].delta.content):
                        yield content
