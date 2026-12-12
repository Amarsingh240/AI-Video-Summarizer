import os
import time
import requests
from dotenv import load_dotenv
from google import genai
from google.genai.errors import APIError

load_dotenv()

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_OLLAMA_MODEL = "llama3.2:3b"


class NonRetryableProviderError(RuntimeError):
    """Raised for invalid API keys or malformed requests that should not be retried."""


def _is_retryable_gemini_error(exc: Exception) -> bool:
    if isinstance(exc, (requests.Timeout, requests.ConnectionError, TimeoutError, ConnectionError)):
        return True
    if isinstance(exc, APIError):
        status = getattr(exc, "code", None)
        msg = str(exc).lower()
        if status in (400, 401, 403) or "api_key_invalid" in msg or "invalid argument" in msg:
            return False
        if status in (429, 500, 502, 503, 504) or "resource_exhausted" in msg or "timeout" in msg:
            return True
    return False


def _extract_interaction_text(interaction) -> str:
    status = getattr(interaction, "status", None)
    output_text = getattr(interaction, "output_text", None)
    outputs = getattr(interaction, "outputs", None) or []
    steps = getattr(interaction, "steps", None) or []
    output_types = [type(o).__name__ for o in outputs]
    step_types = [type(s).__name__ for s in steps]

    print(
        f"[Gemini] status={status}, has_output_text={bool(output_text)}, "
        f"outputs={len(outputs)} {output_types}, steps={len(steps)} {step_types}",
        flush=True,
    )

    if isinstance(output_text, str) and output_text.strip():
        return output_text.strip()

    texts: list[str] = []
    for out in outputs:
        text_val = getattr(out, "text", None)
        if isinstance(text_val, str) and text_val.strip():
            texts.append(text_val.strip())
            continue
        content = getattr(out, "content", None)
        if isinstance(content, list):
            for part in content:
                part_text = getattr(part, "text", None)
                if isinstance(part_text, str) and part_text.strip():
                    texts.append(part_text.strip())

    return "\n".join(texts).strip()


def generate_with_gemini(prompt: str, max_retries: int = 2, base_delay: float = 1.0) -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise NonRetryableProviderError(
            "GEMINI_API_KEY is not set in backend environment variables."
        )

    model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    client = genai.Client(api_key=api_key)

    last_error: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            print(f"[Gemini] Request started (model={model}, attempt={attempt + 1})", flush=True)
            interaction = client.interactions.create(
                model=model,
                input=prompt,
            )
            print("[Gemini] Response received", flush=True)
            text = _extract_interaction_text(interaction)
            print(f"[Gemini] Extracted summary length: {len(text)} chars", flush=True)
            if not text:
                raise RuntimeError(
                    f"Gemini returned an empty response (outputs={len(getattr(interaction, 'outputs', None) or [])})."
                )
            return text
        except Exception as exc:
            last_error = exc
            if not _is_retryable_gemini_error(exc):
                raise NonRetryableProviderError(f"Gemini non-retryable error: {exc}") from exc
            if attempt < max_retries:
                time.sleep(base_delay * (2 ** attempt))

    raise RuntimeError(f"Gemini failed after {max_retries + 1} attempts: {last_error}") from last_error


def is_ollama_reachable(base_url: str, timeout: float = 2.0) -> bool:
    try:
        resp = requests.get(f"{base_url.rstrip('/')}/api/tags", timeout=timeout)
        return resp.status_code == 200
    except requests.RequestException:
        return False


def generate_with_ollama(prompt: str) -> str:
    base_url = os.getenv("OLLAMA_BASE_URL", "").strip()
    if not base_url:
        raise RuntimeError("OLLAMA_BASE_URL is not configured.")

    if not is_ollama_reachable(base_url):
        raise RuntimeError(f"Ollama server is unreachable at {base_url}.")

    model = os.getenv("OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL).strip() or DEFAULT_OLLAMA_MODEL
    resp = requests.post(
        f"{base_url.rstrip('/')}/api/generate",
        json={"model": model, "prompt": prompt, "stream": False},
        timeout=300,
    )
    resp.raise_for_status()
    data = resp.json()
    text = (data.get("response") or "").strip()
    if not text:
        raise RuntimeError("Ollama returned an empty response.")
    return text


def generate_text_with_fallback(prompt: str) -> str:
    return generate_with_gemini(prompt)
