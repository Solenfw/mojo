"""
Gemini through the Interactions API (the `google-genai` SDK), answering in JSON that follows a schema, for AI
feedback features such as guided-writing review. Blocking: call it via anyio.to_thread.

Models are tried in order: the first is preferred, the rest are fallbacks for when it's overloaded, slow or
failing (new models often answer "high demand" for a while). Each try has its own timeout
and the SDK's built-in retries are off, so a learner waits at most about `timeout` per model. When every model
fails, or there's no API key, GeminiUnavailableError lets callers fall back to something simpler.

`base_url` sends the requests through a forwarder instead of straight to Google (see GEMINI_BASE_URL in
core/config.py), with `proxy_secret` in a header the forwarder checks.
"""

import json
import logging
from collections.abc import Sequence
from typing import Any

from google import genai
from google.genai import types

PROXY_SECRET_HEADER = "x-mojo-proxy-secret"  # the client's /gemini forwarder checks it
THINKING_LEVEL = "low"  # the default (deeper) thinking made gemini-4-hydrogen take over a minute per review

logger = logging.getLogger(__name__)


class GeminiUnavailableError(Exception):
    pass


class GeminiClient:
    def __init__(
        self,
        api_key: str | None,
        models: Sequence[str],
        *,
        timeout: float = 20,
        base_url: str | None = None,
        proxy_secret: str | None = None,
    ) -> None:
        self.models = list(models)
        self._client = (
            genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    timeout=int(timeout * 1000),
                    retry_options=types.HttpRetryOptions(attempts=1),
                    base_url=base_url,
                    headers={PROXY_SECRET_HEADER: proxy_secret} if proxy_secret else None,
                ),
            )
            if api_key
            else None
        )

    def generate_json(self, prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
        """The first model's answer to `prompt` that parses as a JSON object following `schema` (a JSON Schema)."""
        if self._client is None:
            raise GeminiUnavailableError("GEMINI_API_KEY isn't set")
        failures = []
        for model in self.models:
            try:
                interaction = self._client.interactions.create(
                    model=model,
                    input=prompt,
                    response_format={"type": "text", "mime_type": "application/json", "schema": schema},
                    generation_config={"thinking_level": THINKING_LEVEL},
                    stream=False,
                )
                text = getattr(interaction, "output_text", None)  # its class lives in a private SDK module
                result = json.loads(text if isinstance(text, str) else "")
            # The SDK raises different error families for its different APIs (and timeouts, network errors,
            # unreadable answers): whatever went wrong, the next model gets a turn.
            except Exception as exc:  # noqa: BLE001
                failures.append(f"{model}: {type(exc).__name__}")
                logger.warning("Gemini model %s failed: %s", model, exc)
                continue
            if isinstance(result, dict):
                return result
            failures.append(f"{model}: the answer isn't a JSON object")
        raise GeminiUnavailableError("; ".join(failures))
