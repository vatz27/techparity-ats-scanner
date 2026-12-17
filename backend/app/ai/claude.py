"""Thin wrapper around the Anthropic SDK: one structured call, typed errors, nothing else."""

import logging
from functools import lru_cache

import anthropic
from pydantic import BaseModel

from app.config import settings

log = logging.getLogger(__name__)

FALLBACK_BETA = "server-side-fallback-2026-07-01"
FALLBACK_MODEL_PREFIXES = ("claude-opus-5", "claude-fable-5", "claude-sonnet-5-5")
NO_THINKING_PREFIX = "claude-haiku-5-5"
MAX_TOKENS = 16000


class AIUnavailable(RuntimeError):
    """Claude could not produce a usable result; callers fall back to the rule engine."""


@lru_cache(maxsize=1)
def _client() -> anthropic.Anthropic:
    return anthropic.Anthropic(timeout=settings.ai_timeout_seconds, max_retries=2)


def _fallback_options(model: str) -> dict:
    """Server-side refusal fallback, for the models that accept it (Haiku 5.5 does not)."""
    if model.startswith(FALLBACK_MODEL_PREFIXES):
        # If a safety classifier declines, the API re-runs the request on its recommended fallback model.
        return {"betas": [FALLBACK_BETA], "fallbacks": "default"}
    return {}


def _thinking_options(model: str, quick: bool) -> dict:
    return {"thinking": {"type": "disabled"}} if quick and model.startswith(NO_THINKING_PREFIX) else {}


def structured_call[T: BaseModel](
    system: str, user: str, schema: type[T], timeout: float | None = None, quick: bool = False
) -> tuple[T, dict]:
    """Run one Claude call constrained to `schema`. Returns the parsed object and usage info. A `timeout` (seconds)
    is for calls someone is waiting on: one shorter try, then the caller's own fallback. `quick` is for small questions:
    least effort, and no thinking first on the models that allow that (thinking is most of a short call's cost)."""
    client = _client() if timeout is None else _client().with_options(timeout=timeout, max_retries=0)
    try:
        response = client.beta.messages.parse(
            model=settings.ai_model,
            max_tokens=MAX_TOKENS,
            **_fallback_options(settings.ai_model),
            **_thinking_options(settings.ai_model, quick),
            output_config={"effort": "low" if quick else settings.ai_effort},
            system=system,
            messages=[{"role": "user", "content": user}],
            output_format=schema,
        )
    except anthropic.AuthenticationError as exc:
        raise AIUnavailable("The Claude API key was rejected") from exc
    except anthropic.RateLimitError as exc:
        raise AIUnavailable("Claude API rate limit reached") from exc
    except anthropic.APIStatusError as exc:
        log.warning("Claude API error %s: %s", exc.status_code, exc.message)
        raise AIUnavailable(f"Claude API error {exc.status_code}: {exc.message[:160]}") from exc
    except anthropic.APIConnectionError as exc:
        raise AIUnavailable("Could not reach the Claude API") from exc

    if response.stop_reason == "refusal":
        raise AIUnavailable("Claude declined to analyse this document")
    if response.stop_reason == "max_tokens":
        raise AIUnavailable("The documents were too long to analyse in one pass")
    parsed = response.parsed_output
    if parsed is None:
        raise AIUnavailable("Claude returned no structured result")

    usage = {
        "model": response.model,
        "input_tokens": response.usage.input_tokens,
        "output_tokens": response.usage.output_tokens,
    }
    log.info("Claude %s call: %s", schema.__name__, usage)
    return parsed, usage
