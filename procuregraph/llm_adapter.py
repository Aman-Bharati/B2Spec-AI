"""Configurable LLM provider adapter with deterministic demonstration fallback."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any, Optional

import httpx

from procuregraph.config import AppConfig, load_config


DETERMINISTIC_DISCLAIMER = (
    "Running in Deterministic Demonstration Mode (no LLM API key configured). "
    "Uses structured regex/rule-based extraction and deterministic numeric validation; "
    "not equivalent to general LLM document understanding on arbitrary unstructured layouts."
)

LLM_DISCLAIMER = (
    "Running in LLM-Assisted Mode for semantic extraction, with all numeric "
    "calculations, citation verification, and math checks executed deterministically."
)


@dataclass
class LLMCallMetrics:
    """Accumulated metrics for an analysis run."""

    mode: str
    provider: str
    model_name: str
    estimated_cost_usd: float = 0.0
    calls_made: int = 0


class LLMProviderAdapter:
    """Adapter that routes optional semantic extraction to a configured LLM or deterministic mode."""

    def __init__(self, config: Optional[AppConfig] = None) -> None:
        self.config = config or load_config()
        self.metrics = LLMCallMetrics(
            mode=self.config.active_mode,
            provider=self.config.resolved_provider,
            model_name=self.config.resolved_model_name,
        )

    @property
    def is_llm_enabled(self) -> bool:
        return self.config.active_mode == "llm_assisted"

    @property
    def disclaimer(self) -> str:
        return LLM_DISCLAIMER if self.is_llm_enabled else DETERMINISTIC_DISCLAIMER

    def complete_json(self, system_prompt: str, user_prompt: str) -> Optional[dict[str, Any]]:
        """Attempt a JSON completion using the configured provider.

        Returns None in deterministic_demo mode or if a live call fails, allowing
        deterministic fallback without crashing. Never logs or returns API keys.
        """
        if not self.is_llm_enabled:
            return None

        provider = self.config.resolved_provider
        model = self.config.resolved_model_name

        try:
            if provider == "openai":
                return self._call_openai(model, system_prompt, user_prompt)
            if provider == "gemini":
                return self._call_gemini(model, system_prompt, user_prompt)
            if provider == "anthropic":
                return self._call_anthropic(model, system_prompt, user_prompt)
        except Exception:
            # Fall back cleanly to deterministic extraction if network/API fails
            return None
        return None

    def _record_usage(self, input_chars: int, output_chars: int) -> None:
        self.metrics.calls_made += 1
        est_in_tokens = max(1, input_chars // 4)
        est_out_tokens = max(1, output_chars // 4)
        # Conservative low-cost model estimate (~$0.15/1M in, $0.60/1M out)
        cost = (est_in_tokens * 0.15 + est_out_tokens * 0.60) / 1_000_000.0
        self.metrics.estimated_cost_usd = round(self.metrics.estimated_cost_usd + cost, 6)

    def _call_openai(self, model: str, system_prompt: str, user_prompt: str) -> Optional[dict[str, Any]]:
        api_key = os.environ.get("OPENAI_API_KEY", "").strip()
        if not api_key:
            return None
        resp = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": model,
                "response_format": {"type": "json_object"},
                "temperature": 0.0,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            },
            timeout=30.0,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        self._record_usage(len(system_prompt) + len(user_prompt), len(content))
        return json.loads(content)

    def _call_gemini(self, model: str, system_prompt: str, user_prompt: str) -> Optional[dict[str, Any]]:
        api_key = (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()
        if not api_key:
            return None
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        resp = httpx.post(
            url,
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json={
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"parts": [{"text": user_prompt}]}],
                "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"},
            },
            timeout=30.0,
        )
        resp.raise_for_status()
        content = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        self._record_usage(len(system_prompt) + len(user_prompt), len(content))
        return json.loads(content)

    def _call_anthropic(self, model: str, system_prompt: str, user_prompt: str) -> Optional[dict[str, Any]]:
        api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
        if not api_key:
            return None
        resp = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "max_tokens": 2048,
                "temperature": 0.0,
                "system": system_prompt,
                "messages": [{"role": "user", "content": user_prompt}],
            },
            timeout=30.0,
        )
        resp.raise_for_status()
        content = resp.json()["content"][0]["text"]
        self._record_usage(len(system_prompt) + len(user_prompt), len(content))
        return json.loads(content)
