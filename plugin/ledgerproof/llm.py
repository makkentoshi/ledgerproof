"""One place for the Claude model, its effort level and readable API errors (used by agent.py and parsers/ocr.py).

LEDGERPROOF_MODEL   claude-opus-5-5 (default) | claude-opus-5-6 | claude-sonnet-5-6
LEDGERPROOF_EFFORT  low | medium | high | xhigh | max, for every request; unset = the tested level of each step

claude-opus-5-6 needs 30-day data retention: an organisation with zero data retention gets HTTP 400 on every request.
The model is never switched silently, the user reads why the step stopped and which models work.
"""
import os

DEFAULT_MODEL = "claude-opus-5-5"
# effort of each step; the 5.6 models start at medium everywhere, raise it only after scripts/benchmark_models.py
MODELS = {
    "claude-opus-5-5": {"proposer": "medium", "verifier": "high", "ocr": "medium"},
    "claude-opus-5-6": {"proposer": "medium", "verifier": "medium", "ocr": "medium"},
    "claude-sonnet-5-6": {"proposer": "medium", "verifier": "medium", "ocr": "medium"},
}
EFFORTS = ("low", "medium", "high", "xhigh", "max")
NO_RETENTION_NEEDED = "claude-opus-5-5 or claude-sonnet-5-6"


class ConfigError(RuntimeError):
    """LEDGERPROOF_MODEL or LEDGERPROOF_EFFORT has a value we do not support: nothing is sent."""


class NoAnswer(RuntimeError):
    """Claude answered, but there is no complete structured result to use."""


def model() -> str:
    name = os.environ.get("LEDGERPROOF_MODEL", "").strip() or DEFAULT_MODEL
    if name not in MODELS:
        raise ConfigError(f"LEDGERPROOF_MODEL={name!r} is not supported, use one of: {', '.join(MODELS)}")
    return name


def effort(step: str) -> str:
    level = os.environ.get("LEDGERPROOF_EFFORT", "").strip().lower() or MODELS[model()][step]
    if level not in EFFORTS:
        raise ConfigError(f"LEDGERPROOF_EFFORT={level!r} is not supported, use one of: {', '.join(EFFORTS)}")
    return level


def result_of(resp):
    """The parsed output, or NoAnswer. The stop reason comes first: cut-off JSON must never be used."""
    reasons = {"refusal": "Claude declined to answer", "max_tokens": "the answer was cut off by the token limit",
               "schema_enforcement_failed": "the answer did not match the required structure"}
    if resp.stop_reason in reasons:
        raise NoAnswer(reasons[resp.stop_reason])
    if resp.parsed_output is None:
        raise NoAnswer("the answer was empty")
    return resp.parsed_output


def explain(ex: Exception) -> str:
    """One sentence for the log instead of a raw API error."""
    text = str(getattr(ex, "message", "") or ex)
    if getattr(ex, "status_code", None) == 400 and "data retention" in text.lower():
        return (f"{os.environ.get('LEDGERPROOF_MODEL') or DEFAULT_MODEL} needs 30-day data retention, and this Anthropic "
                f"organisation or workspace does not have it (for example zero data retention). "
                f"Set LEDGERPROOF_MODEL to {NO_RETENTION_NEEDED}, or ask your admin about retention")
    return f"{type(ex).__name__}: {text[:160]}"
