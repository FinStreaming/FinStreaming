"""Run non-executing static analyzers against PR source downloaded as data."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from .schemas import normalize_finding


PYTHON_SUFFIXES = {".py", ".pyi"}


def _run(command: list[str], timeout: int = 90) -> tuple[int, str, str]:
    try:
        result = subprocess.run(
            command, capture_output=True, text=True, timeout=timeout, check=False
        )
        return result.returncode, result.stdout, result.stderr
    except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
        return 127, "", str(exc)


def analyze_python_files(github, changed_files: list[dict[str, Any]], head_sha: str) -> tuple[list[dict[str, Any]], list[str]]:
    findings: list[dict[str, Any]] = []
    statuses: list[str] = []
    python_files = [
        f for f in changed_files
        if Path(f.get("filename", "")).suffix.lower() in PYTHON_SUFFIXES
        and f.get("status") != "removed"
    ]
    if not python_files:
        return findings, ["Python static analysis: skipped (no changed Python files)."]

    with tempfile.TemporaryDirectory(prefix="finstream-pr-review-") as tmp:
        temp_to_repo: dict[str, str] = {}
        local_paths: list[str] = []

        for index, item in enumerate(python_files):
            repo_path = item["filename"]
            content = github.get_file_at_ref(repo_path, head_sha)
            if content is None:
                statuses.append(f"Source retrieval: skipped {repo_path} (binary, too large, or unavailable).")
                continue
            suffix = Path(repo_path).suffix.lower() or ".py"
            local = Path(tmp) / f"source_{index}{suffix}"
            local.write_bytes(content)
            temp_to_repo[str(local)] = repo_path
            local_paths.append(str(local))

        if not local_paths:
            return findings, statuses + ["Ruff/Bandit: skipped (no source files could be retrieved)."]

        code, stdout, stderr = _run(["ruff", "check", "--output-format", "json", *local_paths])
        if code in (0, 1):
            try:
                for issue in json.loads(stdout or "[]"):
                    local_path = str(Path(issue.get("filename", "")).resolve())
                    repo_path = temp_to_repo.get(local_path)
                    if not repo_path:
                        continue
                    finding = normalize_finding({
                        "title": f"Ruff {issue.get('code', 'finding')}: {issue.get('message', 'Lint issue')}",
                        "file": repo_path,
                        "line": issue.get("location", {}).get("row"),
                        "severity": "LOW",
                        "category": "Maintainability",
                        "confidence": "HIGH",
                        "problem": issue.get("message", "Static lint finding."),
                        "impact": "May reduce consistency or maintainability; assess whether it affects correctness.",
                        "recommendation": issue.get("message", "Apply the corresponding Ruff fix."),
                        "evidence": issue.get("code", ""),
                    }, source="Ruff")
                    if finding:
                        findings.append(finding)
            except (json.JSONDecodeError, TypeError):
                statuses.append("Ruff: completed, but its JSON output could not be parsed.")
            statuses.append(f"Ruff: completed ({sum(1 for x in findings if x['source'] == 'Ruff')} findings).")
        else:
            statuses.append(f"Ruff: unavailable/failed ({stderr[:300]}).")

        code, stdout, stderr = _run(["bandit", "-f", "json", *local_paths])
        if code in (0, 1):
            try:
                parsed = json.loads(stdout or "{}")
                for issue in parsed.get("results", []):
                    local_path = str(Path(issue.get("filename", "")).resolve())
                    repo_path = temp_to_repo.get(local_path)
                    if not repo_path:
                        continue
                    severity = str(issue.get("issue_severity", "LOW")).upper()
                    if severity not in {"CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"}:
                        severity = "MEDIUM"
                    finding = normalize_finding({
                        "title": f"Bandit {issue.get('test_id', '')}: {issue.get('test_name', 'Security finding')}",
                        "file": repo_path,
                        "line": issue.get("line_number"),
                        "severity": severity,
                        "category": "Security",
                        "confidence": str(issue.get("issue_confidence", "MEDIUM")).upper(),
                        "problem": issue.get("issue_text", "Potential security issue."),
                        "impact": "Potential security weakness identified by static analysis; validate exploitability.",
                        "recommendation": f"Review {issue.get('test_id', '')} and apply the recommended secure coding pattern.",
                        "evidence": issue.get("code", ""),
                    }, source="Bandit")
                    if finding:
                        findings.append(finding)
                statuses.append(f"Bandit: completed ({sum(1 for x in findings if x['source'] == 'Bandit')} findings).")
            except (json.JSONDecodeError, TypeError):
                statuses.append("Bandit: completed, but its JSON output could not be parsed.")
        else:
            statuses.append(f"Bandit: unavailable/failed ({stderr[:300]}).")

    return findings, statuses
