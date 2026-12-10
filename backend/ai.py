"""AI layer: OpenAI-compatible API when a key is configured, local fallback otherwise."""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Any

from . import config  # noqa: F401  (loads .env on import)


class LLM:
    def __init__(self) -> None:
        self.api_key = os.getenv("OPENAI_API_KEY", "").strip()
        self.base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.timeout = int(os.getenv("OPENAI_TIMEOUT", "60"))

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    def complete(self, system: str, user: str) -> str | None:
        if not self.enabled:
            return None
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.4,
        }
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"].strip()
        except (urllib.error.URLError, urllib.error.HTTPError, KeyError, IndexError, ValueError):
            return None


def _signals(text: str, keywords: list[str]) -> tuple[list[str], list[str]]:
    lowered = text.lower()
    found = [k for k in keywords if k.lower() in lowered]
    missing = [k for k in keywords if k.lower() not in lowered]
    return found, missing


def offline_report(action: dict[str, Any], text: str, snapshot: str) -> str:
    keywords = action.get("keywords") or []
    found, missing = _signals(text, keywords)
    words = len(re.findall(r"\w+", text))
    lines = [
        f"{action['label']} - offline analysis",
        "",
        f"Input size: {words} words / {len(text)} characters.",
    ]
    if keywords:
        lines.append(f"Detected signals: {', '.join(found) if found else 'none from the expected list'}.")
        if missing:
            lines.append(f"Signals not found (worth checking): {', '.join(missing)}.")
    lines += [
        "",
        "What you can do now:",
        "1. Review the detected signals against your requirement checklist.",
        "2. Collect the missing information before taking a decision.",
        "3. Add OPENAI_API_KEY in .env to unlock the full AI-generated analysis for this module.",
        "",
        snapshot,
    ]
    return "\n".join(lines)


def offline_chat(message: str, snapshot: str) -> str:
    return "\n".join(
        [
            "Offline assistant reply",
            "",
            f"You asked: {message[:240]}",
            "",
            "The live AI model is not configured yet, so here is the current platform snapshot instead:",
            snapshot,
            "",
            "Add OPENAI_API_KEY in the .env file to enable conversational AI answers.",
        ]
    )
