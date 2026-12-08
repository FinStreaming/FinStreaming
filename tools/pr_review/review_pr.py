"""Orchestrate PR retrieval, AI/static analysis, and report publication."""
from __future__ import annotations

import os
import sys

from .ai_orchestrator import review_with_fallback
from .diff_parser import added_line_numbers, build_diff
from .github_client import GitHubClient
from .report_generator import MARKER, render_report
from .schemas import finding_key, normalize_finding
from .static_analyzer import analyze_python_files


def _merge_findings(ai_findings: list[dict], static_findings: list[dict],
                    changed_files: set[str], added_lines: dict[str, set[int]]) -> list[dict]:
    merged = []
    seen = set()
    for finding in ai_findings + static_findings:
        if finding.get("file") not in changed_files:
            continue
        line = finding.get("line", 0)
        # AI findings must point to a line introduced in this PR. Static tools
        # may flag context lines, so retain their valid file/line locations.
        if finding.get("source") not in {"Ruff", "Bandit"} and line:
            allowed = added_lines.get(finding["file"], set())
            if allowed and line not in allowed:
                continue
        key = finding_key(finding)
        if key in seen:
            continue
        seen.add(key)
        merged.append(finding)
    order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "INFO": 4}
    return sorted(merged, key=lambda f: (order.get(f.get("severity"), 5), f.get("file", ""), f.get("line", 0)))


def main() -> int:
    token = os.getenv("GH_TOKEN", "").strip()
    repository = os.getenv("GITHUB_REPOSITORY", "").strip()
    pr_number = int(os.getenv("PR_NUMBER", "0"))
    if not pr_number:
        print("PR_NUMBER is required.", file=sys.stderr)
        return 2

    client = GitHubClient(token, repository)
    pr = client.get_pull(pr_number)
    max_files = max(1, min(100, int(os.getenv("MAX_REVIEW_FILES", "40"))))
    files = client.get_pull_files(pr_number, limit=max_files)
    if not files:
        print("No changed files found; nothing to review.")
        return 0

    changed_files = {str(item.get("filename", "")) for item in files}
    added_lines = {
        str(item.get("filename", "")): added_line_numbers(item.get("patch"))
        for item in files
    }
    diff = build_diff(files, max_chars=max(5000, int(os.getenv("MAX_DIFF_CHARS", "70000"))))
    context = (
        f"Repository: {repository}\nPR number: {pr_number}\n"
        f"Title: {pr.get('title', '')}\nDescription: {pr.get('body') or '(none)'}\n"
        f"Base: {pr.get('base', {}).get('ref', '')}\n"
        f"Head SHA: {pr.get('head', {}).get('sha', '')}\n"
        f"Changed files: {', '.join(sorted(changed_files))}"
    )

    ai_result, provider, provider_errors = review_with_fallback(diff, context)
    ai_findings = ai_result.get("findings", []) if ai_result else []
    static_findings, static_status = analyze_python_files(
        client, files, pr.get("head", {}).get("sha", "")
    )
    findings = _merge_findings(ai_findings, static_findings, changed_files, added_lines)
    body = render_report(pr, findings, ai_result, provider, static_status, provider_errors)
    client.upsert_report_comment(pr_number, body, MARKER)

    print(f"Published FinStreaming review for PR #{pr_number}.")
    print(f"AI provider: {provider}; findings: {len(findings)}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
