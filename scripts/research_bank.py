"""Import researched emission factors and turn everyday rows into playable answers.

Figures are copied from the bundled source files. Serving sizes and trip
distances are stated conversions, not new emission measurements.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"

AGRIBALYSE_URL = "https://data.ademe.fr/datasets/agribalyse-31-synthese"
DESNZ_URL = "https://www.gov.uk/government/publications/greenhouse-gas-reporting-conversion-factors-2025"
EPA_URL = "https://www.epa.gov/climateleadership/ghg-emission-factors-hub"
OWID_FOOD_URL = "https://ourworldindata.org/grapher/ghg-per-kg-poore"
OWID_TRAVEL_URL = "https://ourworldindata.org/grapher/carbon-footprint-travel-mode"
OWID_GRID_URL = "https://ourworldindata.org/grapher/carbon-intensity-electricity"

MILE_KM = 1.609344
SHORT_TON_KG = 907.18474

# Grams of product for one answer. Agribalyse publishes kg CO2e per kg.
SERVING_G = {
    "légumes": (80, "one vegetable serving", "side"),
    "fruits": (120, "one piece of fruit", "snack"),
    "fruits à coque et graines oléagineuses": (30, "one nut serving", "snack"),
    "légumineuses": (80, "one pulse serving", "side"),
    "pommes de terre et autres tubercules": (200, "one potato serving", "side"),
    "pâtes, riz et céréales": (75, "one grain serving", "side"),
    "pains et viennoiseries": (80, "one bread serving", "breakfast"),
    "céréales de petit-déjeuner et biscuits": (40, "one cereal or biscuit serving", "breakfast"),
    "viandes crues": (150, "one dinner portion", "dinner"),
    "viandes cuites": (150, "one dinner portion", "dinner"),
    "charcuteries": (40, "one serving of cured meat", "dinner"),
    "autres produits à base de viande": (150, "one dinner portion", "dinner"),
    "substituts de viande": (150, "one dinner portion", "dinner"),
    "substituts de charcuterie": (40, "one serving", "dinner"),
    "poissons crus": (150, "one dinner portion", "dinner"),
    "poissons cuits": (150, "one dinner portion", "dinner"),
    "produits à base de poissons et produits de la mer": (150, "one dinner portion", "dinner"),
    "mollusques et crustacés crus": (150, "one dinner portion", "dinner"),
    "mollusques et crustacés cuits": (150, "one dinner portion", "dinner"),
    "œufs": (100, "two eggs", "breakfast"),
    "laits": (200, "one glass", "drink"),
    "fromages": (40, "one cheese serving", "snack"),
    "produits laitiers frais et assimilés": (125, "one pot", "breakfast"),
    "crèmes et spécialités à base de crème": (30, "one spoon of cream", "snack"),
    "beurres": (10, "one spread", "snack"),
    "margarines": (10, "one spread", "snack"),
    "huiles et graisses végétales": (15, "one spoon of oil", "side"),
    "plats composés": (350, "one plate", "dinner"),
    "plats végétariens": (350, "one plate", "dinner"),
    "pizzas, tartes et crêpes salées": (300, "one plate", "dinner"),
    "sandwichs": (180, "one sandwich or burger", "dinner"),
    "soupes": (300, "one bowl", "dinner"),
    "salades composées et crudités": (250, "one salad", "dinner"),
    "feuilletées et autres entrées": (120, "one starter", "dinner"),
    "gâteaux et pâtisseries": (80, "one slice", "snack"),
    "desserts glacés": (80, "one scoop serving", "snack"),
    "glaces": (80, "one scoop serving", "snack"),
    "sorbets": (80, "one scoop serving", "snack"),
    "chocolats et produits à base de chocolat": (40, "one chocolate serving", "snack"),
    "confiseries non chocolatées": (30, "one sweet serving", "snack"),
    "confitures et assimilés": (20, "one spoon", "breakfast"),
    "sucres, miels et assimilés": (20, "one sweet serving", "snack"),
    "boissons sans alcool": (250, "one glass or cup", "drink"),
    "boisson alcoolisées": (250, "one glass", "drink"),
    "eaux": (250, "one glass", "drink"),
    "sauces": (30, "one spoon of sauce", "side"),
    "condiments": (15, "one spoon", "side"),
    "herbes": (5, "one pinch", "side"),
    "épices": (5, "one pinch", "side"),
    "sels": (2, "one pinch", "side"),
    "algues": (10, "one small serving", "side"),
    "aides culinaires": (10, "one small serving", "side"),
    "ingrédients divers": (20, "one small serving", "side"),
    "farines et pâtes à tarte": (80, "one baking serving", "side"),
    "autres matières grasses": (15, "one spoon", "side"),
    "huiles de poissons": (5, "one spoon", "side"),
}

SKIP_GROUPS = {
    "aliments infantiles",
    "laits et boissons infantiles",
    "denrées destinées à une alimentation particulière",
}

# Everyday names, attached only when that alias is still free.
CURATED_ALIASES = {
    "Croissant, butter, from bakery": ["croissant", "butter croissant"],
    "Beer, regular (4-5° alcohol)": ["beer", "lager", "pint of beer"],
    "Cheeseburger, from fast foods restaurant": ["cheeseburger", "cheese burger"],
    "Hamburger, from fast foods restaurant": ["hamburger", "beef burger fast food"],
    "Bread, French bread, baguette": ["baguette", "french bread"],
    "Salmon, grilled/pan-fried": ["grilled salmon", "salmon fillet"],
    "Chicken, breast, without skin, cooked": ["chicken breast", "grilled chicken breast"],
    "French fries or chips, frozen, deep-fried": ["french fries", "fries", "chips"],
    "Sushi or maki with seafood products": ["sushi", "maki"],
    "Hummus": ["hummus dip"],
    "Doughnut filled with jam": ["doughnut", "donut", "jam doughnut"],
    "Orange juice, reconstituted from a concentrate": ["orange juice carton"],
    "Pizza, cheese and tomato or Margherita pizza": ["margherita pizza"],
    "Veggie burger": ["veggie burger", "vegetarian burger"],
    "Fish burger, fast foods restaurant": ["fish burger"],
    "Chicken burger , fast foods restaurant": ["chicken burger"],
}


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def slug(value: str) -> str:
    cleaned = "".join(char.lower() if char.isalnum() else "_" for char in value)
    return "_".join(part for part in cleaned.split("_") if part)[:48]


def short_name(label: str) -> str:
    text = label.split(",")[0].split("(")[0].strip().lower()
    text = re.sub(r"\s+", " ", text)
    return text


def load_desnz_flat() -> list[dict]:
    try:
        import openpyxl
    except ImportError as error:
        raise SystemExit("openpyxl is required to read the DESNZ workbook") from error
    workbook = openpyxl.load_workbook(RAW / "desnz-2025-flat.xlsx", read_only=True, data_only=True)
    sheet = workbook["Factors by Category"]
    rows = []
    for row in sheet.iter_rows(min_row=7, values_only=True):
        if not row or not row[0]:
            continue
        rows.append(
            {
                "id": str(row[0]),
                "scope": row[1] or "",
                "level1": row[2] or "",
                "level2": row[3] or "",
                "level3": row[4] or "",
                "level4": row[5] or "",
                "column": row[6] or "",
                "uom": row[7] or "",
                "ghg": row[8] or "",
                "kg_co2e": row[9],
            }
        )
    workbook.close()
    return rows


def desnz_value(rows, **wanted) -> float:
    matches = []
    for row in rows:
        if row["ghg"] != "kg CO2e" or row["kg_co2e"] in (None, ""):
            continue
        if any(row[key] != value for key, value in wanted.items()):
            continue
        matches.append(row)
    if len(matches) != 1:
        raise SystemExit(f"Expected 1 DESNZ factor for {wanted}, found {len(matches)}")
    return float(matches[0]["kg_co2e"])


def load_epa_tables() -> tuple[list[dict], list[dict]]:
    try:
        import openpyxl
    except ImportError as error:
        raise SystemExit("openpyxl is required to read the EPA workbook") from error
    workbook = openpyxl.load_workbook(RAW / "epa-2025.xlsx", read_only=True, data_only=True)
    sheet = workbook["Emission Factors Hub"]
    waste = []
    travel = []
    mode = None
    for row in sheet.iter_rows(values_only=True):
        label = row[1] if len(row) > 1 else None
        if label == "Table 9":
            mode = "waste-header"
            continue
        if label == "Table 10":
            mode = "travel-header"
            continue
        if label == "Table 11":
            mode = None
            continue
        if mode == "waste-header" and row[2] == "Material":
            mode = "waste"
            continue
        if mode == "travel-header" and row[2] == "Vehicle Type":
            mode = "travel"
            continue
        if mode == "waste" and row[2] and row[2] != "Source:":
            if str(row[2]).startswith("Source"):
                mode = None
                continue
            waste.append(
                {
                    "name": str(row[2]).strip(),
                    "recycled": row[3],
                    "landfilled": row[4],
                    "combusted": row[5],
                    "composted": row[6],
                    "digested_dry": row[7],
                    "digested_wet": row[8],
                }
            )
        if mode == "travel" and row[2] and not str(row[2]).startswith("Source"):
            travel.append({"name": str(row[2]).strip(), "co2": row[3], "ch4_g": row[4], "n2o_g": row[5], "unit": row[6]})
        if mode == "travel" and row[2] and str(row[2]).startswith("Source"):
            mode = None
    workbook.close()
    return waste, travel


def epa_number(value):
    if value in (None, "", "NA"):
        return None
    return float(value)


def collect_factors() -> list[dict]:
    factors = []

    for row in read_csv(RAW / "agribalyse-31-synthese.csv"):
        climate = row.get("Changement climatique")
        if climate in (None, ""):
            continue
        factors.append(
            {
                "id": f"agribalyse:{row['Code AGB']}",
                "source_id": "agribalyse_31",
                "name": row["LCI Name"],
                "group_name": row["Sous-groupe d'aliment"],
                "unit": "kg CO2e per kg of product",
                "kg_co2e": float(climate),
                "notes": f"Agribalyse code {row['Code AGB']}. French name: {row['Nom du Produit en Français']}. DQR {row['DQR']}.",
            }
        )

    for row in load_desnz_flat():
        if row["ghg"] != "kg CO2e" or row["kg_co2e"] in (None, ""):
            continue
        name = " / ".join(part for part in (row["level1"], row["level2"], row["level3"], row["level4"], row["column"]) if part)
        factors.append(
            {
                "id": f"desnz:{row['id']}",
                "source_id": "desnz_2025",
                "name": name,
                "group_name": row["level1"],
                "unit": f"kg CO2e per {row['uom']}",
                "kg_co2e": float(row["kg_co2e"]),
                "notes": f"DESNZ 2025 flat file {row['id']}, {row['scope']}.",
            }
        )

    waste, travel = load_epa_tables()
    routes = (
        ("recycled", "recycled"),
        ("landfilled", "landfilled"),
        ("combusted", "combusted"),
        ("composted", "composted"),
        ("digested_dry", "anaerobically digested, dry"),
        ("digested_wet", "anaerobically digested, wet"),
    )
    for row in waste:
        for key, label in routes:
            value = epa_number(row[key])
            if value is None:
                continue
            factors.append(
                {
                    "id": f"epa:waste:{slug(row['name'])}:{key}",
                    "source_id": "epa_2025",
                    "name": f"{row['name']} ({label})",
                    "group_name": "Waste",
                    "unit": "metric tons CO2e per short ton",
                    "kg_co2e": value,
                    "notes": "EPA GHG Emission Factors Hub 2025, Table 9.",
                }
            )
    for row in travel:
        if row["co2"] in (None, ""):
            continue
        kg_per_mile = float(row["co2"]) + (float(row["ch4_g"]) / 1000.0) * 28 + (float(row["n2o_g"]) / 1000.0) * 265
        factors.append(
            {
                "id": f"epa:travel:{slug(row['name'])}",
                "source_id": "epa_2025",
                "name": row["name"],
                "group_name": "Travel",
                "unit": f"kg CO2e per {row['unit']}",
                "kg_co2e": kg_per_mile,
                "notes": "EPA GHG Emission Factors Hub 2025, Table 10. CO2, CH4, and N2O combined with AR5 GWPs from the same hub.",
            }
        )

    for row in read_csv(RAW / "owid-food-ghg-per-kg.csv"):
        factors.append(
            {
                "id": f"owid-food:{slug(row['Entity'])}",
                "source_id": "poore_nemecek_2018",
                "name": row["Entity"],
                "group_name": "Food",
                "unit": "kg CO2e per kg",
                "kg_co2e": float(row["Greenhouse gas emissions per kilogram"]),
                "notes": "Poore & Nemecek 2018 via Our World in Data.",
            }
        )
    for row in read_csv(RAW / "owid-travel-per-km.csv"):
        factors.append(
            {
                "id": f"owid-travel:{slug(row['Entity'])}",
                "source_id": "desnz_via_owid_travel",
                "name": row["Entity"],
                "group_name": "Travel",
                "unit": "kg CO2e per passenger-km",
                "kg_co2e": float(row["Transport emissions per kilometer traveled"]) / 1000.0,
                "notes": "Our World in Data travel chart, based on UK DESNZ factors.",
            }
        )
    grid_rows = read_csv(RAW / "owid-world-carbon-intensity.csv")
    latest = max(grid_rows, key=lambda row: int(row["Year"]))
    factors.append(
        {
            "id": "owid-grid:world",
            "source_id": "ember_via_owid",
            "name": f"World electricity carbon intensity {latest['Year']}",
            "group_name": "Electricity",
            "unit": "kg CO2e per kWh",
            "kg_co2e": float(latest["Carbon intensity"]) / 1000.0,
            "notes": "Ember via Our World in Data.",
        }
    )
    factors.extend(base_carbone_factors())
    return factors


BASE_CARBONE_URL = "https://data.ademe.fr/datasets/base-carboner"


def base_carbone_rows() -> list[dict]:
    path = RAW / "base-carbone.csv"
    if not path.exists():
        raise SystemExit(f"Missing {path}")
    with path.open(newline="", encoding="latin-1") as handle:
        return list(csv.DictReader(handle, delimiter=";"))


def base_carbone_total(row: dict):
    raw = (row.get("Total poste non décomposé") or "").replace(",", ".").strip()
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def base_carbone_factors() -> list[dict]:
    factors = []
    for row in base_carbone_rows():
        if row.get("Type Ligne") != "Elément":
            continue
        if not str(row.get("Statut de l'élément") or "").startswith("Valide"):
            continue
        if row.get("Type de l'élément") != "Facteur d'émission":
            continue
        total = base_carbone_total(row)
        if total is None:
            continue
        name = " / ".join(
            part for part in (
                row.get("Nom base anglais") or row.get("Nom base français"),
                row.get("Nom attribut anglais") or row.get("Nom attribut français"),
                row.get("Nom frontière anglais") or row.get("Nom frontière français"),
            ) if part
        )
        element_id = row["Identifiant de l'élément"]
        factors.append(
            {
                "id": f"base-carbone:{element_id}",
                "source_id": "base_carbone",
                "name": name,
                "group_name": row.get("Code de la catégorie") or "",
                "unit": row.get("Unité anglais") or row.get("Unité français") or "kg CO2e",
                "kg_co2e": total,
                "notes": f"ADEME Base Carbone {row["Identifiant de l'élément"]}. {row.get('Localisation géographique') or ''}".strip(),
            }
        )
    return factors


def add_researched_answers(items: list[dict], item_factory, round_kg) -> None:
    existing_ids = {entry["id"] for entry in items}
    used_aliases = set()
    for entry in items:
        used_aliases.add(entry["label"].lower())
        used_aliases.update(alias.lower() for alias in entry["aliases"])

    def claim(aliases: list[str]) -> list[str]:
        kept = []
        for alias in aliases:
            key = re.sub(r"\s+", " ", alias.lower()).strip()
            if len(key) < 3 or key in used_aliases:
                continue
            used_aliases.add(key)
            kept.append(key)
        return kept

    def add(entry: dict) -> None:
        if entry["id"] in existing_ids:
            raise SystemExit(f"Researched item duplicates {entry['id']}")
        entry["aliases"] = claim([entry["label"], *entry["aliases"]])
        if not entry["aliases"]:
            entry["aliases"] = [entry["id"].replace("_", " ")]
        existing_ids.add(entry["id"])
        items.append(entry)

    # Agribalyse foods that a player might type. Infant products stay in the factor table only.
    short_counts = {}
    agri_rows = []
    for row in read_csv(RAW / "agribalyse-31-synthese.csv"):
        if row["Groupe d'aliment"] in SKIP_GROUPS or row["Sous-groupe d'aliment"] not in SERVING_G:
            continue
        if row.get("Changement climatique") in (None, ""):
            continue
        climate = float(row["Changement climatique"])
        if climate < 0:
            continue
        agri_rows.append(row)
        key = short_name(row["LCI Name"])
        short_counts[key] = short_counts.get(key, 0) + 1

    for row in agri_rows:
        grams, unit, role = SERVING_G[row["Sous-groupe d'aliment"]]
        climate = float(row["Changement climatique"])
        label = row["LCI Name"].strip()
        aliases = [label]
        short = short_name(label)
        if short_counts.get(short) == 1:
            aliases.append(short)
        aliases.extend(CURATED_ALIASES.get(label, []))
        add(
            item_factory(
                id=f"agb_{row['Code AGB']}",
                label=label[:90],
                aliases=aliases,
                category="food",
                unit=f"{unit} ({grams} g)",
                kg_co2e=climate * grams / 1000.0,
                source="agribalyse_31",
                source_url=AGRIBALYSE_URL,
                confidence="medium",
                notes=(
                    f"Agribalyse 3.1 {climate} kg CO2e per kg × {grams} g. "
                    f"Code {row['Code AGB']}. French consumption average, Environmental Footprint climate indicator."
                ),
                fact=f"{label} is scored from the Agribalyse climate factor for food eaten in France, scaled to {unit}.",
                role=role,
            )
        )

    desnz = load_desnz_flat()

    def trip(item_id, label, aliases, kg_per_km, notes, fact, role="transport"):
        add(
            item_factory(
                id=item_id,
                label=label,
                aliases=aliases,
                category="transport",
                unit="one 10 km trip",
                kg_co2e=kg_per_km * 10,
                source="desnz_2025",
                source_url=DESNZ_URL,
                confidence="high",
                notes=notes,
                fact=fact,
                role=role,
            )
        )

    vehicles = [
        ("supermini_petrol", "Petrol supermini", ["supermini", "petrol supermini"], "Supermini", "Petrol"),
        ("supermini_diesel", "Diesel supermini", ["diesel supermini"], "Supermini", "Diesel"),
        ("mpv_petrol", "Petrol MPV", ["mpv", "people carrier"], "MPV", "Petrol"),
        ("suv_petrol", "Petrol SUV", ["suv", "petrol suv", "4x4"], "Dual purpose 4X4", "Petrol"),
        ("suv_diesel", "Diesel SUV", ["diesel suv"], "Dual purpose 4X4", "Diesel"),
        ("sports_petrol", "Petrol sports car", ["sports car"], "Sports", "Petrol"),
        ("luxury_petrol", "Petrol luxury car", ["luxury car"], "Luxury", "Petrol"),
        ("executive_diesel", "Diesel executive car", ["executive car"], "Executive", "Diesel"),
        ("cng_car", "CNG car", ["cng car", "gas car"], "Average car", "CNG"),
        ("lpg_car", "LPG car", ["lpg car"], "Average car", "LPG"),
    ]
    for item_id, label, aliases, level3, fuel in vehicles:
        level2 = "Cars (by size)" if level3 == "Average car" else "Cars (by market segment)"
        factor = desnz_value(desnz, level1="Passenger vehicles", level2=level2, level3=level3, column=fuel, uom="km")
        trip(
            item_id,
            label,
            aliases,
            factor,
            f"DESNZ 2025 {level3} {fuel} {factor} kg CO2e/km × 10 km.",
            f"A {label.lower()} is scored on the DESNZ passenger-vehicle factor for that size and fuel.",
        )

    ev = desnz_value(desnz, level1="UK electricity for EVs", level2="Cars (by size)", level3="Average car", column="Battery Electric Vehicle", uom="km")
    trip(
        "ev_average_desnz",
        "Average battery electric car",
        ["battery electric car", "average ev"],
        ev,
        f"DESNZ 2025 UK electricity for an average battery-electric car {ev} kg CO2e/km × 10 km. Tailpipe emissions are zero; this is the electricity factor.",
        "A battery electric car's trip score here is the UK electricity used to drive it.",
    )
    phev_fuel = desnz_value(desnz, level1="Passenger vehicles", level2="Cars (by size)", level3="Average car", column="Plug-in Hybrid Electric Vehicle", uom="km")
    phev_power = desnz_value(desnz, level1="UK electricity for EVs", level2="Cars (by size)", level3="Average car", column="Plug-in Hybrid Electric Vehicle", uom="km")
    trip(
        "phev_average_desnz",
        "Average plug-in hybrid car",
        ["average plug-in hybrid"],
        phev_fuel + phev_power,
        f"DESNZ 2025 average plug-in hybrid {phev_fuel} kg CO2e/km plus UK electricity {phev_power} kg CO2e/km, × 10 km.",
        "A plug-in hybrid score adds the fuel factor and the electricity factor published for that car.",
    )

    _, epa_travel = load_epa_tables()
    epa_by_name = {row["name"]: row for row in epa_travel}
    for item_id, label, aliases, name in (
        ("us_commuter_rail", "US commuter rail", ["commuter rail", "commuter train"], "Commuter Rail D"),
        ("us_air_short", "US short-haul flight", ["us short flight"], "Air Travel - Short Haul (< 300 miles)"),
        ("us_air_medium", "US medium-haul flight", ["us medium flight"], "Air Travel - Medium Haul (>= 300 miles, < 2300 miles)"),
        ("us_air_long", "US long-haul flight", ["us long flight"], "Air Travel - Long Haul (>= 2300 miles)"),
    ):
        row = epa_by_name[name]
        kg_per_mile = float(row["co2"]) + (float(row["ch4_g"]) / 1000.0) * 28 + (float(row["n2o_g"]) / 1000.0) * 265
        kg_per_km = kg_per_mile / MILE_KM
        add(
            item_factory(
                id=item_id,
                label=label,
                aliases=aliases,
                category="transport",
                unit="one 10 km trip",
                kg_co2e=kg_per_km * 10,
                source="epa_2025",
                source_url=EPA_URL,
                confidence="high",
                notes=f"EPA 2025 {name}: {kg_per_mile:.5f} kg CO2e per passenger-mile, converted to km, × 10 km.",
                fact=f"{label} uses the EPA distance factor, scaled to the same 10 km trip as the other travel answers.",
                role="transport",
            )
        )

    materials = [
        ("ldpe_bag", "LDPE plastic bag", ["ldpe bag", "bin liner"], "Plastics: LDPE and LLDPE (incl. forming)", 0.02, "one bag"),
        ("pet_tray", "PET plastic tray", ["plastic tray", "pet tray"], "Plastics: PET (incl. forming)", 0.03, "one tray"),
        ("polystyrene_cup", "Polystyrene cup", ["polystyrene cup", "foam cup"], "Plastics: PS (incl. forming)", 0.01, "one cup"),
        ("pvc_pack", "PVC packaging", ["pvc", "pvc packaging"], "Plastics: PVC (incl. forming)", 0.02, "one pack"),
        ("plastic_film", "Plastic film wrap", ["cling film", "plastic wrap", "plastic film"], "Plastics: average plastic film", 0.01, "one wrap"),
        ("steel_can_new", "New steel can", ["steel can"], "Metal: steel cans", 0.05, "one can"),
        ("scrap_metal", "Scrap metal item", ["scrap metal"], "Metal: scrap metal", 0.20, "200 g metal"),
        ("lithium_battery", "Lithium-ion battery", ["lithium battery", "li-ion battery"], "Batteries - Li ion", 0.05, "one small battery"),
        ("rubber_tyre", "Tyre", ["tyre", "tire"], "Tyres", 8.0, "one tyre"),
        ("wooden_board", "Wooden board", ["timber", "wooden board", "plank"], "Wood", 1.0, "1 kg wood"),
        ("brick", "Clay brick", ["brick", "clay brick"], "Bricks", 2.5, "one brick"),
    ]
    material_rows = {
        row["level3"]: row
        for row in desnz
        if row["level1"] == "Material use" and row["column"] == "Primary material production" and row["uom"] == "tonnes" and row["ghg"] == "kg CO2e" and row["kg_co2e"] not in (None, "")
    }
    for item_id, label, aliases, level3, mass_kg, unit in materials:
        factor = float(material_rows[level3]["kg_co2e"])
        add(
            item_factory(
                id=item_id,
                label=label,
                aliases=aliases,
                category="shopping",
                unit=unit,
                kg_co2e=factor * mass_kg / 1000.0,
                source="desnz_2025",
                source_url=DESNZ_URL,
                confidence="medium",
                notes=f"DESNZ 2025 primary material {level3}: {factor} kg CO2e/tonne × {mass_kg} kg.",
                fact=f"{label} is scored from the DESNZ material factor times a stated item mass.",
                role="shopping",
            )
        )

    waste_rows, _ = load_epa_tables()
    waste_by_name = {row["name"]: row for row in waste_rows}

    def epa_waste(item_id, label, aliases, material, route, mass_kg, unit, role):
        value = epa_number(waste_by_name[material][route])
        if value is None:
            raise SystemExit(f"EPA waste factor missing for {material} {route}")
        kg = value * (mass_kg / SHORT_TON_KG) * 1000.0
        add(
            item_factory(
                id=item_id,
                label=label,
                aliases=aliases,
                category="waste",
                unit=unit,
                kg_co2e=kg,
                source="epa_2025",
                source_url=EPA_URL,
                confidence="medium",
                notes=(
                    f"EPA 2025 Table 9, {material} {route}: {value} metric tons CO2e per short ton, "
                    f"scaled to {mass_kg} kg. Avoided production is not included."
                ),
                fact=f"{label} uses the EPA waste factor for that material and route.",
                role=role,
            )
        )

    epa_waste("epa_cardboard_recycle", "US recycle cardboard", ["recycle cardboard us", "us cardboard recycling"], "Corrugated Containers", "recycled", 0.30, "one box", "waste_paper")
    epa_waste("epa_cardboard_landfill", "US cardboard to landfill", ["landfill cardboard us"], "Corrugated Containers", "landfilled", 0.30, "one box", "waste_paper")
    epa_waste("epa_newspaper_recycle", "US recycle newspaper", ["recycle newspaper"], "Newspaper", "recycled", 0.20, "one newspaper", "waste_paper")
    epa_waste("epa_office_paper_landfill", "US office paper to landfill", ["landfill office paper"], "Office Paper", "landfilled", 0.20, "200 g paper", "waste_paper")
    epa_waste("epa_pet_recycle", "US recycle a PET bottle", ["recycle pet", "recycle plastic bottle"], "PET", "recycled", 0.03, "one bottle", "waste_plastic")
    epa_waste("epa_pet_landfill", "US PET bottle to landfill", ["landfill plastic bottle"], "PET", "landfilled", 0.03, "one bottle", "waste_plastic")
    epa_waste("epa_hdpe_recycle", "US recycle HDPE", ["recycle hdpe", "recycle milk bottle"], "HDPE", "recycled", 0.04, "one bottle", "waste_plastic")
    epa_waste("epa_steel_recycle", "US recycle a steel can", ["recycle steel can us"], "Steel Cans", "recycled", 0.05, "one can", "waste_can")
    epa_waste("epa_steel_landfill", "US steel can to landfill", ["landfill steel can"], "Steel Cans", "landfilled", 0.05, "one can", "waste_can")
    epa_waste("epa_bread_landfill", "US bread waste to landfill", ["landfill bread", "bin bread"], "Bread", "landfilled", 0.40, "400 g of food waste", "waste_food")
    epa_waste("epa_bread_compost", "US compost bread", ["compost bread"], "Bread", "composted", 0.40, "400 g of food waste", "waste_food")
    epa_waste("epa_veg_landfill", "US vegetable scraps to landfill", ["landfill vegetable scraps"], "Fruits and Vegetables", "landfilled", 0.40, "400 g of food waste", "waste_food")
    epa_waste("epa_veg_compost", "US compost vegetable scraps", ["compost vegetable scraps"], "Fruits and Vegetables", "composted", 0.40, "400 g of food waste", "waste_food")
    epa_waste("epa_electronics_recycle", "US recycle electronics", ["recycle electronics", "e-waste recycling"], "Mixed Electronics", "recycled", 0.30, "300 g small electrical", "waste_gadget")
    epa_waste("epa_electronics_landfill", "US electronics to landfill", ["landfill electronics"], "Mixed Electronics", "landfilled", 0.30, "300 g small electrical", "waste_gadget")
    epa_waste("epa_yard_compost", "US compost garden waste", ["compost garden waste", "compost leaves"], "Yard Trimmings", "composted", 1.0, "1 kg garden waste", "waste_bag")

    add_common_answers(items, item_factory, desnz, grid_kg=None)
    add_catalog_answers(items, item_factory, desnz)
    _ = round_kg


ICCT_CAR_URL = "https://theicct.org/wp-content/uploads/2025/07/ID-392-%E2%80%93-Life-cycle-GHG_report_final.pdf"
BICYCLE_URL = "https://link.springer.com/article/10.1007/s10668-024-05550-0"
LIGHTING_URL = "https://energysavingtrust.org.uk/advice/lighting/"
AIR_FRYER_URL = "https://www.which.co.uk/reviews/air-fryers/article/air-fryer-vs-oven-energy-cost-cooking-results-compared-aPpAt8D1Agy5"

# The same everyday word can name different answers on different prompts.
SHARED_ALIASES = {"car", "chips", "bike"}


def add_common_answers(items, item_factory, desnz, grid_kg=None) -> None:
    """Attach names people actually type, and add answers the first sources omitted."""
    by_id = {entry["id"]: entry for entry in items}
    world_grid = next((entry for entry in items if entry["id"] == "led_bulb"), None)
    grid = None
    if world_grid and "world grid intensity" in world_grid["notes"]:
        grid = float(world_grid["notes"].split("world grid intensity")[1].split("kg")[0].strip())

    def add(entry: dict) -> None:
        if entry["id"] in by_id:
            raise SystemExit(f"Common answer duplicates {entry['id']}")
        by_id[entry["id"]] = entry
        items.append(entry)

    def alias(item_id: str, *names: str, role: str | None = None) -> None:
        entry = by_id.get(item_id)
        if not entry:
            raise SystemExit(f"Cannot alias missing item {item_id}")
        entry["aliases"] = list(dict.fromkeys([*entry["aliases"], *names]))
        if role:
            entry["role"] = role

    alias("agb_18018", "cola", "coke", "soda", "coca-cola", role="drink")
    alias("agb_4004", "crisps", "potato crisps", "chips", "crisps packet", role="snack")
    alias("agb_32014", "cereal", "corn flakes", "cornflakes", "breakfast cereal", role="breakfast")
    alias("agb_18905", "oat milk", "oat drink", role="drink")
    alias("agb_18107", "almond milk", role="drink")
    alias("agb_2500", "smoothie", role="drink")
    alias("agb_18104", "hot chocolate", "cocoa", role="drink")
    alias("agb_23851", "waffle", "waffles", role="breakfast")
    alias("agb_26259", "coleslaw", role="side")
    alias("agb_18430", "bottled water", "mineral water", role="drink")
    alias("agb_9085", "noodles", "ramen", role="dinner")
    alias("agb_13004", "avocado", "avocado toast", role="breakfast")
    alias("potatoes", "mash", "mashed potato", "mashed potatoes")
    alias("other_fruit", "fruit")
    alias("console_tv", "playstation", "xbox", "ps5")
    alias("food_landfill", "trash", "garbage", "rubbish")
    alias("bin_landfill", "trash", "garbage", "dump")
    alias("book_new", "bookshop", "buy a book")
    alias("phone_scroll", "text", "texting", "message")
    alias("laptop_browse", "email", "mac")
    alias("line_dry", "hang dry")
    alias("agb_5001", "beer")
    alias("dark_chocolate", "chocolate")
    alias("wine", "wine")

    add(
        item_factory(
            id="new_petrol_car",
            label="New petrol car",
            aliases=["car", "buy a car", "new car"],
            category="shopping",
            unit="one car, manufacture and recycling",
            kg_co2e=7200,
            source="icct_2025",
            source_url=ICCT_CAR_URL,
            confidence="high",
            notes="ICCT 2025 EU passenger-car LCA, Table 1, citing Hill et al. 2020: 7.2 t CO2e to produce and recycle a gasoline car, excluding fuel use.",
            fact="Buying a petrol car is scored on manufacturing and recycling, not on one trip.",
            role="shopping",
        )
    )
    add(
        item_factory(
            id="new_electric_car",
            label="New electric car",
            aliases=["buy an electric car", "new ev"],
            category="shopping",
            unit="one car, manufacture, battery, and recycling",
            kg_co2e=10400,
            source="icct_2025",
            source_url=ICCT_CAR_URL,
            confidence="high",
            notes="ICCT 2025: 6.5 t CO2e to produce and recycle a battery-electric car, plus 3.9 t CO2e for a 53.4 kWh battery at 72.8 kg CO2e/kWh. Driving is not included.",
            fact="A new electric car carries a larger factory footprint than a petrol car, mostly because of the battery.",
            role="shopping",
        )
    )
    add(
        item_factory(
            id="new_bicycle",
            label="New bicycle",
            aliases=["bike", "buy a bike", "new bike", "bicycle"],
            category="shopping",
            unit="one bicycle, manufacture",
            kg_co2e=153.5,
            source="dolci_2024",
            source_url=BICYCLE_URL,
            confidence="medium",
            notes="Dolci et al. 2024: a bicycle made in China and sold in Europe is 141–166 kg CO2e. This uses the midpoint, 153.5 kg. Riding is not included.",
            fact="A new bicycle is far below a new car, and the score here is the factory footprint only.",
            role="shopping",
        )
    )

    petrol_van = desnz_value(desnz, level1="Delivery vehicles", level2="Vans", level3="Average (up to 3.5 tonnes)", column="Petrol", uom="km")
    diesel_van = desnz_value(desnz, level1="Delivery vehicles", level2="Vans", level3="Average (up to 3.5 tonnes)", column="Diesel", uom="km")
    for item_id, label, aliases, factor, fuel in (
        ("petrol_van", "Petrol van", ["van", "petrol van"], petrol_van, "petrol"),
        ("diesel_van", "Diesel van", ["diesel van"], diesel_van, "diesel"),
    ):
        add(
            item_factory(
                id=item_id,
                label=label,
                aliases=aliases,
                category="transport",
                unit="one 10 km trip",
                kg_co2e=factor * 10,
                source="desnz_2025",
                source_url=DESNZ_URL,
                confidence="high",
                notes=f"DESNZ 2025 average {fuel} van up to 3.5 tonnes: {factor} kg CO2e/km × 10 km.",
                fact=f"A {fuel} van is scored on the DESNZ delivery-vehicle factor for a 10 km trip.",
                role="transport",
            )
        )

    if grid is None:
        raise SystemExit("Could not read the world grid intensity used for lighting")
    for item_id, label, aliases, kwh, fact, notes in (
        (
            "halogen_bulb",
            "Halogen bulb",
            ["halogen", "halogen bulb"],
            0.042,
            "A halogen bulb uses more electricity than an LED for the same brightness.",
            "42 W for one hour, the Energy Saving Trust equivalent of a 60 W incandescent, × the world grid factor.",
        ),
        (
            "cfl_bulb",
            "Compact fluorescent bulb",
            ["cfl", "fluorescent", "energy saving bulb"],
            0.014,
            "A compact fluorescent bulb sits between a halogen and an LED.",
            "14 W for one hour, the Energy Saving Trust equivalent of a 60 W incandescent, × the world grid factor.",
        ),
        (
            "air_fryer",
            "Air fryer",
            ["air fryer", "airfryer"],
            0.54,
            "Which? measured less energy for an air fryer than for a full oven on the same roast chicken.",
            "Which? laboratory test: 0.54 kWh to cook a roast chicken in an air fryer, × the world grid factor.",
        ),
    ):
        add(
            item_factory(
                id=item_id,
                label=label,
                aliases=aliases,
                category="home" if item_id != "air_fryer" else "home",
                unit="one hour of lighting one room" if item_id.endswith("bulb") else "one cooking session",
                kg_co2e=kwh * grid,
                source="ember_via_owid" if item_id != "air_fryer" else "which_2024",
                source_url=LIGHTING_URL if item_id.endswith("bulb") else AIR_FRYER_URL,
                confidence="medium",
                notes=f"{notes} World grid {grid:.5f} kg CO2e/kWh.",
                fact=fact,
                role="light" if item_id.endswith("bulb") else "cook",
            )
        )


def catalog_label(row: dict) -> str:
    name = (row.get("Nom base anglais") or row.get("Nom base français") or "").strip()
    attribute = (row.get("Nom attribut anglais") or row.get("Nom attribut français") or "").strip()
    place = (row.get("Localisation géographique") or "").strip()
    label = name if not attribute else f"{name}, {attribute}"
    if place and place.lower() not in label.lower():
        label = f"{label} ({place})"
    return label[:90]


def waste_family(text: str) -> str | None:
    blob = text.lower()
    if any(word in blob for word in ("food", "bread", "beef", "poultry", "grain", "fruit", "vegetable", "dairy", "organic", "compost")):
        return "waste_food"
    if any(word in blob for word in ("paper", "book", "newspaper", "magazine", "cardboard", "office")):
        return "waste_paper"
    if any(word in blob for word in ("plastic", "pet", "hdpe", "ldpe", "lldpe", "poly")):
        return "waste_plastic"
    if "glass" in blob:
        return "waste_bottle"
    if any(word in blob for word in ("can", "aluminium", "aluminum", "steel can", "metal")):
        return "waste_can"
    if any(word in blob for word in ("cloth", "textile")):
        return "waste_clothes"
    if any(word in blob for word in ("weee", "electronic", "battery", "batteries", "computer", "display")):
        return "waste_gadget"
    if any(word in blob for word in ("household", "residual", "refuse", "msw", "mixed")):
        return "waste_bag"
    return None


WASTE_SCALE = {
    "waste_food": (0.40, "400 g of food waste"),
    "waste_paper": (0.20, "200 g paper"),
    "waste_plastic": (0.05, "50 g plastic"),
    "waste_bottle": (0.40, "one glass bottle"),
    "waste_can": (0.015, "one aluminium can"),
    "waste_clothes": (0.40, "400 g clothing"),
    "waste_gadget": (0.30, "300 g small electrical"),
    "waste_bag": (1.0, "1 kg household residual waste"),
}


def add_catalog_answers(items, item_factory, desnz) -> None:
    """Turn remaining published rows into answers a player can type."""
    existing = {entry["id"] for entry in items}

    def add(entry: dict) -> None:
        if entry["id"] in existing:
            return
        existing.add(entry["id"])
        items.append(entry)

    def trip_label(row: dict) -> str:
        parts = [row["level2"], row["level3"], row["level4"], row["column"]]
        return ", ".join(str(part) for part in parts if part)[:90]

    for row in desnz:
        if row["ghg"] != "kg CO2e" or row["kg_co2e"] in (None, ""):
            continue
        factor = float(row["kg_co2e"])
        if factor < 0:
            continue
        item_id = f"dx_{row['id']}"
        if row["level1"] in {"Passenger vehicles", "Delivery vehicles", "Business travel- land", "UK electricity for EVs"} and row["uom"] == "km":
            label = trip_label(row)
            add(item_factory(
                id=item_id, label=label, aliases=[label], category="transport", unit="one 10 km trip",
                kg_co2e=factor * 10, source="desnz_2025", source_url=DESNZ_URL, confidence="high",
                notes=f"DESNZ 2025 {row['level1']} {label}: {factor} kg CO2e/km × 10 km.",
                fact=f"{label} is scored from the DESNZ kilometre factor, scaled to a 10 km trip.",
                role="transport",
            ))
        elif row["level1"] == "Business travel- air" and row["uom"] == "passenger.km":
            label = trip_label(row)
            add(item_factory(
                id=item_id, label=label, aliases=[label], category="transport", unit="one 10 km trip",
                kg_co2e=factor * 10, source="desnz_2025", source_url=DESNZ_URL, confidence="high",
                notes=f"DESNZ 2025 flight {label}: {factor} kg CO2e/passenger.km × 10 km.",
                fact=f"{label} uses the DESNZ flight factor, scaled to the same 10 km as the other trips.",
                role="transport",
            ))
        elif row["level1"] == "Hotel stay" and row["uom"] == "Room per night":
            label = f"Hotel night, {row['level3'] or row['level2']}"
            add(item_factory(
                id=item_id, label=label[:90], aliases=[label, row["level3"] or ""], category="wildcard",
                unit="one hotel night", kg_co2e=factor, source="desnz_2025", source_url=DESNZ_URL, confidence="high",
                notes=f"DESNZ 2025 hotel stay {row['level3']}: {factor} kg CO2e per room per night.",
                fact=f"A hotel night in {row['level3']} uses the DESNZ room-night factor.",
                role="night",
            ))
        elif row["level1"] == "Fuels" and row["uom"] == "kWh (Net CV)":
            label = f"Heat with {row['level3'] or row['level2']}"
            add(item_factory(
                id=item_id, label=label[:90], aliases=[label], category="home", unit="one hour of space heating",
                kg_co2e=(2.5 / 0.85) * factor, source="desnz_2025", source_url=DESNZ_URL, confidence="medium",
                notes=f"Assumes 2.5 kWh useful heat and 85% efficiency. DESNZ {row['level3']} {factor} kg CO2e/kWh net CV.",
                fact=f"{label} uses the DESNZ fuel factor for one heated hour.",
                role="heat",
            ))
        elif row["level1"] == "Waste disposal" and row["uom"] == "tonnes":
            family = waste_family(" ".join(str(part) for part in (row["level2"], row["level3"], row["level4"]) if part))
            if not family:
                continue
            mass, unit = WASTE_SCALE[family]
            label = trip_label(row)
            add(item_factory(
                id=item_id, label=label, aliases=[label], category="waste", unit=unit,
                kg_co2e=factor * mass / 1000.0, source="desnz_2025", source_url=DESNZ_URL, confidence="high",
                notes=f"DESNZ 2025 waste {label}: {factor} kg CO2e/tonne × {mass} kg.",
                fact=f"{label} uses the DESNZ disposal factor, scaled to {unit}.",
                role=family,
            ))
        elif row["level1"] == "Material use" and row["column"] == "Primary material production" and row["uom"] == "tonnes":
            label = f"1 kg {row['level3'] or row['level2']}"
            add(item_factory(
                id=item_id, label=label[:90], aliases=[label, row["level3"] or ""], category="shopping", unit="1 kg",
                kg_co2e=factor / 1000.0, source="desnz_2025", source_url=DESNZ_URL, confidence="medium",
                notes=f"DESNZ 2025 primary material {row['level3']}: {factor} kg CO2e/tonne × 1 kg.",
                fact=f"{label} is one kilogram of that material, scored from the DESNZ production factor.",
                role="shopping",
            ))

    waste_rows, _ = load_epa_tables()
    routes = (
        ("recycled", "recycled"),
        ("landfilled", "landfilled"),
        ("combusted", "combusted"),
        ("composted", "composted"),
        ("digested_dry", "digested dry"),
        ("digested_wet", "digested wet"),
    )
    for row in waste_rows:
        family = waste_family(row["name"])
        if not family:
            family = "waste_bag"
        mass, unit = WASTE_SCALE[family]
        for key, route_label in routes:
            value = epa_number(row[key])
            if value is None or value < 0:
                continue
            label = f"US {row['name']}, {route_label}"
            add(item_factory(
                id=f"epa_{slug(row['name'])}_{key}", label=label[:90], aliases=[label], category="waste", unit=unit,
                kg_co2e=value * (mass / SHORT_TON_KG) * 1000.0, source="epa_2025", source_url=EPA_URL, confidence="medium",
                notes=f"EPA 2025 Table 9, {row['name']} {route_label}: {value} metric tons CO2e per short ton, scaled to {mass} kg.",
                fact=f"{label} uses the EPA waste factor, scaled to {unit}.",
                role=family,
            ))

    clothing_roles = (
        ("t-shirt", "clothing_top"),
        ("shirt", "clothing_top"),
        ("polo", "clothing_top"),
        ("sweater", "clothing_top"),
        ("sweat", "clothing_top"),
        ("dress", "clothing_top"),
        ("jeans", "clothing_trousers"),
        ("coat", "clothing_coat"),
        ("jacket", "clothing_coat"),
        ("polar", "clothing_coat"),
    )
    for row in base_carbone_rows():
        if row.get("Type Ligne") != "Elément" or not str(row.get("Statut de l'élément") or "").startswith("Valide"):
            continue
        if row.get("Type de l'élément") != "Facteur d'émission":
            continue
        total = base_carbone_total(row)
        if total is None or total < 0:
            continue
        category = row.get("Code de la catégorie") or ""
        unit = row.get("Unité anglais") or row.get("Unité français") or ""
        label = catalog_label(row)
        item_id = f"bc_{row["Identifiant de l'élément"]}"
        if category.startswith("Transport de personnes") and unit in {"kgCO2e/passager.km", "kgCO2e/passenger.km", "kgCO2e/km", "kgCO2e/vehicle.km"}:
            add(item_factory(
                id=item_id, label=label, aliases=[label], category="transport", unit="one 10 km trip",
                kg_co2e=total * 10, source="base_carbone", source_url=BASE_CARBONE_URL, confidence="medium",
                notes=f"ADEME Base Carbone {row["Identifiant de l'élément"]}: {total} {unit} × 10 km.",
                fact=f"{label} uses the Base Carbone travel factor, scaled to a 10 km trip.",
                role="transport",
            ))
        elif "Boissons" in category and "kg" in unit:
            add(item_factory(
                id=item_id, label=label, aliases=[label], category="food", unit="one glass or cup (250 g)",
                kg_co2e=total * 0.25, source="base_carbone", source_url=BASE_CARBONE_URL, confidence="medium",
                notes=f"ADEME Base Carbone {row["Identifiant de l'élément"]}: {total} kg CO2e/kg × 250 g.",
                fact=f"{label} is scored from the Base Carbone drink factor for one glass.",
                role="drink",
            ))
        elif category.startswith("Combustibles") and unit == "kgCO2e/kWh":
            heat_label = f"Heat with {label}"
            add(item_factory(
                id=item_id, label=heat_label[:90], aliases=[heat_label], category="home", unit="one hour of space heating",
                kg_co2e=(2.5 / 0.85) * total, source="base_carbone", source_url=BASE_CARBONE_URL, confidence="medium",
                notes=f"Assumes 2.5 kWh useful heat and 85% efficiency. Base Carbone {total} kg CO2e/kWh.",
                fact=f"{heat_label} uses the Base Carbone fuel factor for one heated hour.",
                role="heat",
            ))
        elif category.startswith("Electricité > Mix réseau") and unit == "kgCO2e/kWh":
            heat_label = f"Electric heating, {label}"
            add(item_factory(
                id=item_id, label=heat_label[:90], aliases=[heat_label], category="home", unit="one hour of space heating",
                kg_co2e=2.5 * total, source="base_carbone", source_url=BASE_CARBONE_URL, confidence="medium",
                notes=f"2.5 kWh of resistance heat × Base Carbone grid factor {total} kg CO2e/kWh.",
                fact=f"{heat_label} scores one hour of electric heat on that grid.",
                role="heat",
            ))
        elif category.startswith("Traitement des déchets") and "Archive" not in category and unit == "kgCO2e/ton of waste":
            family = waste_family(f"{label} {category}") or "waste_bag"
            mass, waste_unit = WASTE_SCALE[family]
            add(item_factory(
                id=item_id, label=label, aliases=[label], category="waste", unit=waste_unit,
                kg_co2e=total * mass / 1000.0, source="base_carbone", source_url=BASE_CARBONE_URL, confidence="medium",
                notes=f"ADEME Base Carbone {row["Identifiant de l'élément"]}: {total} kg CO2e/ton × {mass} kg.",
                fact=f"{label} uses the Base Carbone waste factor, scaled to {waste_unit}.",
                role=family,
            ))
        elif category.startswith("Achats de biens") and "agro-alimentaires" not in category and "agriculture" not in category and unit in {"kgCO2e/unit", "kgCO2e/device"}:
            role = "shopping"
            lowered = label.lower()
            for needle, clothing_role in clothing_roles:
                if lowered.startswith(needle) or f" {needle}" in lowered:
                    role = clothing_role
                    break
            if "informatique" in category.lower() or "électronique" in category.lower() or "electronique" in category.lower():
                role = "gadget"
            add(item_factory(
                id=item_id, label=label, aliases=[label], category="shopping", unit="one item",
                kg_co2e=total, source="base_carbone", source_url=BASE_CARBONE_URL, confidence="medium",
                notes=f"ADEME Base Carbone {row["Identifiant de l'élément"]}: {total} {unit}.",
                fact=f"{label} uses the Base Carbone factor for one item.",
                role=role,
            ))

    # Same appliance energy already used in the game, scored on each published grid mix.
    grid_uses = (
        ("grid_wash", "home", "Washing machine at 30°C", 0.4, 0.0, "one wash cycle"),
        ("grid_wash", "home", "Washing machine at 60°C", 1.0, 0.0, "one wash cycle"),
        ("grid_dry", "home", "Tumble dryer", 2.5, 0.0, "one load dried"),
        ("grid_boil", "home", "Kettle, one full boil", 0.11, 0.0, "one drink of boiled water"),
        ("grid_boil", "home", "Microwave, boiling water", 0.15, 0.0, "one drink of boiled water"),
        ("grid_body", "home", "Electric shower, 8 minutes", 1.2, 0.0, "one wash"),
        ("grid_cook", "home", "Oven", 2.0, 0.0, "one cooking session"),
        ("grid_cook", "home", "Microwave", 0.15, 0.0, "one cooking session"),
        ("grid_cook", "home", "Induction hob", 0.3, 0.0, "one cooking session"),
        ("light", "home", "LED bulb", 0.01, 0.0, "one hour of lighting one room"),
        ("light", "home", "Incandescent bulb", 0.06, 0.0, "one hour of lighting one room"),
        ("grid_screen", "home", "Television", 0.10, 0.0, "one hour of use"),
        ("grid_screen", "home", "Laptop", 0.05, 0.0, "one hour of use"),
        ("grid_screen", "home", "Desktop computer", 0.20, 0.0, "one hour of use"),
        ("grid_screen", "home", "Games console", 0.15, 0.0, "one hour of use"),
        ("grid_work", "digital", "Laptop", 0.05, 0.0, "one hour"),
        ("grid_work", "digital", "Desktop computer", 0.20, 0.0, "one hour"),
        ("grid_watch", "digital", "HD streaming on a TV", 0.12, 0.04, "one hour"),
        ("grid_watch", "digital", "Television", 0.10, 0.0, "one hour"),
        ("grid_play", "digital", "Games console", 0.15, 0.0, "one hour"),
        ("grid_call", "digital", "Phone call", 0.006, 0.01, "one hour"),
        ("grid_call", "digital", "Video call on a laptop", 0.06, 0.03, "one hour"),
        ("grid_read", "digital", "Reading on a phone", 0.006, 0.01, "one hour"),
        ("grid_read", "digital", "Reading on a laptop", 0.05, 0.0, "one hour"),
        ("grid_download", "digital", "Laptop browsing", 0.05, 0.01, "one hour"),
        ("grid_download", "digital", "HD streaming on a TV", 0.12, 0.04, "one hour"),
        ("grid_background", "digital", "Fridge-freezer, one hour", 1.0 / 24.0, 0.0, "one hour"),
        ("grid_background", "digital", "Television on standby", 0.005, 0.0, "one hour"),
        ("grid_background", "digital", "Router", 0.01, 0.0, "one hour"),
    )
    grids = []
    for row in base_carbone_rows():
        if row.get("Type Ligne") != "Elément" or not str(row.get("Statut de l'élément") or "").startswith("Valide"):
            continue
        category = row.get("Code de la catégorie") or ""
        unit = row.get("Unité anglais") or row.get("Unité français") or ""
        total = base_carbone_total(row)
        if not category.startswith("Electricité > Mix réseau") or unit != "kgCO2e/kWh" or total is None or total < 0:
            continue
        grids.append((row, total, catalog_label(row)))
    for role, item_category, activity, kwh, extra, unit in grid_uses:
        for row, factor, place in grids:
            label = f"{activity}, {place}"
            element_id = row["Identifiant de l'élément"]
            add(item_factory(
                id=f"grid_{role}_{slug(activity)}_{element_id}",
                label=label[:90],
                aliases=[label],
                category=item_category,
                unit=unit,
                kg_co2e=kwh * factor + extra,
                source="base_carbone",
                source_url=BASE_CARBONE_URL,
                confidence="medium",
                notes=(
                    f"{kwh:.4g} kWh × Base Carbone grid factor {factor} kg CO2e/kWh"
                    + (f", plus {extra} kg allowance" if extra else "")
                    + f". Grid row {element_id}."
                ),
                fact=f"{label} uses the same appliance energy as the world-grid answer, on this published grid mix.",
                role=role,
            ))


def widen_accepted(prompt_id: str, category: str, items: list[dict], accepted: list[str]) -> list[str]:
    chosen = list(accepted)
    seen = set(chosen)

    def take(predicate):
        for entry in items:
            if entry["id"] in seen:
                continue
            if predicate(entry):
                chosen.append(entry["id"])
                seen.add(entry["id"])

    if prompt_id == "food_drink":
        take(lambda entry: entry.get("role") == "drink")
    elif prompt_id == "food_breakfast":
        take(lambda entry: entry.get("role") == "breakfast")
    elif prompt_id in {"food_snack", "wild_treat"}:
        take(lambda entry: entry.get("role") == "snack")
    elif prompt_id == "food_side":
        take(lambda entry: entry.get("role") == "side")
    elif category == "food" or prompt_id in {"food_dinner_protein", "food_comfort", "food_lunch", "food_roast"}:
        take(lambda entry: entry["category"] == "food" and entry.get("role") != "drink")
    elif category == "transport" or prompt_id == "wild_extra_trip":
        take(lambda entry: entry["category"] == "transport")
    elif prompt_id in {"wild_parcel", "wild_gift"}:
        take(lambda entry: entry["category"] in {"shopping", "food"})
    elif prompt_id in {"waste_food", "wild_leftover"}:
        take(lambda entry: entry.get("role") == "waste_food")
    elif prompt_id == "waste_paper":
        take(lambda entry: entry.get("role") == "waste_paper")
    elif prompt_id == "waste_plastic":
        take(lambda entry: entry.get("role") == "waste_plastic")
    elif prompt_id == "waste_can":
        take(lambda entry: entry.get("role") == "waste_can")
    elif prompt_id == "waste_bottle":
        take(lambda entry: entry.get("role") == "waste_bottle")
    elif prompt_id == "waste_clothes":
        take(lambda entry: entry.get("role") == "waste_clothes")
    elif prompt_id == "waste_gadget":
        take(lambda entry: entry.get("role") == "waste_gadget")
    elif prompt_id == "waste_bag":
        take(lambda entry: entry.get("role") == "waste_bag")
    elif prompt_id == "shop_bag":
        take(lambda entry: entry["id"] in {"ldpe_bag", "plastic_film"})
    elif prompt_id == "shop_drink_pack":
        take(lambda entry: entry["id"] in {"pet_tray", "polystyrene_cup"})
    elif prompt_id == "shop_upgrade":
        take(lambda entry: entry.get("role") == "gadget" or entry["id"] == "lithium_battery")
    elif prompt_id == "shop_top":
        take(lambda entry: entry.get("role") == "clothing_top")
    elif prompt_id == "shop_trousers":
        take(lambda entry: entry.get("role") == "clothing_trousers")
    elif prompt_id == "shop_coat":
        take(lambda entry: entry.get("role") == "clothing_coat")
    elif prompt_id in {"home_heat_hour", "wild_heat_or_layer"}:
        take(lambda entry: entry.get("role") == "heat")
    elif prompt_id == "wild_night":
        take(lambda entry: entry.get("role") == "night")
    elif prompt_id == "home_light":
        take(lambda entry: entry.get("role") == "light")
    elif prompt_id == "home_cook":
        take(lambda entry: entry.get("role") in {"cook", "grid_cook"})
    elif prompt_id == "home_laundry_wash":
        take(lambda entry: entry.get("role") == "grid_wash")
    elif prompt_id == "home_laundry_dry":
        take(lambda entry: entry.get("role") == "grid_dry")
    elif prompt_id == "home_hot_drink":
        take(lambda entry: entry.get("role") == "grid_boil")
    elif prompt_id == "home_wash_body":
        take(lambda entry: entry.get("role") == "grid_body")
    elif prompt_id == "home_evening_screen":
        take(lambda entry: entry.get("role") == "grid_screen" or entry["id"] in {"phone_scroll", "stream_phone"})
    elif prompt_id == "digital_play":
        take(lambda entry: entry.get("role") == "grid_play" or entry["id"] == "offline_evening")
    elif prompt_id == "digital_background":
        take(lambda entry: entry.get("role") == "grid_background" or entry["id"] in {"fridge_day", "games_console"})
    elif prompt_id == "digital_work":
        take(lambda entry: entry.get("role") == "grid_work")
    elif prompt_id in {"digital_watch", "digital_evening"}:
        take(lambda entry: entry.get("role") == "grid_watch")
    elif prompt_id == "digital_call":
        take(lambda entry: entry.get("role") == "grid_call")
    elif prompt_id == "digital_read":
        take(lambda entry: entry.get("role") == "grid_read")
    elif prompt_id == "digital_download":
        take(lambda entry: entry.get("role") == "grid_download")
    elif prompt_id == "wild_screen_off":
        take(lambda entry: entry.get("role") in {"grid_background", "grid_screen"})
    elif prompt_id == "food_breakfast":
        take(lambda entry: entry["id"] in {"other_fruit", "agb_13004"})
    elif prompt_id == "wild_gift":
        take(lambda entry: entry["id"] in {"dark_chocolate", "wine", "new_bicycle"})
    elif prompt_id == "wild_treat":
        take(lambda entry: entry["id"] in {"agb_5001", "agb_18020", "agb_4004"})
    return chosen
