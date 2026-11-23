"""Shared finding schema and normalization helpers."""
from __future__ import annotations

from typing import Any

SEVERITIES = {"CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"}
CONFIDENCE = {"HIGH", "MEDIUM", "LOW"}


def normalize_finding(raw: dict[str, Any], source: str = "AI") -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None

    title = str(raw.get("title", "")).strip()[:180]
    path = str(raw.get("file", raw.get("path", ""))).strip()
    problem = str(raw.get("problem", raw.get("description", ""))).strip()
    if not title or not path or not problem:
        return None

    severity = str(raw.get("severity", "MEDIUM")).upper()
    if severity not in SEVERITIES:
        severity = "MEDIUM"

    confidence = str(raw.get("confidence", "MEDIUM")).upper()
    if confidence not in CONFIDENCE:
        confidence = "MEDIUM"

    line = raw.get("line")
    try:
        line = int(line) if line is not None else None
        if line is not None and line < 1:
            line = None
    except (TypeError, ValueError):
        line = None

    return {
        "title": title,
        "file": path.replace("\\", "/").lstrip("./"),
        "line": line,
        "severity": severity,
        "category": str(raw.get("category", "Correctness")).strip()[:80],
        "confidence": confidence,
        "problem": problem[:2500],
        "impact": str(raw.get("impact", "")).strip()[:2000],
        "recommendation": str(raw.get("recommendation", raw.get("fix", ""))).strip()[:2500],
        "code_example": str(raw.get("code_example", "")).strip()[:5000],
        "evidence": str(raw.get("evidence", raw.get("evidence_quote", ""))).strip()[:1000],
        "source": source,
        "inline_eligible": False,
    }
