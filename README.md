# Terraria Index

A searchable, data-first reference for **Terraria**. Look up item statistics, crafting recipes, drops, enemy and boss information, biomes, events, and progression data without digging through long-form wiki pages.

**Live site:** https://mrcaddlr.github.io/Terraria-Index/

## What is indexed

- **Items:** armor, accessories, tools, materials, blocks, furniture, consumables, vanity, fishing, pets, mounts, and currency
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

## Sprites

`scripts/build_sprites.py` maps each item to an image from the Official Terraria Wiki. An image is used only when it belongs to the entry itself. Collection artwork (such as an armour set image shown on every piece) is rejected, and the builder looks for the entry's own `File:` image instead. Entries with no image of their own show a placeholder rather than an unrelated sprite. The refresh-sprites workflow runs whenever this script or the data changes.

## Weapon categories

Items are classified from the wiki's item type. A weapon that also has a placed or other role is filed by that role: rockets, cannons, and mines go under Items, ammunition under Ammunition, shields under Accessories, and throwable potions under Consumables. Melee tools such as chainsaws and waraxes are listed under Weapons, and other tools stay under Tools.

The Weapons view can be narrowed by type. Summon, Magic, Ranged, Melee, and Throwing come from name and stat rules, so some weapons may land in the wrong group and about a third are Unclassified.

## Creatures and data cleanup

Creature names have platform notes removed, and their Life, Defense, and Contact damage show the Classic, Expert, and Master values. Drop chances use the same per-mode format. Descriptions and stats have wiki markup, such as file embeds and link syntax, converted to plain text at build time.

## Game art (optional)

If you own Terraria, `scripts/extract_from_game.py --art` can use the game's own item and NPC images. They're named by internal ID (`Item_<id>.xnb`), so they match items exactly. The script converts them to PNG with XnaConvert, which you install separately. Results go to `assets/` and `data/game/item-art.json`, and the site uses them when present.

Art belongs to Re-Logic. Commit the PNGs only if you have permission to publish them.

## Weapon types

The Weapons view is filtered by name and stats. Summon comes from the description or a whip name, Magic from the mana cost, and Ranged from the ammunition type or a ranged weapon name. Melee, Throwing, and Unclassified use name patterns. These are estimates, so some weapons may land in the wrong group, and about a third are Unclassified.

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
