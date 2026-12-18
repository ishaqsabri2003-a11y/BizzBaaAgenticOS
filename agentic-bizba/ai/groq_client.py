"""Thin Groq wrapper: retries on rate limits, friendly errors, never logs the key."""
from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field

from ai.response_handler import AIError, parse_arguments
from ai.token_manager import TokenManager
from config.settings import DEFAULT_GROQ_MODEL, RETIRED_GROQ_MODELS


log = logging.getLogger(__name__)
MAX_RETRIES = 2
FALLBACK_MODEL = DEFAULT_GROQ_MODEL


def _usable_model(model: str) -> str:
    return DEFAULT_GROQ_MODEL if model in RETIRED_GROQ_MODELS else model


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict


@dataclass
class LLMResponse:
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)

    def assistant_message(self) -> dict:
        msg: dict = {"role": "assistant", "content": self.content or None}
        if self.tool_calls:
            msg["tool_calls"] = [{"id": t.id, "type": "function",
                                  "function": {"name": t.name, "arguments": json.dumps(t.arguments)}} for t in self.tool_calls]
        return msg


def _retry_after(exc) -> float | None:
    try:
        return float(exc.response.headers.get("retry-after"))
    except Exception:
        return None


class GroqClient:
    def __init__(self, settings, tokens: TokenManager | None = None):
        self.settings = settings
        self.tokens = tokens or TokenManager()
        self._client = None
        self._key = ""

    @property
    def available(self) -> bool:
        return bool(self.settings.api_key)

    def refresh(self) -> None:
        """Call after the key changes."""
        self._client, self._key = None, ""

    def _get_client(self):
        key = self.settings.api_key
        if not key:
            raise AIError("No Groq API key is configured. Add one in Settings or set GROQ_API_KEY.")
        if self._client is None or key != self._key:
            try:
                from groq import Groq
            except ImportError as e:
                raise AIError("The 'groq' package isn't installed (pip install groq).") from e
            self._client, self._key = Groq(api_key=key, timeout=30.0, max_retries=0), key
        return self._client

    def chat(self, messages: list[dict], tools: list[dict] | None = None, max_tokens: int | None = None,
             temperature: float = 0.2) -> LLMResponse:
        client = self._get_client()
        import groq
        kwargs = dict(model=_usable_model(self.settings.groq_model), messages=messages,
                      max_tokens=max_tokens or self.settings.max_output_tokens, temperature=temperature)
        if tools:
            kwargs.update(tools=tools, tool_choice="auto")
        fallback_attempted = False
        for attempt in range(MAX_RETRIES + 1):
            try:
                resp = client.chat.completions.create(**kwargs)
                self.tokens.record(getattr(resp, "usage", None))
                msg = resp.choices[0].message
                calls = [ToolCall(tc.id, tc.function.name, parse_arguments(tc.function.arguments)) for tc in (msg.tool_calls or [])]
                return LLMResponse((msg.content or "").strip(), calls)
            except groq.RateLimitError as e:
                wait = _retry_after(e)
                if attempt < MAX_RETRIES and wait is not None and wait <= 15:
                    time.sleep(wait + 0.5)
                    continue
                raise AIError(f"Groq's rate limit was reached. Please try again in about {int(wait or 30)} seconds.") from e
            except groq.AuthenticationError as e:
                raise AIError("Groq rejected the API key. Check it in Settings.") from e
            except groq.APIConnectionError as e:
                raise AIError("Couldn't reach Groq. Check your internet connection.") from e
            except groq.BadRequestError as e:
                if "tool_use_failed" in str(e) and attempt < 1:
                    kwargs["temperature"] = 0  # malformed tool call: one deterministic retry
                    continue
                raise AIError("Groq couldn't process that request (the model may be unavailable or the request too large).") from e
            except groq.NotFoundError as e:
                if not fallback_attempted and kwargs["model"] != FALLBACK_MODEL and attempt < MAX_RETRIES:
                    log.warning("Groq model %s returned 404; retrying with supported fallback %s.",
                                kwargs["model"], FALLBACK_MODEL)
                    kwargs["model"] = FALLBACK_MODEL
                    fallback_attempted = True
                    continue
                raise AIError(
                    f"Groq returned 404 for model '{kwargs['model']}'. This model may be retired or unavailable "
                    "to your account. Select a currently available model in Settings and check Groq model permissions."
                ) from e
            except groq.APIStatusError as e:
                if e.status_code >= 500 and attempt < MAX_RETRIES:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise AIError(f"Groq returned an error (HTTP {e.status_code}).") from e
        raise AIError("Groq didn't respond. Please try again.")

    def complete(self, system: str, user: str, max_tokens: int | None = None) -> str:
        return self.chat([{"role": "system", "content": system}, {"role": "user", "content": user}], None, max_tokens).content
