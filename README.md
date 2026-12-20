# Footprint Dive

A daily climate-trivia game. Answer seven prompts about everyday choices, see the carbon footprint of each answer, and grow a tree.

Everyone gets the same Dive for a UTC date. Progress stays in the browser. There are no accounts and no cookies.

## Play locally

```bash
npm install
npm run dev
```

Rebuild the item database from the raw tables:

```bash
python3 scripts/build_dataset.py
python3 scripts/validate.py
npm test
npm run build
```

## Rules in brief

- Seven prompts: food, transport, home, shopping, waste, digital, wildcard.
- The goal is to grow the tree as tall as possible. Score runs from 0 to 700.
- Each answer scores up to 100 from rarity and carbon impact. Rare high-carbon answers score near zero.
- Rarity uses curated priors in this version, because GitHub Pages has no server.
- A finished Dive can be shared as an emoji grid that does not reveal the answers.

## Defaults chosen for the open questions

- There is no daily carbon budget. Height comes from the score.
- Answers are free text, with suggestions you can tap.
- Footprints are global averages. Region packs are left for later.

## Hosting

The production build is static. `.github/workflows/build-deploy.yml` tests the project and deploys `dist` to GitHub Pages from `main`. In the repository settings, set Pages to GitHub Actions.

Sources and licences are listed in [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md). The product spec is in [docs/SPECS.md](docs/SPECS.md).
