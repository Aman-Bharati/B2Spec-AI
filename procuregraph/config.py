"""Runtime configuration and safe environment inspection (no secrets exposed)."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class AppConfig:
    """Application configuration loaded from environment variables."""

    llm_provider: str
    llm_model: str
    has_openai_key: bool
    has_gemini_key: bool
    has_anthropic_key: bool
    db_path: str

    @property
    def active_mode(self) -> str:
        """Return 'llm_assisted' if a provider is configured and enabled, else 'deterministic_demo'."""
        if self.llm_provider == "deterministic":
            return "deterministic_demo"
        if self.llm_provider == "openai" and self.has_openai_key:
            return "llm_assisted"
        if self.llm_provider == "gemini" and self.has_gemini_key:
            return "llm_assisted"
        if self.llm_provider == "anthropic" and self.has_anthropic_key:
            return "llm_assisted"
        if self.llm_provider == "auto":
            if self.has_openai_key or self.has_gemini_key or self.has_anthropic_key:
                return "llm_assisted"
        return "deterministic_demo"

    @property
    def resolved_provider(self) -> str:
        """Return the resolved provider name without exposing any key."""
        if self.active_mode == "deterministic_demo":
            return "deterministic_demo"
        if self.llm_provider in {"openai", "gemini", "anthropic"}:
            return self.llm_provider
        if self.has_openai_key:
            return "openai"
        if self.has_gemini_key:
            return "gemini"
        if self.has_anthropic_key:
            return "anthropic"
        return "deterministic_demo"

    @property
    def resolved_model_name(self) -> str:
        """Return the active model identifier or deterministic engine label."""
        if self.active_mode == "deterministic_demo":
            return "deterministic-rule-parser-v1"
        if self.llm_model:
            return self.llm_model
        provider = self.resolved_provider
        defaults = {
            "openai": "gpt-4o-mini",
            "gemini": "gemini-2.5-flash",
            "anthropic": "claude-3-5-haiku-latest",
        }
        return defaults.get(provider, "deterministic-rule-parser-v1")


def load_config() -> AppConfig:
    """Load configuration from environment variables without exposing secrets."""
    provider = os.environ.get("PROCUREGRAPH_LLM_PROVIDER", "auto").strip().lower()
    model = os.environ.get("PROCUREGRAPH_LLM_MODEL", "").strip()
    db_path = os.environ.get("PROCUREGRAPH_DB_PATH", "procuregraph.db").strip() or "procuregraph.db"

    return AppConfig(
        llm_provider=provider,
        llm_model=model,
        has_openai_key=bool(os.environ.get("OPENAI_API_KEY", "").strip()),
        has_gemini_key=bool(
            os.environ.get("GEMINI_API_KEY", "").strip()
            or os.environ.get("GOOGLE_API_KEY", "").strip()
        ),
        has_anthropic_key=bool(os.environ.get("ANTHROPIC_API_KEY", "").strip()),
        db_path=db_path,
    )
