import os
from pathlib import Path

from dotenv import load_dotenv


class Settings:
    def __init__(self):
        load_dotenv(Path(__file__).resolve().parents[1] / ".env")
        self.groq_key = os.getenv("GROQ_API_KEY")
        self.gemini_key = os.getenv("GEMINI_API_KEY")
        self.gemini_model = os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite"
        self.groq_model = os.getenv("GROQ_MODEL") or "openai/gpt-oss-20b"
        self.temperature = 1
        self.top_p = 1
        self.reasoning_effort = "medium"
        self.max_tokens = 2048
        self.timeout = 30
