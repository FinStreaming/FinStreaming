"""Entry point for the FinStreaming GitHub Actions PR reviewer."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from tools.pr_review.ai_orchestrator import review_with_fallback
from tools.pr_review.diff_parser import changed_lines_from_patch, extract_patch_context
from tools.pr_review.github_client import GitHubAPIError, GitHubClient
from tools.pr_review.report_generator import MARKER, build_report, deduplicate, make_inline_comments
from tools.pr_review.static_analyzer import analyze_python_files


def main() -> int:
    token = os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN")
    repository = os.getenv("GITHUB_REPOSITORY")
    pr_number = os.getenv("PR_NUMBER")
    if not all((token, repository, pr_number)):
        print("Missing GH_TOKEN/GITHUB_TOKEN, GITHUB_REPOSITORY, or PR_NUMBER.", file=sys.stderr)
        return 2

    try:
        number = int(pr_number)
        github = GitHubClient(token, repository)
        pr = github.get_pull(number)
        head_sha = pr["head"]["sha"]
        max_files = int(os.getenv("MAX_REVIEW_FILES", "40"))
        max_diff_chars = int(os.getenv("MAX_DIFF_CHARS", "70000"))

        changed_files = github.get_pull_files(number, limit=max(max_files, 1))
        diff_text, diff_truncated = extract_patch_context(changed_files, max_diff_chars)
        changed_lines = {
            item["filename"]: changed_lines_from_patch(item.get("patch"))
            for item in changed_files
        }

        static_findings, static_status = analyze_python_files(github, changed_files, head_sha)

        pr_context = (
            f"Repository: {repository}\n"
            f"PR number: {number}\n"
            f"Title: {pr.get('title', '')}\n"
            f"Base branch: {pr.get('base', {}).get('ref', '')}\n"
            f"Head branch: {pr.get('head', {}).get('ref', '')}\n"
            f"Description:\n{(pr.get('body') or '')[:5000]}\n"
        )
        ai_result, provider, provider_errors = review_with_fallback(diff_text, pr_context)

        ai_findings = (ai_result or {}).get("findings", [])
        valid_paths = {f["filename"] for f in changed_files}
        # Do not allow model-generated comments against files outside this PR.
        ai_findings = [f for f in ai_findings if f.get("file") in valid_paths]
        findings = deduplicate(static_findings + ai_findings)

        report = build_report(
            pr=pr,
            findings=findings,
            ai_result=ai_result,
            provider=provider,
            provider_errors=provider_errors,
            static_status=static_status,
            diff_truncated=diff_truncated,
            files_reviewed=len(changed_files),
        )

        # Publish the summary first so a failure in inline review does not erase the report.
        github.upsert_report_comment(number, report, MARKER)

        inline_comments = make_inline_comments(findings, changed_lines)
        if inline_comments:
            try:
                prior = github.get_review_comments(number)
                existing_markers = {
                    comment.get("body", "").split("-->", 1)[0] + "-->"
                    for comment in prior
                    if "<!-- finstream-ai-inline-v2:" in comment.get("body", "")
                }
                inline_comments = [
                    comment for comment in inline_comments
                    if comment["body"].split("-->", 1)[0] + "-->" not in existing_markers
                ]
                if inline_comments:
                    github.create_inline_review(number, head_sha, inline_comments)
                    print(f"Published {len(inline_comments)} new inline review comments.")
                else:
                    print("No new inline comments; matching findings already have review comments.")
            except GitHubAPIError as exc:
                print(f"Inline comments could not be published; summary report remains available: {exc}")

        print(json.dumps({
            "repository": repository,
            "pull_request": number,
            "ai_provider": provider,
            "ai_available": ai_result is not None,
            "finding_count": len(findings),
            "inline_comment_count": len(inline_comments),
            "diff_truncated": diff_truncated,
        }, indent=2))
        return 0

    except (GitHubAPIError, KeyError, ValueError, OSError) as exc:
        print(f"PR review failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
