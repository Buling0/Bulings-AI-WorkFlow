"""尽力脱敏常见敏感信息；不能代替人工审核或识别所有项目机密。"""
from __future__ import annotations

import re


def redact_sensitive(text: str) -> str:
    text = re.sub(r"(?i)(bearer\s+)[^\s,;]+", r"\1[REDACTED]", text)
    text = re.sub(
        r"(?i)\b(api[_-]?key|access[_-]?token|refresh[_-]?token|token|password|passwd|secret)"
        r"(\s*[:=]\s*)([^\s,;]+)",
        r"\1\2[REDACTED]", text,
    )
    text = re.sub(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", "[EMAIL]", text)
    text = re.sub(r"(?<!\d)(?:\+86[ -]?)?1[3-9]\d{9}(?!\d)", "[PHONE]", text)
    text = re.sub(r"(?i)([a-z]:[\\/]users[\\/])[^\\/\s]+", r"\1[USER]", text)
    return text
