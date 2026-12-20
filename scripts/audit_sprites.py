#!/usr/bin/env python3
"""Write a fresh, exact sprite-coverage audit for the supported catalogue."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from build_sprites import load_entries, normalise, page_title

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def main() -> int:
    entries = load_entries()
    manifest = json.loads((DATA / "sprites.json").read_text(encoding="utf-8"))
    mapped = {
        (str(row.get("id") or ""), normalise(row.get("pageTitle") or "")): row
        for row in manifest
        if isinstance(row, dict)
    }

    missing = [
        entry for entry in entries
        if (str(entry.get("id") or ""), normalise(page_title(entry))) not in mapped
        or not str(mapped[(str(entry.get("id") or ""), normalise(page_title(entry)))].get("url") or "").startswith(("https://", "http://"))
    ]
    invalid = [
        row for row in manifest
        if not str(row.get("url") or "").startswith(("https://", "http://"))
    ]

    counts = Counter(str(entry.get("category") or "unknown") for entry in missing)
    lines = [
        "# Terraria Index sprite audit",
        "",
        "Generated from the current supported catalogue and data/sprites.json.",
        "",
        f"- Unique supported entries checked: {len(entries)}",
        f"- Entries without an exact ID + page-title sprite mapping: {len(missing)}",
        f"- Manifest rows with missing or non-HTTP URLs: {len(invalid)}",
        "",
        "The manifest is refreshed from the Official Terraria Wiki by scripts/build_sprites.py.",
        "This audit checks mapping coverage, not whether a remote host is temporarily unavailable.",
        "",
    ]
    for category in sorted(counts):
        rows = [entry for entry in missing if str(entry.get("category") or "unknown") == category]
        lines.extend([f"## {category} ({len(rows)})", ""])
        for entry in sorted(rows, key=lambda row: str(row.get("name") or "").casefold()):
            lines.append(f"- {entry.get('name', '(unnamed)')} [{entry.get('id', 'no-id')}]")
        lines.append("")

    (ROOT / "SPRITE_AUDIT.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    print(f"Sprite audit: {len(entries)} entries checked; {len(missing)} missing mappings; {len(invalid)} invalid manifest URLs.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
