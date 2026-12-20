# Data sources

Treevia stores researched factors and playable answers in `data/treevia.sqlite`. Every item has a `source`, `source_url`, `confidence`, and `notes` field. The `factors` table keeps the published scores the answers are converted from. Rebuild with `python3 scripts/build_dataset.py`.

## Licences checked before bundling

| Source | What we use | Licence | Bundled as |
|---|---|---|---|
| Poore & Nemecek (2018), via Our World in Data | Greenhouse gas emissions per kilogram of food | CC BY 4.0 (OWID) | Per-serving conversions in the SQLite `items` table; raw table in `data/raw/owid-food-ghg-per-kg.csv` |
| Agribalyse 3.1, ADEME | Climate change indicator for foods eaten in France, kg CO2e per kg | Licence Ouverte | `data/raw/agribalyse-31-synthese.csv`; playable servings in SQLite |
| Our World in Data travel chart | Passenger-km factors derived from UK DESNZ | CC BY 4.0 | `data/raw/owid-travel-per-km.csv` |
| Ember, via Our World in Data | World carbon intensity of electricity | CC BY 4.0 | Latest world year from `data/raw/owid-world-carbon-intensity.csv` |
| UK DESNZ GHG conversion factors 2025 | Fuels, waste disposal, material use, hotels, some vehicle factors | Open Government Licence v3.0 | Full flat file `data/raw/desnz-2025-flat.xlsx`; selected rows also in `data/raw/desnz-2025-selected.csv` |
| Poore & Nemecek (2018), via Our World in Data | Greenhouse gas emissions per 100 g protein | CC BY 4.0 (OWID) | Cross-check note on food items; raw table in `data/raw/owid-food-ghg-per-100g-protein.csv` |
| US EPA GHG Emission Factors Hub 2025 | US passenger travel, eGRID electricity, and WARM-based waste factors | US government work | Workbook `data/raw/epa-2025.xlsx`; selected rows also in `data/raw/epa-2025-selected.csv` |

Our World in Data material is used under CC BY. Credit: Poore & Nemecek (2018), Ember, and Hannah Ritchie's travel article, published by Our World in Data.

DESNZ material is used under the Open Government Licence v3.0. Contains public sector information licensed under the Open Government Licence v3.0.

Agribalyse figures are ADEME open data under the Licence Ouverte. Playable food answers scale the published kg CO2e per kg by a stated serving weight. Those figures describe food eaten in France.

EPA Emission Factors Hub figures are US government work. Travel factors are converted from miles to kilometres, and CO2, CH4, and N2O are combined with the AR5 global warming potentials printed in the same hub. Waste factors are scaled from metric tons of CO2e per short ton.

## Functional units

Prompts compare answers on one unit, for example one dinner portion, one 10 km trip, or one hour of heating.

- Food servings convert the per-kilogram Poore & Nemecek figure by a stated gram weight. Composite plates add ingredient footprints and are marked medium confidence.
- Travel answers scale the per-kilometre factor to 10 km. Car-share answers split a DESNZ vehicle-km factor across occupants.
- Home heating assumes 2.5 kWh of useful heat for one evening hour. Most electricity answers use the world grid intensity. The US grid heating answer uses the EPA eGRID national average.
- Shopping uses DESNZ material factors times a stated item mass. Footwear uses the clothing factor as a proxy and is marked low confidence.
- Waste uses DESNZ disposal factors scaled to a household amount. Those recycling factors mainly cover collection; landfill factors include methane.

## Estimates

Some answers players will type are not in the official tables: helicopter, refurbished phones, repaired clothes, and several digital sessions. Those items are marked `confidence: low` and show an Estimate badge in the reveal. They are teaching comparisons, not inventory-grade LCAs.

## Caveats

Figures are averages. They vary by region, production system, occupancy, and grid mix. The game does not measure a player's real footprint.
