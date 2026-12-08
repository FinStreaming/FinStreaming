"""Validation and normalization for AI/static-analysis findings."""
from __future__ import annotations

import re
from typing import Any

SEVERITIES = {"CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"}
CATEGORIES = {
    "Correctness", "Security", "Data Integrity", "Streaming", "Database",
    "API", "Performance", "Architecture", "Testing", "Maintainability",
    "Reliability", "Dependency",
}


def normalize_finding(item: Any, source: str = "AI") -> dict | None:
    if not isinstance(item, dict):
        return None

    title = str(item.get("title", "")).strip()[:180]
    file_path = str(item.get("file", "")).strip().replace("\\", "/")
    if not title or not file_path or file_path.startswith("/") or ".." in file_path.split("/"):
        return None

    try:
        line = int(item.get("line", 0))
    except (TypeError, ValueError):
        line = 0
    if line < 1:
        line = 0

    severity = str(item.get("severity", "MEDIUM")).upper()
    if severity not in SEVERITIES:
        severity = "MEDIUM"

    category = str(item.get("category", "Correctness"))
    if category not in CATEGORIES:
        category = "Correctness"

    confidence = str(item.get("confidence", "MEDIUM")).upper()
    if confidence not in {"HIGH", "MEDIUM", "LOW"}:
        confidence = "MEDIUM"

    return {
        "title": title,
        "file": file_path,
        "line": line,
        "severity": severity,
        "category": category,
        "confidence": confidence,
        "problem": str(item.get("problem", "")).strip()[:3000],
        "impact": str(item.get("impact", "")).strip()[:2000],
        "recommendation": str(item.get("recommendation", item.get("recommended_fix", ""))).strip()[:2500],
        "code_example": str(item.get("code_example", "")).strip()[:2500],
        "evidence": str(item.get("evidence", "")).strip()[:1000],
        "source": source,
    }


def finding_key(finding: dict) -> tuple:
    return (
        finding.get("file", ""),
        finding.get("line", 0),
        re.sub(r"\W+", " ", finding.get("title", "").lower()).strip(),
    )
