#!/usr/bin/env python3
"""Build item art and damage-class data from a copy of Terraria you own.

Nothing here comes from the wiki. Art is read from your own Terraria install:

1. Art. Terraria stores item and NPC images as Content/Images/Item_<id>.xnb and
   NPC_<id>.xnb. The number is the game's internal ID, so art is matched to
   items by ID instead of by name. Files are converted to PNG with XnaConvert
   (https://github.com/Athari/XnaConvert), which you install separately.

Usage:
  python3 scripts/extract_from_game.py \
      --terraria "C:/Program Files (x86)/Steam/steamapps/common/Terraria" \
      --xnaconvert "path/to/XnaConvert.exe" --art

Output (written into this repository):
  assets/items/<id>.png, assets/npcs/<id>.png
  data/game/item-art.json   item and NPC ID -> art path

Art is Re-Logic's work. Only commit the PNGs if you have permission to publish them.
Without --art nothing is written, and the site uses the wiki-derived sprites.json.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

CLASS_FLAGS = {
    "melee": "Melee",
    "ranged": "Ranged",
    "magic": "Magic",
    "summon": "Summon",
    "thrown": "Throwing",
}


def convert_art(terraria: Path, xnaconvert: Path, kind: str, out_dir: Path) -> dict[str, str]:
    """Convert Content/Images/<kind>_<id>.xnb files to PNG and return {id: relative path}."""
    images = terraria / "Content" / "Images"
    pattern = re.compile(rf"^{kind}_(\d+)\.xnb$", re.IGNORECASE)
    matches = {}
    for path in images.glob("*.xnb"):
        found = pattern.match(path.name)
        if found:
            matches[found.group(1)] = path
    if not matches:
        print(f"No {kind}_*.xnb files found in {images}", file=sys.stderr)
        return {}

    staging = out_dir / "_xnb"
    staging.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, str] = {}
    for item_id, source in sorted(matches.items(), key=lambda kv: int(kv[0])):
        target = out_dir / f"{item_id}.png"
        if not target.exists():
            shutil.copy(source, staging / source.name)
            subprocess.run(
                [str(xnaconvert), "convert", "-v", "4", "-d", str(staging / source.name), "-o", str(out_dir)],
                check=False, capture_output=True,
            )
            produced = out_dir / (source.stem + ".png")
            if produced.exists():
                produced.rename(target)
            (staging / source.name).unlink(missing_ok=True)
        if target.exists():
            manifest[item_id] = str(target.relative_to(ROOT)).replace("\\", "/")
    shutil.rmtree(staging, ignore_errors=True)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--terraria", type=Path, help="Your Terraria install folder (contains Content/).")
    parser.add_argument("--xnaconvert", type=Path, help="Path to XnaConvert.exe (or the xnaconvert binary).")
    parser.add_argument("--art", action="store_true", help="Also convert the art to PNG into assets/.")
    args = parser.parse_args()

    if args.terraria and args.art:
        if not args.xnaconvert:
            raise SystemExit("--art needs --xnaconvert")
        items = convert_art(args.terraria, args.xnaconvert, "Item", ROOT / "assets" / "items")
        npcs = convert_art(args.terraria, args.xnaconvert, "NPC", ROOT / "assets" / "npcs")
        (DATA / "game").mkdir(parents=True, exist_ok=True)
        (DATA / "game" / "item-art.json").write_text(json.dumps({"items": items, "npcs": npcs}, indent=2) + "\n", encoding="utf-8")
        print(f"Art: {len(items)} item images, {len(npcs)} NPC images.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
