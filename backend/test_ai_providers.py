import os
import unittest
from unittest.mock import MagicMock, patch

from google.genai.errors import APIError

import ai_providers
import summarizer


class TestDualAIProviders(unittest.TestCase):
    def test_1_gemini_success(self):
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = MagicMock(text="MAIN TOPIC:\nTest summary")

        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "gemini-2.5-flash"}):
            with patch("ai_providers.genai.Client", return_value=mock_client):
                result = ai_providers.generate_text_with_fallback("hello")

        self.assertEqual(result, "MAIN TOPIC:\nTest summary")
        self.assertEqual(mock_client.models.generate_content.call_count, 1)

    def test_2_gemini_retry_then_success(self):
        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = [
            TimeoutError("temporary timeout"),
            MagicMock(text="Recovered summary"),
        ]

        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            with patch("ai_providers.genai.Client", return_value=mock_client):
                with patch("ai_providers.time.sleep") as mock_sleep:
                    result = ai_providers.generate_with_gemini("hello", max_retries=2, base_delay=0.1)

        self.assertEqual(result, "Recovered summary")
        self.assertEqual(mock_client.models.generate_content.call_count, 2)
        mock_sleep.assert_called_once()

    def test_3_gemini_fails_ollama_fallback_succeeds(self):
        with patch.dict(
            os.environ,
            {
                "GEMINI_API_KEY": "test-key",
                "OLLAMA_BASE_URL": "http://localhost:11434",
                "OLLAMA_MODEL": "llama3.2:3b",
            },
        ):
            with patch("ai_providers.generate_with_gemini", side_effect=RuntimeError("Gemini down")):
                with patch("ai_providers.is_ollama_reachable", return_value=True):
                    mock_resp = MagicMock()
                    mock_resp.json.return_value = {"response": "Ollama fallback summary"}
                    with patch("ai_providers.requests.post", return_value=mock_resp):
                        result = ai_providers.generate_text_with_fallback("hello")

        self.assertEqual(result, "Ollama fallback summary")

    def test_4_gemini_fails_ollama_unavailable(self):
        with patch.dict(
            os.environ,
            {"GEMINI_API_KEY": "test-key", "OLLAMA_BASE_URL": "http://localhost:11434"},
        ):
            with patch("ai_providers.generate_with_gemini", side_effect=RuntimeError("Gemini down")):
                with patch("ai_providers.is_ollama_reachable", return_value=False):
                    with self.assertRaises(RuntimeError) as ctx:
                        ai_providers.generate_text_with_fallback("hello")

        self.assertIn("unreachable", str(ctx.exception).lower())

    def test_5_invalid_gemini_key_no_retry(self):
        mock_client = MagicMock()
        err = APIError(401, {"error": {"message": "API_KEY_INVALID"}})
        mock_client.models.generate_content.side_effect = err

        with patch.dict(os.environ, {"GEMINI_API_KEY": "bad-key"}):
            with patch("ai_providers.genai.Client", return_value=mock_client):
                with self.assertRaises(ai_providers.NonRetryableProviderError):
                    ai_providers.generate_with_gemini("hello", max_retries=2)

        self.assertEqual(mock_client.models.generate_content.call_count, 1)

    def test_6_empty_transcript(self):
        with self.assertRaises(ValueError):
            summarizer.generate_summary("   ")

    def test_7_long_transcript_chunking(self):
        long_text = ("word " * 7000).strip()  # > 24,000 chars
        with patch("summarizer.generate_text_with_fallback", return_value="Chunk summary") as mock_gen:
            result = summarizer.generate_summary(long_text)

        self.assertEqual(result, "Chunk summary")
        self.assertGreater(mock_gen.call_count, 2)


if __name__ == "__main__":
    unittest.main()
