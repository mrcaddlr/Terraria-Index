# Terraria Index

A compact, dark, searchable Terraria reference built for GitHub Pages.

## Deployment

The site is static and deploys through GitHub Actions. Pushes to \`main\` run the Pages workflow:

1. Install the small Python build dependency.
2. Query the Official Terraria Wiki's Cargo API for the supported reference categories.
3. Generate JSON files into \`data/\`.
4. Upload the generated static site to GitHub Pages.

In **Settings → Pages**, choose **GitHub Actions** as the deployment source.

## Local preview

Run a static server from the repository root:

\`\`\`sh
python3 -m http.server 8000
\`\`\`

Open http://localhost:8000.

The data refresh runs in GitHub Actions. To preview refreshed data locally, install \`requests\` and run:

\`\`\`sh
python3 -m pip install requests
python3 scripts/build_data.py
\`\`\`

## Data and attribution

The data builder queries structured tables from the [Official Terraria Wiki](https://terraria.wiki.gg/), including supported item, NPC, and recipe records. Generated records retain source attribution; the interface does not expose per-entry outbound links.

Wiki-derived data is attributed to the Official Terraria Wiki and is subject to its [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) terms. If you redistribute adapted wiki-derived data, retain attribution and the same license, and do not use it commercially. Terraria and its original assets are owned by Re-Logic. This is an unofficial fan project and is not affiliated with Re-Logic.

## Scope and data quality

The reference focuses on world content, crafting, NPCs, creatures, bosses, biomes, events, progression, and non-combat item categories. Combat-equipment catalogues and their crafting or acquisition details are not included.

Platform availability is taken from wiki metadata where available. Historical version coverage is still being expanded, and missing platform/version metadata is shown as unspecified rather than guessed. Boss encounter summaries include concise summon/spawn notes and link to their wiki pages for verification.

## Data format

Each generated file in \`data/\` is a JSON array. Entries can contain:

- \`id\`, \`name\`, \`category\`, \`description\`
- \`platforms\`, \`versions\`
- \`stats\`
- \`summon\`, \`obtaining\`, \`recipes\`, \`drops\`
- \`sourceUrl\`, \`source\`
