# Terraria Index

A searchable, data-first reference for **Terraria**. Look up item statistics, crafting recipes, drops, enemy and boss information, biomes, events, and progression data without digging through long-form wiki pages.

**Live site:** https://mrcaddlr.github.io/Terraria-Index/

## What is indexed

- **Items:** weapons, armor, accessories, tools, materials, blocks, furniture, consumables, ammunition, vanity, fishing, pets, mounts, and currency
- **Crafting:** recipe ingredients, quantities, and crafting stations
- **Creatures:** town NPCs, enemies, and bosses
- **World data:** biomes, events, progression milestones, buffs, and debuffs

Entry pages can include stats, descriptions, crafting recipes, where an item is used, obtaining methods, drops, spawn or summon conditions, and related entries. Available fields vary by source coverage. Missing data is identified instead of being invented.

## Using the index

1. Search by an entry name or a stat.
2. Filter the results by category.
3. Select an entry to view its reference information.
4. Follow highlighted in-page links to open related entries directly.
5. Use **Back to results** to return to the entry list.

The site is a static GitHub Pages project. It does not require an account or backend service.

## Local preview

Run a static server from the repository root:

```sh
python3 -m http.server 8000
```

Open http://localhost:8000.

## Updating the data

The data builder queries the Official Terraria Wiki Cargo API.

```sh
python3 -m pip install requests
python3 scripts/build_data.py
```

Generated datasets are written to `data/*.json`. Review the generated data before committing a refresh. The GitHub Actions workflows handle data refreshes and GitHub Pages deployment.

## Data source and attribution

Structured game data is sourced from the [Official Terraria Wiki](https://terraria.wiki.gg/). Wiki-derived content is licensed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Adapted or redistributed wiki-derived material must retain attribution and the same license, and must not be used commercially.

Terraria and its original assets are owned by Re-Logic. Terraria Index is an unofficial fan project and is not affiliated with, endorsed by, or sponsored by Re-Logic.
