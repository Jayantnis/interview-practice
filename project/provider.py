import os
from typing import Protocol

import httpx


class ChatProvider(Protocol):
    def complete(self, messages: list[dict[str, str]]) -> str: ...


class ProviderError(Exception):
    status_code = 503
    public_message = "The AI interviewer is unavailable. Please try again shortly."


class ProviderBusy(ProviderError):
    public_message = "The AI interviewer is busy right now. Please try again in a moment."


class ProviderRejected(ProviderError):
    status_code = 502

    def __init__(self, upstream_status: int) -> None:
        if upstream_status in (401, 403):
            message = (
                "Groq rejected the server credentials. Check GROQ_API_KEY in the "
                "server environment."
            )
        elif upstream_status == 404:
            message = (
                "Groq could not find the configured endpoint or model. Check "
                "GROQ_BASE_URL and GROQ_MODEL in the server environment."
            )
        elif upstream_status == 400:
            message = (
                "Groq rejected the request. Check that GROQ_MODEL is available "
                "and supports JSON output."
            )
        else:
            message = (
                f"Groq rejected the request (HTTP {upstream_status}). Check the "
                "server's Groq configuration."
            )
        super().__init__(message)
        self.public_message = message


class ProviderConfigurationError(ProviderError):
    public_message = (
        "The AI interviewer is not configured. Set GROQ_API_KEY, GROQ_BASE_URL, "
        "and GROQ_MODEL on the server and try again."
    )


class ModelOutputError(Exception):
    public_message = (
        "The AI returned a response we couldn't understand. Please try your "
        "answer again."
    )


class OpenAICompatibleProvider:
    def complete(self, messages: list[dict[str, str]]) -> str:
        api_key = os.environ.get("GROQ_API_KEY", "").strip()
        base_url = os.environ.get("GROQ_BASE_URL", "").strip()
        model = os.environ.get("GROQ_MODEL", "").strip()
        if not api_key or not base_url or not model:
            raise ProviderConfigurationError

        try:
            response = httpx.post(
                f"{base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "messages": messages,
                    "response_format": {"type": "json_object"},
                },
                timeout=30.0,
            )
        except httpx.TimeoutException as exc:
            raise ProviderBusy from exc
        except httpx.RequestError as exc:
            raise ProviderBusy from exc

        if response.status_code == 429 or response.status_code >= 500:
            raise ProviderBusy
        if response.is_error:
            raise ProviderRejected(response.status_code)

        try:
            content = response.json()["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ModelOutputError from exc

        if not isinstance(content, str) or not content.strip():
            raise ModelOutputError
        return content
