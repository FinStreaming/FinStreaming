"""Parse unified PR patches and track changed new-side line numbers."""
from __future__ import annotations

import re
from typing import Any


HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def changed_lines_from_patch(patch: str | None) -> set[int]:
    changed: set[int] = set()
    if not patch:
        return changed

    new_line = 0
    for line in patch.splitlines():
        match = HUNK_RE.match(line)
        if match:
            new_line = int(match.group(3))
            continue
        if line.startswith(("diff ", "index ", "---", "+++", "\\ No newline")):
            continue
        if line.startswith("+"):
            changed.add(new_line)
            new_line += 1
        elif line.startswith("-"):
            continue
        else:
            new_line += 1
    return changed


def extract_patch_context(files: list[dict[str, Any]], max_chars: int = 70000) -> tuple[str, bool]:
    sections: list[str] = []
    used = 0
    truncated = False
    for item in files:
        filename = item.get("filename", "unknown")
        patch = item.get("patch")
        if not patch:
            body = "[Patch unavailable: binary, oversized, or not returned by GitHub.]"
        else:
            body = patch
        section = f"\n### FILE: {filename}\n```diff\n{body}\n```\n"
        if used + len(section) > max_chars:
            remaining = max_chars - used
            if remaining > 300:
                sections.append(section[:remaining] + "\n[DIFF TRUNCATED]\n")
            truncated = True
            break
        sections.append(section)
        used += len(section)
    return "".join(sections), truncated
