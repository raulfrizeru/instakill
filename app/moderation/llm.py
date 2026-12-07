"""Small OpenAI-compatible client for local model servers."""

import json
from urllib.error import URLError
from urllib.request import Request, urlopen


class LLMUnavailableError(Exception):
    """The configured local model server could not be reached."""


class LLMResponseError(Exception):
    """The server returned a response that was not valid JSON."""


class LocalLLMClient:
    def __init__(self, url: str, model: str, timeout_seconds: float) -> None:
        self.url = url
        self.model = model
        self.timeout_seconds = timeout_seconds

    def complete(self, payload: dict) -> dict:
        if not self.url or not self.model:
            raise LLMUnavailableError("LLM_URL and LLM_MODEL must be configured")
        body = json.dumps({**payload, "model": self.model}).encode("utf-8")
        request = Request(
            self.url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                response_body = response.read()
        except (URLError, TimeoutError, OSError) as exc:
            raise LLMUnavailableError("local LLM request failed") from exc
        try:
            result = json.loads(response_body)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise LLMResponseError("local LLM returned invalid JSON") from exc
        if not isinstance(result, dict):
            raise LLMResponseError("local LLM returned an invalid response")
        return result
