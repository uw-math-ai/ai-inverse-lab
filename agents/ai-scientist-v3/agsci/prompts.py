"""Prompt templates under prompts/ with ``{{NAME}}`` placeholders."""
from __future__ import annotations

import json
import re

from .util import PROMPTS_DIR

_PLACEHOLDER = re.compile(r"\{\{([A-Z0-9_]+)\}\}")


def render(name: str, **values) -> str:
    template = (PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8")

    def sub(match: re.Match) -> str:
        key = match.group(1)
        if key not in values:
            return ""
        value = values[key]
        if isinstance(value, (dict, list)):
            return json.dumps(value, indent=2, default=str)
        return "" if value is None else str(value)

    return _PLACEHOLDER.sub(sub, template)
