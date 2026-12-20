#!/usr/bin/env python3
"""Refresh Wiki image mappings for non-combat catalogue categories.

Existing mappings for other categories are preserved without being refreshed.
Artwork is referenced from the Wiki rather than copied into this repository.
"""
from __future__ import annotations

import html
import json
import re
import time
from pathlib import Path
from urllib.parse import unquote, urlparse

import requests

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
API = "https://terraria.wiki.gg/api.php"
UA = "TerrariaIndexSpriteManifest/1.0 (https://github.com/mrcaddlr/Terraria-Index)"
BATCH_SIZE = 40
DELAY = 0.2
SAFE_SPRITE_CATEGORIES = {
    "seeds", "fishing", "vanity", "consumables", "currency",
    "materials", "furniture", "tiles", "pets", "mounts",
}


def log(message: str) -> None:
    print(message, flush=True)


def normalise(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "").replace("_", " ")).strip().casefold()


def page_title(entry: dict) -> str:
    # Always resolve the individual entry page from its own name. sourceUrl can
    # point to a category or set page shared by hundreds of unrelated entries.
    name = str(entry.get("name") or "")
    name = re.sub(r"<[^>]*>", " ", name)
    name = re.sub(
        r"\[\[([^]|]+)\|?([^\]]*)\]\]",
        lambda match: match.group(2) or match.group(1),
        name,
    )
    return html.unescape(re.sub(r"\s+", " ", name)).strip()


def load_entries() -> list[dict]:
    """Load only non-combat entries whose image mappings may be refreshed."""
    merged: dict[str, dict] = {}
    for path in sorted(DATA.glob("*.json")):
        if path.name in {"corrections.json", "meta.json", "sprites.json"}:
            continue
        try:
            records = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            log(f"Skipping unreadable {path.name}: {exc}")
            continue
        if not isinstance(records, list):
            continue
        for entry in records:
            if not isinstance(entry, dict):
                continue
            if entry.get("category") not in SAFE_SPRITE_CATEGORIES:
                continue
            title = page_title(entry)
            if not title:
                continue
            key = str(entry.get("id") or (str(entry.get("category") or path.stem) + ":" + normalise(title)))
            merged[key] = {**merged.get(key, {}), **entry}
    return list(merged.values())

def fetch_batch(session: requests.Session, titles: list[str]) -> dict[str, dict]:
    params = {
        "action": "query",
        "format": "json",
        "formatversion": "2",
        "redirects": "1",
        "prop": "pageimages",
        "piprop": "thumbnail|name",
        "pithumbsize": "256",
        "titles": "|".join(titles),
        "maxlag": "5",
    }
    last_error = None
    for attempt in range(6):
        try:
            response = session.get(API, params=params, timeout=60)
            if response.status_code == 429 or response.status_code in {500, 502, 503, 504}:
                wait = min(30 * (attempt + 1), 120)
                log(f"Wiki API returned {response.status_code}; retrying in {wait}s.")
                time.sleep(wait)
                continue
            response.raise_for_status()
            payload = response.json()
            if "error" in payload:
                raise RuntimeError(str(payload["error"]))
            query = payload.get("query", {})
            aliases = {}
            for alias in query.get("normalized", []) + query.get("redirects", []):
                aliases[normalise(alias.get("from"))] = normalise(alias.get("to"))

            def resolve(title: str) -> str:
                value = normalise(title)
                seen = set()
                while value in aliases and value not in seen:
                    seen.add(value)
                    value = aliases[value]
                return value

            found = {}
            for page in query.get("pages", []):
                thumbnail = page.get("thumbnail") or {}
                source = thumbnail.get("source")
                image_title = page.get("pageimage", "")
                resolved_title = str(page.get("title") or "")
                if not source or not image_title:
                    continue
                # Pageimages may return a collection/redirect image rather than
                # the individual entry icon. Reject those instead of assigning
                # the same unrelated artwork to dozens of entries.
                if normalise(resolved_title) != normalise(page.get("title") or ""):
                    continue
                image_key = normalise(re.sub(r"\\.[^.]+$", "", image_title))
                page_key = normalise(resolved_title)
                if not image_key or not (image_key in page_key or page_key in image_key):
                    continue
                found[normalise(resolved_title)] = {
                    # Use the exact URL returned by MediaWiki instead of
                    # reconstructing a Special:FilePath URL.
                    "url": source,
                    "imageTitle": image_title,
                    "pageTitle": page.get("title", ""),
                }
            return {
                title: found.get(resolve(title), {}) if resolve(title) == normalise(title) else {}
                for title in titles
            }
        except (requests.RequestException, ValueError, RuntimeError) as exc:
            last_error = exc
            if attempt < 5:
                time.sleep(min(5 * (attempt + 1), 30))
    raise RuntimeError(f"Wiki API request failed: {last_error}")


def main() -> int:
    entries = load_entries()
    title_to_ids: dict[str, list[str]] = {}
    for entry in entries:
        title = page_title(entry)
        title_to_ids.setdefault(normalise(title), []).append(str(entry.get("id") or title))

    titles = sorted({page_title(entry) for entry in entries}, key=normalise)
    session = requests.Session()
    session.headers.update({"User-Agent": UA})
    # Preserve mappings for categories that this refresh does not touch.
    target = DATA / "sprites.json"
    try:
        previous = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        previous = []
    # Drop old mappings for the categories being refreshed. Keeping stale
    # mappings when a lookup fails is what allowed wrong collection images to
    # survive every rebuild.
    target_ids = {
        str(entry.get("id") or page_title(entry))
        for entry in entries
    }
    manifest: dict[str, dict] = {
        str(entry["id"]): entry for entry in previous
        if isinstance(entry, dict)
        and entry.get("id") is not None
        and str(entry["id"]) not in target_ids
    }
    missing = 0

    for start in range(0, len(titles), BATCH_SIZE):
        batch = titles[start:start + BATCH_SIZE]
        results = fetch_batch(session, batch)
        for title, result in results.items():
            if not result.get("url"):
                missing += len(title_to_ids.get(normalise(title), []))
                continue
            for entry_id in title_to_ids.get(normalise(title), []):
                manifest[entry_id] = {
                    "id": entry_id,
                    "url": result["url"],
                    "imageTitle": result.get("imageTitle", ""),
                    "pageTitle": result.get("pageTitle", title),
                    "sourceUrl": "https://terraria.wiki.gg/wiki/" + result.get("pageTitle", title).replace(" ", "_"),
                }
        log(f"Resolved {min(start + len(batch), len(titles))}/{len(titles)} article images.")
        time.sleep(DELAY)

    output = [manifest[key] for key in sorted(manifest)]
    DATA.mkdir(parents=True, exist_ok=True)
    target = DATA / "sprites.json"
    target.write_text(json.dumps(output, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    log(f"Wrote {len(output)} exact image mappings to {target.relative_to(ROOT)}; {missing} entries have no page image.")
    if not output:
        raise RuntimeError("No sprites were resolved; refusing to replace the manifest with an empty file.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        log(f"Sprite manifest build failed: {exc}")
        raise
