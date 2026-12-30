import json
from unittest import TestCase
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from src.application import Application
from src.dependencies import AppDependencies
from src.settings import Settings


class TestChatAPI(TestCase):
    url = "/v1/chat/stream"

    def setUp(self):
        with (
            patch("src.settings.load_dotenv"),
            patch.dict(
                "os.environ", {"GROQ_API_KEY": "test", "GEMINI_API_KEY": "test"}
            ),
        ):
            self.settings = Settings()
        app = Application()
        app.dependency_overrides[AppDependencies.settings] = self.get_settings
        self.client = self.enterContext(TestClient(app))
        self.hosts = []
        self.rate_limited = True
        self.enterContext(patch.object(httpx.AsyncClient, "send", self.respond))

    def get_settings(self):
        return self.settings

    async def respond(self, request, **kwargs):
        self.hosts.append(request.url.host)
        payload = json.loads(request.content)
        self.assertTrue(payload["stream"])
        self.assertEqual(payload["messages"], [{"role": "user", "content": "hi"}])
        if request.url.host == "api.groq.com":
            self.assertEqual(payload["model"], self.settings.groq_model)
            if self.rate_limited:
                return httpx.Response(
                    429, request=request, json={"error": {"message": "busy"}}
                )
        else:
            self.assertEqual(payload["model"], self.settings.gemini_model)
        return httpx.Response(
            200,
            request=request,
            headers={"content-type": "text/event-stream"},
            text='data: {"choices":[{"delta":{"content":"Hello"}}]}\n\ndata: [DONE]\n\n',
        )

    def test_groq_success(self):
        self.rate_limited = False
        result = self.client.post(self.url, json={"message": "hi"})
        self.assertEqual(result.text, "Hello")
        self.assertEqual(self.hosts, ["api.groq.com"])

    def test_rate_limit_uses_gemini(self):
        result = self.client.post(self.url, json={"message": "hi"})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.text, "Hello")
        self.assertTrue(result.headers["content-type"].startswith("text/plain"))
        self.assertEqual(
            self.hosts, ["api.groq.com", "generativelanguage.googleapis.com"]
        )

    def test_fallback_logs_are_correlated_and_exclude_content(self):
        self.settings.groq_key = "private-groq-key"
        self.settings.gemini_key = "private-gemini-key"
        with self.assertLogs("rag", level="INFO") as captured:
            result = self.client.post(
                self.url + "?q=private-query", json={"message": "hi"}
            )
        self.assertEqual(result.status_code, 200)
        lines = [record.getMessage() for record in captured.records]
        self.assertEqual(len({line.split()[0] for line in lines}), 1)
        self.assertRegex(lines[0], r"^request_id=[a-f0-9]{32} ")
        output = "\n".join(lines)
        self.assertIn("provider=groq failed", output)
        self.assertIn("provider=gemini stream started", output)
        self.assertIn("POST /v1/chat/stream status=200 finished=True", output)
        for value in ("private-", "hi", "Hello", "busy"):
            self.assertNotIn(value, output)

    def test_blank_message(self):
        self.assertEqual(
            self.client.post(self.url, json={"message": " "}).status_code, 422
        )
        self.assertFalse(self.hosts)

    def test_no_keys(self):
        self.settings.groq_key = self.settings.gemini_key = None
        self.assertEqual(
            self.client.post(self.url, json={"message": "hi"}).status_code, 503
        )

    def test_no_backup(self):
        self.settings.gemini_key = None
        self.assertEqual(
            self.client.post(self.url, json={"message": "hi"}).status_code, 502
        )
