"""Helpers for extracting changed lines from GitHub unified diffs."""
from __future__ import annotations

import re
from typing import Iterable


HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


def added_line_numbers(patch: str | None) -> set[int]:
    """Return new-file line numbers introduced by a unified diff."""
    if not patch:
        return set()

    added: set[int] = set()
    new_line = 0
    for line in patch.splitlines():
        match = HUNK_RE.match(line)
        if match:
            new_line = int(match.group(1))
            continue
        if line.startswith("+++"):
            continue
        if line.startswith("+"):
            added.add(new_line)
            new_line += 1
        elif line.startswith("-"):
            continue
        elif line.startswith("\\"):
            continue
        else:
            new_line += 1
    return added


def build_diff(files: Iterable[dict], max_chars: int = 70000) -> str:
    """Build a bounded, readable diff from GitHub pull-request file objects."""
    chunks: list[str] = []
    used = 0
    for item in files:
        path = str(item.get("filename", "unknown"))
        patch = item.get("patch") or "[Patch unavailable: binary, generated, or oversized file.]"
        chunk = f"\n### FILE: {path}\n{patch}\n"
        if used + len(chunk) > max_chars:
            remaining = max_chars - used
            if remaining > 100:
                chunks.append(chunk[:remaining])
            chunks.append("\n[DIFF TRUNCATED: configured character limit reached.]\n")
            break
        chunks.append(chunk)
        used += len(chunk)
    return "".join(chunks)
