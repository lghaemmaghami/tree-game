# Treevia

Treevia is tree plus trivia: a daily climate game. Answer seven prompts about everyday choices, see the carbon footprint of each answer, and grow a tree as tall as you can.

Everyone gets the same round for a UTC date. Progress stays in the browser. There are no accounts and no cookies.

## Play locally

```bash
npm install
npm run dev
```

The answers and scores live in `data/treevia.sqlite`. Rebuild that database from the researched source tables:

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
- Answers are matched case-insensitively, and close typos are accepted.
- If an answer is not in the database, you can try again. The timer keeps running.
- After a footprint is revealed, press Enter or Next to continue.
- Answers, aliases, prompts, and scores are stored in a SQLite database and read in the browser.
- Rarity uses curated priors in this version, because GitHub Pages has no server.
- A finished round can be shared as an emoji grid that does not reveal the answers.

## Defaults

- There is no daily carbon budget. Height comes from the score.
- Answers are typed in. The game does not show a list of choices.
- Footprints are global averages, with US EPA factors added for some travel, waste, and heating answers. Region packs are left for later.

## Hosting

The production build is static. `.github/workflows/build-deploy.yml` tests the project and deploys `dist` to GitHub Pages from `main`. In the repository settings, set Pages to GitHub Actions.

Sources and licences are listed in [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md). The original product spec is in [docs/SPECS.md](docs/SPECS.md).
