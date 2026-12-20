# Footprint Dive: Product Specs (v0.1)

A daily climate-trivia game hosted on GitHub Pages. Players answer 7 open prompts about everyday activities, see the real carbon footprint of each answer, and grow a tree with every answer.

## 1. Goals
- Teach the relative carbon impact of everyday choices through a 2-minute daily ritual.
- Reward answers that are both uncommon and low-carbon.
- Be shareable (emoji grid) and fully static-hostable.

Non-goals (v1): accounts, payments, native apps, exact personal carbon accounting.

## 2. Core Loop
1. Player opens the site and sees today's Dive (same 7 prompts for everyone, keyed to the UTC date).
2. For each prompt (25 s timer): type an answer, with autocomplete from the item database.
3. Reveal: "Your answer: 2.1 kg CO2e. Typical answer: 6.4 kg." plus a short fact and the growth animation.
4. After prompt 7: final tree, carbon budget summary, and a shareable emoji grid.

## 3. Carbon Budget
- Each Dive has a budget of **10 kg CO2e** across the 7 prompts (the "daily budget"). Tunable in config.
- Each prompt normalizes to a defined functional unit (e.g., one dinner portion, one 10 km trip, one hour of heating) so answers are comparable.
- Budget bar: starts full, drains by each answer's kg CO2e. Staying under budget triggers a "Net Zero Hero" bonus.
- Reveal shows: player value, typical (median of the weighted answer distribution) value, and the difference.

## 4. Scoring: Rarest-and-Smartest Hybrid
For each answer:
- `rarity` r = 1 - (share of players giving that answer), range 0 to 1. Computed from a rarity table (see 7).
- `impact` s = 1 - clamp(kg / kg_cap, 0, 1), where kg_cap is the prompt's 95th-percentile footprint. Low carbon gives a value near 1.
- `points = round(100 * r^a * s^b)`, default a = 0.6, b = 1.0. Impact is a multiplier, so rare high-carbon answers (helicopter) score near 0 and common low-carbon answers score modestly.
- Unknown answers: matched by fuzzy/alias search. If no match, the player stays on the same prompt and can try again. The timer does not reset. Unmatched text is logged locally for the maintainer.

Tiers (total over 7 prompts, max 700):
| Score | Tier | Tree stage |
|---|---|---|
| 0-149 | Seedling | Sprout |
| 150-299 | Sapling | Young tree |
| 300-449 | Grove Keeper | Full canopy |
| 450-599 | Old Growth | Large tree with roots |
| 600+ | Ancient Giant | Huge glowing tree |

## 5. Tree Growth (Core Visual Goal)
- Each answer adds growth equal to its points: trunk height, branch count and leaf density scale with cumulative points.
- Each prompt maps to a branch (food, transport, home, shopping, waste, digital, wildcard). Strong answers produce a full branch with leaves. Weak answers produce a bare or wilted branch.
- Persistent layer: a "forest" page shows a tree per day completed (stored in localStorage), so the tree grows over weeks. Streaks add rings to the trunk.
- Implementation: SVG with parameterized branches (or Canvas), CSS transitions, `prefers-reduced-motion` respected.

## 6. Prompts and Content
- 7 prompts per day with fixed category slots: Food, Transport, Home energy, Shopping, Waste, Digital, Wildcard.
- Prompt format: `{ id, category, text, unit, kg_cap, accepted_items[] }`.
- Schedule: `data/schedule.json` maps date -> 7 prompt IDs. Pre-generate 90 days. Fallback: deterministic seeded shuffle by date if the date is missing.
- Everyone sees the same Dive: the date is read from UTC, not the local clock. Prevent replay: completed state saved in localStorage per date.

## 7. Static Architecture (GitHub Pages)
GitHub Pages serves only static files, so there is no server-side rarity count. Options:

| Approach | Pros | Cons |
|---|---|---|
| A. Precomputed rarity priors (v1, recommended) | Fully static, free, no privacy issues | Rarity is estimated, not live |
| B. Lightweight serverless counter (Cloudflare Worker + KV, or Supabase) | Real crowd rarity | Extra service, abuse and rate-limit handling |

v1 uses A: `data/rarity_priors.json` holds per-prompt answer weights, seeded from curated estimates and optionally from LLM-simulated answer distributions. v1.1 adds B: the client POSTs `{date, prompt_id, item_id}` anonymously, and a nightly GitHub Action recalculates `rarity.json` and commits it. The game blends priors and live counts (Bayesian smoothing) so early days still work.

Stack:
- Vanilla JS or Preact + Vite, built by a GitHub Actions workflow and deployed to the `gh-pages` branch.
- No runtime dependencies on third-party APIs. Search uses Fuse.js on a prebuilt item index.
- All logic client-side: scoring, state, share generation.

Repo layout:
```
/src            app code (ui, scoring, tree renderer)
/data           treevia.sqlite
/scripts        build_dataset.py (ETL), validate.py
/.github/workflows  build-deploy.yml, nightly-rarity.yml
/docs           SPECS.md, DATA_SOURCES.md
```

## 8. Data Layer
Sources (open, attributed in the footer and DATA_SOURCES.md):
- **Our World in Data** (CC BY): food GHG per kg and per serving, transport emissions per passenger-km, electricity carbon intensity.
- **Poore & Nemecek (2018, Science)**: food lifecycle emissions per kg across production systems, via the OWID release of the dataset.
- Additional open sources for non-food items: UK government (DESNZ/DEFRA) GHG conversion factors, which are published under the Open Government Licence, and Ember for grid intensity. Confirm each licence before bundling.

Item schema:
```json
{
  "id": "beef_herd",
  "label": "Beef (beef herd)",
  "aliases": ["steak", "burger", "beef"],
  "category": "food",
  "unit": "per 150 g serving",
  "kg_co2e": 9.9,
  "source": "poore_nemecek_2018",
  "source_url": "...",
  "confidence": "high|medium|low",
  "notes": "Includes land-use change"
}
```
ETL (`build_dataset.py`): ingest the source tables, convert to the prompt's functional unit (kg to serving, per-km to trip distance), attach source and confidence, and write `data/treevia.sqlite`. Every figure must have a source field. Items with low confidence show an "estimate" badge in the reveal.

Typical answer: weighted median of `kg_co2e` using the prompt's rarity priors.

Caveats shown in-app: figures are averages and vary by region and production method; the game is educational, not an audit.

## 9. UX and Visual Design
- **Dark mode only (v1).** Background #0B1410, surface #11201A.
- Green palette: primary #2ECC71, secondary #1E8E5A, accent lime #B6F36A, deep forest #0F3D2A, warning amber #F2C94C for high-carbon, muted red #E5645A only for over-budget.
- Contrast: WCAG AA minimum for text. Never rely on color alone (icons plus labels).
- Layout: mobile-first, single column. Top: carbon budget bar. Centre: prompt, input and timer ring. Bottom or side: the tree, always visible and growing.
- Typography: rounded sans (Inter or Nunito), large numerals for the kg reveal.
- Motion: leaves unfurl after each answer. Reduced-motion fallback is a fade.
- Accessibility: keyboard-first, ARIA live region for reveals, timer can be extended in settings (a "relaxed" mode with no timer).

Screens: Home (streak, today's status), Play, Reveal (per answer), Results (tree, tier, share), Forest (history), About/Data sources.

## 10. Shareable Emoji Grid
One row per prompt, with a tier emoji and a carbon indicator. Example:
```
Footprint Dive #42  Grove Keeper  412/700
Budget: 7.8 / 10 kg
🌱🌿  Food
🌳🌿  Transport
🌱     Home
🌲🌲  Shopping
🌳     Waste
🥀     Digital
🌲     Wildcard
```
- Tile scale: 🥀 (high carbon / 0 points), 🌱, 🌿, 🌳, 🌲 (top score).
- Copy to clipboard via the Web Share API with a clipboard fallback. Include the site URL. Do not reveal the answers (avoids spoilers).

## 11. Persistence and Privacy
- localStorage: today's answers, history, streak, settings.
- No cookies, no accounts and no PII. Analytics, if added, must be cookieless (e.g., GoatCounter) and disclosed.
- If the v1.1 counter is enabled, only `{date, prompt_id, item_id}` is sent, with no identifiers.

## 12. Edge Cases
- Gibberish or offensive input: reject without scoring, with a profanity filter on the free-text field. The player can try again.
- Unknown answers: stay on the same prompt so the player can try again. The timer keeps running.
- After a reveal, Enter advances to the next prompt.
- Timer expiry: counts as a skip (0 points, a bare branch).
- Timezone: Dive rollover at 00:00 UTC, with a countdown on the home screen.
- Offline: a service worker caches the app shell and data, and the Dive plays offline.
- Duplicate answers within a Dive are allowed but score 50% on repeats.

## 13. Success Metrics
- D1 and D7 return rate, streak length distribution.
- Dive completion rate (target above 80%).
- Share rate per completion (target above 15%).
- Unmatched-answer rate (target below 10%, used to grow the alias list).

## 14. Milestones
1. **M1 (week 1-2):** ETL, item database for 150 items, scoring engine with unit tests.
2. **M2 (week 3):** UI: play loop, timer, reveal, budget bar.
3. **M3 (week 4):** tree renderer, tiers, emoji share, localStorage.
4. **M4 (week 5):** 30 days of prompts, GitHub Actions deploy, PWA caching, accessibility pass.
5. **M5 (post-launch):** serverless rarity counter, forest history, city/grid-specific packs.

## 15. Risks
| Risk | Mitigation |
|---|---|
| Emission figures disputed | Show source and confidence per item, link to DATA_SOURCES.md |
| Cold-start rarity is inaccurate | Priors plus Bayesian blending with live counts |
| Free-text matching misses answers | Alias list, fuzzy match, log unmatched for review |
| Static hosting cannot stop cheating | Accept for v1, since the game has no prizes |
| Licence misuse | Attribution footer and per-source licence check before bundling |

## 16. Open Questions
- One fixed daily budget, or a budget that varies by day?
- Multiple-choice fallback for mobile, or free-text only?
- Region-specific footprints (US vs UK grid) in v1 or later?
