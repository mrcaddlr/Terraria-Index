# Terraria Index

A compact, dark, searchable Terraria reference built for GitHub Pages.

## Deployment
This repository deploys through GitHub Actions. Pushes to `main` trigger the Pages workflow. In **Settings → Pages**, choose **GitHub Actions** as the deployment source.

## Local preview
From the repository root, run a static server:

```sh
python3 -m http.server 8000
```

Open http://localhost:8000.

## Data format
Each file in `data/` is a JSON array. Entries use stable string IDs and can contain:

- `name`, `category`, `description`, `symbol`
- `platforms`, `versions`
- `stats` (object of display labels and values)
- `obtaining`, `recipes`, `drops`, `related`

## Current status
The first interface and JSON-loading foundation are committed. A handful of example records are included to exercise the UI. The full Terraria catalogue, platform/version differences, sprites, source attribution, and data validation are **not populated yet**.

Keep provenance and license information for imported datasets. Game sprites, wiki prose, and factual datasets can have different licensing terms. This is an unofficial fan project and is not affiliated with Re-Logic.
