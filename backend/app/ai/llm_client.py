"""Thin, provider-neutral LLM interface with an Anthropic implementation.

Services depend on the `LLMClient` protocol, so tests can inject a fake (see set_llm_client).
"""

import logging
import time
from dataclasses import dataclass, field
from typing import Protocol, TypeVar

from pydantic import BaseModel

from app.config import get_settings

log = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

FALLBACK_BETA = "server-side-fallback-2026-07-01"


class LLMError(Exception):
    """Raised when the provider is unavailable, misconfigured, or declines the request."""


@dataclass
class LLMResult:
    text: str
    usage: dict = field(default_factory=dict)


class LLMClient(Protocol):
    def complete(self, system: str, messages: list[dict], max_tokens: int = 4000) -> LLMResult: ...
    def structured(self, system: str, prompt: str, schema: type[T], max_tokens: int = 8000) -> tuple[T, dict]: ...


class AnthropicLLM:
    def __init__(self, api_key: str, model: str):
        import anthropic

        self._anthropic = anthropic
        self.client = anthropic.Anthropic(api_key=api_key, max_retries=2, timeout=120)
        self.model = model

    def _usage(self, resp, started: float) -> dict:
        u = resp.usage
        return {
            "model": resp.model,
            "input_tokens": u.input_tokens,
            "output_tokens": u.output_tokens,
            "latency_ms": int((time.perf_counter() - started) * 1000),
            "request_id": getattr(resp, "_request_id", None),
        }

    def _check(self, resp) -> None:
        if resp.stop_reason == "refusal":
            raise LLMError("The model declined this request.")

    def _call(self, fn, **kwargs):
        a = self._anthropic
        try:
            return fn(
                model=self.model,
                betas=[FALLBACK_BETA],
                fallbacks="default",
                **kwargs,
            )
        except a.AuthenticationError as e:
            raise LLMError("Anthropic API key is invalid.") from e
        except a.RateLimitError as e:
            raise LLMError("The AI provider is rate limiting requests. Try again shortly.") from e
        except a.APIConnectionError as e:
            raise LLMError("Could not reach the AI provider.") from e
        except a.APIStatusError as e:
            log.warning("Anthropic API error %s: %s", e.status_code, e.message)
            raise LLMError(f"AI provider error ({e.status_code}).") from e

    def complete(self, system: str, messages: list[dict], max_tokens: int = 4000) -> LLMResult:
        started = time.perf_counter()
        resp = self._call(self.client.beta.messages.create, max_tokens=max_tokens, system=system, messages=messages)
        self._check(resp)
        text = "".join(b.text for b in resp.content if b.type == "text")
        return LLMResult(text=text, usage=self._usage(resp, started))

    def structured(self, system: str, prompt: str, schema: type[T], max_tokens: int = 8000) -> tuple[T, dict]:
        started = time.perf_counter()
        resp = self._call(
            self.client.beta.messages.parse,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            output_format=schema,
        )
        self._check(resp)
        parsed = resp.parsed_output
        if parsed is None:
            raise LLMError("The model returned output that did not match the expected schema.")
        return parsed, self._usage(resp, started)


_override: LLMClient | None = None


def set_llm_client(c: LLMClient | None) -> None:
    global _override
    _override = c


def get_llm() -> LLMClient:
    if _override is not None:
        return _override
    s = get_settings()
    if not s.anthropic_api_key:
        raise LLMError("AI features need ANTHROPIC_API_KEY set in .env.")
    return AnthropicLLM(s.anthropic_api_key, s.anthropic_model)
