from __future__ import annotations

import logging
import re
from app.tools.base import ToolResult

logger = logging.getLogger("tools")

SECRET_PATTERNS = [
    ("AWS access key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("Generic password assignment", re.compile(r"(?i)(password|passwd|pwd)\s*=\s*['\"][^'\"]+['\"]")),
    ("Private key", re.compile(r"-----BEGIN (RSA|OPENSSH|EC|DSA)? ?PRIVATE KEY-----")),
    ("Bearer token", re.compile(r"(?i)bearer\s+[a-z0-9._\-]{20,}")),
]

RISKY_CODE_PATTERNS = [
    ("Use of eval", re.compile(r"\beval\s*\(")),
    ("Use of exec", re.compile(r"\bexec\s*\(")),
    ("SQL string concatenation", re.compile(r"(?i)(select|update|delete).*(\+|%s|format\()")),
    ("Disabled SSL verification", re.compile(r"verify\s*=\s*False")),
]


def scan_text(text: str) -> ToolResult:
    logger.info("TOOLS | security.scan_text | chars=%s", len(text))
    findings = []
    for name, pattern in SECRET_PATTERNS + RISKY_CODE_PATTERNS:
        for match in pattern.finditer(text):
            findings.append({"rule": name, "match": match.group(0)[:120]})
    logger.info("TOOLS | security.scan_text | findings=%s", len(findings))
    return ToolResult(
        "security.scan_text",
        {"findings": findings, "count": len(findings)},
        f"Security scan found {len(findings)} potential issues",
    )
