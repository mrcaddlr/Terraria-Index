#!/usr/bin/env python3
"""Build the complete Terraria Index reference data from the Official Terraria Wiki Cargo API.

All item types are queried. Recipe and drop queries are then
restricted to the returned item names. Entity variants are consolidated and
armor set-bonus-only pseudo-entries are excluded before writing the catalogue.
Run this script only when refreshing the checked-in static database, not during
ordinary site deployment.
"""
from __future__ import annotations

import json
import os
import re
from html.parser import HTMLParser
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
API = "https://terraria.wiki.gg/api.php"
PROJECT = "https://github.com/mrcaddlr/Terraria-Index"
TERRUSTIA_COMMIT = "70c8ab328a0f87671c885083b382f127e3dbaf88"
TERRUSTIA_RAW = f"https://raw.githubusercontent.com/bybrooklyn/terrustia/{TERRUSTIA_COMMIT}/crates/terrustia-proto/src"
UA = f"TerrariaIndexDataBuilder/1.0 ({PROJECT}; contact: {os.getenv('WIKI_CONTACT', PROJECT)})"
PAGE_SIZE = 500
DELAY = 0.15

# Classify every item returned by the wiki, rather than filtering out combat equipment.
TYPE_RULES = [
    ("weapons", ("melee weapon", "ranged weapon", "magic weapon", "summon weapon", "whip", "weapon")),
    ("seeds", ("seed", "seeds")),
    ("ammunition", ("ammunition", "ammo")),
    ("armor", ("armor", "armour", "helmet", "breastplate", "greaves")),
    ("accessories", ("accessory", "accessories")),
    ("tools", ("tool", "pickaxe", "axe", "hammer", "fishing pole", "paintbrush", "hamaxe")),
    ("mounts", ("mount",)),
    ("pets", ("pet", "light pet")),
    ("fishing", ("bait", "fishing", "quest fish")),
    ("vanity", ("vanity", "dye", "paint")),
    ("consumables", ("potion", "food", "drink", "consumable")),
    ("currency", ("coin", "currency")),
    ("materials", ("crafting material", "material", "ore", "bar", "gem", "wood")),
    ("furniture", ("furniture", "crafting station")),
    ("tiles", ("block", "wall", "tile", "placeable")),
]

BOSS_SUMMONS = {
    "King Slime": "Use a Slime Crown, or encounter it during a qualifying Slime Rain.",
    "Eye of Cthulhu": "Use a Suspicious Looking Eye at night. It can also spawn naturally when world conditions are met.",
    "Eater of Worlds": "Break three Shadow Orbs, or use Worm Food in the Corruption.",
    "Brain of Cthulhu": "Break three Crimson Hearts, or use a Bloody Spine in the Crimson.",
    "Queen Bee": "Destroy a Larva inside a Bee Hive, or use Abeemination in the Jungle.",
    "Skeletron": "Speak to the Old Man at the Dungeon entrance at night and choose the curse option.",
    "Deerclops": "Use a Deer Thing in the Snow biome, or meet its natural blizzard spawn conditions.",
    "Wall of Flesh": "Drop a Guide Voodoo Doll into lava in the Underworld while the Guide is alive.",
    "Queen Slime": "Use a Gelatin Crystal in the Underground Hallow.",
    "The Twins": "Use a Mechanical Eye at night, or meet its natural spawn conditions.",
    "The Destroyer": "Use a Mechanical Worm at night, or meet its natural spawn conditions.",
    "Skeletron Prime": "Use a Mechanical Skull at night, or meet its natural spawn conditions.",
    "Plantera": "Break a Plantera's Bulb in the Underground Jungle after the mechanical bosses are defeated.",
    "Golem": "Use a Lihzahrd Power Cell at the Lihzahrd Altar in the Jungle Temple.",
    "Duke Fishron": "Fish in the Ocean using a Truffle Worm as bait.",
    "Empress of Light": "Defeat a Prismatic Lacewing in the Hallow at night.",
    "Lunatic Cultist": "Defeat the four Cultists at the Dungeon entrance after Golem has been defeated.",
    "Moon Lord": "Use a Celestial Sigil, or defeat the four Celestial Pillars.",
}

BIOMES = [
    ("Forest", "A common surface biome with trees, grass and early-game wildlife."),
    ("Desert", "A sandy biome with surface and underground variants."),
    ("Ocean", "The large body of water at either edge of the world."),
    ("Snow biome", "A cold biome with snow, ice and unique underground areas."),
    ("Jungle", "A dense, hazardous biome with surface and underground regions."),
    ("Underground Jungle", "The cavernous Jungle region containing unique plants and structures."),
    ("Glowing Mushroom biome", "A biome characterized by glowing mushroom grass and vegetation."),
    ("The Corruption", "An evil biome with purple terrain and unique world-generation features."),
    ("The Crimson", "An evil biome with red terrain and unique world-generation features."),
    ("The Hallow", "A bright biome that appears after Hardmode begins."),
    ("The Underworld", "The deepest layer of the world, beneath the Caverns."),
    ("Space", "The uppermost layer of the world."),
    ("Dungeon", "A large underground structure guarded at its entrance."),
    ("Underground Desert", "The underground region beneath a surface Desert."),
    ("Granite Cave", "An underground mini-biome made of granite."),
    ("Marble Cave", "An underground mini-biome made of marble."),
    ("Aether", "A rare underground mini-biome containing Shimmer."),
]
EVENTS = [
    ("Blood Moon", "A nighttime event that changes enemy spawns and several world interactions."),
    ("Slime Rain", "An event in which slimes fall from the sky."),
    ("Goblin Army", "An invasion event that approaches the world spawn area."),
    ("Pirate Invasion", "An invasion event involving pirates."),
    ("Frost Legion", "A seasonal invasion event."),
    ("Martian Madness", "A late-game invasion event triggered by Martian probes."),
    ("Solar Eclipse", "A daytime event with unusual enemy spawns."),
    ("Pumpkin Moon", "A nighttime wave event that begins with a Pumpkin Moon Medallion."),
    ("Frost Moon", "A nighttime wave event that begins with a Naughty Present."),
    ("Old One's Army", "A tower-defense style event started at an Eternia Crystal Stand."),
    ("Sandstorm", "A weather event that can occur in the Desert."),
    ("Party", "A town event with decorations and special NPC behavior."),
    ("Lantern Night", "A peaceful town event that follows certain milestones."),
]

def log(message: str) -> None:
    print(message, flush=True)

class Wiki:
    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": UA})

    def get(self, **params):
        params.update({"format": "json", "formatversion": "2", "maxlag": "5"})
        last_error = None
        for attempt in range(7):
            try:
                response = self.session.get(API, params=params, timeout=90)
                if response.status_code == 429:
                    retry_after = response.headers.get("Retry-After")
                    wait = min(float(retry_after), 300) if retry_after and retry_after.isdigit() else min(30 * (attempt + 1), 180)
                    last_error = requests.HTTPError("HTTP 429")
                    log(f"  Wiki rate limit reached; waiting {int(wait)}s before retry {attempt + 1}/7.")
                    time.sleep(wait)
                    continue
                if response.status_code in (500, 502, 503, 504):
                    raise requests.HTTPError(f"HTTP {response.status_code}")
                response.raise_for_status()
                data = response.json()
                if "error" in data:
                    raise RuntimeError(str(data["error"]))
                time.sleep(DELAY)
                return data
            except (requests.RequestException, ValueError, RuntimeError) as exc:
                last_error = exc
                time.sleep(min(5 * (attempt + 1), 30))
        raise RuntimeError(f"Wiki API request failed: {last_error}")

    def schema(self, table: str) -> list[str]:
        data = self.get(action="cargofields", table=table)
        fields = list(data.get("cargofields", {}).keys())
        if not fields:
            raise RuntimeError(f"No Cargo schema returned for {table}")
        return fields

    def query(self, table: str, fields: list[str], where: str | None = None) -> list[dict]:
        aliases = {field: "f_" + re.sub(r"\W", "_", field).strip("_") for field in fields}
        rows, offset = [], 0
        while True:
            params = {
                "action": "cargoquery",
                "tables": table,
                "fields": ",".join(f"{table}.{field}={alias}" for field, alias in aliases.items()),
                "limit": PAGE_SIZE,
                "offset": offset,
                "order_by": f"{table}._ID",
            }
            if where:
                params["where"] = where
            data = self.get(**params)
            page = []
            for result in data.get("cargoquery", []):
                record = result.get("title", result)
                page.append({field: record.get(alias) for field, alias in aliases.items()})
            rows.extend(page)
            if len(page) < PAGE_SIZE:
                break
            offset += PAGE_SIZE
        return rows

def wiki_url(page: str) -> str:
    from urllib.parse import quote
    return "https://terraria.wiki.gg/wiki/" + quote(str(page).replace(" ", "_"), safe="()_,'")

def write_json(name: str, rows: list[dict]) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    path = DATA / f"{name}.json"
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    log(f"  wrote {path.relative_to(ROOT)}: {len(rows)} entries")

class _WikiTextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag.lower() in {"br", "li", "tr"}:
            self.parts.append(";")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"li", "tr"}:
            self.parts.append(";")

    def handle_data(self, data: str) -> None:
        if data and data.strip():
            self.parts.append(data.strip())

def strip_wiki_markup(value: str) -> str:
    """Remove wiki link syntax: drop File/Image embeds and keep the visible label of other links."""
    text = re.sub(r"\[\[(?:File|Image):[^\]]*\]\]", "", value)
    text = re.sub(r"\[\[([^\]|]+)\|([^\]]*)\]\]", lambda m: m.group(2).strip() or m.group(1).strip(), text)
    text = re.sub(r"\[\[([^\]]+)\]\]", lambda m: m.group(1).strip(), text)
    return text


PLATFORM_NOTE = re.compile(r"\s*\((?:Desktop|Console|Mobile|Old-gen|3DS|Switch|PlayStation|Xbox|PS4|PS5)[^)]*\)", re.I)


def creature_name(raw) -> str:
    """Creature name without platform notes such as '(Desktop, Console and Mobile versions)'."""
    return PLATFORM_NOTE.sub("", clean_wiki_value(raw)).strip()


def monster_stat(raw) -> str:
    """Turn a creature's per-difficulty wiki stat into 'Classic · Expert n · Master n'.

    Wiki values hold one span per mode (m-normal, m-expert, m-master, m-all) plus
    platform notes. Only the numbers are kept.
    """
    text = str(raw or "")
    if not text:
        return ""
    if re.search(r'class="m-all', text):
        match = re.search(r'class="m-all[^"]*"[^>]*>\s*(\d[\d,]*)', text)
        return match.group(1).replace(",", "") if match else clean_wiki_value(text)
    normal = re.search(r'class="m-normal[^"]*"[^>]*>\s*(\d[\d,]*)', text)
    expert = re.search(r'class="m-expert[^"]*"[^>]*>.*?>\s*(\d[\d,]*)', text, flags=re.S)
    master = re.search(r'class="m-master[^"]*"[^>]*>.*?>\s*(\d[\d,]*)', text, flags=re.S)
    if not normal:
        return clean_wiki_value(text)
    parts = [normal.group(1).replace(",", "")]
    if expert:
        parts.append("Expert " + expert.group(1).replace(",", ""))
    if master:
        parts.append("Master " + master.group(1).replace(",", ""))
    return " · ".join(parts)


def mode_text(raw) -> str:
    """Drop-chance or quantity text with per-mode values, e.g. '6.67% · Expert 10% · Master 25%'."""
    text = str(raw or "")
    if "[[Expert Mode|" not in text and "[[Master Mode|" not in text and "m-normal" not in text:
        return clean_wiki_value(text)
    chunks = re.split(r"\[\[(Expert Mode|Master Mode)\|([^\]]*)\]\]", text)

    def first_value(fragment: str) -> str:
        found = re.search(r"\d[\d.,\u2013\-]*%?", clean_wiki_value(fragment))
        return found.group(0) if found else ""

    parts = []
    normal = first_value(chunks[0])
    if normal:
        parts.append(normal)
    for index in range(1, len(chunks) - 1, 3):
        label = "Expert" if chunks[index].startswith("Expert") else "Master"
        value = first_value(chunks[index + 1])
        if value:
            parts.append(f"{label} {value}")
    if not parts:
        return clean_wiki_value(text)
    return " · ".join(parts)


def clean_wiki_value(value, *, type_value: bool = False) -> str:
    """Convert Cargo's HTML-formatted values into readable plain text."""
    if value is None:
        return ""
    value = strip_wiki_markup(str(value))
    parser = _WikiTextParser()
    try:
        parser.feed(str(value))
        parser.close()
        text = " ".join(parser.parts)
    except Exception:
        text = re.sub(r"<[^>]*>", " ", str(value))
    text = text.replace("\xa0", " ").replace("\u00a0", " ")
    text = re.sub(r"\s*;\s*", "; ", text)
    text = re.sub(r"\s+", " ", text).strip(" ;")
    if type_value:
        text = re.sub(r"\s*\^\s*", " · ", text)
        text = re.sub(r"\s+", " ", text).strip(" ·")
    return text

def is_generic_description(value) -> bool:
    """Reject Cargo type labels that are not actual item descriptions."""
    normalized = clean_wiki_value(value).casefold().strip(" .:;")
    return normalized in {
        "wall", "block", "tile", "furniture", "placeable",
        "material", "materials", "tool", "tools", "seed", "seeds", "potion", "vanity",
        "armor", "armour", "accessory", "accessories", "item", "items",
        "weapon", "weapons", "ammunition", "ammo", "consumable", "consumables",
        "pet", "pets", "mount", "mounts", "bait", "dye", "dyes", "coin", "coins",
        "currency", "fishing", "fishing item", "crafting material", "crafting station",
    }


def rarity_level(value) -> str | None:
    """Turn Cargo rarity markup into a plain level, e.g. '[[File:Rarity color 1.png|…' -> '1'."""
    text = str(value or "")
    match = re.search(r"Rarity color\s*(-?\d+)", text, flags=re.I) or re.search(r"Rarity level:\s*(-?\d+)", text, flags=re.I)
    if match:
        return str(int(match.group(1)))
    plain_match = re.match(r"\s*(-?\d+)\b", clean_wiki_value(text))
    if plain_match:
        return str(int(plain_match.group(1)))
    return None


def truthy(value) -> bool:
    return str(value or "").strip().lower() in {"1", "yes", "true", "y"}

def type_category(item_type: str) -> str | None:
    value = (item_type or "").lower()
    tokens = {part.strip() for part in value.replace("^", "·").split("·")}
    # Several wiki types carry "weapon" alongside another role. The other role wins:
    # rockets and cannons are placed mechanisms, ammunition is ammunition, and shields
    # are accessories. Only true weapons stay in Weapons.
    if "weapon" in tokens:
        if "mechanism" in tokens or "furniture" in tokens:
            return "items"
        if "ammunition" in tokens:
            return "ammunition"
        if "shield" in tokens:
            return "accessories"
        if "consumable" in tokens or "potion" in tokens:
            return "consumables"
        return "weapons"
    for category, rule_tokens in TYPE_RULES:
        if any(token in value for token in rule_tokens):
            return category
    return "items"


# Tools that also work as melee weapons. They are moved into Weapons; other tools stay in Tools.
MELEE_TOOL_NAME = re.compile(r"\b(?:Chainsaw|Waraxe|Greataxe|Jackhammer)\b")
# Names the wiki types ambiguously, decided by name.
NAME_CATEGORY_OVERRIDES = {
    "Snowball": "ammunition",
    "Firecracker (mobile)": "consumables",
    "Sergeant United Shield": "accessories",
    "Red Rocket": "items", "Green Rocket": "items", "Blue Rocket": "items", "Yellow Rocket": "items",
    "Land Mine": "items", "Cannon": "items", "Bunny Cannon": "items", "Snowball Launcher": "items",
}


def reclassify_item(item: dict) -> None:
    """Put an item in the category a player expects. Works on the record in place."""
    name = clean_wiki_value(item.get("name"))
    stats = item.setdefault("stats", {})
    category = NAME_CATEGORY_OVERRIDES.get(name)
    if category is None and MELEE_TOOL_NAME.search(name) and str(item.get("category")) == "tools":
        category = "weapons"
    if category is None:
        return
    item["category"] = category
    # Mechanisms and placed items show a Damage of -1 or nothing, which is not a weapon stat.
    damage = str(stats.get("Damage") or "").strip()
    if category != "weapons" and damage and not re.fullmatch(r"\d+(?:\.\d+)?", damage):
        stats.pop("Damage", None)

def sql_values(values: list[str]) -> str:
    return ",".join("'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'" for value in values)

def rust_table(path: str) -> str:
    """Fetch a pinned, public terrustia-proto source table."""
    response = requests.get(f"{TERRUSTIA_RAW}/{path}", headers={"User-Agent": UA}, timeout=90)
    response.raise_for_status()
    return response.text


def normalized_name(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", clean_wiki_value(value).lower())


def parse_cargo_recipe_ingredients(row: dict, by_name: dict[str, dict]) -> list[dict]:
    """Parse the Recipes Cargo table's canonical args field.

    Cargo stores args as item-name¦amount pairs separated by ^. Ingredient
    names may include #i: and #n: display metadata, which is not part of the
    actual item name. Keep unmatched source names rather than silently
    dropping them from the reference database.
    """
    normalized_items = {normalized_name(name): name for name in by_name}
    ingredients = []

    def add(raw_name: str, raw_amount: str = "1") -> None:
        name = clean_wiki_value(raw_name)
        name = re.sub(r"#(?:i|n):[^#]*", "", name).strip(" ¦;")
        if not name:
            return
        canonical = normalized_items.get(normalized_name(name), name)
        amount = clean_wiki_value(raw_amount).strip() or "1"
        key = (canonical.casefold(), amount)
        if not any((item["name"].casefold(), item["amount"]) == key for item in ingredients):
            ingredients.append({"name": canonical, "amount": amount})

    # args is the canonical display field. ings is the normalized legacy
    # field and preserves quantities, so try it before the names-only field.
    for field in ("args", "ings"):
        raw_value = row.get(field)
        if not raw_value:
            continue
        for part in str(raw_value).split("^"):
            if "¦" not in part:
                continue
            raw_name, raw_amount = part.rsplit("¦", 1)
            add(raw_name, raw_amount)
    if ingredients:
        return ingredients

    # Last-resort compatibility for older rows that only contain ingredients.
    raw_ingredients = row.get("ingredients")
    if raw_ingredients:
        for part in str(raw_ingredients).split("^"):
            names = [name.strip() for name in part.strip(" ¦").split("¦") if name.strip()]
            if names:
                add(" / ".join(names), "1")
    return ingredients


def import_terrustia_npc_data(items: list[dict], records: list[dict]) -> int:
    """Merge protocol-crate NPC stats and unconditional NPC drop metadata."""
    npc_source = rust_table("npc_data.rs")
    npc_stats = {}
    pattern = re.compile(r'(?m)^\s*(\d+)\s*=>\s*NpcStats\s*\{(.*?)^\s*\},', re.S)
    for match in pattern.finditer(npc_source):
        npc_id = int(match.group(1))
        body = match.group(2)
        def field(name: str, default=None):
            found = re.search(rf'\b{name}:\s*([^,\n]+)', body)
            return found.group(1).strip() if found else default
        name_match = re.search(r'\bname:\s*"([^"]+)"', body)
        if not name_match:
            continue
        npc_stats[npc_id] = {
            "name": name_match.group(1),
            "width": field("width"),
            "height": field("height"),
            "ai_style": field("ai_style"),
            "damage": field("damage"),
            "defense": field("defense"),
            "life_max": field("life_max"),
            "knockback_resist": field("knockback_resist"),
            "value": field("value"),
            "npc_slots": field("npc_slots"),
            "friendly": field("friendly", "false") == "true",
            "town_npc": field("town_npc", "false") == "true",
            "boss": field("boss", "false") == "true",
            "lava_immune": field("lava_immune", "false") == "true",
            "dont_take_damage": field("dont_take_damage", "false") == "true",
        }

    if not npc_stats:
        raise RuntimeError("Could not parse terrustia-proto NPC stats")

    by_npc_id = {}
    by_name = {normalized_name(r.get("name", "")): r for r in records if r.get("name")}
    boss_ids = {
        "king slime": 50, "eye of cthulhu": 4, "eater of worlds": 13,
        "brain of cthulhu": 266, "queen bee": 222, "skeletron": 35,
        "wall of flesh": 113, "queen slime": 657, "the twins": 125,
        "retinazer": 125, "spazmatism": 126, "the destroyer": 134,
        "skeletron prime": 127, "plantera": 262, "golem": 245,
        "duke fishron": 370, "empress of light": 636,
        "lunatic cultist": 439, "moon lord": 398, "betsy": 551,
    }
    matched = 0
    for record in records:
        stats = record.setdefault("stats", {})
        raw_id = stats.get("NPC ID") or stats.get("id")
        npc_id = None
        if raw_id is not None:
            id_match = re.search(r"\d+", str(raw_id))
            if id_match:
                npc_id = int(id_match.group(0))
        if npc_id is None:
            npc_id = boss_ids.get(record.get("name", "").lower())
        if npc_id is None:
            npc_id = next((key for key, value in npc_stats.items()
                           if normalized_name(value["name"]) == normalized_name(record.get("name", ""))), None)
        source = npc_stats.get(npc_id)
        if not source:
            continue
        by_npc_id[npc_id] = record
        stats.update({
            "NPC ID": str(npc_id),
            "Contact damage": source["damage"],
            "Defense": source["defense"],
            "Life": source["life_max"],
            "AI style": source["ai_style"],
            "Size": f'{source["width"]} × {source["height"]} px',
            "Knockback resistance": source["knockback_resist"],
            "Coin value (copper)": source["value"],
            "NPC slots": source["npc_slots"],
            "Boss": "Yes" if source["boss"] else "No",
            "Town NPC": "Yes" if source["town_npc"] else "No",
            "Friendly": "Yes" if source["friendly"] else "No",
        })
        record["statsSource"] = "terrustia-proto NPC.SetDefaults table"
        matched += 1

    return matched




def deduplicate_item_ids(items: list[dict]) -> list[dict]:
    """Ensure stable unique IDs while merging duplicate rows for the same item."""
    by_id = {}
    result = []
    for item in items:
        base_id = str(item.get("id") or "").strip()
        if not base_id:
            base_id = "item-" + re.sub(r"[^a-z0-9]+", "-", str(item.get("name") or "unknown").lower()).strip("-")
        existing = by_id.get(base_id)
        if existing is None:
            item["id"] = base_id
            by_id[base_id] = item
            result.append(item)
            continue

        if normalized_name(existing.get("name", "")) == normalized_name(item.get("name", "")):
            # Repeated Cargo rows for the same item should enrich, not duplicate, it.
            merged_stats = dict(item.get("stats") or {})
            merged_stats.update(existing.get("stats") or {})
            existing["stats"] = merged_stats
            if not existing.get("description") and item.get("description"):
                existing["description"] = item["description"]
            for key, value in item.items():
                if key in {"id", "name", "stats", "description"}:
                    continue
                if not existing.get(key) and value:
                    existing[key] = value
                elif isinstance(existing.get(key), list) and isinstance(value, list):
                    existing[key] = list(dict.fromkeys(existing[key] + value))
            continue

        # Distinct names can occasionally share a source ID. Keep both records
        # and make the index key deterministic without changing the source stat.
        slug = re.sub(r"[^a-z0-9]+", "-", str(item.get("name") or "duplicate").lower()).strip("-")
        candidate = f"{base_id}-{slug or 'duplicate'}"
        suffix = 2
        while candidate in by_id:
            candidate = f"{base_id}-{slug or 'duplicate'}-{suffix}"
            suffix += 1
        item["id"] = candidate
        by_id[candidate] = item
        result.append(item)
    return result



ACCESSORY_MODIFIER = re.compile(
    r"^(?P<base>.+?)\s*(?:\((?P<parenthetical>[^)]*(?:defen[cs]e|modifier|warding|menacing|guarding)[^)]*)\)|"
    r"(?P<suffix>warding|menacing|guarding|armored|hard|jagged|spiked|violent|quick|arcane|lucky|celestial|healing|hasty|intrepid|precise|reckless|savage|shielding|sighted|sluggish|small|sturdy|unhappy|wild|zombie))$",
    flags=re.I,
)


def collapse_accessory_modifiers(items: list[dict]) -> list[dict]:
    """Collapse accessory modifier variants while preserving merged source data."""
    result = []
    base_by_name = {}
    variants_by_name = {}

    for item in items:
        if str(item.get("category", "")).lower() != "accessories":
            result.append(item)
            continue
        name = clean_wiki_value(item.get("name", ""))
        match = ACCESSORY_MODIFIER.match(name)
        if not match:
            result.append(item)
            base_by_name[normalized_name(name)] = item
            continue
        base = match.group("base").strip()
        variants_by_name.setdefault(normalized_name(base), []).append((item, base))

    for key, variants in variants_by_name.items():
        target = base_by_name.get(key)
        if target is None:
            target = dict(variants[0][0])
            target["name"] = variants[0][1]
            target["stats"] = dict(target.get("stats") or {})
            result.append(target)
            base_by_name[key] = target

        for variant, _base in variants:
            target_stats = target.setdefault("stats", {})
            for stat_name, value in (variant.get("stats") or {}).items():
                if value not in (None, ""):
                    target_stats.setdefault(stat_name, value)
            for field, value in variant.items():
                if field in {"id", "name", "category", "stats", "description"}:
                    continue
                if not target.get(field) and value:
                    target[field] = value
                elif isinstance(target.get(field), list) and isinstance(value, list):
                    seen = {json.dumps(entry, sort_keys=True, ensure_ascii=False) for entry in target[field]}
                    for entry in value:
                        marker = json.dumps(entry, sort_keys=True, ensure_ascii=False)
                        if marker not in seen:
                            target[field].append(entry)
                            seen.add(marker)

    return result

def merge_accessory_modifier_duplicates(items: list[dict]) -> list[dict]:
    """Fold explicitly named modifier variants into an existing base accessory."""
    modifiers = (
        "arcane", "armored", "brisk", "demonic", "fleeting", "guarding",
        "hasty", "intrepid", "keen", "lucky", "menacing", "quick",
        "rash", "violent", "warding", "wild",
    )

    def base_name(name: str) -> str:
        value = re.sub(r"\s+", " ", str(name or "")).strip()
        choices = "|".join(modifiers)
        patterns = (
            (r"^(.*?)\s+\((" + choices + r")\)$", 1),
            (r"^(.*?)\s+(" + choices + r")$", 1),
            (r"^(" + choices + r")\s+(.+)$", 2),
        )
        for pattern, group in patterns:
            match = re.match(pattern, value, re.I)
            if match:
                return match.group(group).strip()
        return ""

    base_by_name = {
        normalized_name(item.get("name", "")): item
        for item in items
        if str(item.get("category") or "").casefold() == "accessories"
    }
    removed = set()
    for item in items:
        if str(item.get("category") or "").casefold() != "accessories":
            continue
        base = base_name(str(item.get("name") or ""))
        canonical = base_by_name.get(normalized_name(base)) if base else None
        if canonical is None or canonical is item:
            continue
        canonical_stats = canonical.setdefault("stats", {})
        for key, value in (item.get("stats") or {}).items():
            if key not in canonical_stats and value not in (None, ""):
                canonical_stats[key] = value
        if not canonical.get("description") and item.get("description"):
            canonical["description"] = item["description"]
        for key, value in item.items():
            if key in {"id", "name", "category", "stats", "description"}:
                continue
            if not canonical.get(key) and value:
                canonical[key] = value
            elif isinstance(canonical.get(key), list) and isinstance(value, list):
                canonical[key] = list(dict.fromkeys(canonical[key] + value))
        removed.add(str(item.get("id") or ""))
    if removed:
        log(f"  merged {len(removed)} accessory modifier variants into their base entries")
    return [item for item in items if str(item.get("id") or "") not in removed]



SET_BONUS_LISTING = re.compile(r"\b(?:armor\s+)?set\s+bonus(?:es)?\b", re.I)
WALL_VARIANT = re.compile(r"^(?P<base>.+?)(?:\s+on\s+(?:the\s+)?walls?|\s+\(on\s+(?:the\s+)?walls?\))$", re.I)
PARTS_VARIANT = re.compile(r"^(?P<base>.+?)\s+parts?$", re.I)


def drop_set_bonus_listings(items: list[dict]) -> list[dict]:
    """Remove bonus-only pseudo-entries; the bonus belongs with the armor set."""
    kept = [
        item for item in items
        if not SET_BONUS_LISTING.search(clean_wiki_value(item.get("name", "")))
    ]
    removed = len(items) - len(kept)
    if removed:
        log(f"  removed {removed} armor set bonus-only listings")
    return kept


def _merge_variant_into(base: dict, variant: dict) -> None:
    """Fold useful entity data into its canonical base listing without overwriting it."""
    for key, value in (variant.get("stats") or {}).items():
        if value not in (None, ""):
            base.setdefault("stats", {}).setdefault(key, value)
    if not base.get("description") and variant.get("description"):
        base["description"] = variant["description"]

    for field in ("drops", "obtaining"):
        values = variant.get(field)
        if not isinstance(values, list) or not values:
            continue
        target = base.setdefault(field, [])
        seen = {json.dumps(row, sort_keys=True, ensure_ascii=False) for row in target}
        for row in values:
            marker = json.dumps(row, sort_keys=True, ensure_ascii=False)
            if marker not in seen:
                target.append(row)
                seen.add(marker)


def merge_entity_variants(items: list[dict]) -> list[dict]:
    """Merge 'X on Walls' and 'X Parts' records into their base entity."""
    by_name = {}
    for item in items:
        category = str(item.get("category") or "").casefold()
        name = clean_wiki_value(item.get("name", ""))
        if name:
            by_name[(category, normalized_name(name))] = item

    def find_base(category: str, name: str):
        candidates = [name]
        if name.casefold().endswith("s"):
            candidates.append(name[:-1])
        else:
            candidates.append(name + "s")
        for candidate in candidates:
            match = by_name.get((category, normalized_name(candidate)))
            if match is not None:
                return match
        return None

    result = []
    removed = 0
    for item in items:
        name = clean_wiki_value(item.get("name", ""))
        category = str(item.get("category") or "").casefold()
        match = WALL_VARIANT.match(name) or PARTS_VARIANT.match(name)
        if match:
            base = find_base(category, match.group("base").strip())
            if base is not None and base is not item:
                if WALL_VARIANT.match(name):
                    # Keep form-specific stats visible instead of silently flattening
                    # different wall-form values into the canonical enemy.
                    variant_name = "On Wall"
                    variants = base.setdefault("variants", [])
                    if not any(str(v.get("name", "")).casefold() == variant_name.casefold() for v in variants):
                        variants.append({
                            "id": item.get("id"),
                            "name": variant_name,
                            "stats": dict(item.get("stats") or {}),
                            **({"description": item["description"]} if item.get("description") else {}),
                        })
                _merge_variant_into(base, item)
                removed += 1
                continue
        result.append(item)

    if removed:
        log(f"  merged {removed} wall/parts entity variants into their base listings")
    return drop_set_bonus_listings(result)



COMPONENT_VARIANT_SUFFIX = re.compile(
    r"^(?P<base>.+?)\s+\((?P<part>.+)\)$",
    re.I,
)
COMPONENT_PART = re.compile(
    r"^(?:(?:.+?)\s+)?(?:head|body(?:\s+\d+)?|tail|legs?|hand|eye|mouth|core)$",
    re.I,
)


def merge_entity_components(items: list[dict]) -> list[dict]:
    """Collapse segmented enemy hitboxes into one enemy entry, retaining part data."""
    by_name = {
        normalized_name(clean_wiki_value(row.get("name", ""))): row
        for row in items
        if str(row.get("category") or "").casefold() in {"enemies", "bosses"}
        and clean_wiki_value(row.get("name", ""))
    }
    groups: dict[str, list[tuple[dict, str]]] = {}
    for row in items:
        if str(row.get("category") or "").casefold() != "enemies":
            continue
        name = clean_wiki_value(row.get("name", ""))
        match = COMPONENT_VARIANT_SUFFIX.match(name)
        if not match:
            continue
        base_name, part_name = match.group("base").strip(), match.group("part").strip()
        # Only merge actual segmented body parts, not ordinary named enemy variants.
        base_key = normalized_name(base_name)
        part_key = normalized_name(part_name)
        base_words = base_key.split()
        if not COMPONENT_PART.fullmatch(part_name):
            continue
        # Component label must contain the base creature name (e.g. Solar Crawltipede Head).
        if base_key not in part_key and not part_key.startswith(base_key + " "):
            continue
        groups.setdefault(base_key, []).append((row, part_name))

    removed_ids = set()
    added_bases = []
    for base_key, parts in groups.items():
        base = by_name.get(base_key)
        if base is None:
            # Terraria's segmented enemies often have no separate root record.
            head = next((row for row, label in parts if label.casefold().endswith(" head")), parts[0][0])
            base_name = clean_wiki_value(parts[0][0].get("name", "")).split(" (", 1)[0]
            base = {
                "id": "npc-" + re.sub(r"[^a-z0-9]+", "-", base_name.casefold()).strip("-"),
                "name": base_name,
                "category": "enemies",
                "description": head.get("description") or f"{base_name}, a segmented enemy with multiple body parts.",
                "stats": dict(head.get("stats") or {}),
                "sourceUrl": head.get("sourceUrl") or wiki_url(base_name),
                "source": head.get("source", "Official Terraria Wiki"),
            }
            added_bases.append(base)
            by_name[base_key] = base
        variants = base.setdefault("variants", [])
        existing_ids = {str(v.get("id")) for v in variants}
        for row, part_name in parts:
            row_id = str(row.get("id") or "")
            if row_id in existing_ids:
                continue
            variant = {
                "id": row.get("id"),
                "name": part_name,
                "stats": dict(row.get("stats") or {}),
            }
            for field in ("description", "drops", "obtaining", "sourceUrl"):
                if row.get(field):
                    variant[field] = row[field]
            variants.append(variant)
            existing_ids.add(row_id)
            removed_ids.add(row_id)
        variants.sort(key=lambda v: str(v.get("name", "")).casefold())

    result = [row for row in items if str(row.get("id") or "") not in removed_ids]
    result.extend(added_bases)
    if removed_ids:
        log(f"  consolidated {len(removed_ids)} segmented enemy parts into {len(groups)} creature entries")
    return result

BONE_VARIANT = re.compile(
    r"^(?P<family>Angry Bones|Armored Skeleton|Blue Armored Bones|Rusty Armored Bones|Hell Armored Bones)\s+\((?P<variant>.+)\)$",
    re.I,
)


def merge_bone_family_variants(items: list[dict]) -> list[dict]:
    """Keep bone enemy families as one entry while preserving each form's stats."""
    families = {
        "angry bones": ("Angry Bones", "npc-angry-bones"),
        "armored skeleton": ("Armored Skeleton", "npc-armored-skeleton"),
        "blue armored bones": ("Blue Armored Bones", "npc-blue-armored-bones"),
        "rusty armored bones": ("Rusty Armored Bones", "npc-rusty-armored-bones"),
        "hell armored bones": ("Hell Armored Bones", "npc-hell-armored-bones"),
    }
    by_family = {}
    for item in items:
        if str(item.get("category") or "").casefold() != "enemies":
            continue
        name = clean_wiki_value(item.get("name", ""))
        family_match = BONE_VARIANT.match(name)
        family_key = (family_match.group("family") if family_match else name).casefold()
        if family_key in families and not family_match:
            by_family[family_key] = item

    for key, (family_name, family_id) in families.items():
        if key not in by_family:
            source = next((item for item in items
                if BONE_VARIANT.match(clean_wiki_value(item.get("name", "")))
                and BONE_VARIANT.match(clean_wiki_value(item.get("name", ""))).group("family").casefold() == key), None)
            if source is None:
                continue
            base = {
                "id": family_id,
                "name": family_name,
                "category": "enemies",
                "description": f"{family_name} variants found in the Dungeon.",
                "stats": {},
                "sourceUrl": "https://terraria.wiki.gg/wiki/" + family_name.replace(" ", "_"),
            }
            items.append(base)
            by_family[key] = base

    result = []
    merged = 0
    for item in items:
        name = clean_wiki_value(item.get("name", ""))
        match = BONE_VARIANT.match(name)
        if not match or str(item.get("category") or "").casefold() != "enemies":
            result.append(item)
            continue
        key = match.group("family").casefold()
        base = by_family.get(key)
        if base is None or base is item:
            result.append(item)
            continue
        variant = {
            "id": item.get("id"),
            "name": match.group("variant").strip(),
            "stats": item.get("stats") or {},
        }
        for field in ("description", "drops", "obtaining", "sourceUrl"):
            if item.get(field):
                variant[field] = item[field]
        variants = base.setdefault("variants", [])
        if not any(str(existing.get("id")) == str(variant.get("id")) for existing in variants):
            variants.append(variant)
        merged += 1

    for base in by_family.values():
        variants = base.get("variants")
        if isinstance(variants, list):
            variants.sort(key=lambda row: str(row.get("name", "")).casefold())
            # Family pages such as Rusty Armored Bones have no separate root
            # creature row. Preserve only facts shared by every form instead
            # of leaving the family entry completely blank or copying one
            # variant's different combat values onto the whole family.
            variant_stats = [
                row.get("stats") for row in variants
                if isinstance(row.get("stats"), dict) and row.get("stats")
            ]
            if variant_stats:
                common = dict(variant_stats[0])
                for stats in variant_stats[1:]:
                    common = {
                        key: value for key, value in common.items()
                        if stats.get(key) == value
                    }
                target_stats = base.setdefault("stats", {})
                for key, value in common.items():
                    target_stats.setdefault(key, value)
    if merged:
        log(f"  consolidated {merged} Angry/Armored Bones/Skeleton variants into family entries")
    return result

def merge_enemy_family_variants(items: list[dict]) -> list[dict]:
    """Fold named forms that share a canonical Wiki page into one family entry."""
    groups: dict[str, list[tuple[dict, str]]] = {}
    bases: dict[str, dict] = {}
    for row in items:
        if str(row.get("category") or "").casefold() != "enemies":
            continue
        name = clean_wiki_value(row.get("name", ""))
        match = COMPONENT_VARIANT_SUFFIX.match(name)
        if not match:
            bases[normalized_name(name)] = row
            continue
        family = match.group("base").strip()
        # Cargo exposes The Torch God as a single entity named
        # "The Torch God (dummy)". The suffix is an internal NPC label,
        # not a real enemy variant or family member.
        if match.group("part").strip().casefold() == "dummy":
            row["name"] = family
            row["id"] = "npc-" + re.sub(r"[^a-z0-9]+", "-", family.casefold()).strip("-")
            bases[normalized_name(family)] = row
            continue
        source = str(row.get("sourceUrl") or "")
        source_match = re.search(r"/wiki/([^?#]+)", source, flags=re.I)
        source_title = source_match.group(1).replace("_", " ") if source_match else ""
        family_key = normalized_name(family)
        source_key = normalized_name(source_title)
        # Only fold forms when their source explicitly points to the same
        # family page (including plural page titles such as Ducks or Slimes).
        if not source_key or source_key not in {family_key, family_key + "s", family_key.removesuffix("s")}:
            continue
        groups.setdefault(family_key, []).append((row, match.group("part").strip()))

    removed_ids: set[str] = set()
    added: list[dict] = []
    for family_key, forms in groups.items():
        family_name = forms[0][0].get("name", "").split(" (", 1)[0].strip()
        base = bases.get(family_key)
        if base is None:
            source_row = forms[0][0]
            base = {
                "id": "npc-" + re.sub(r"[^a-z0-9]+", "-", family_name.casefold()).strip("-"),
                "name": family_name,
                "category": "enemies",
                "description": f"{family_name} enemy family.",
                "stats": {},
                "sourceUrl": source_row.get("sourceUrl") or wiki_url(family_name),
                "source": source_row.get("source", "Official Terraria Wiki"),
            }
            added.append(base)
            bases[family_key] = base

        variants = base.setdefault("variants", [])
        existing_ids = {str(v.get("id")) for v in variants}
        for row, label in forms:
            row_id = str(row.get("id") or "")
            if row_id in existing_ids:
                removed_ids.add(row_id)
                continue
            variant = {
                "id": row.get("id"),
                "name": label,
                "stats": dict(row.get("stats") or {}),
            }
            for field in ("description", "drops", "obtaining", "sourceUrl"):
                if row.get(field):
                    variant[field] = row[field]
            variants.append(variant)
            existing_ids.add(row_id)
            removed_ids.add(row_id)

        # If this family needed a synthetic base, only expose stats shared by
        # every form. Tier-specific life, damage, and defense stay on variants.
        if base in added:
            stat_sets = [row.get("stats") or {} for row, _ in forms]
            common = dict(stat_sets[0]) if stat_sets else {}
            for stats in stat_sets[1:]:
                common = {key: value for key, value in common.items() if stats.get(key) == value}
            base["stats"].update(common)
        variants.sort(key=lambda variant: str(variant.get("name", "")).casefold())

    result = [row for row in items if str(row.get("id") or "") not in removed_ids]
    result.extend(added)
    if removed_ids:
        log(f"  consolidated {len(removed_ids)} canonical-page enemy forms into {len(groups)} family entries")
    return result


def apply_item_data_corrections(items: list[dict]) -> list[dict]:
    """Normalize armor labels, merge accessory modifier duplicates, and apply corrections."""
    items = merge_accessory_modifier_duplicates(items)
    for item in items:
        reclassify_item(item)
        stats = item.get("stats")
        if isinstance(stats, dict) and "Rarity" in stats:
            level = rarity_level(stats.get("Rarity"))
            if level is not None:
                stats["Rarity"] = level
        if is_generic_description(item.get("description")):
            item["description"] = ""
        if str(item.get("category") or "").casefold() != "armor":
            continue
        name = str(item.get("name") or "").strip()
        if re.search(r"\s+armor$", name, flags=re.I):
            item["name"] = re.sub(r"\s+armor$", " Armor", name, flags=re.I)

        stats = item.setdefault("stats", {})
        raw_type = str(stats.get("Type") or "").strip()
        if re.fullmatch(r"armor(?:\s*(?:\^|·)\s*set)?", raw_type, flags=re.I):
            stats["Type"] = "Armor set" if re.search(r"set$", raw_type, flags=re.I) else "Armor"
        else:
            type_match = re.fullmatch(r"armor\s*(?:\^|·)\s*(.+)", raw_type, flags=re.I)
            if type_match:
                stats["Type"] = "Armor · " + type_match.group(1).strip().title()

        description = str(item.get("description") or "").strip()
        if re.fullmatch(r"armor\s*(?:\^|·)\s*set\.?", description, flags=re.I):
            item["description"] = "Armor set."
        elif re.fullmatch(r"armor\.?", description, flags=re.I):
            item["description"] = "Armor piece."
        else:
            description_match = re.fullmatch(r"armor\s*(?:\^|·)\s*(.+?)\.?", description, flags=re.I)
            if description_match:
                item["description"] = "Armor " + description_match.group(1).strip().rstrip(".") + "."

        defense = str(stats.get("Defense") or "")
        if "[[File:" in defense:
            pattern = re.compile(r"\[\[File:([^|\]]+)(?:\|[^\]]*)?\]\]\s*:\s*(\d+)")
            matches = pattern.findall(defense)
            if matches:
                labels = []
                for filename, value in matches:
                    label = re.sub(r"\.[^.]+$", "", filename).replace("_", " ")
                    labels.append(f"{label}: {value}")
                stats["Defense"] = " / ".join(labels) + " (set)"

    for item in items:
        if str(item.get("id")) != "item-27":
            continue
        item["category"] = "seeds"
        item.setdefault("stats", {})["Type"] = "seeds · crafting material"
        item["description"] = "A seed used to grow trees. Acorns can be obtained by shaking trees, chopping them down, or buying them from the Dryad."
        item["obtaining"] = [
            {"method": "Shaken from", "source": "Forest tree", "chance": "14.0206%", "quantity": "1–2"},
            {"method": "Shaken from", "source": "Ash tree", "chance": "14.1429%", "quantity": "1–2"},
            {"method": "Shaken from", "source": "Boreal tree", "chance": "14.1429%", "quantity": "1–2"},
            {"method": "Shaken from", "source": "Pearlwood tree", "chance": "14.1429%", "quantity": "1–2"},
            {"method": "Chopped from", "source": "Trees", "chance": "Chance per leaf patch"},
            {"method": "Sold by", "source": "Dryad", "chance": "10 Copper each"},
        ]
    return items

def fetch_page_extracts(wiki: Wiki, page_names: list[str]) -> dict[str, str]:
    """Fetch short plain-text introductions for pages missing Cargo descriptions."""
    extracts = {}
    unique_pages = sorted({str(page).strip() for page in page_names if str(page).strip()})
    for start in range(0, len(unique_pages), 50):
        batch = unique_pages[start:start + 50]
        data = wiki.get(
            action="query",
            prop="extracts",
            exintro=1,
            explaintext=1,
            exchars=500,
            redirects=1,
            titles="|".join(batch),
        )
        query = data.get("query", {})
        aliases = {}
        for alias in query.get("normalized", []) + query.get("redirects", []):
            source = normalized_name(alias.get("from", ""))
            target = normalized_name(alias.get("to", ""))
            if source and target:
                aliases[source] = target
        for page in query.get("pages", []):
            title = str(page.get("title") or "")
            extract = clean_wiki_value(page.get("extract"))
            if title and extract:
                extracts[normalized_name(title)] = extract
        for source, target in aliases.items():
            canonical = target
            seen = set()
            while canonical in aliases and canonical not in seen:
                seen.add(canonical)
                canonical = aliases[canonical]
            if canonical in extracts:
                extracts[source] = extracts[canonical]
        log(f"  fetched page introductions: {min(start + len(batch), len(unique_pages))}/{len(unique_pages)}")
    return extracts


def _page_title_from_source_url(source_url: str) -> str:
    from urllib.parse import unquote, urlparse
    parsed = urlparse(str(source_url or ""))
    if parsed.netloc.endswith("terraria.wiki.gg") and "/wiki/" in parsed.path:
        return unquote(parsed.path.split("/wiki/", 1)[1]).replace("_", " ").strip()
    return ""


def _short_item_extract(value: str, limit: int = 160) -> str:
    """Keep a concise first sentence from a Wiki introduction."""
    text = re.sub(r"\s+", " ", clean_wiki_value(value)).strip()
    if not text:
        return ""
    sentence = re.match(r"^(.{1," + str(limit) + r"}?[.!?])(?:\s|$)", text)
    if sentence:
        return sentence.group(1).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit - 1].rfind(" ")
    return text[:cut if cut > limit // 2 else limit - 1].rstrip(" ,;:") + "…"


def enrich_missing_item_descriptions(wiki: Wiki, items: list[dict], raw_items: list[dict]) -> int:
    """Fill missing descriptions for every item category, including combat gear."""
    source_by_name = {
        normalized_name(row.get("name")): row
        for row in raw_items if row.get("name")
    }
    missing = [item for item in items if not item.get("description")]
    page_by_id = {}
    for item in missing:
        source = source_by_name.get(normalized_name(item.get("name", "")), {})
        page = (
            _page_title_from_source_url(item.get("sourceUrl", ""))
            or str(source.get("_pageName") or item.get("name") or "").strip()
        )
        if page:
            page_by_id[str(item.get("id") or item.get("name"))] = page
    extracts = fetch_page_extracts(wiki, list(page_by_id.values()))
    filled = 0
    for item in missing:
        page = page_by_id.get(str(item.get("id") or item.get("name")), "")
        extract = extracts.get(normalized_name(page))
        concise = _short_item_extract(extract or "")
        if concise:
            item["description"] = concise
            item["descriptionSource"] = "Official Terraria Wiki page introduction"
            filled += 1
    log(f"  enriched {filled}/{len(missing)} missing item descriptions across all categories")
    return filled


def enrich_missing_reference_descriptions(wiki: Wiki, records: list[dict]) -> int:
    """Fill missing NPC, enemy and boss summaries from their official page introductions."""
    missing = [record for record in records if not record.get("description")]
    page_by_id = {}
    for record in missing:
        page = _page_title_from_source_url(record.get("sourceUrl", "")) or str(record.get("name") or "")
        if page:
            page_by_id[str(record.get("id") or record.get("name"))] = page
    extracts = fetch_page_extracts(wiki, list(page_by_id.values()))
    filled = 0
    for record in missing:
        page = page_by_id.get(str(record.get("id") or record.get("name")), "")
        extract = extracts.get(normalized_name(page))
        if extract:
            record["description"] = extract[:700].rstrip()
            record["descriptionSource"] = "Official Terraria Wiki page introduction"
            filled += 1
    log(f"  enriched {filled}/{len(missing)} missing NPC/enemy/boss descriptions")
    return filled


def build():
    """Refresh the complete catalogue, including weapons and ammunition, and connected reference data."""
    DATA.mkdir(parents=True, exist_ok=True)
    wiki = Wiki()
    log("Terraria Index: querying the official wiki's all item categories…")

    item_schema = wiki.schema("Items")
    item_fields = ["_pageName", "name", "type", "itemid", "stack", "rare", "buy", "sell", "allversions",
                   "use", "useanimation", "damage", "knockback", "crit", "mana", "defense",
                   "shootspeed", "speed", "pick", "axe", "hammer", "placeable",
                   "placedwidth", "placedheight", "hardmode", "introduced", "version", "tooltip", "description", "research", "ammo", "shoot", "material"]
    item_fields = [field for field in item_fields if field == "_pageName" or field in item_schema]
    raw_items = wiki.query("Items", item_fields)

    items = []
    for row in raw_items:
        item_type = clean_wiki_value(row.get("type"), type_value=True)
        category = type_category(item_type)
        if not category:
            continue
        name = clean_wiki_value(row.get("name"))
        if not name:
            continue
        page = row.get("_pageName")
        stats = {}
        stat_names = {
            "itemid": "Internal ID", "type": "Type", "stack": "Max stack",
            "rare": "Rarity", "buy": "Buy price", "sell": "Sell price",
            "use": "Use time", "placeable": "Placeable",
            "placedwidth": "Width", "placedheight": "Height",
            "hardmode": "Hardmode", "damage": "Damage", "knockback": "Knockback",
            "crit": "Critical chance", "mana": "Mana cost", "defense": "Defense",
            "shootspeed": "Projectile speed", "speed": "Speed", "pick": "Pickaxe power",
            "axe": "Axe power", "hammer": "Hammer power", "useanimation": "Use animation",
            "ammo": "Ammunition type", "shoot": "Projectile", "material": "Crafting material",
        }
        for field, label in stat_names.items():
            value = row.get(field)
            if value not in (None, ""):
                text = PLATFORM_NOTE.sub("", clean_wiki_value(value, type_value=(field == "type")))
                if field == "stack":
                    # "9999 (Desktop…) / 99 (3DS)": the stack limit on the main platform is the first number.
                    first = re.search(r"\d+", text)
                    text = first.group(0) if first else text
                stats[label] = text.strip()
        description = clean_wiki_value(row.get("tooltip") or row.get("description"))
        if is_generic_description(description):
            description = ""
        record = {
            "id": f"item-{row.get('itemid') or re.sub(r'[^a-z0-9]+','-',name.lower()).strip('-')}",
            "name": name,
            "category": category,
            "description": description,
            "stats": stats,
            "recipes": [],
            "source": "Official Terraria Wiki Cargo data",
            "sourceUrl": wiki_url(page or name),
        }
        introduced = row.get("introduced") or row.get("version")
        if introduced:
            record["versions"] = [str(introduced)]
        items.append(record)

    # Keep every item category, including weapons and ammunition. Combat
    # entries use the same canonical Cargo fields and enrichment pipeline.

    # Use the official page introduction when the structured item row has no
    # description, including weapon and ammunition pages.
    try:
        enrich_missing_item_descriptions(wiki, items, raw_items)
    except Exception as exc:
        log(f"  non-combat item description enrichment skipped: {exc}")

    # Platform exclusivity is queried only for pages present in the item catalogue.
    page_names = sorted({str(r.get("_pageName")) for r in raw_items if r.get("_pageName")})
    try:
        exclusive_schema = wiki.schema("Exclusive")
        page_field = next((f for f in ("pagename", "page", "_pageName") if f in exclusive_schema), None)
        platform_fields = [f for f in ("desktop", "console", "oldgen", "mobile", "3ds", "japanese") if f in exclusive_schema]
        if page_field and platform_fields and page_names:
            platform_rows = []
            for start in range(0, len(page_names), 60):
                batch = page_names[start:start + 60]
                platform_rows.extend(wiki.query(
                    "Exclusive", [page_field] + platform_fields,
                    f"Exclusive.{page_field} IN ({sql_values(batch)})"
                ))
            by_page = {str(r.get(page_field)): r for r in platform_rows}
            source_by_name = {
                clean_wiki_value(r.get("name")): r
                for r in raw_items if r.get("name")
            }
            all_platforms = ["desktop", "console", "oldgen", "mobile", "3ds", "japanese"]
            for record in items:
                source = source_by_name.get(record["name"])
                if not source:
                    continue
                page = str(source.get("_pageName") or "")
                row = by_page.get(page)
                if row:
                    available = [p for p in platform_fields if truthy(row.get(p))]
                    if available:
                        record["platforms"] = available
                    else:
                        record["platforms"] = []
                        record["availabilityStatus"] = "unavailable"
                elif truthy(source.get("allversions")):
                    record["platforms"] = all_platforms
                elif str(source.get("allversions") or "").strip().lower() in {"0", "no", "false"}:
                    record["platforms"] = []
                    record["availabilityStatus"] = "unavailable"
    except Exception as exc:
        log(f"  platform metadata skipped: {exc}")

    # Version history is restricted to pages present in the item catalogue.
    try:
        history_schema = wiki.schema("History")
        history_page = next((f for f in ("pagename", "page", "_pageName") if f in history_schema), None)
        history_version = next((f for f in ("patch", "gameversion", "version") if f in history_schema), None)
        if history_page and history_version and page_names:
            history_rows = []
            for start in range(0, len(page_names), 60):
                batch = page_names[start:start + 60]
                history_rows.extend(wiki.query(
                    "History", [history_page, history_version],
                    f"History.{history_page} IN ({sql_values(batch)})"
                ))
            versions_by_page = {}
            for history_row in history_rows:
                page = str(history_row.get(history_page) or "")
                value = str(history_row.get(history_version) or "")
                match = re.search(r"\d+\.\d+(?:\.\d+)?", value)
                if page and match:
                    versions_by_page.setdefault(page, set()).add(match.group(0))
            for record in items:
                source = next((r for r in raw_items if str(r.get("name") or "") == record["name"]), None)
                if source:
                    versions = versions_by_page.get(str(source.get("_pageName") or ""), set())
                    if versions:
                        record["versions"] = sorted(versions, key=lambda v: tuple(int(p) for p in v.split(".")))
    except Exception as exc:
        log(f"  historical version metadata skipped: {exc}")

    # Keep the recipe index scoped to non-combat catalogue categories.
    # Terraria.tools documents station-free recipes and interchangeable
    # ingredient groups; the Wiki Cargo table remains the structured record
    # source, with its station and ingredient fields preserved verbatim.
    safe_recipe_categories = {
        "seeds", "fishing", "vanity", "consumables", "currency",
        "materials", "furniture", "tiles", "pets", "mounts",
        "weapons", "ammunition", "armor", "accessories",
    }
    recipes = []
    try:
        recipe_schema = wiki.schema("Recipes")
        result_field = next((f for f in ("result", "resultname") if f in recipe_schema), None)
        if result_field and items:
            fields = [f for f in recipe_schema if f not in {"_ID", "_pageName", "_pageID"}]
            by_name = {
                item["name"]: item for item in items
                if item.get("category") in safe_recipe_categories
            }
            names = sorted(by_name)
            for start in range(0, len(names), 150):
                batch = names[start:start + 150]
                rows = wiki.query(
                    "Recipes", fields,
                    f"Recipes.{result_field} IN ({sql_values(batch)})"
                )
                for row in rows:
                    result = str(row.get(result_field) or "")
                    if result not in by_name:
                        continue
                    station_value = row.get("station") or row.get("craftingstation")
                    station = clean_wiki_value(station_value) if station_value else "None required"
                    ingredients = parse_cargo_recipe_ingredients(row, by_name)
                    is_transmutation = station.strip().lower() == "shimmer"
                    recipe_row = {
                        "station": station,
                        "ingredients": ingredients,
                        **({"kind": "transmutation"} if is_transmutation else {}),
                        **({"amount": clean_wiki_value(row.get("amount"))} if row.get("amount") else {}),
                        **({"version": clean_wiki_value(row.get("version"))} if row.get("version") else {}),
                    }
                    recipe = {
                        "id": "recipe-" + re.sub(r"[^a-z0-9]+", "-", result.lower()).strip("-") + "-" + str(len(recipes) + 1),
                        "name": result,
                        "category": "recipes",
                        "description": "Crafting recipe",
                        "stats": {"Crafting station": station},
                        "source": "Official Terraria Wiki Cargo API",
                        "sourceUrl": wiki_url("Recipes"),
                        "recipes": [recipe_row],
                    }
                    recipes.append(recipe)
                    by_name[result].setdefault("recipes", []).append(recipe_row)
    except Exception as exc:
        log(f"  recipe data skipped: {exc}")

    # Drop rows are requested for every item in the catalogue.
    try:
        drop_schema = wiki.schema("Drops")
        drop_item_field = next((f for f in ("item", "drop", "itemname", "dropname") if f in drop_schema), None)
        if drop_item_field and items:
            drop_fields = [f for f in drop_schema if f not in {"_ID", "_pageName", "_pageID"}]
            item_map = {item["name"]: item for item in items}
            names = sorted(item_map)
            for start in range(0, len(names), 150):
                batch = names[start:start + 150]
                rows = wiki.query(
                    "Drops", drop_fields,
                    f"Drops.{drop_item_field} IN ({sql_values(batch)})"
                )
                for row in rows:
                    dropped_name = str(row.get(drop_item_field) or "")
                    item = item_map.get(dropped_name)
                    if not item:
                        continue
                    source_field = next((f for f in ("source", "sourcepage", "npc", "enemy", "container", "_pageName") if row.get(f)), None)
                    chance_field = next((f for f in ("rate", "chance", "dropchance") if row.get(f) not in (None, "")), None)
                    quantity_field = next((f for f in ("quantity", "amount", "stack") if row.get(f) not in (None, "")), None)
                    source_name = clean_wiki_value(row.get(source_field)) if source_field else ""
                    source_lower = source_name.lower()
                    if "tree" in source_lower:
                        method = "Shaken from"
                    elif "chest" in source_lower or "crate" in source_lower:
                        method = "Found in"
                    else:
                        method = "Dropped by" if source_field else "Source not recorded"
                    detail = {"method": method}
                    if source_field:
                        detail["source"] = source_name
                    if chance_field:
                        detail["chance"] = mode_text(row.get(chance_field))
                    if quantity_field:
                        detail["quantity"] = mode_text(row.get(quantity_field))
                    item.setdefault("obtaining", []).append(detail)
    except Exception as exc:
        log(f"  drop data skipped: {exc}")

    # NPC data contains town NPCs, creatures and bosses.
    npcs, enemies, bosses = [], [], []
    try:
        npc_schema = wiki.schema("NPCs")
        wanted = ["_pageName", "name", "id", "type", "description", "tooltip", "environment", "life", "defense",
                  "damage", "boss", "town", "townnpc", "spawn", "spawntime", "spawncondition", "maxlife", "maxhealth"]
        npc_fields = [f for f in wanted if f == "_pageName" or f in npc_schema]
        npc_rows = wiki.query("NPCs", npc_fields)
        known_bosses = set(BOSS_SUMMONS) | {"Retinazer", "Spazmatism"}
        town_names = {"Guide", "Merchant", "Nurse", "Demolitionist", "Dye Trader", "Angler", "Zoologist", "Dryad", "Painter", "Golfer", "Arms Dealer", "Tavernkeep", "Stylist", "Goblin Tinkerer", "Witch Doctor", "Clothier", "Mechanic", "Party Girl", "Wizard", "Tax Collector", "Truffle", "Pirate", "Steampunker", "Cyborg", "Santa Claus", "Princess", "Old Man", "Traveling Merchant", "Skeleton Merchant"}
        for row in npc_rows:
            name = str(row.get("name") or row.get("_pageName") or "").strip()
            if not name:
                continue
            page = row.get("_pageName") or name
            name = creature_name(name)
            stats = {}
            for field, label in (("id", "NPC ID"), ("type", "Type"), ("life", "Life"), ("maxlife", "Life"), ("maxhealth", "Life"),
                                 ("defense", "Defense"), ("damage", "Contact damage"),
                                 ("environment", "Environment")):
                if row.get(field) not in (None, ""):
                    stats[label] = (monster_stat(row[field]) if label in {"Life", "Defense", "Contact damage"}
                                    else clean_wiki_value(row[field]))
            spawn_parts = [row.get(f) for f in ("spawn", "spawntime", "spawncondition") if row.get(f)]
            record = {
                "id": "npc-" + re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"),
                "name": name,
                "description": clean_wiki_value(row.get("description") or row.get("tooltip") or row.get("type")),
                "stats": stats,
                "source": "Official Terraria Wiki Cargo data",
                "sourceUrl": wiki_url(page),
            }
            if spawn_parts:
                record["summon"] = " ".join(str(v) for v in spawn_parts)
            if name in known_bosses:
                record["category"] = "bosses"
                record["summon"] = BOSS_SUMMONS.get(name, BOSS_SUMMONS["The Twins"])
                bosses.append(record)
            elif truthy(row.get("town")) or truthy(row.get("townnpc")) or name in town_names or "town" in str(row.get("type") or "").lower():
                record["category"] = "npcs"
                npcs.append(record)
            else:
                record["category"] = "enemies"
                enemies.append(record)
    except Exception as exc:
        log(f"  NPC data skipped: {exc}")

    # The wiki's NPC table does not consistently expose town-NPC flags, so preserve the known town roster.
    known_town_npcs = [["Guide","Provides crafting recipes and progression advice."],["Merchant","Sells basic supplies."],["Nurse","Provides healing services."],["Demolitionist","Sells explosives."],["Dye Trader","Trades dyes and dye-related items."],["Angler","Gives fishing quests and rewards."],["Zoologist","Sells animal and creature-related items."],["Dryad","Provides world-status information and nature items."],["Painter","Sells paints and painting tools."],["Golfer","Sells golf equipment."],["Arms Dealer","Sells guns and ammunition."],["Tavernkeep","Trades items used for the Old One's Army event."],["Stylist","Changes player hairstyles."],["Goblin Tinkerer","Provides reforging and sells engineering items."],["Witch Doctor","Sells summoning and jungle-related items."],["Clothier","Sells vanity clothing."],["Mechanic","Sells wiring tools and mechanisms."],["Party Girl","Sells party-themed items."],["Wizard","Sells magical items."],["Tax Collector","Collects taxes from housed town NPCs."],["Truffle","Sells mushroom-themed items."],["Pirate","Sells pirate-themed items."],["Steampunker","Sells mechanical and steampunk items."],["Cyborg","Sells rockets and futuristic items."],["Santa Claus","Sells seasonal items during the Christmas season."],["Princess","Sells royal-themed items."],["Old Man","Guards the Dungeon and summons Skeletron."],["Traveling Merchant","Visits periodically with a rotating inventory."],["Skeleton Merchant","A traveling merchant found underground."]]
    existing_town_names = {entry["name"] for entry in npcs}
    for town_name, town_description in known_town_npcs:
        if town_name not in existing_town_names:
            npcs.append({
                "id": "npc-" + re.sub(r"[^a-z0-9]+", "-", town_name.lower()).strip("-"),
                "name": town_name, "category": "npcs",
                "description": town_description,
                "source": "Official Terraria Wiki",
                "sourceUrl": wiki_url(town_name),
            })

    # Fill identity-only metadata for town NPCs absent from the pinned
    # protocol-crate stats table. These are identifiers, not combat values.
    known_town_npc_ids = {
        "Zoologist": "633",
        "Tavernkeep": "550",
        "Traveling Merchant": "368",
    }
    for npc in npcs:
        npc_id = known_town_npc_ids.get(npc.get("name", ""))
        if npc_id:
            stats = npc.setdefault("stats", {})
            stats.setdefault("NPC ID", npc_id)
            stats.setdefault("Type", "NPC")
            stats.setdefault("Environment", "Valid house")
            npc["statsSource"] = "Official Terraria Wiki NPC statistics"

    # Add encounter pages even when the NPC table represents a multi-part encounter separately.
    existing_bosses = {entry["name"] for entry in bosses}
    for boss_name, summon_text in BOSS_SUMMONS.items():
        if boss_name not in existing_bosses:
            bosses.append({
                "id": "boss-" + re.sub(r"[^a-z0-9]+", "-", boss_name.lower()).strip("-"),
                "name": boss_name, "category": "bosses",
                "summon": summon_text,
                "source": "Official Terraria Wiki",
                "sourceUrl": wiki_url(boss_name),
            })

    # Keep a readable, small set of world reference pages alongside the live Cargo records.
    biome_rows = [
        {"id": "biome-" + re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"),
         "name": name, "category": "biomes", "description": description,
         "source": "Official Terraria Wiki", "sourceUrl": wiki_url(name)}
        for name, description in BIOMES
    ]
    event_rows = [
        {"id": "event-" + re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"),
         "name": name, "category": "events", "description": description,
         "sourceUrl": wiki_url(name)}
        for name, description in EVENTS
    ]

    # Cargo omits coin denominations and Defender Medals from the Items table.
    # Add the canonical currency entries explicitly so this category is populated.
    currency_rows = [
        {"id": "item-71", "name": "Copper Coin", "category": "currency", "description": "The smallest coin denomination. 100 Copper Coins make 1 Silver Coin.", "stats": {"Internal ID": "71", "Type": "Currency · Ammunition", "Max stack": "100", "Value": "1 Copper"}, "platforms": ["desktop", "console", "mobile"], "sourceUrl": wiki_url("Coins"), "source": "Official Terraria Wiki"},
        {"id": "item-72", "name": "Silver Coin", "category": "currency", "description": "A coin denomination worth 100 Copper Coins.", "stats": {"Internal ID": "72", "Type": "Currency · Ammunition", "Max stack": "100", "Value": "100 Copper"}, "platforms": ["desktop", "console", "mobile"], "sourceUrl": wiki_url("Coins"), "source": "Official Terraria Wiki"},
        {"id": "item-73", "name": "Gold Coin", "category": "currency", "description": "A coin denomination worth 100 Silver Coins.", "stats": {"Internal ID": "73", "Type": "Currency · Ammunition", "Max stack": "100", "Value": "10,000 Copper"}, "platforms": ["desktop", "console", "mobile"], "sourceUrl": wiki_url("Coins"), "source": "Official Terraria Wiki"},
        {"id": "item-74", "name": "Platinum Coin", "category": "currency", "description": "The highest standard coin denomination, worth 100 Gold Coins.", "stats": {"Internal ID": "74", "Type": "Currency · Ammunition", "Max stack": "9999", "Value": "1,000,000 Copper"}, "platforms": ["desktop", "console", "mobile"], "sourceUrl": wiki_url("Coins"), "source": "Official Terraria Wiki"},
        {"id": "item-3817", "name": "Defender Medal", "category": "currency", "description": "A special currency used to trade with the Tavernkeep.", "stats": {"Internal ID": "3817", "Type": "Currency", "Max stack": "9999"}, "platforms": ["desktop", "console", "mobile"], "sourceUrl": wiki_url("Defender Medal"), "source": "Official Terraria Wiki"},
    ]
    by_id = {str(item.get("id")): item for item in items}
    for row in currency_rows:
        existing = by_id.get(row["id"])
        if existing:
            # These items already exist in Cargo, but the general classifier files
            # them under Ammunition or Items. Currency is the more useful index category.
            existing["category"] = "currency"
            existing.setdefault("description", row["description"])
            existing.setdefault("sourceUrl", row["sourceUrl"])
            existing.setdefault("source", row["source"])
        else:
            items.append(row)

    items = apply_item_data_corrections(collapse_accessory_modifiers(deduplicate_item_ids(items)))
    items = drop_set_bonus_listings(items)

    # Collapse duplicate multi-form entity pages before importing supplemental stats.
    merged_entities = merge_enemy_family_variants(merge_bone_family_variants(merge_entity_components(merge_entity_variants(npcs + enemies + bosses))))
    npcs = [entry for entry in merged_entities if entry.get("category") == "npcs"]
    enemies = [entry for entry in merged_entities if entry.get("category") == "enemies"]
    bosses = [entry for entry in merged_entities if entry.get("category") == "bosses"]

    terrustia_stats = 0
    try:
        terrustia_stats = import_terrustia_npc_data(items, npcs + enemies + bosses)
        log(f"  terrustia-proto: merged {terrustia_stats} NPC stat records")
    except Exception as exc:
        log(f"  terrustia-proto data skipped: {exc}")

    # Fill missing encyclopedia summaries for creature records separately.
    # This does not alter item or recipe records.
    try:
        enrich_missing_reference_descriptions(wiki, npcs + enemies + bosses)
    except Exception as exc:
        log(f"  NPC/enemy/boss description enrichment skipped: {exc}")

    # Write only the refreshed catalogue. The legacy items.json and its
    # category files are intentionally preserved; the site merges this file
    # into the existing index at runtime.
    write_json("items-refresh", items)
    write_json("recipes", recipes)
    write_json("npcs", npcs)
    write_json("enemies", enemies)
    write_json("bosses", bosses)
    write_json("biomes", biome_rows)
    write_json("buffs", [
        {"id": "buff-well-fed", "name": "Well Fed", "category": "buffs", "description": "Food buff that improves several player stats.", "stats": {"Effect type": "Buff", "Defense": "+2"}, "sourceUrl": wiki_url("Well_Fed")},
        {"id": "buff-well-stuffed", "name": "Well Stuffed", "category": "buffs", "description": "A stronger food buff with improved stat bonuses.", "stats": {"Effect type": "Buff"}, "sourceUrl": wiki_url("Well_Stuffed")},
        {"id": "buff-plenty-satisfied", "name": "Plenty Satisfied", "category": "buffs", "description": "A food buff that improves several player stats.", "stats": {"Effect type": "Buff", "Defense": "+3"}, "sourceUrl": wiki_url("Plenty_Satisfied")},
        {"id": "buff-regeneration", "name": "Regeneration", "category": "buffs", "description": "Gradually restores health over time.", "stats": {"Effect type": "Buff"}, "sourceUrl": wiki_url("Regeneration")},
        {"id": "buff-ironskin", "name": "Ironskin", "category": "buffs", "description": "Increases player defense.", "stats": {"Effect type": "Buff", "Defense": "+8"}, "sourceUrl": wiki_url("Ironskin")},
        {"id": "buff-swiftness", "name": "Swiftness", "category": "buffs", "description": "Increases movement speed.", "stats": {"Effect type": "Buff"}, "sourceUrl": wiki_url("Swiftness")},
        {"id": "buff-shine", "name": "Shine", "category": "buffs", "description": "Emits light around the player.", "stats": {"Effect type": "Buff"}, "sourceUrl": wiki_url("Shine")},
        {"id": "buff-night-owl", "name": "Night Owl", "category": "buffs", "description": "Improves vision in darkness.", "stats": {"Effect type": "Buff"}, "sourceUrl": wiki_url("Night_Owl")},
        {"id": "buff-archery", "name": "Archery", "category": "buffs", "description": "Improves arrows fired by the player.", "stats": {"Effect type": "Buff"}, "sourceUrl": wiki_url("Archery")},
        {"id": "buff-magic-power", "name": "Magic Power", "category": "buffs", "description": "Increases magic damage.", "stats": {"Effect type": "Buff"}, "sourceUrl": wiki_url("Magic_Power")},
        {"id": "buff-mana-regeneration", "name": "Mana Regeneration", "category": "buffs", "description": "Improves mana regeneration.", "stats": {"Effect type": "Buff"}, "sourceUrl": wiki_url("Mana_Regeneration")},
        {"id": "buff-thorns", "name": "Thorns", "category": "buffs", "description": "Reflects a portion of contact damage.", "stats": {"Effect type": "Buff"}, "sourceUrl": wiki_url("Thorns")},
        {"id": "buff-water-walking", "name": "Water Walking", "category": "buffs", "description": "Allows the player to walk on water surfaces.", "stats": {"Effect type": "Buff"}, "sourceUrl": wiki_url("Water_Walking")},
        {"id": "buff-obsidian-skin", "name": "Obsidian Skin", "category": "buffs", "description": "Protects the player from lava and other hot hazards.", "stats": {"Effect type": "Buff"}, "sourceUrl": wiki_url("Obsidian_Skin")},
        {"id": "buff-mining", "name": "Mining", "category": "buffs", "description": "Increases mining speed.", "stats": {"Effect type": "Buff"}, "sourceUrl": wiki_url("Mining")},
        {"id": "buff-builder", "name": "Builder", "category": "buffs", "description": "Increases placement and tool range.", "stats": {"Effect type": "Buff"}, "sourceUrl": wiki_url("Builder")},
        {"id": "buff-summoning", "name": "Summoning", "category": "buffs", "description": "Increases minion capacity.", "stats": {"Effect type": "Buff"}, "sourceUrl": wiki_url("Summoning")},
        {"id": "buff-wrath", "name": "Wrath", "category": "buffs", "description": "Increases damage dealt.", "stats": {"Effect type": "Buff"}, "sourceUrl": wiki_url("Wrath")},
        {"id": "buff-rage", "name": "Rage", "category": "buffs", "description": "Increases critical strike chance.", "stats": {"Effect type": "Buff"}, "sourceUrl": wiki_url("Rage")},
        {"id": "buff-endurance", "name": "Endurance", "category": "buffs", "description": "Reduces damage taken.", "stats": {"Effect type": "Buff", "Damage reduction": "10%"}, "sourceUrl": wiki_url("Endurance")},
        {"id": "buff-lifeforce", "name": "Lifeforce", "category": "buffs", "description": "Increases maximum life.", "stats": {"Effect type": "Buff"}, "sourceUrl": wiki_url("Lifeforce")},
        {"id": "buff-inferno", "name": "Inferno", "category": "buffs", "description": "Creates a damaging aura around the player.", "stats": {"Effect type": "Buff"}, "sourceUrl": wiki_url("Inferno")},
        {"id": "buff-exquisitely-stuffed", "name": "Exquisitely Stuffed", "category": "buffs", "description": "The highest food-buff tier. Increases several player stats, including defense.", "stats": {"Effect type": "Buff", "Defense": "+4"}, "sourceUrl": wiki_url("Exquisitely_Stuffed")},
        {"id": "buff-the-bast-defense", "name": "The Bast Defense", "category": "buffs", "description": "A defensive buff that increases the player's defense.", "stats": {"Effect type": "Buff", "Defense": "+5"}, "sourceUrl": wiki_url("The_Bast_Defense")},
        {"id": "buff-dryads-blessing", "name": "Dryad's Blessing", "category": "buffs", "description": "A defensive buff that increases player defense while active.", "stats": {"Effect type": "Buff", "Defense": "+8 (players)"}, "sourceUrl": wiki_url("Dryad's_Blessing")},
        {"id": "buff-tipsy", "name": "Tipsy", "category": "buffs", "description": "A status buff that lowers player defense while active.", "stats": {"Effect type": "Buff", "Defense": "-4 (players)"}, "sourceUrl": wiki_url("Tipsy")},
        {"id": "debuff-weak", "name": "Weak", "category": "buffs", "description": "A debuff that reduces player defense.", "stats": {"Effect type": "Debuff", "Defense": "-4"}, "sourceUrl": wiki_url("Weak")},
        {"id": "debuff-ichor", "name": "Ichor", "category": "buffs", "description": "A debuff that reduces defense.", "stats": {"Effect type": "Debuff", "Defense": "-15"}, "sourceUrl": wiki_url("Ichor")},
        {"id": "debuff-withered-armor", "name": "Withered Armor", "category": "buffs", "description": "A debuff that reduces defense by 50%.", "stats": {"Effect type": "Debuff", "Defense": "-50%"}, "sourceUrl": wiki_url("Withered_Armor")},
        {"id": "debuff-poisoned", "name": "Poisoned", "category": "buffs", "description": "A damage-over-time status effect.", "stats": {"Effect type": "Debuff"}, "sourceUrl": wiki_url("Poisoned")},
        {"id": "debuff-on-fire", "name": "On Fire!", "category": "buffs", "description": "A damage-over-time status effect.", "stats": {"Effect type": "Debuff"}, "sourceUrl": wiki_url("On_Fire!")},
        {"id": "debuff-frostburn", "name": "Frostburn", "category": "buffs", "description": "A cold damage-over-time status effect.", "stats": {"Effect type": "Debuff"}, "sourceUrl": wiki_url("Frostburn")},
        {"id": "debuff-cursed", "name": "Cursed", "category": "buffs", "description": "Prevents item use while the effect is active.", "stats": {"Effect type": "Debuff"}, "sourceUrl": wiki_url("Cursed")},
        {"id": "debuff-silenced", "name": "Silenced", "category": "buffs", "description": "Prevents use of magic weapons and items.", "stats": {"Effect type": "Debuff"}, "sourceUrl": wiki_url("Silenced")},
        {"id": "debuff-broken-armor", "name": "Broken Armor", "category": "buffs", "description": "Reduces player defense by 50%.", "stats": {"Effect type": "Debuff", "Defense": "-50% (players)"}, "sourceUrl": wiki_url("Broken_Armor")},
        {"id": "debuff-confused", "name": "Confused", "category": "buffs", "description": "Reverses enemy movement controls.", "stats": {"Effect type": "Debuff"}, "sourceUrl": wiki_url("Confused")},
        {"id": "debuff-potion-sickness", "name": "Potion Sickness", "category": "buffs", "description": "Temporarily prevents consuming another healing potion.", "stats": {"Effect type": "Debuff"}, "sourceUrl": wiki_url("Potion_Sickness")}
    ])
    write_json("progression", [
        {"id": "progression-king-slime", "name": "King Slime", "category": "progression", "order": 1, "stage": "Pre-Hardmode", "description": "An optional early boss encounter. Defeating it is not required to reach the next major milestone.", "sourceUrl": wiki_url("King_Slime")},
        {"id": "progression-eye", "name": "Eye of Cthulhu", "category": "progression", "order": 2, "stage": "Pre-Hardmode", "description": "An early boss and a common first major progression target.", "sourceUrl": wiki_url("Eye_of_Cthulhu")},
        {"id": "progression-evil-boss", "name": "Eater of Worlds / Brain of Cthulhu", "category": "progression", "order": 3, "stage": "Pre-Hardmode", "description": "Defeat the boss associated with the world's evil biome to access the next crafting tier.", "sourceUrl": wiki_url("Bosses")},
        {"id": "progression-queen-bee", "name": "Queen Bee", "category": "progression", "order": 4, "stage": "Pre-Hardmode", "description": "Optional Jungle boss with useful equipment and progression rewards.", "sourceUrl": wiki_url("Queen_Bee")},
        {"id": "progression-skeletron", "name": "Skeletron", "category": "progression", "order": 5, "stage": "Pre-Hardmode", "description": "Defeating Skeletron grants access to the Dungeon.", "sourceUrl": wiki_url("Skeletron")},
        {"id": "progression-wall", "name": "Wall of Flesh", "category": "progression", "order": 6, "stage": "Pre-Hardmode", "description": "The final major Pre-Hardmode boss. Defeating it permanently converts the world to Hardmode.", "sourceUrl": wiki_url("Wall_of_Flesh")},
        {"id": "progression-queen-slime", "name": "Queen Slime", "category": "progression", "order": 7, "stage": "Hardmode", "description": "An optional early-Hardmode boss encountered in the Underground Hallow.", "sourceUrl": wiki_url("Queen_Slime")},
        {"id": "progression-mechanical", "name": "Mechanical bosses", "category": "progression", "order": 8, "stage": "Hardmode", "description": "Defeat The Twins, The Destroyer and Skeletron Prime. Their defeat unlocks later world progression.", "sourceUrl": wiki_url("Mechanical_bosses")},
        {"id": "progression-plantera", "name": "Plantera", "category": "progression", "order": 9, "stage": "Hardmode", "description": "Defeating Plantera unlocks further Dungeon content and advances Hardmode.", "sourceUrl": wiki_url("Plantera")},
        {"id": "progression-golem", "name": "Golem", "category": "progression", "order": 10, "stage": "Hardmode", "description": "A Jungle Temple boss encountered after Plantera.", "sourceUrl": wiki_url("Golem")},
        {"id": "progression-cultist", "name": "Lunatic Cultist", "category": "progression", "order": 11, "stage": "Hardmode", "description": "Defeating the Cultist begins the Lunar Events.", "sourceUrl": wiki_url("Lunatic_Cultist")},
        {"id": "progression-pillars", "name": "Lunar Events", "category": "progression", "order": 12, "stage": "Hardmode", "description": "Four Celestial Pillars appear after the Cultist encounter.", "sourceUrl": wiki_url("Lunar_Events")},
        {"id": "progression-moon-lord", "name": "Moon Lord", "category": "progression", "order": 13, "stage": "Hardmode", "description": "The final major boss in the main Terraria progression.", "sourceUrl": wiki_url("Moon_Lord")},
        {"id": "progression-deerclops", "name": "Deerclops", "category": "progression", "order": 14, "stage": "Optional", "description": "An optional crossover boss associated with the Snow biome.", "sourceUrl": wiki_url("Deerclops")},
        {"id": "progression-duke", "name": "Duke Fishron", "category": "progression", "order": 15, "stage": "Optional", "description": "An optional Ocean boss that can be challenged during Hardmode.", "sourceUrl": wiki_url("Duke_Fishron")},
        {"id": "progression-empress", "name": "Empress of Light", "category": "progression", "order": 16, "stage": "Optional", "description": "An optional Hallow boss with a demanding encounter.", "sourceUrl": wiki_url("Empress_of_Light")},
        {"id": "progression-events", "name": "Events and invasions", "category": "progression", "order": 17, "stage": "Optional", "description": "Optional world events provide additional challenges, materials and rewards.", "sourceUrl": wiki_url("Events")}
    ])
    recipe_rows = [recipe for entry in recipes for recipe in entry.get("recipes", [])]
    write_json("meta", [{
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "source": "Official Terraria Wiki Cargo API",
        "itemEntries": len(items),
        "itemMissingDescriptions": sum(not item.get("description") for item in items),
        "itemMissingStats": sum(not item.get("stats") for item in items),
        "recipeEntries": len(recipes),
        "recipeRows": len(recipe_rows),
        "recipesMissingIngredients": sum(not recipe.get("ingredients") for recipe in recipe_rows),
        "npcEntries": len(npcs),
        "npcsMissingStats": sum(not npc.get("stats") for npc in npcs),
        "enemyEntries": len(enemies),
        "enemiesMissingStats": sum(not enemy.get("stats") for enemy in enemies),
        "bossEntries": len(bosses),
        "bossesMissingSummonInfo": sum(not boss.get("summon") for boss in bosses),
        "terrustiaNpcStatRecords": terrustia_stats,
        "terrustiaSourceCommit": TERRUSTIA_COMMIT,
        "recipeScope": "Non-combat catalogue categories only",
        "recipeCrossCheck": {
            "source": "https://www.terraria.tools/recipes",
            "referenceVersion": "Terraria 1.4.5",
            "referenceCounts": {"recipes": 3603, "stations": 35, "stationFreeRecipes": 421},
            "use": "Station coverage and station-free recipe sanity check; not merged as item-level records."
        },
        "supplementalReference": {
            "source": "https://github.com/cr0wst/terraria-info",
            "license": "CC BY-NC-SA 3.0",
            "use": "Schema and platform-variation reference only; source records require item-level verification before import."
        },
        "note": "Item descriptions are left blank when the source has no description; placeholder text is not substituted."
    }])
    log("Terraria Index data build finished.")

if __name__ == "__main__":
    try:
        build()
    except Exception as exc:
        log(f"Data refresh failed: {exc}")
        sys.exit(1)
