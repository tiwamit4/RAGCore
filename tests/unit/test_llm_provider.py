from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock

import httpx

from src.v1.core.llm_provider import LLMProvider, ProviderUnavailable


class TestLLMProvider(IsolatedAsyncioTestCase):
    @staticmethod
    async def chunks(*items):
        for item in items:
            if isinstance(item, Exception):
                raise item
            yield item

    async def test_primary_keeps_first_chunk(self):
        primary, backup = Mock(), Mock()
        primary.stream.return_value = self.chunks("one", " two")
        stream = await LLMProvider(primary, backup).stream("hi")
        self.assertEqual([part async for part in stream], ["one", " two"])
        backup.stream.assert_not_called()

    async def test_empty_primary_uses_backup(self):
        primary, backup = Mock(), Mock()
        primary.stream.return_value = self.chunks()
        backup.stream.return_value = self.chunks("backup")
        stream = await LLMProvider(primary, backup).stream("hi")
        self.assertEqual([part async for part in stream], ["backup"])

    async def test_failure_after_first_chunk_never_switches(self):
        primary, backup = Mock(), Mock()
        primary.stream.return_value = self.chunks("one", httpx.ReadError("lost"))
        stream = await LLMProvider(primary, backup).stream("hi")
        self.assertEqual(await anext(stream), "one")
        with self.assertRaises(httpx.ReadError):
            await anext(stream)
        backup.stream.assert_not_called()

    async def test_both_fail(self):
        primary, backup = Mock(), Mock()
        primary.stream.return_value = self.chunks(httpx.ReadTimeout("timeout"))
        backup.stream.return_value = self.chunks(ValueError("invalid event"))
        with self.assertRaises(ProviderUnavailable):
            await LLMProvider(primary, backup).stream("hi")
