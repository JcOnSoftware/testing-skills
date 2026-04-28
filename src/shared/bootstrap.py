"""Shared startup checks: load `.env` from the project root (not CWD) and
validate that OPENAI_API_KEY looks usable. A loud, friendly error is much
better than the cryptic openai.OpenAIError further down the stack.
"""

from __future__ import annotations

import os
import sys

from dotenv import load_dotenv

from .paths import PROJECT_ROOT

_PLACEHOLDER_VALUES = {"sk-replace-me", "", "your-key-here", "sk-..."}


def load_env_or_exit() -> str:
    dotenv_path = PROJECT_ROOT / ".env"
    if dotenv_path.exists():
        load_dotenv(dotenv_path=dotenv_path, override=False)
    else:
        print(
            f"[bootstrap] .env not found at {dotenv_path}. "
            "Copy env.sample to .env and add your OPENAI_API_KEY.",
            file=sys.stderr,
        )
        sys.exit(2)

    key = (os.getenv("OPENAI_API_KEY") or "").strip().strip('"').strip("'")
    if key in _PLACEHOLDER_VALUES or not key.startswith("sk-"):
        print(
            "[bootstrap] OPENAI_API_KEY is missing or still set to the placeholder. "
            f"Edit {dotenv_path} and put a real key.",
            file=sys.stderr,
        )
        sys.exit(2)

    os.environ["OPENAI_API_KEY"] = key
    return key


def model_name() -> str:
    return os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
