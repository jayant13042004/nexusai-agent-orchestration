"""Per-request BYOK credentials. Never persist user-supplied keys."""
from contextvars import ContextVar

_credentials = ContextVar("nexusai_credentials", default={})


def set_credentials(values):
    return _credentials.set({k: (v or "").strip() for k, v in values.items()})


def reset_credentials(token):
    _credentials.reset(token)


def get_secret(name: str) -> str:
    return _credentials.get().get(name, "")


def get_provider() -> str:
    return _credentials.get().get("LLM_PROVIDER", "groq").lower()
