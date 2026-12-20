#!/usr/bin/env python3
"""Refresh exact Wiki image mappings for supported item and creature categories.

A mapping is only kept when the image belongs to the entry itself:

* the entry's own page (or a redirect to a page with the same name) must
  provide the image, and the image file must be named after that page;
* when the page only shows a collection image (for example the armour set
  artwork shown on "Chlorophyte Mask"), the builder looks for the entry's own
  File:<name>.png or File:<name>.gif instead;
* anything else is left without an image, so the site shows a placeholder
  instead of an unrelated sprite.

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
UA = "TerrariaIndexSpriteManifest/1.1 (https://github.com/mrcaddlr/Terraria-Index)"
BATCH_SIZE = 40
DELAY = 0.2
THUMB_SIZE = 256  # 8x for 32px pixel art; rendered at 2x with pixelated scaling

ITEM_SPRITE_CATEGORIES = {
    "items", "seeds", "armor", "accessories", "tools",
    "tiles", "furniture", "materials", "consumables", "currency", "vanity", "buffs",
    "fishing", "pets", "mounts",
}
# Creatures and bosses have artwork on their own pages, so they follow the same rules.
CREATURE_SPRITE_CATEGORIES = {"npcs", "enemies", "bosses"}
SPRITE_CATEGORIES = ITEM_SPRITE_CATEGORIES | CREATURE_SPRITE_CATEGORIES | {"biomes", "events"}
# Biome and event artwork is refreshed by hand-curated mappings, so those rows are kept.
KEPT_PREFIXES = ("biome-", "event-")
NON_ENTRY_FILES = {"corrections.json", "meta.json", "sprites.json"}
# Keep the one unsupported weapon entry out of automatic sprite discovery.
EXCLUDED_SPRITE_IDS = {"item-3315"}


def log(message: str) -> None:
    print(message, flush=True)


def normalise(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "").replace("_", " ")).strip().casefold()


def key(value: str) -> str:
    """Loose comparison key: letters and digits only, file extension removed."""
    text = re.sub(r"<[^>]*>", " ", str(value or ""))
    text = re.sub(r"\.(png|gif|jpg|jpeg|webp)$", "", text.strip(), flags=re.I)
    return re.sub(r"[^a-z0-9]", "", text.lower())


def page_title(entry: dict) -> str:
    """Resolve an entry's own page name, never a shared category or set page."""
    name = str(entry.get("name") or "")
    name = re.sub(r"<[^>]*>", " ", name)
    name = re.sub(r"\[\[([^]|]+)\|?([^\]]*)\]\]", lambda m: m.group(2) or m.group(1), name)
    return html.unescape(re.sub(r"\s+", " ", name)).strip()

def source_page_title(entry: dict) -> str:
    """Read the canonical Wiki page named by an entry's source URL."""
    source = str(entry.get("sourceUrl") or "")
    path = urlparse(source).path
    if "/wiki/" not in path:
        return ""
    title = unquote(path.split("/wiki/", 1)[1]).replace("_", " ")
    return html.unescape(title.split("#", 1)[0]).strip()


def page_thumbnail_images(session: requests.Session, titles: list[str]) -> dict[str, dict]:
    """Get a page's lead image without requiring its filename to match the page title."""
    if not titles:
        return {}
    payload = api_get(session, {
        "action": "query",
        "redirects": "1",
        "prop": "pageimages",
        "piprop": "thumbnail|name",
        "pithumbsize": str(THUMB_SIZE),
        "titles": "|".join(titles),
    })
    result: dict[str, dict] = {}
    for page in payload.get("query", {}).get("pages", []):
        thumbnail = page.get("thumbnail") or {}
        source = thumbnail.get("source")
        image_title = page.get("pageimage", "")
        page_name = str(page.get("title") or "")
        if not source or not image_title:
            continue
        result[normalise(page_name)] = {
            "url": source,
            "imageTitle": image_title,
            "pageTitle": page_name,
        }
    return result


def load_entries() -> list[dict]:
    """Load supported entries while keeping distinct names that share an ID."""
    merged: dict[tuple[str, str], dict] = {}
    for path in sorted(DATA.glob("*.json")):
        if path.name in NON_ENTRY_FILES:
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
            # Several curated data files omit a redundant category field.
            # Infer it from the source filename so events and buffs are not
            # silently skipped by the sprite builder.
            inferred_category = "items" if path.stem == "items-refresh" else path.stem
            category = entry.get("category") or inferred_category
            if category not in SPRITE_CATEGORIES or str(entry.get("id") or "") in EXCLUDED_SPRITE_IDS:
                continue
            entry = {**entry, "category": category}
            title = page_title(entry)
            if not title or not entry.get("id"):
                continue
            entry_key = (str(entry["id"]), normalise(title))
            merged[entry_key] = {**merged.get(entry_key, {}), **entry}
    return list(merged.values())


def api_get(session: requests.Session, params: dict) -> dict:
    last_error: Exception | None = None
    for attempt in range(6):
        try:
            response = session.get(API, params={**params, "format": "json", "formatversion": "2", "maxlag": "5"}, timeout=60)
            if response.status_code == 429 or response.status_code in {500, 502, 503, 504}:
                wait = min(30 * (attempt + 1), 120)
                log(f"Wiki API returned {response.status_code}; retrying in {wait}s.")
                time.sleep(wait)
                continue
            response.raise_for_status()
            payload = response.json()
            if "error" in payload:
                raise RuntimeError(str(payload["error"]))
            return payload
        except (requests.RequestException, ValueError, RuntimeError) as exc:
            last_error = exc
            time.sleep(min(5 * (attempt + 1), 30))
    raise RuntimeError(f"Wiki API request failed: {last_error}")


def page_images(session: requests.Session, titles: list[str]) -> dict[str, dict]:
    """Return {normalised entry title: image} for entries whose own page owns the image."""
    payload = api_get(session, {
        "action": "query",
        "redirects": "1",
        "prop": "pageimages",
        "piprop": "thumbnail|name",
        "pithumbsize": str(THUMB_SIZE),
        "titles": "|".join(titles),
    })
    query = payload.get("query", {})
    # Map each requested title to the page it finally resolves to.
    resolved = {normalise(t): normalise(t) for t in titles}
    for alias in query.get("normalized", []) + query.get("redirects", []):
        source, target = normalise(alias.get("from")), normalise(alias.get("to"))
        for requested, current in resolved.items():
            if current == source:
                resolved[requested] = target

    found: dict[str, dict] = {}
    for page in query.get("pages", []):
        thumbnail = page.get("thumbnail") or {}
        source = thumbnail.get("source")
        image_title = page.get("pageimage", "")
        page_name = str(page.get("title") or "")
        if not source or not image_title:
            continue
        # Reject collection or set artwork: the image must be named after the page itself.
        if key(image_title) != key(page_name):
            continue
        found[normalise(page_name)] = {"url": source, "imageTitle": image_title, "pageTitle": page_name}

    result: dict[str, dict] = {}
    for title in titles:
        target = resolved.get(normalise(title), normalise(title))
        # A redirect to a differently named page means the artwork is not this entry's own.
        if target != normalise(title) and key(target) != key(title):
            continue
        if normalise(target) in found:
            result[normalise(title)] = found[normalise(target)]
    return result


def file_images(session: requests.Session, titles: list[str]) -> dict[str, dict]:
    """Look for the entry's own File:<name>.png/.gif, used when the page shows a collection image."""
    result: dict[str, dict] = {}
    for extension in ("png", "gif", "webp", "jpg", "jpeg"):
        remaining = [t for t in titles if normalise(t) not in result]
        for start in range(0, len(remaining), BATCH_SIZE):
            batch = remaining[start:start + BATCH_SIZE]
            payload = api_get(session, {
                "action": "query",
                "prop": "imageinfo",
                "iiprop": "url",
                "iiurlwidth": str(THUMB_SIZE),
                "titles": "|".join(f"File:{t}.{extension}" for t in batch),
            })
            for page in payload.get("query", {}).get("pages", []):
                info = (page.get("imageinfo") or [{}])[0]
                url = info.get("thumburl") or info.get("url")
                file_name = str(page.get("title") or "")
                if not url or not file_name.startswith("File:"):
                    continue
                base = file_name[len("File:"):]
                entry_title = re.sub(r"\.(png|gif|webp|jpg|jpeg)$", "", base, flags=re.I)
                result[normalise(entry_title)] = {"url": url, "imageTitle": base, "pageTitle": entry_title}
            time.sleep(DELAY)
    return result



def searched_file_images(session: requests.Session, targets: dict[str, list[str]]) -> dict[str, dict]:
    """Find exact Wiki file titles for catalogue entries whose files are not on their own pages."""
    selected: dict[str, str] = {}
    for entry_title, candidates in targets.items():
        accepted = set()
        for candidate in candidates:
            stem = re.sub(r"\s*\((?:buff|debuff)\)$", "", candidate, flags=re.I)
            accepted.add(key(stem))
        for candidate in candidates:
            payload = api_get(session, {
                "action": "query",
                "list": "search",
                "srnamespace": "6",
                "srlimit": "30",
                "srsearch": candidate,
            })
            results = payload.get("query", {}).get("search", [])
            for row in results:
                file_title = str(row.get("title") or "")
                if not file_title.startswith("File:"):
                    continue
                stem = re.sub(r"^File:", "", file_title, flags=re.I)
                stem = re.sub(r"\.(png|gif|webp|jpg|jpeg)$", "", stem, flags=re.I)
                stem = re.sub(r"\s*\((?:buff|debuff)\)$", "", stem, flags=re.I)
                if key(stem) in accepted:
                    selected[entry_title] = file_title
                    break
            if entry_title in selected:
                break
            time.sleep(DELAY)

    if not selected:
        return {}
    payload = api_get(session, {
        "action": "query",
        "prop": "imageinfo",
        "iiprop": "url",
        "iiurlwidth": str(THUMB_SIZE),
        "titles": "|".join(dict.fromkeys(selected.values())),
    })
    info_by_title: dict[str, dict] = {}
    for page in payload.get("query", {}).get("pages", []):
        info = (page.get("imageinfo") or [{}])[0]
        url = info.get("thumburl") or info.get("url")
        if url:
            info_by_title[str(page.get("title") or "")] = {
                "url": url,
                "imageTitle": str(page.get("title") or "").removeprefix("File:"),
            }
    return {
        normalise(entry_title): {
            **info_by_title[file_title],
            "pageTitle": entry_title,
        }
        for entry_title, file_title in selected.items()
        if file_title in info_by_title
    }


def biome_images(session: requests.Session, entries: list[dict]) -> dict[tuple[str, str], dict]:
    """Resolve biome and mini-biome banner art from each biome page's own image gallery."""
    result: dict[tuple[str, str], dict] = {}
    for entry in entries:
        if entry.get("category") != "biomes":
            continue
        title = page_title(entry)
        if not title:
            continue
        lookup_title = "The Aether" if normalise(title) == "aether" else title
        payload = api_get(session, {
            "action": "query", "redirects": "1", "prop": "images",
            "imlimit": "max", "titles": lookup_title,
        })
        files = [
            image.get("title", "")
            for page in payload.get("query", {}).get("pages", [])
            for image in page.get("images", [])
            if image.get("title", "").startswith("File:")
        ]
        title_key = key(title)
        preferred = [
            f for f in files
            if "biomebanner" in key(f) and title_key in key(f)
        ]
        if not preferred:
            preferred = [
                f for f in files
                if title_key in key(f)
            ]
        if not preferred and title == "Space":
            preferred = [f for f in files if key(f).endswith("bestiarysky")]
        if not preferred:
            log(f"No clearly matching biome banner found for {title}; leaving placeholder.")
            continue
        file_title = preferred[0]
        info_payload = api_get(session, {
            "action": "query", "prop": "imageinfo", "iiprop": "url",
            "iiurlwidth": str(THUMB_SIZE), "titles": file_title,
        })
        for page in info_payload.get("query", {}).get("pages", []):
            info = (page.get("imageinfo") or [{}])[0]
            url = info.get("thumburl") or info.get("url")
            if url:
                result[(str(entry["id"]), normalise(title))] = {
                    "url": url,
                    "imageTitle": str(page.get("title") or "").removeprefix("File:"),
                    "pageTitle": title,
                }
        time.sleep(DELAY)
    return result



def event_images(session: requests.Session, entries: list[dict]) -> dict[tuple[str, str], dict]:
    """Resolve event banner art from each event page's own image gallery."""
    result: dict[tuple[str, str], dict] = {}
    for entry in entries:
        if entry.get("category") != "events":
            continue
        title = page_title(entry)
        if not title:
            continue
        payload = api_get(session, {
            "action": "query", "redirects": "1", "prop": "images",
            "imlimit": "max", "titles": title,
        })
        files = [
            image.get("title", "")
            for page in payload.get("query", {}).get("pages", [])
            for image in page.get("images", [])
            if image.get("title", "").startswith("File:")
        ]
        title_key = key(title)
        preferred = [
            file_title for file_title in files
            if "screenshotbanner" in key(file_title) and title_key in key(file_title)
        ]
        if not preferred:
            preferred = [file_title for file_title in files if title_key in key(file_title)]
        if not preferred:
            lead = page_thumbnail_images(session, [title]).get(normalise(title))
            if lead:
                result[(str(entry["id"]), normalise(title))] = {
                    **lead,
                    "pageTitle": title,
                }
                time.sleep(DELAY)
                continue
            log(f"No event artwork found for {title}; leaving placeholder.")
            continue
        file_title = preferred[0]
        info_payload = api_get(session, {
            "action": "query", "prop": "imageinfo", "iiprop": "url",
            "iiurlwidth": str(THUMB_SIZE), "titles": file_title,
        })
        for page in info_payload.get("query", {}).get("pages", []):
            info = (page.get("imageinfo") or [{}])[0]
            url = info.get("thumburl") or info.get("url")
            if url:
                result[(str(entry["id"]), normalise(title))] = {
                    "url": url,
                    "imageTitle": str(page.get("title") or "").removeprefix("File:"),
                    "pageTitle": title,
                }
        time.sleep(DELAY)
    return result

def collection_images(session: requests.Session, missing_titles: list[str]) -> dict[str, dict]:
    """Resolve item sprites that are listed on shared category pages rather than their own pages."""
    targets = {
        "Trapped Chests": {
            "Fake_newchest1": {"fakenewchest1", "fakenewchest1itemsprite"},
            "Fake_newchest2": {"fakenewchest2", "fakenewchest2itemsprite"},
        },
        "Timers": {
            "1/2 Second Timer": {"12secondtimer"},
            "1/4 Second Timer": {"14secondtimer"},
        },
        "Paintings": {
            "r/Terraria": {"rterraria"},
            "r/Terraria 2023": {"rterraria2023"},
            "Remix": {"remix"},
        },
    }
    missing_keys = {normalise(title) for title in missing_titles}
    resolved_files: dict[str, str] = {}
    for page_title, page_targets in targets.items():
        wanted = {name: keys for name, keys in page_targets.items() if normalise(name) in missing_keys}
        if not wanted:
            continue
        payload = api_get(session, {
            "action": "query",
            "prop": "images",
            "imlimit": "max",
            "titles": page_title,
        })
        file_titles = [
            image.get("title", "")
            for page in payload.get("query", {}).get("pages", [])
            for image in page.get("images", [])
            if image.get("title", "").startswith("File:")
        ]
        by_key = {
            key(re.sub(r"^File:", "", file_title, flags=re.I).rsplit(".", 1)[0]): file_title
            for file_title in file_titles
        }
        for entry_title, aliases in wanted.items():
            match = next((by_key[alias] for alias in aliases if alias in by_key), None)
            if match:
                resolved_files[normalise(entry_title)] = match
        time.sleep(DELAY)

    if not resolved_files:
        return {}
    file_titles = list(dict.fromkeys(resolved_files.values()))
    payload = api_get(session, {
        "action": "query",
        "prop": "imageinfo",
        "iiprop": "url",
        "iiurlwidth": str(THUMB_SIZE),
        "titles": "|".join(file_titles),
    })
    file_info: dict[str, dict] = {}
    for page in payload.get("query", {}).get("pages", []):
        info = (page.get("imageinfo") or [{}])[0]
        url = info.get("thumburl") or info.get("url")
        if url:
            file_info[str(page.get("title") or "")] = {
                "url": url,
                "imageTitle": str(page.get("title") or "").removeprefix("File:"),
            }
    result: dict[str, dict] = {}
    for entry_title, file_title in resolved_files.items():
        info = file_info.get(file_title)
        if info:
            display_title = next((name for page in targets.values() for name in page if normalise(name) == entry_title), entry_title)
            result[entry_title] = {**info, "pageTitle": display_title}
    return result


def buff_icon_images(session: requests.Session, entries: list[dict]) -> dict[str, dict]:
    """Resolve 32px buff/debuff icons from the Wiki's curated image categories."""
    wanted = {
        normalise(page_title(entry)): entry
        for entry in entries
        if entry.get("category") == "buffs"
    }
    if not wanted:
        return {}

    files: list[str] = []
    for category in ("Category:Buff images", "Category:Debuff images"):
        continuation: dict = {}
        while True:
            payload = api_get(session, {
                "action": "query",
                "list": "categorymembers",
                "cmtitle": category,
                "cmtype": "file",
                "cmlimit": "max",
                **continuation,
            })
            files.extend(
                row.get("title", "")
                for row in payload.get("query", {}).get("categorymembers", [])
                if row.get("title", "").startswith("File:")
            )
            continuation = payload.get("continue", {})
            if not continuation:
                break
            time.sleep(DELAY)

    def icon_key(file_title: str) -> str:
        stem = re.sub(r"^File:", "", file_title, flags=re.I)
        stem = re.sub(r"\.(png|gif|jpg|jpeg|webp)$", "", stem, flags=re.I)
        stem = re.sub(r"\s*\((?:buff|debuff)\)$", "", stem, flags=re.I)
        return key(stem)

    by_key: dict[str, str] = {}
    for file_title in files:
        by_key.setdefault(icon_key(file_title), file_title)

    matches: dict[str, str] = {}
    for title in wanted:
        match = by_key.get(key(title))
        if not match:
            # Wiki file names occasionally omit punctuation or the status suffix.
            match = by_key.get(key(re.sub(r"[!?.]+$", "", title)))
        if match:
            matches[title] = match

    result: dict[str, dict] = {}
    file_titles = list(dict.fromkeys(matches.values()))
    for start in range(0, len(file_titles), BATCH_SIZE):
        batch = file_titles[start:start + BATCH_SIZE]
        payload = api_get(session, {
            "action": "query",
            "prop": "imageinfo",
            "iiprop": "url",
            "iiurlwidth": str(THUMB_SIZE),
            "titles": "|".join(batch),
        })
        for page in payload.get("query", {}).get("pages", []):
            info = (page.get("imageinfo") or [{}])[0]
            url = info.get("thumburl") or info.get("url")
            if not url:
                continue
            file_title = str(page.get("title") or "")
            for entry_title, matched_file in matches.items():
                if matched_file == file_title:
                    result[entry_title] = {
                        "url": url,
                        "imageTitle": file_title.removeprefix("File:"),
                        "pageTitle": wanted[entry_title].get("name", entry_title),
                    }
        time.sleep(DELAY)
    return result


def main() -> int:
    entries = load_entries()
    title_to_entries: dict[str, list[dict]] = {}
    for entry in entries:
        title_to_entries.setdefault(normalise(page_title(entry)), []).append(entry)
    titles = sorted({page_title(entry) for entry in entries}, key=normalise)

    session = requests.Session()
    session.headers.update({"User-Agent": UA})

    images: dict[str, dict] = {}
    for start in range(0, len(titles), BATCH_SIZE):
        batch = titles[start:start + BATCH_SIZE]
        images.update(page_images(session, batch))
        log(f"Page images: {min(start + len(batch), len(titles))}/{len(titles)} checked.")
        time.sleep(DELAY)

    still_missing = [t for t in titles if normalise(t) not in images]
    log(f"{len(still_missing)} entries need their own File: image; checking files.")
    images.update(file_images(session, still_missing))
    # The wiki filename omits punctuation from this entry's display name.
    if normalise("Advanced Combat Techniques: Volume Two") in {normalise(t) for t in still_missing}:
        alias_payload = api_get(session, {
            "action": "query", "prop": "imageinfo", "iiprop": "url",
            "iiurlwidth": str(THUMB_SIZE),
            "titles": "File:Advanced Combat Techniques Volume Two.png",
        })
        for page in alias_payload.get("query", {}).get("pages", []):
            info = (page.get("imageinfo") or [{}])[0]
            url = info.get("thumburl") or info.get("url")
            if url:
                images[normalise("Advanced Combat Techniques: Volume Two")] = {
                    "url": url, "imageTitle": "Advanced Combat Techniques Volume Two.png",
                    "pageTitle": "Advanced Combat Techniques: Volume Two",
                }
    still_missing = [t for t in titles if normalise(t) not in images]

    # Resolve special-case catalogue records through exact Wiki file searches.
    targeted_art = searched_file_images(session, {
        "Slime": ["Green Slime"],
        "Fake_newchest1": ["Fake_newchest1 item sprite", "Fake_newchest1", "Trapped Chest"],
        "Fake_newchest2": ["Fake_newchest2 item sprite", "Fake_newchest2", "Trapped Chest"],
        "Well Stuffed": ["Well Stuffed", "Well Stuffed (buff)"],
        "Remix": ["Remix (placed)"],
    })
    images.update(targeted_art)
    log(f"Resolved {len(targeted_art)} targeted special-case sprites.")

    # Cargo often stores an NPC's canonical Wiki page in sourceUrl while the
    # display name includes a variant label (e.g. "Scarecrow (Variant 2)").
    # Reuse that page's own lead sprite, but write a distinct exact ID/title row.
    missing_enemy_entries = [
        entry for entry in entries
        if entry.get("category") in CREATURE_SPRITE_CATEGORIES
        and normalise(page_title(entry)) not in images
        and source_page_title(entry)
    ]
    source_titles = sorted(
        {source_page_title(entry) for entry in missing_enemy_entries},
        key=normalise,
    )
    source_art = page_images(session, source_titles)
    source_still_missing = [title for title in source_titles if normalise(title) not in source_art]
    if source_still_missing:
        source_art.update(file_images(session, source_still_missing))

    # Some grouped creatures use a plural or redirected family page whose
    # lead image is a valid representative, even though its filename differs
    # from the family title (for example Pigron or Slimes). Use this fallback
    # only for entries that explicitly contain variants, never for ordinary
    # standalone entries or item collection pages. Keep this as an isolated sprite-only refresh.
    grouped_source_titles = sorted({
        source_page_title(entry)
        for entry in missing_enemy_entries
        if entry.get("variants") and source_page_title(entry)
        and normalise(source_page_title(entry)) not in source_art
    }, key=normalise)
    if grouped_source_titles:
        source_art.update(page_thumbnail_images(session, grouped_source_titles))

    family_mappings = 0
    for entry in missing_enemy_entries:
        source_title = source_page_title(entry)
        art = source_art.get(normalise(source_title))
        if art:
            images[normalise(page_title(entry))] = {
                **art,
                "pageTitle": page_title(entry),
            }
            family_mappings += 1
    log(f"Resolved {family_mappings} additional creature variants from their canonical Wiki pages.")

    # Wizard set catalogue rows are composites of the matching robe item.
    for entry in entries:
        if entry.get("category") != "armor":
            continue
        match = re.fullmatch(r"(.+?) Wizard set", page_title(entry), flags=re.I)
        if match and normalise(page_title(entry)) not in images:
            robe = images.get(normalise(f"{match.group(1)} Robe"))
            if robe:
                images[normalise(page_title(entry))] = {
                    **robe,
                    "pageTitle": page_title(entry),
                }

    # Vanity set rows use one of their actual set pieces as the representative icon.
    for entry in entries:
        if entry.get("category") != "vanity" or normalise(page_title(entry)) in images:
            continue
        set_name = re.sub(r"\s+set$", "", page_title(entry), flags=re.I)
        members = [
            candidate for candidate in entries
            if candidate.get("category") == "vanity"
            and candidate is not entry
            and normalise(page_title(candidate)).startswith(normalise(set_name) + " ")
        ]
        representative = next(
            (images[normalise(page_title(candidate))] for candidate in members
             if normalise(page_title(candidate)) in images),
            None,
        )
        if representative:
            images[normalise(page_title(entry))] = {
                **representative,
                "pageTitle": page_title(entry),
            }

    still_missing = [t for t in titles if normalise(t) not in images]
    collection = collection_images(session, still_missing)
    images.update(collection)
    log(f"Resolved {len(collection)} additional sprites from shared category pages.")
    buff_art = buff_icon_images(session, entries)
    images.update(buff_art)
    log(f"Resolved {len(buff_art)} buff/debuff icons.")

    # Some catalogue rows are composites or internal placeholders rather than
    # standalone Wiki pages. Reuse only verified representative artwork.
    def use_representative(target: str, source: str) -> None:
        art = images.get(normalise(source))
        if art and normalise(target) not in images:
            images[normalise(target)] = {**art, "pageTitle": target}

    use_representative("Slime", "Green Slime")
    use_representative("Fake_newchest1", "Trapped Chest")
    use_representative("Fake_newchest2", "Trapped Chest")
    use_representative("Well Stuffed", "Well Fed")

    # Composite vanity-set rows use one of their actual set pieces.
    for entry in entries:
        if entry.get("category") != "vanity" or normalise(page_title(entry)) in images:
            continue
        set_name = re.sub(r"\s+set$", "", page_title(entry), flags=re.I)
        members = [
            candidate for candidate in entries
            if candidate.get("category") == "vanity"
            and candidate is not entry
            and normalise(page_title(candidate)).startswith(normalise(set_name) + " ")
        ]
        representative = next(
            (images[normalise(page_title(candidate))] for candidate in members
             if normalise(page_title(candidate)) in images),
            None,
        )
        if representative:
            images[normalise(page_title(entry))] = {
                **representative,
                "pageTitle": page_title(entry),
            }

    # The Remix painting's canonical image is exposed as its placed artwork.
    if normalise("Remix") not in images:
        placed_art = file_images(session, ["Remix (placed)"]).get(normalise("Remix (placed)"))
        if placed_art:
            images[normalise("Remix")] = {**placed_art, "pageTitle": "Remix"}

    biome_art = biome_images(session, entries)
    event_art = event_images(session, entries)

    # Keep existing mappings first so ID-only consumers retain their prior
    # fallback. New supported mappings are stored by both ID and page title,
    # allowing distinct catalogue entries to share an internal ID safely.
    try:
        previous = json.loads((DATA / "sprites.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        previous = []
    manifest: dict[tuple[str, str], dict] = {}
    for row in previous:
        if not isinstance(row, dict) or not row.get("id") or str(row["id"]) in EXCLUDED_SPRITE_IDS:
            continue
        manifest[(str(row["id"]), normalise(row.get("pageTitle", "")))] = row

    missing = 0
    for title in titles:
        result = images.get(normalise(title))
        matching_entries = title_to_entries.get(normalise(title), [])
        if not result:
            missing += len(matching_entries)
            continue
        for entry in matching_entries:
            entry_id = str(entry["id"])
            manifest[(entry_id, normalise(title))] = {
                "id": entry_id,
                "url": result["url"],
                "imageTitle": result["imageTitle"],
                "pageTitle": title,
                "sourceUrl": "https://terraria.wiki.gg/wiki/" + title.replace(" ", "_"),
            }
    for entry in entries:
        entry_key = (str(entry["id"]), normalise(page_title(entry)))
        art = biome_art.get(entry_key) or event_art.get(entry_key)
        if not art:
            continue
        manifest[entry_key] = {
            "id": str(entry["id"]),
            **art,
            "sourceUrl": "https://terraria.wiki.gg/wiki/" + page_title(entry).replace(" ", "_"),
        }

    if not images and not biome_art:
        raise RuntimeError("No supported item sprites were resolved; refusing to replace the manifest with an empty file.")
    output = list(manifest.values())
    target = DATA / "sprites.json"
    target.write_text(json.dumps(output, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    log(f"Wrote {len(output)} exact image mappings to {target.relative_to(ROOT)}; {missing} entries have no image of their own.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        log(f"Sprite manifest build failed: {exc}")
        raise
