"""Small GitHub REST API client using Python's standard library."""
from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


class GitHubAPIError(RuntimeError):
    pass


class GitHubClient:
    def __init__(self, token: str, repository: str):
        if not token or not repository or "/" not in repository:
            raise ValueError("GH_TOKEN and GITHUB_REPOSITORY=owner/repo are required")
        self.token = token
        self.repository = repository
        self.base = "https://api.github.com"

    def request(self, method: str, path: str, payload: Any = None, retries: int = 3) -> Any:
        url = path if path.startswith("https://") else self.base + path
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self.token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "FinStreaming-AI-PR-Reviewer/3.0",
        }
        if data is not None:
            headers["Content-Type"] = "application/json"

        for attempt in range(retries + 1):
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            try:
                with urllib.request.urlopen(req, timeout=40) as response:
                    raw = response.read()
                    return json.loads(raw.decode("utf-8")) if raw else None
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", errors="replace")[:1800]
                if exc.code in (429, 500, 502, 503, 504) and attempt < retries:
                    retry_after = exc.headers.get("Retry-After", "")
                    delay = min(int(retry_after), 20) if retry_after.isdigit() else 2 ** attempt
                    time.sleep(delay)
                    continue
                raise GitHubAPIError(f"GitHub API {exc.code}: {detail}") from exc
            except (urllib.error.URLError, TimeoutError) as exc:
                if attempt < retries:
                    time.sleep(2 ** attempt)
                    continue
                raise GitHubAPIError(f"GitHub network error: {exc}") from exc
        raise GitHubAPIError("GitHub request failed after retries")

    def get_pull(self, number: int) -> dict:
        return self.request("GET", f"/repos/{self.repository}/pulls/{number}")

    def get_pull_files(self, number: int, limit: int = 100) -> list[dict]:
        output = []
        for page in range(1, 4):
            batch = self.request(
                "GET", f"/repos/{self.repository}/pulls/{number}/files?per_page=100&page={page}"
            ) or []
            output.extend(batch)
            if len(batch) < 100 or len(output) >= limit:
                break
        return output[:limit]

    def get_file_at_ref(self, path: str, ref: str, max_bytes: int = 250_000) -> bytes | None:
        encoded_path = urllib.parse.quote(path, safe="/")
        query_ref = urllib.parse.quote(ref, safe="")
        result = self.request(
            "GET", f"/repos/{self.repository}/contents/{encoded_path}?ref={query_ref}"
        )
        if not isinstance(result, dict) or result.get("encoding") != "base64":
            return None
        try:
            content = base64.b64decode(result.get("content", "").replace("\n", ""), validate=False)
        except Exception:
            return None
        return content if len(content) <= max_bytes else None

    def get_issue_comments(self, number: int) -> list[dict]:
        return self.request(
            "GET", f"/repos/{self.repository}/issues/{number}/comments?per_page=100"
        ) or []

    def upsert_report_comment(self, number: int, body: str, marker: str) -> None:
        comments = self.get_issue_comments(number)
        existing = next((c for c in comments if marker in c.get("body", "")), None)
        if existing:
            self.request(
                "PATCH", f"/repos/{self.repository}/issues/comments/{existing['id']}",
                {"body": body},
            )
        else:
            self.request(
                "POST", f"/repos/{self.repository}/issues/{number}/comments",
                {"body": body},
            )
