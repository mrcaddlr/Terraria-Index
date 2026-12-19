# Terraria Database

A searchable, static reference for Terraria. The site brings structured game information into one place, with an emphasis on readable facts rather than editorial guides.

## Reference sections

The database currently includes:

- Items and item subcategories
- Town NPCs, enemies, and bosses
- Crafting records
- Biomes and events
- Progression milestones
- Buffs and debuffs

Entry details can include descriptions, stats, crafting stations, ingredients, obtaining methods, drops, summon information, and related entries. The exact fields available depend on the source data for each entry.

## Using the site

The site is published with GitHub Pages and does not require a backend.

- Search by entry name or indexed data.
- Filter by category and available platform, version, biome, or rarity metadata.
- Open an entry to inspect its available reference data.
- Save favorites and compare two entries.

Some source fields are incomplete or unavailable in the wiki's structured data. Missing information is left unspecified rather than filled with guesses. Crafting ingredient coverage is currently incomplete and is being worked on.

## Local preview

Run a static server from the repository root:

```sh
python3 -m http.server 8000
```

Then open http://localhost:8000.

## Refreshing the database

The data builder uses Python and `requests` to query the Official Terraria Wiki Cargo API.

```sh
python3 -m pip install requests
python3 scripts/build_data.py
```

The refresh workflow generates the JSON files in `data/`. The Pages deployment workflow publishes the checked-in site and data.

## Data source and attribution

Structured reference data is sourced from the [Official Terraria Wiki](https://terraria.wiki.gg/). Wiki-derived content is subject to the wiki's [CC BY-NC-SA 4.0 license](https://creativecommons.org/licenses/by-nc-sa/4.0/). Adapted or redistributed wiki-derived data must retain attribution and the same license, and must not be used commercially.

Terraria and its original assets are owned by Re-Logic. This is an unofficial fan-made project and is not affiliated with or endorsed by Re-Logic.

## Project structure

- `index.html`: application shell
- `css/styles.css`: layout and visual design
- `js/app.js`: search, filters, entry details, favorites, and comparison
- `scripts/build_data.py`: wiki data builder
- `data/*.json`: generated reference datasets
- `.github/workflows/`: data refresh and Pages deployment workflows
