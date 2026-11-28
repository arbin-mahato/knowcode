import asyncio
import logging
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class GroqClient:
    """
    Client for Groq AI inference.
    Configurable model (default: openai/gpt-oss-20b).
    Strictly used for reasoning and summarization over deterministic repository evidence.
    """

    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key or settings.GROQ_API_KEY
        self.model = model or settings.GROQ_MODEL
        self.base_url = "https://api.groq.com/openai/v1"

    async def complete(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 2048,
        retries: int = 2,
    ) -> str:
        """
        Sends chat completion request to Groq API with rate-limit retry.
        If no API key is set or all retries fail, returns structured fallback text.
        """
        if not self.api_key:
            raise ValueError("GROQ_API_KEY is not configured.")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            for attempt in range(retries + 1):
                try:
                    resp = await client.post(
                        f"{self.base_url}/chat/completions",
                        json=payload,
                        headers=headers,
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        return data["choices"][0]["message"]["content"]
                    elif resp.status_code == 429:
                        # Rate limit reached
                        retry_after = int(resp.headers.get("Retry-After", "2"))
                        logger.warning(f"Groq 429 rate limit hit. Backing off for {retry_after}s (attempt {attempt + 1})")
                        if attempt < retries:
                            await asyncio.sleep(retry_after)
                            continue
                        raise RuntimeError("Groq API rate limit exceeded (429). Please retry later.")
                    elif resp.status_code >= 500:
                        logger.warning(f"Groq server error {resp.status_code}. Attempt {attempt + 1}")
                        if attempt < retries:
                            await asyncio.sleep(1.5)
                            continue
                        raise RuntimeError(f"Groq server error: {resp.status_code}")
                    else:
                        raise RuntimeError(f"Groq API returned error: {resp.status_code} - {resp.text}")
                except (httpx.TimeoutException, httpx.NetworkError) as err:
                    logger.warning(f"Network error communicating with Groq: {err}")
                    if attempt < retries:
                        await asyncio.sleep(1.0)
                        continue
                    raise RuntimeError(f"Groq connection failure: {err}")

        raise RuntimeError("Failed to obtain response from Groq API.")

