"""Provider selection. Frontends only ever call /api/ai/*, never a model directly.

Farmer assistant: the deterministic mock provider, and responses say so.
Manager voice agent: offline rules by default; when ANTHROPIC_API_KEY is set, Claude helps map the
command to an intent (manager_llm.py). Data access, permissions and confirmations are always
enforced by the backend, whichever interpreter is used.
"""
from sqlalchemy.orm import Session

from ..config import get_settings
from ..security import Actor
from . import mock_provider


def provider_status() -> dict:
    has_key = bool(get_settings().anthropic_api_key)
    return {"active": mock_provider.PROVIDER, "claude_key_configured": has_key,
            # Claude is used only to understand manager commands, never for farmers or confirmations
            "claude_enabled": has_key, "claude_scope": "manager_command_understanding" if has_key else None}


def process(db: Session, actor: Actor, text: str, language: str | None, context: dict | None, source: str,
            alternatives: list | None = None) -> dict:
    return mock_provider.process(db, actor, text, language, context, source, alternatives)
