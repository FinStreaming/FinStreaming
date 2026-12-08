"""Run Ruff and Bandit against fetched Python source as static data only."""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from .schemas import normalize_finding


def analyze_python_files(client, files: list[dict], head_sha: str) -> tuple[list[dict], list[str]]:
    findings: list[dict] = []
    statuses: list[str] = []
    python_files = [
        f for f in files
        if str(f.get("filename", "")).endswith(".py")
        and f.get("status") != "removed"
    ][:40]

    if not python_files:
        return findings, ["Ruff: skipped (no changed Python files).",
                          "Bandit: skipped (no changed Python files)."]

    with tempfile.TemporaryDirectory(prefix="finstream-pr-static-") as temp:
        root = Path(temp)
        written = []
        for index, item in enumerate(python_files):
            rel = Path(str(item["filename"]))
            if rel.is_absolute() or ".." in rel.parts:
                continue
            try:
                content = client.get_file_at_ref(str(item["filename"]), head_sha)
                if content is None:
                    continue
                target = root / f"file_{index}" / rel.name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
                written.append((target, str(item["filename"])))
            except Exception:
                continue

        if not written:
            return findings, ["Ruff: skipped (changed source could not be fetched).",
                              "Bandit: skipped (changed source could not be fetched)."]

        paths = [str(path) for path, _ in written]
        mapping = {str(path): original for path, original in written}

        try:
            proc = subprocess.run(
                ["ruff", "check", "--output-format", "json", *paths],
                capture_output=True, text=True, timeout=60, check=False,
            )
            data = json.loads(proc.stdout or "[]")
            for issue in data if isinstance(data, list) else []:
                filename = mapping.get(issue.get("filename", ""), "")
                location = issue.get("location", {})
                finding = normalize_finding({
                    "title": f"{issue.get('code', 'RUFF')}: {issue.get('message', 'Lint issue')}",
                    "file": filename, "line": location.get("row", 0),
                    "severity": "LOW", "category": "Maintainability",
                    "confidence": "HIGH", "problem": issue.get("message", ""),
                    "impact": "Static lint finding; assess whether it affects correctness or maintainability.",
                    "recommendation": "Apply the Ruff fix or update the code intentionally.",
                    "evidence": issue.get("code", ""),
                }, source="Ruff")
                if finding:
                    findings.append(finding)
            statuses.append(f"Ruff: completed ({len(data) if isinstance(data, list) else 0} findings).")
        except Exception as exc:
            statuses.append(f"Ruff: unavailable ({str(exc)[:250]}).")

        try:
            proc = subprocess.run(
                ["bandit", "-f", "json", "-q", *paths],
                capture_output=True, text=True, timeout=60, check=False,
            )
            try:
                data = json.loads(proc.stdout or "{}")
            except json.JSONDecodeError:
                data = {}
            issues = data.get("results", []) if isinstance(data, dict) else []
            for issue in issues:
                filename = mapping.get(issue.get("filename", ""), "")
                severity_map = {"HIGH": "HIGH", "MEDIUM": "MEDIUM", "LOW": "LOW"}
                finding = normalize_finding({
                    "title": f"{issue.get('test_id', 'BANDIT')}: {issue.get('test_name', 'Security finding')}",
                    "file": filename, "line": issue.get("line_number", 0),
                    "severity": severity_map.get(str(issue.get("issue_severity", "MEDIUM")).upper(), "MEDIUM"),
                    "category": "Security", "confidence": str(issue.get("issue_confidence", "MEDIUM")).upper(),
                    "problem": issue.get("issue_text", ""),
                    "impact": "Potential security weakness detected by Bandit static analysis.",
                    "recommendation": "Review the flagged code and apply the mitigation recommended by Bandit.",
                    "evidence": issue.get("code", ""),
                }, source="Bandit")
                if finding:
                    findings.append(finding)
            statuses.append(f"Bandit: completed ({len(issues)} findings).")
        except Exception as exc:
            statuses.append(f"Bandit: unavailable ({str(exc)[:250]}).")

    return findings, statuses
