#!/usr/bin/env python3
"""Build Treevia static datasets from open source tables.

Reads CSVs in data/raw and writes:
  data/items.json, aliases.json, prompts.json, schedule.json, rarity_priors.json
"""

from __future__ import annotations

import csv
import json
import math
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data"

OWID_FOOD_URL = "https://ourworldindata.org/grapher/ghg-per-kg-poore"
OWID_TRAVEL_URL = "https://ourworldindata.org/grapher/carbon-footprint-travel-mode"
OWID_GRID_URL = "https://ourworldindata.org/grapher/carbon-intensity-electricity"
OWID_PROTEIN_URL = "https://ourworldindata.org/grapher/ghg-per-protein-poore"
DESNZ_URL = "https://www.gov.uk/government/publications/greenhouse-gas-reporting-conversion-factors-2025"
EPA_URL = "https://www.epa.gov/climateleadership/ghg-emission-factors-hub"
MILE_KM = 1.609344
SHORT_TON_KG = 907.18474

SCHEDULE_START = date(2026, 12, 20)
SCHEDULE_DAYS = 90
CATEGORIES = ["food", "transport", "home", "shopping", "waste", "digital", "wildcard"]

# Typical edible serving used to convert Poore & Nemecek per-kg figures
# into one dinner / snack / drink portion. Grams are of the product as sold.
FOOD_SERVINGS = {
    "Apples": ("apple", "Apple", ["apples", "apple"], 120, "one piece of fruit"),
    "Bananas": ("banana", "Banana", ["bananas", "banana"], 120, "one piece of fruit"),
    "Barley": ("barley", "Barley", ["pearl barley", "barley"], 75, "one grain serving"),
    "Beef (beef herd)": ("beef_herd", "Beef (beef herd)", ["steak", "beef", "beef burger patty", "roast beef"], 150, "one dinner portion"),
    "Beef (dairy herd)": ("beef_dairy", "Beef (dairy herd)", ["dairy beef", "beef mince"], 150, "one dinner portion"),
    "Beet Sugar": ("beet_sugar", "Beet sugar", ["sugar", "beet sugar"], 20, "one sweet serving"),
    "Berries & Grapes": ("berries", "Berries and grapes", ["berries", "grapes", "strawberries", "blueberries"], 100, "one fruit serving"),
    "Brassicas": ("brassicas", "Cabbage and broccoli", ["broccoli", "cabbage", "kale", "cauliflower", "brassicas"], 80, "one vegetable serving"),
    "Cane Sugar": ("cane_sugar", "Cane sugar", ["cane sugar"], 20, "one sweet serving"),
    "Cassava": ("cassava", "Cassava", ["cassava", "yuca"], 150, "one dinner portion"),
    "Cheese": ("cheese", "Cheese", ["cheese", "cheddar", "mozzarella"], 40, "one cheese serving"),
    "Citrus Fruit": ("citrus", "Citrus fruit", ["orange", "lemon", "citrus", "grapefruit"], 130, "one piece of fruit"),
    "Coffee": ("coffee", "Coffee", ["coffee", "espresso", "latte coffee"], 15, "one coffee serving of beans"),
    "Dark Chocolate": ("dark_chocolate", "Dark chocolate", ["chocolate", "dark chocolate", "cocoa"], 40, "one chocolate serving"),
    "Eggs": ("eggs", "Eggs", ["egg", "eggs", "omelette"], 100, "two eggs"),
    "Fish (farmed)": ("fish_farmed", "Farmed fish", ["fish", "salmon", "farmed fish", "trout"], 150, "one dinner portion"),
    "Groundnuts": ("groundnuts", "Groundnuts", ["peanuts", "groundnuts", "peanut butter"], 30, "one nut serving"),
    "Lamb & Mutton": ("lamb", "Lamb and mutton", ["lamb", "mutton", "lamb chop"], 150, "one dinner portion"),
    "Maize": ("maize", "Maize", ["corn", "maize", "sweetcorn"], 80, "one grain serving"),
    "Milk": ("milk", "Cow's milk", ["milk", "cow milk", "dairy milk", "whole milk"], 200, "one glass"),
    "Nuts": ("nuts", "Nuts", ["nuts", "almonds", "walnuts", "cashews"], 30, "one nut serving"),
    "Oatmeal": ("oatmeal", "Oatmeal", ["oats", "oatmeal", "porridge"], 40, "one bowl of dry oats"),
    "Onions & Leeks": ("onions", "Onions and leeks", ["onion", "onions", "leek", "leeks"], 80, "one vegetable serving"),
    "Other Fruit": ("other_fruit", "Other fruit", ["fruit", "pear", "peach", "mango"], 120, "one piece of fruit"),
    "Other Pulses": ("pulses", "Pulses", ["beans", "lentils", "chickpeas", "pulses"], 80, "one pulse serving"),
    "Other Vegetables": ("other_vegetables", "Other vegetables", ["vegetables", "salad", "peppers", "courgette", "zucchini"], 80, "one vegetable serving"),
    "Peas": ("peas", "Peas", ["peas", "pea"], 80, "one vegetable serving"),
    "Pig Meat": ("pig_meat", "Pig meat", ["pork", "bacon", "ham", "sausage", "pig"], 150, "one dinner portion"),
    "Potatoes": ("potatoes", "Potatoes", ["potato", "potatoes", "chips", "fries"], 200, "one potato serving"),
    "Poultry Meat": ("poultry", "Poultry", ["chicken", "turkey", "poultry", "chicken breast"], 150, "one dinner portion"),
    "Prawns (farmed)": ("prawns", "Farmed prawns", ["prawns", "shrimp", "prawn"], 150, "one dinner portion"),
    "Rice": ("rice", "Rice", ["rice", "white rice", "brown rice"], 75, "one dry rice serving"),
    "Root Vegetables": ("root_veg", "Root vegetables", ["carrot", "carrots", "beetroot", "parsnip", "roots"], 80, "one vegetable serving"),
    "Soy milk": ("soy_milk", "Soy milk", ["soy milk", "soya milk", "plant milk"], 200, "one glass"),
    "Tofu": ("tofu", "Tofu", ["tofu", "bean curd"], 150, "one dinner portion"),
    "Tomatoes": ("tomatoes", "Tomatoes", ["tomato", "tomatoes"], 80, "one vegetable serving"),
    "Wheat & Rye": ("wheat", "Wheat and rye", ["bread", "wheat", "pasta", "toast", "rye"], 80, "one bread or pasta serving"),
    "Wine": ("wine", "Wine", ["wine", "red wine", "white wine"], 175, "one glass"),
}

FOOD_FACTS = {
    "beef_herd": "Beef from a dedicated beef herd is among the most greenhouse-gas intensive foods, partly because of methane and land use.",
    "beef_dairy": "Beef from dairy herds shares the cow's footprint with milk, so each kilo is usually lower than beef-herd beef.",
    "lamb": "Lamb and mutton are ruminant meats, so methane is a large part of the footprint.",
    "cheese": "Cheese concentrates milk, so a small serving can outweigh a much larger vegetable portion.",
    "poultry": "Chicken is usually far lower-carbon than beef or lamb for the same dinner portion.",
    "pig_meat": "Pork sits between poultry and ruminant meat in most lifecycle studies.",
    "tofu": "Tofu delivers protein with a fraction of the footprint of ruminant meat.",
    "pulses": "Beans, lentils and chickpeas are among the lowest-carbon ways to put protein on a plate.",
    "rice": "Flooded rice paddies emit methane, so rice is higher-carbon than many other staples.",
    "milk": "A glass of cow's milk is modest next to cheese, but higher than most plant drinks.",
    "soy_milk": "Soy milk is typically much lower-carbon than cow's milk per glass.",
    "dark_chocolate": "Cocoa can be land-intensive, so a small chocolate serving can rival a meat side.",
    "coffee": "Most of coffee's footprint sits in farming and processing, even though the serving is small.",
    "prawns": "Farmed prawns are often higher-carbon than many finfish because of feed and pond management.",
    "oatmeal": "Oats are a low-carbon staple for breakfast or a side.",
    "potatoes": "Potatoes are a low-carbon staple, even as a generous dinner portion.",
    "nuts": "Most nuts have a low footprint per kilo; almonds can be higher where irrigation is intensive.",
}


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def load_desnz() -> list[dict]:
    return read_csv(RAW / "desnz-2025-selected.csv")


def desnz_factor(rows, *, level1, level2=None, level3=None, column=None, uom=None) -> float:
    matches = []
    for row in rows:
        if row["level1"] != level1:
            continue
        if level2 is not None and row["level2"] != level2:
            continue
        if level3 is not None and row["level3"] != level3:
            continue
        if column is not None and row["column_text"] != column:
            continue
        if uom is not None and row["uom"] != uom:
            continue
        matches.append(row)
    if len(matches) != 1:
        raise SystemExit(
            f"Expected 1 DESNZ row for {level1=} {level2=} {level3=} {column=} {uom=}, found {len(matches)}"
        )
    return float(matches[0]["kg_co2e"])


def round_kg(value: float) -> float:
    if value == 0:
        return 0.0
    if abs(value) < 0.01:
        return round(value, 4)
    if abs(value) < 1:
        return round(value, 3)
    return round(value, 2)


def item(**kwargs) -> dict:
    required = ["id", "label", "aliases", "category", "unit", "kg_co2e", "source", "source_url", "confidence"]
    for key in required:
        if key not in kwargs:
            raise SystemExit(f"Item missing {key}: {kwargs}")
    kwargs["kg_co2e"] = round_kg(float(kwargs["kg_co2e"]))
    kwargs.setdefault("notes", "")
    kwargs.setdefault("fact", "")
    return kwargs


def load_epa() -> dict[str, dict]:
    return {row["name"]: row for row in read_csv(RAW / "epa-2025-selected.csv")}


def epa_travel_kg_per_km(row: dict) -> float:
    # EPA Table 10 lists CO2 in kg and CH4/N2O in grams. Convert with AR5 GWPs from the same hub.
    kg_per_mile = float(row["co2"]) + (float(row["ch4_g"]) / 1000.0) * 28 + (float(row["n2o_g"]) / 1000.0) * 265
    return kg_per_mile / MILE_KM


def epa_electricity_kg_per_kwh(row: dict) -> float:
    lb_per_mwh = float(row["co2"]) + float(row["ch4_g"]) * 28 + float(row["n2o_g"]) * 265
    return (lb_per_mwh / 2.2046226218) / 1000.0


def epa_waste_kg(row: dict, kg_material: float) -> float:
    # Table 9 is metric tons CO2e per short ton of material. Convert to kg CO2e.
    return float(row["co2"]) * (kg_material / SHORT_TON_KG) * 1000.0


def world_grid_kg_per_kwh() -> tuple[float, str]:
    rows = read_csv(RAW / "owid-world-carbon-intensity.csv")
    latest = max(rows, key=lambda row: int(row["Year"]))
    grams = float(latest["Carbon intensity"])
    return grams / 1000.0, latest["Year"]


def build_food_items() -> list[dict]:
    rows = {row["Entity"]: row for row in read_csv(RAW / "owid-food-ghg-per-kg.csv")}
    items = []
    per_kg = {}
    for entity, meta in FOOD_SERVINGS.items():
        item_id, label, aliases, grams, portion = meta
        if entity not in rows:
            raise SystemExit(f"Missing food row {entity}")
        kg_per_kg = float(rows[entity]["Greenhouse gas emissions per kilogram"])
        per_kg[item_id] = kg_per_kg
        kg = kg_per_kg * grams / 1000.0
        items.append(
            item(
                id=item_id,
                label=label,
                aliases=aliases,
                category="food",
                unit=f"per {portion} ({grams} g)",
                kg_co2e=kg,
                source="poore_nemecek_2018",
                source_url=OWID_FOOD_URL,
                confidence="high",
                notes=f"Poore & Nemecek (2018) via Our World in Data: {kg_per_kg} kg CO2e/kg × {grams} g. Includes land-use change where reported.",
                fact=FOOD_FACTS.get(item_id, f"{label} is scored for {portion.lower()}, so answers stay comparable."),
                grams=grams,
                kg_co2e_per_kg=kg_per_kg,
            )
        )

    def composed(item_id, label, aliases, parts, fact, unit="one dinner plate"):
        kg = 0.0
        notes = []
        for part_id, grams in parts:
            kg += per_kg[part_id] * grams / 1000.0
            notes.append(f"{grams} g {part_id}")
        return item(
            id=item_id,
            label=label,
            aliases=aliases,
            category="food",
            unit=unit,
            kg_co2e=kg,
            source="poore_nemecek_2018",
            source_url=OWID_FOOD_URL,
            confidence="medium",
            notes="Composed from Poore & Nemecek ingredient footprints: " + ", ".join(notes) + ". Estimate, not a branded product LCA.",
            fact=fact,
        )

    items.extend(
        [
            composed("beef_burger", "Beef burger", ["burger", "hamburger", "beefburger"], [("beef_herd", 100), ("wheat", 60), ("cheese", 20), ("tomatoes", 20)], "A beef burger stacks a ruminant patty with bread and often cheese."),
            composed("chicken_sandwich", "Chicken sandwich", ["chicken sandwich", "chicken wrap"], [("poultry", 80), ("wheat", 60), ("other_vegetables", 30)], "Swapping the filling from beef to chicken usually cuts the plate's footprint sharply."),
            composed("veggie_bowl", "Vegetable and pulse bowl", ["veggie bowl", "buddha bowl", "grain bowl", "salad bowl"], [("pulses", 80), ("rice", 60), ("other_vegetables", 80), ("root_veg", 40)], "A bowl built on pulses and vegetables is one of the lowest-carbon dinners in this set."),
            composed("cheese_toastie", "Cheese toastie", ["toastie", "grilled cheese", "cheese sandwich"], [("wheat", 70), ("cheese", 40)], "Cheese is the climate-heavy part of an otherwise simple lunch."),
            composed("fish_and_potatoes", "Fish with potatoes", ["fish and chips style plate", "salmon and potatoes", "fish dinner"], [("fish_farmed", 150), ("potatoes", 200), ("peas", 60)], "Farmed fish with potatoes is usually well below a beef dinner."),
            composed("lentil_soup", "Lentil soup", ["lentil soup", "bean soup", "dal", "dhal"], [("pulses", 70), ("onions", 40), ("tomatoes", 40), ("root_veg", 30)], "Pulse soups are filling and among the lowest-carbon hot meals here.", unit="one bowl"),
            composed("pork_stir_fry", "Pork stir fry", ["stir fry", "pork stir fry"], [("pig_meat", 120), ("rice", 75), ("other_vegetables", 80)], "A pork stir fry is typically lower-carbon than the same plate made with beef."),
            composed("omelette_plate", "Vegetable omelette", ["omelette", "omelet", "egg breakfast"], [("eggs", 100), ("tomatoes", 40), ("onions", 30), ("cheese", 15)], "Eggs sit in the middle: higher than plants, lower than most meat.", unit="one plate"),
            composed("yogurt_oats", "Oats with milk", ["porridge with milk", "oats and milk", "overnight oats"], [("oatmeal", 40), ("milk", 150)], "The milk often outweighs the oats in a breakfast bowl.", unit="one bowl"),
            composed("plant_porridge", "Oats with soy milk", ["porridge with soy", "oats and plant milk"], [("oatmeal", 40), ("soy_milk", 150)], "Plant milk is an easy way to shrink a familiar breakfast.", unit="one bowl"),
            composed("prawn_pasta", "Prawn pasta", ["prawn pasta", "shrimp pasta"], [("prawns", 120), ("wheat", 80), ("tomatoes", 60)], "Prawns can surprise people: farmed prawns are often closer to cheese than to vegetables."),
            composed("lamb_dinner", "Lamb dinner", ["roast lamb", "lamb dinner"], [("lamb", 150), ("potatoes", 200), ("brassicas", 80)], "The lamb, not the potatoes, dominates this plate."),
        ]
    )
    return items


def build_transport_items(desnz_rows) -> list[dict]:
    travel = {row["Entity"]: float(row["Transport emissions per kilometer traveled"]) / 1000.0 for row in read_csv(RAW / "owid-travel-per-km.csv")}
    items = []

    def trip(item_id, label, aliases, kg_per_km, source, url, confidence, notes, fact):
        items.append(
            item(
                id=item_id,
                label=label,
                aliases=aliases,
                category="transport",
                unit="one 10 km trip",
                kg_co2e=kg_per_km * 10,
                source=source,
                source_url=url,
                confidence=confidence,
                notes=notes,
                fact=fact,
            )
        )

    mapping = [
        ("bus", "Bus", ["bus", "local bus"], "Bus (average)", "An average bus spreads the vehicle's emissions across many passengers."),
        ("coach", "Coach", ["coach", "intercity bus"], "Coach (bus)", "Coaches are among the lowest-carbon motorised ways to travel."),
        ("diesel_car", "Diesel car", ["diesel", "diesel car"], "Diesel car", "A diesel car's 10 km trip is far above rail or coach for one person."),
        ("petrol_car", "Petrol car", ["car", "drive", "driving", "petrol car", "gasoline car"], "Petrol car", "Driving alone is usually the highest-carbon everyday option for a short trip."),
        ("electric_car", "Electric car", ["ev", "electric car", "electric vehicle"], "Electric car", "Electric cars cut use-phase emissions, especially on a cleaner grid. Manufacturing is not included here."),
        ("hybrid_car", "Plug-in hybrid", ["hybrid", "plug-in hybrid", "phev"], "Plug-in hybrid", "A plug-in hybrid sits between a petrol car and a battery electric car."),
        ("motorbike", "Motorbike", ["motorbike", "motorcycle", "scooter"], "Motorbike", "A motorbike is usually lower than a car, but still well above a train."),
        ("national_rail", "National rail", ["train", "rail", "national rail"], "National rail", "Rail is typically about a fifth of the footprint of driving the same distance."),
        ("underground", "Metro or underground", ["metro", "subway", "underground", "tube"], "London Underground", "Urban rail is a low-carbon way to cover 10 km in a city."),
        ("tram", "Tram", ["tram", "light rail"], "Tram", "Trams and light rail are close to metro for short urban trips."),
        ("eurostar", "International rail", ["eurostar", "international train", "high speed rail"], "Eurostar (to Paris)", "International electric rail can be dramatically lower-carbon than flying."),
        ("ferry_foot", "Ferry as foot passenger", ["ferry", "foot ferry"], "Ferry (foot passenger)", "A foot passenger on a ferry is far lower-carbon than bringing a car."),
        ("domestic_flight", "Domestic flight", ["domestic flight", "short flight"], "Domestic flight", "Short flights have a high footprint per kilometre because take-off burns so much fuel."),
        ("short_haul_flight", "Short-haul flight", ["flight", "plane", "flying", "short haul"], "Short-haul flight", "Flying is rarely the low-carbon choice for trips that a train can cover."),
        ("long_haul_flight", "Long-haul flight", ["long haul", "long-haul flight", "international flight"], "Long-haul flight", "Long-haul flying spreads take-off over more kilometres, but a 10 km flight is not a realistic trip; this figure is still scaled to 10 km for comparison."),
    ]
    for item_id, label, aliases, entity, fact in mapping:
        trip(
            item_id,
            label,
            aliases,
            travel[entity],
            "desnz_via_owid_travel",
            OWID_TRAVEL_URL,
            "high",
            f"Our World in Data travel chart, based on UK DESNZ factors: {travel[entity]*1000:.2f} g CO2e per passenger-km × 10 km. Aviation figures include a radiative-forcing uplift.",
            fact,
        )

    petrol_vehicle = desnz_factor(desnz_rows, level1="Passenger vehicles", level3="Average car", column="Petrol", uom="km")
    ev_vehicle = desnz_factor(desnz_rows, level1="Passenger vehicles", level3="Average car", column="Battery Electric Vehicle", uom="km")
    taxi = desnz_factor(desnz_rows, level1="Business travel- land", level2="Taxis", level3="Regular taxi", uom="passenger.km")
    black_cab = desnz_factor(desnz_rows, level1="Business travel- land", level2="Taxis", level3="Black cab", uom="passenger.km")

    trip("car_share_2", "Petrol car with one passenger", ["car share", "carpool", "lift", "shared car"], petrol_vehicle / 2, "desnz_2025", DESNZ_URL, "high", f"DESNZ 2025 average petrol car {petrol_vehicle} kg CO2e/km, split across 2 people, × 10 km.", "Sharing a car roughly halves each person's footprint versus driving alone.")
    trip("car_share_4", "Petrol car with four people", ["full car", "car with four", "shared ride"], petrol_vehicle / 4, "desnz_2025", DESNZ_URL, "high", f"DESNZ 2025 average petrol car {petrol_vehicle} kg CO2e/km, split across 4 people, × 10 km.", "A full car can approach the per-person footprint of some public transport.")
    trip("ev_share_2", "Electric car with one passenger", ["shared ev", "electric carpool"], ev_vehicle / 2, "desnz_2025", DESNZ_URL, "medium", f"DESNZ 2025 average battery-electric car {ev_vehicle} kg CO2e/km including UK electricity, split across 2 people. Grid mix is UK, not world average.", "Sharing an electric car stacks two of the bigger travel cuts.")
    trip("taxi", "Taxi", ["taxi", "cab", "uber", "ride hail"], taxi, "desnz_2025", DESNZ_URL, "high", f"DESNZ 2025 regular taxi {taxi} kg CO2e per passenger-km × 10 km. Empty return running is included in the passenger-km factor.", "A taxi can exceed a private car because the vehicle also travels to the pickup and after drop-off.")
    trip("black_cab", "Black cab", ["black cab", "london taxi"], black_cab, "desnz_2025", DESNZ_URL, "medium", f"DESNZ 2025 black cab {black_cab} kg CO2e per passenger-km × 10 km.", "Black cabs are higher-carbon than a regular taxi on the DESNZ passenger-km factors.")

    # Walking and cycling are outside the OWID chart. Use the ranges discussed on that page.
    trip("walk", "Walking", ["walk", "walking", "on foot"], 0.0, "owid_travel_discussion", OWID_TRAVEL_URL, "medium", "Operational emissions treated as zero. Extra food calories are not counted, matching the usual travel comparison on Our World in Data.", "For a 10 km trip that you can walk, walking is the lowest-carbon option in this game.")
    trip("cycle", "Cycling", ["cycle", "cycling", "bike", "bicycle"], 0.016, "owid_travel_discussion", OWID_TRAVEL_URL, "medium", "Our World in Data cites about 16 g CO2e/km for cycling on an average European diet. Diet can move this figure. × 10 km.", "Cycling stays low-carbon even after counting the extra food energy of an average diet.")
    trip("ebike", "E-bike", ["e-bike", "ebike", "electric bike"], 0.022, "owid_travel_discussion", OWID_TRAVEL_URL, "low", "Estimate: cycling food energy plus a small electricity use of about 0.01 kWh/km on the world grid. Not a full lifecycle study.", "An e-bike adds a little electricity to cycling and still stays far below a car.")

    # Helicopter is not in DESNZ passenger factors. Keep it as a labelled estimate so rare high-carbon answers exist.
    trip("helicopter", "Helicopter", ["helicopter", "heli"], 2.4, "estimate_low_confidence", "https://ourworldindata.org/travel-carbon-footprint", "low", "No DESNZ passenger-helicopter factor is bundled. Estimate assumes a light helicopter burning far more fuel per passenger-km than a domestic flight. Treat as an order-of-magnitude figure.", "A helicopter is a rare answer and a very high-carbon one, so it scores near zero.")
    return items


def build_home_items(desnz_rows, grid_kg, grid_year) -> list[dict]:
    gas = desnz_factor(desnz_rows, level1="Fuels", level3="Natural gas", uom="kWh (Net CV)")
    oil = desnz_factor(desnz_rows, level1="Fuels", level3="Burning oil", uom="kWh (Net CV)")
    coal = desnz_factor(desnz_rows, level1="Fuels", level3="Coal (domestic)", uom="kWh (Net CV)")
    lpg = desnz_factor(desnz_rows, level1="Fuels", level3="LPG", uom="kWh (Net CV)")
    heat_hw = desnz_factor(desnz_rows, level1="Homeworking", level2="Heating")
    office_hw = desnz_factor(desnz_rows, level1="Homeworking", level2="Office Equipment")
    water_supply = desnz_factor(desnz_rows, level1="Water supply", level3="Water supply", uom="cubic metres")
    water_treat = desnz_factor(desnz_rows, level1="Water treatment", level3="Water treatment", uom="cubic metres")
    uk_elec = desnz_factor(desnz_rows, level1="UK electricity", level3="Electricity: UK", uom="kWh")
    uk_td = desnz_factor(desnz_rows, level1="Transmission and distribution", level2="T&D- UK electricity", uom="kWh")

    # One evening heating hour: 2.5 kWh of useful heat.
    heat_kwh = 2.5
    items = []

    def home(item_id, label, aliases, kg, unit, source, url, confidence, notes, fact, category="home"):
        items.append(item(id=item_id, label=label, aliases=aliases, category=category, unit=unit, kg_co2e=kg, source=source, source_url=url, confidence=confidence, notes=notes, fact=fact))

    home("heat_gas", "Gas boiler heating", ["gas heating", "gas boiler", "central heating", "gas"], (heat_kwh / 0.85) * gas, "one hour of space heating", "desnz_2025", DESNZ_URL, "medium", f"Assumes 2.5 kWh useful heat, 85% boiler efficiency, DESNZ natural gas {gas} kg CO2e/kWh net CV.", "Gas heating is common, and an hour of it is a visible part of a home's footprint.")
    home("heat_oil", "Oil boiler heating", ["oil heating", "oil boiler"], (heat_kwh / 0.85) * oil, "one hour of space heating", "desnz_2025", DESNZ_URL, "medium", f"Assumes 2.5 kWh useful heat, 85% efficiency, DESNZ burning oil {oil} kg CO2e/kWh.", "Heating oil is more carbon-intensive per kWh than natural gas.")
    home("heat_coal", "Coal heating", ["coal fire", "coal heating", "coal"], (heat_kwh / 0.70) * coal, "one hour of space heating", "desnz_2025", DESNZ_URL, "medium", f"Assumes 2.5 kWh useful heat, 70% efficiency, DESNZ domestic coal {coal} kg CO2e/kWh.", "Coal is the highest-carbon common heating fuel in this set.")
    home("heat_lpg", "LPG heating", ["lpg", "bottled gas", "propane heater"], (heat_kwh / 0.85) * lpg, "one hour of space heating", "desnz_2025", DESNZ_URL, "medium", f"Assumes 2.5 kWh useful heat, 85% efficiency, DESNZ LPG {lpg} kg CO2e/kWh net CV.", "Bottled gas sits close to mains gas for an hour of heat.")
    home("heat_electric", "Electric resistance heating", ["electric heater", "plug-in heater", "electric heating"], heat_kwh * grid_kg, "one hour of space heating", "ember_via_owid", OWID_GRID_URL, "medium", f"2.5 kWh electricity × world grid intensity {grid_kg:.5f} kg/kWh in {grid_year} (Ember via Our World in Data).", "A plug-in electric heater turns every kWh of heat into a kWh of grid electricity.")
    home("heat_pump", "Heat pump", ["heat pump", "air source heat pump", "ashp"], (heat_kwh / 3.0) * grid_kg, "one hour of space heating", "ember_via_owid", OWID_GRID_URL, "medium", f"Assumes COP 3, so 2.5/3 kWh electricity × world grid {grid_kg:.5f} kg/kWh ({grid_year}).", "A heat pump moves more heat than the electricity it uses, so the same warm hour is smaller.")
    home("heat_wood", "Wood stove", ["wood stove", "log burner", "wood fire"], 0.15, "one hour of space heating", "estimate_low_confidence", DESNZ_URL, "low", "Biogenic CO2 is accounted differently across inventories. This game uses a low estimate for non-CO2 gases and supply-chain emissions only, not a full wood-fuel LCA.", "Wood heat is hard to score: the result depends on whether the wood is a waste stream and how completely it burns.")
    home("heat_off", "No heating, extra layer", ["jumper", "sweater", "extra layer", "no heating", "blanket"], 0.0, "one hour of space heating", "defined_zero", DESNZ_URL, "high", "No fuel or electricity is used for heating in this hour.", "Turning the heating down and putting on a layer is a zero-carbon answer for this prompt.")
    home("heat_homeworking_uk", "UK average home heating hour", ["average heating", "typical heating"], heat_hw, "one hour of space heating", "desnz_2025", DESNZ_URL, "medium", f"DESNZ 2025 homeworking heating factor {heat_hw} kg CO2e per working hour, used as a UK average heated hour.", "The UK homeworking heating factor is a useful cross-check on the fuel-by-fuel estimates.")

    # Lighting and appliances, 1 hour or one cycle as labelled.
    def electric(item_id, label, aliases, kwh, unit, fact, confidence="medium"):
        home(item_id, label, aliases, kwh * grid_kg, unit, "ember_via_owid", OWID_GRID_URL, confidence, f"{kwh} kWh × world grid intensity {grid_kg:.5f} kg CO2e/kWh ({grid_year}, Ember via Our World in Data).", fact)

    electric("led_bulb", "LED bulb", ["led", "led bulb", "led light"], 0.01, "one hour of lighting one room", "An LED bulb uses about 10 W, so an hour of light is a tiny footprint.")
    electric("incandescent", "Incandescent bulb", ["incandescent", "old bulb", "filament bulb"], 0.06, "one hour of lighting one room", "An old filament bulb can use about six times the electricity of an LED for the same hour.")
    electric("laptop_home", "Laptop", ["laptop"], 0.05, "one hour of use", "A laptop's hour of electricity is small next to heating or a tumble dryer.")
    electric("desktop_home", "Desktop computer", ["desktop", "pc", "desktop computer"], 0.20, "one hour of use", "A desktop draws more than a laptop for the same hour of use.")
    electric("tv_home", "Television", ["tv", "television"], 0.10, "one hour of use", "An hour of television is modest unless the screen is very large.")
    electric("games_console", "Games console", ["console", "playstation", "xbox", "gaming"], 0.15, "one hour of play", "A console hour is usually smaller than the heating or the trip that got you home.")
    electric("dishwasher_eco", "Dishwasher eco cycle", ["dishwasher", "eco dishwasher"], 0.8, "one cycle", "A full dishwasher on eco is usually lower-carbon than washing the same dishes under a hot tap.")
    electric("washing_30", "Washing machine at 30°C", ["cold wash", "30 degree wash", "washing machine"], 0.4, "one cycle", "Dropping the wash temperature cuts the electricity used to heat water.")
    electric("washing_60", "Washing machine at 60°C", ["hot wash", "60 degree wash"], 1.0, "one cycle", "A 60°C wash uses much more electricity than a 30°C wash.")
    electric("tumble_dryer", "Tumble dryer", ["tumble dryer", "dryer"], 2.5, "one cycle", "A tumble dryer is one of the hungriest everyday appliances.")
    electric("line_dry", "Washing line", ["washing line", "line dry", "air dry", "clothes horse"], 0.0, "one load dried", "Drying clothes on a line uses no electricity.")
    electric("kettle_boil", "Kettle, one full boil", ["kettle", "boil the kettle"], 0.11, "one full boil", "Boiling a full kettle for one mug wastes most of that heat.", confidence="medium")
    electric("kettle_cup", "Kettle, one cup only", ["one cup", "just enough water"], 0.02, "one cup boiled", "Boiling only the water you need is a small, repeatable saving.")
    electric("shower_electric", "Electric shower, 8 minutes", ["electric shower", "shower"], 1.2, "one 8-minute shower", "An electric shower can use more than a kilowatt-hour in a few minutes.")
    home("shower_gas", "Gas-heated shower, 8 minutes", ["gas shower", "short shower"], 0.35 * gas + 0.04 * (water_supply + water_treat), "one 8-minute shower", "desnz_2025", DESNZ_URL, "low", f"Estimate: 0.35 kWh gas at DESNZ {gas} kg/kWh plus 40 litres of water supply and treatment.", "Shower footprint depends on water heating and on how long the water runs.")
    home("bath", "Bath", ["bath", "bathtub"], 1.5 * gas + 0.08 * (water_supply + water_treat), "one bath", "desnz_2025", DESNZ_URL, "low", f"Estimate: 1.5 kWh gas to heat bath water plus 80 litres of water services.", "A bath usually uses more heated water than a short shower.")
    electric("oven_hour", "Oven", ["oven", "bake"], 2.0, "one hour of cooking", "An oven hour is a large home-energy answer compared with a hob or microwave.")
    electric("microwave", "Microwave", ["microwave"], 0.15, "one 10-minute cook", "A microwave puts heat into the food, so a short cook stays small.")
    electric("hob_induction", "Induction hob", ["induction", "induction hob"], 0.3, "20 minutes of cooking", "Induction is efficient because the pan, not the air, takes the heat.")
    home("hob_gas", "Gas hob", ["gas hob", "gas cooker"], 0.4 * gas, "20 minutes of cooking", "desnz_2025", DESNZ_URL, "medium", f"Estimate 0.4 kWh gas × DESNZ natural gas {gas} kg/kWh.", "A gas hob burns fuel directly; the footprint depends on how long and how high the flame runs.")
    electric("fridge_day", "Fridge-freezer", ["fridge", "fridge freezer"], 1.0, "one day of running", "A fridge runs all day, so its daily electricity is larger than an hour of lighting.")
    home("uk_grid_note", "UK grid electricity, 1 kWh", ["uk electricity", "uk grid"], uk_elec + uk_td, "one kWh", "desnz_2025", DESNZ_URL, "high", f"DESNZ 2025 UK electricity {uk_elec} plus T&D {uk_td} kg CO2e/kWh. Not the default for play; the game uses the world average grid.", "The UK grid is currently much lower-carbon than the world average used in this game.")
    home("standby", "Devices left on standby", ["standby", "chargers left in"], 0.02 * grid_kg * 5, "one evening of standby", "ember_via_owid", OWID_GRID_URL, "low", "Estimate: 20 W of standby for 5 hours on the world grid.", "Standby is small per hour and easy to leave running.")
    home("office_hour_uk", "Home office equipment hour", ["home office", "working from home kit"], office_hw, "one hour", "desnz_2025", DESNZ_URL, "medium", f"DESNZ 2025 homeworking office-equipment factor {office_hw} kg CO2e per hour.", "Screens and routers add a little; heating the room usually adds more.")
    return items


def build_shopping_items(desnz_rows) -> list[dict]:
    clothing = desnz_factor(desnz_rows, level1="Material use", level2="Other", level3="Clothing", column="Primary material production", uom="tonnes")
    clothing_reuse = desnz_factor(desnz_rows, level1="Material use", level2="Other", level3="Clothing", column="Re-used", uom="tonnes")
    it = desnz_factor(desnz_rows, level1="Material use", level2="Electrical items", level3="Electrical items - IT", column="Primary material production", uom="tonnes")
    small_e = desnz_factor(desnz_rows, level1="Material use", level2="Electrical items", level3="Electrical items - small", column="Primary material production", uom="tonnes")
    large_e = desnz_factor(desnz_rows, level1="Material use", level2="Electrical items", level3="Electrical items - large", column="Primary material production", uom="tonnes")
    fridge = desnz_factor(desnz_rows, level1="Material use", level2="Electrical items", level3="Electrical items - fridges and freezers", column="Primary material production", uom="tonnes")
    paper = desnz_factor(desnz_rows, level1="Material use", level2="Paper", level3="Paper and board: paper", column="Primary material production", uom="tonnes")
    paper_recycled = desnz_factor(desnz_rows, level1="Material use", level2="Paper", level3="Paper and board: paper", column="Closed-loop source", uom="tonnes")
    board = desnz_factor(desnz_rows, level1="Material use", level2="Paper", level3="Paper and board: board", column="Primary material production", uom="tonnes")
    pet = desnz_factor(desnz_rows, level1="Material use", level2="Plastic", level3="Plastics: PET (incl. forming)", column="Primary material production", uom="tonnes")
    plastic = desnz_factor(desnz_rows, level1="Material use", level2="Plastic", level3="Plastics: average plastics", column="Primary material production", uom="tonnes")
    plastic_recycled = desnz_factor(desnz_rows, level1="Material use", level2="Plastic", level3="Plastics: average plastics", column="Closed-loop source", uom="tonnes")
    aluminium = desnz_factor(desnz_rows, level1="Material use", level2="Metal", level3="Metal: aluminium cans and foil (excl. forming)", column="Primary material production", uom="tonnes")
    aluminium_recycled = desnz_factor(desnz_rows, level1="Material use", level2="Metal", level3="Metal: aluminium cans and foil (excl. forming)", column="Closed-loop source", uom="tonnes")
    steel = desnz_factor(desnz_rows, level1="Material use", level2="Metal", level3="Metal: steel cans", column="Primary material production", uom="tonnes")
    glass = desnz_factor(desnz_rows, level1="Material use", level2="Other", level3="Glass", column="Primary material production", uom="tonnes")
    glass_recycled = desnz_factor(desnz_rows, level1="Material use", level2="Other", level3="Glass", column="Closed-loop source", uom="tonnes")
    li_ion = desnz_factor(desnz_rows, level1="Material use", level2="Electrical items", level3="Batteries - Li ion", column="Primary material production", uom="tonnes")

    items = []

    def shop(item_id, label, aliases, kg, unit, notes, fact, confidence="medium", source="desnz_2025", url=DESNZ_URL):
        items.append(item(id=item_id, label=label, aliases=aliases, category="shopping", unit=unit, kg_co2e=kg, source=source, source_url=url, confidence=confidence, notes=notes, fact=fact))

    shop("tshirt_new", "New cotton-blend t-shirt", ["t-shirt", "tshirt", "new shirt", "shirt"], clothing * 0.20 / 1000, "one t-shirt", f"DESNZ clothing primary material {clothing} kg/tonne × 0.20 kg. Fibre blend varies.", "A new t-shirt's footprint is mostly in the fibre and manufacturing, before it is ever worn.")
    shop("jeans_new", "New jeans", ["jeans", "new jeans", "denim"], clothing * 0.60 / 1000, "one pair of jeans", f"DESNZ clothing primary material {clothing} kg/tonne × 0.60 kg.", "Jeans weigh more than a t-shirt, so the same clothing factor produces a larger footprint.")
    shop("jumper_new", "New jumper", ["jumper", "sweater", "new jumper"], clothing * 0.45 / 1000, "one jumper", f"DESNZ clothing primary material {clothing} kg/tonne × 0.45 kg.", "A jumper sits between a t-shirt and a coat if scored on the same clothing factor.")
    shop("coat_new", "New coat", ["coat", "jacket", "new coat"], clothing * 1.1 / 1000, "one coat", f"DESNZ clothing primary material {clothing} kg/tonne × 1.1 kg.", "A coat is a large clothing item; wearing it for years spreads that footprint out.")
    shop("shoes_new", "New shoes", ["shoes", "trainers", "sneakers"], clothing * 0.80 / 1000, "one pair", f"Uses the DESNZ clothing factor as a proxy × 0.80 kg. Footwear LCAs vary widely.", "Shoes are scored here with the clothing material factor as a proxy, so treat the figure as an estimate.", confidence="low")
    shop("tshirt_secondhand", "Second-hand t-shirt", ["second hand shirt", "charity shop shirt", "used t-shirt", "thrift shirt"], clothing_reuse * 0.20 / 1000, "one t-shirt", f"DESNZ reused clothing {clothing_reuse} kg/tonne × 0.20 kg. This factor is far below primary production.", "Buying a shirt second-hand avoids most of the manufacturing footprint of a new one.")
    shop("jeans_secondhand", "Second-hand jeans", ["used jeans", "second hand jeans", "thrift jeans"], clothing_reuse * 0.60 / 1000, "one pair", f"DESNZ reused clothing {clothing_reuse} kg/tonne × 0.60 kg.", "Reuse is one of the largest shopping cuts available in this game.")
    shop("coat_secondhand", "Second-hand coat", ["used coat", "second hand coat"], clothing_reuse * 1.1 / 1000, "one coat", f"DESNZ reused clothing {clothing_reuse} kg/tonne × 1.1 kg.", "A reused coat keeps a high-mass garment in use.")
    shop("repair_clothes", "Repair what you already own", ["repair", "mend", "sew", "fix clothes"], 0.05, "one repair", "Small allowance for thread, patch fabric and a short machine cycle. Not a DESNZ factor.", "Repairing beats replacing when the garment still has life in it.", confidence="low", source="estimate_low_confidence")
    shop("phone_new", "New smartphone", ["phone", "smartphone", "new phone", "iphone", "android"], it * 0.17 / 1000, "one phone", f"DESNZ IT electrical items {it} kg/tonne × 0.17 kg. A phone is more than its mass; this is a materials proxy.", "Most of a phone's footprint is in manufacturing, which is why keeping it longer matters.", confidence="medium")
    shop("laptop_new", "New laptop", ["new laptop", "buy laptop"], it * 1.8 / 1000, "one laptop", f"DESNZ IT electrical items {it} kg/tonne × 1.8 kg.", "A laptop is a high-mass IT product, so a new one is a large shopping answer.")
    shop("tablet_new", "New tablet", ["tablet", "ipad"], it * 0.50 / 1000, "one tablet", f"DESNZ IT electrical items {it} kg/tonne × 0.50 kg.", "Tablets sit between phones and laptops on a mass-based IT factor.")
    shop("headphones", "New headphones", ["headphones", "earbuds"], small_e * 0.25 / 1000, "one pair", f"DESNZ small electrical items {small_e} kg/tonne × 0.25 kg.", "Small electronics still carry a manufacturing footprint out of proportion to their size.")
    shop("tv_new", "New television", ["new tv", "buy tv"], small_e * 8.0 / 1000, "one television", f"DESNZ small electrical items factor used as a proxy × 8 kg. Screens vary.", "A new television is a large purchase; the materials factor is only a proxy.", confidence="low")
    shop("washing_machine_new", "New washing machine", ["new washing machine", "buy washer"], large_e * 70 / 1000, "one machine", f"DESNZ large electrical items {large_e} kg/tonne × 70 kg.", "White goods are heavy, so manufacturing dominates the first years of ownership.")
    shop("fridge_new", "New fridge-freezer", ["new fridge", "buy fridge"], fridge * 70 / 1000, "one fridge-freezer", f"DESNZ fridges and freezers {fridge} kg/tonne × 70 kg.", "A fridge-freezer has a large manufacturing footprint and then uses electricity for years.")
    shop("phone_refurbished", "Refurbished phone", ["refurbished phone", "used phone", "second hand phone"], it * 0.17 / 1000 * 0.25, "one phone", "Estimate: 25% of the new-phone materials proxy, allowing for testing, a battery, and shipping.", "A refurbished phone avoids most of the manufacturing of a new device.", confidence="low", source="estimate_low_confidence")
    shop("book_new", "New paperback", ["book", "paperback", "new book"], paper * 0.25 / 1000, "one book", f"DESNZ paper primary {paper} kg/tonne × 0.25 kg. Printing energy is not fully separated.", "A paperback is mostly paper; the footprint is modest next to clothing or electronics.")
    shop("book_library", "Borrow from a library", ["library", "library book", "borrow book"], 0.02, "one borrow", "Small allowance for shared logistics. The book's production is spread across many readers.", "Borrowing spreads one book's footprint across many readers.", confidence="low", source="estimate_low_confidence")
    shop("book_secondhand", "Second-hand book", ["used book", "second hand book"], paper_recycled * 0.05 / 1000, "one book", "Small residual for handling; production already happened for the first reader.", "A second-hand book mostly avoids a new print run.", confidence="low", source="estimate_low_confidence")
    shop("plastic_bottle", "Single-use plastic bottle", ["plastic bottle", "bottled water", "pet bottle"], pet * 0.025 / 1000 + 0.05, "one 500 ml bottle", f"DESNZ PET {pet} kg/tonne × 25 g, plus a small fill-and-chill allowance.", "The bottle is small, but single-use packaging adds up when it replaces tap water.")
    shop("aluminium_can", "Aluminium drink can", ["can", "aluminium can", "soda can"], aluminium * 0.015 / 1000, "one can", f"DESNZ primary aluminium cans {aluminium} kg/tonne × 15 g.", "Primary aluminium is energy-intensive; recycling changes the picture sharply.")
    shop("aluminium_can_recycled", "Drink from a recycled aluminium can", ["recycled can"], aluminium_recycled * 0.015 / 1000, "one can", f"DESNZ closed-loop aluminium {aluminium_recycled} kg/tonne × 15 g.", "Closed-loop aluminium is much lower-carbon than primary aluminium.")
    shop("glass_bottle", "Single-use glass bottle", ["glass bottle"], glass * 0.30 / 1000, "one bottle", f"DESNZ primary glass {glass} kg/tonne × 300 g.", "Glass is heavy, so a single-use bottle carries a noticeable footprint.")
    shop("steel_can_food", "Steel food can", ["tin can", "food can", "steel can"], steel * 0.05 / 1000, "one can", f"DESNZ steel cans {steel} kg/tonne × 50 g.", "The can is only part of a meal; the food inside often matters more.")
    shop("cardboard_box", "New cardboard delivery box", ["cardboard box", "delivery box", "parcel box"], board * 0.30 / 1000, "one box", f"DESNZ board primary {board} kg/tonne × 300 g.", "A delivery box is modest next to the product inside, unless the order is mostly packaging.")
    shop("plastic_bag", "Single-use plastic bag", ["plastic bag", "carrier bag"], plastic * 0.008 / 1000, "one bag", f"DESNZ average plastics {plastic} kg/tonne × 8 g.", "One bag is tiny; the habit is what the prompt is really about.")
    shop("reusable_bag", "Reuse a bag you already own", ["reusable bag", "bag for life", "tote"], plastic_recycled * 0.002 / 1000, "one use of an existing bag", "Negligible residual allocated to one reuse of a bag already owned.", "Reusing a bag you already own is close to zero for this prompt.", confidence="medium")
    shop("battery_pack", "New lithium-ion power bank", ["power bank", "battery pack"], li_ion * 0.30 / 1000, "one power bank", f"DESNZ lithium-ion batteries {li_ion} kg/tonne × 0.30 kg.", "Batteries are carbon-intensive to manufacture relative to their size.")
    shop("nothing_new", "Buy nothing new", ["buy nothing", "nothing", "no purchase", "use what I have"], 0.0, "one shopping decision", "Defined as zero new production for this prompt.", "The lowest-carbon shopping answer is often not buying a replacement.", source="defined_zero", confidence="high")
    return items


def build_waste_items(desnz_rows) -> list[dict]:
    def waste_factor(level3, column):
        return desnz_factor(desnz_rows, level1="Waste disposal", level3=level3, column=column, uom="tonnes")

    items = []

    def waste(item_id, label, aliases, kg, unit, notes, fact, confidence="medium"):
        items.append(item(id=item_id, label=label, aliases=aliases, category="waste", unit=unit, kg_co2e=kg, source="desnz_2025", source_url=DESNZ_URL, confidence=confidence, notes=notes, fact=fact))

    # Household amounts.
    food_kg = 0.40
    residual_kg = 1.0
    paper_kg = 0.20
    plastic_kg = 0.05
    glass_kg = 0.40
    can_kg = 0.015
    clothing_kg = 0.40
    weee_kg = 0.30

    food_landfill = waste_factor("Organic: food and drink waste", "Landfill")
    food_compost = waste_factor("Organic: food and drink waste", "Composting")
    food_ad = waste_factor("Organic: food and drink waste", "Anaerobic digestion")
    food_burn = waste_factor("Organic: food and drink waste", "Incineration with Energy Recovery")
    residual_landfill = waste_factor("Household residual waste", "Landfill")
    residual_burn = waste_factor("Household residual waste", "Incineration with Energy Recovery")
    paper_landfill = waste_factor("Paper and board: paper", "Landfill")
    paper_recycle = waste_factor("Paper and board: paper", "Closed-loop")
    plastic_landfill = waste_factor("Plastics: average plastics", "Landfill")
    plastic_recycle = waste_factor("Plastics: average plastics", "Closed-loop")
    glass_landfill = waste_factor("Glass", "Landfill")
    glass_recycle = waste_factor("Glass", "Closed-loop")
    can_landfill = waste_factor("Metal: aluminium cans and foil (excl. forming)", "Landfill")
    can_recycle = waste_factor("Metal: aluminium cans and foil (excl. forming)", "Closed-loop")
    cloth_landfill = waste_factor("Clothing", "Landfill")
    cloth_recycle = waste_factor("Clothing", "Closed-loop")
    weee_landfill = waste_factor("WEEE - small", "Landfill")
    weee_recycle = waste_factor("WEEE - small", "Open-loop")
    garden_landfill = waste_factor("Organic: garden waste", "Landfill")
    garden_compost = waste_factor("Organic: garden waste", "Composting")

    note = "DESNZ 2025 waste-disposal factors. Recycling figures mainly cover collection and transport; landfill figures include methane. Values are per tonne, scaled to a household amount."

    waste("food_landfill", "Food waste to landfill", ["bin food", "food in bin", "landfill food", "throw away food"], food_landfill * food_kg / 1000, "400 g of food waste", note, "Food in landfill produces methane, which is why this answer is so much higher than composting.")
    waste("food_compost", "Compost food scraps", ["compost", "compost food", "food compost"], food_compost * food_kg / 1000, "400 g of food waste", note, "Composting food scraps avoids the methane that landfill would produce.")
    waste("food_ad", "Food waste to anaerobic digestion", ["food caddy", "anaerobic digestion", "council food waste"], food_ad * food_kg / 1000, "400 g of food waste", note, "A food-waste collection that goes to anaerobic digestion stays close to composting on these factors.")
    waste("food_burn", "Food waste to energy recovery", ["incinerate food", "energy from waste food"], food_burn * food_kg / 1000, "400 g of food waste", note, "On DESNZ disposal factors, energy recovery is scored mainly on collection, not on avoided landfill methane.")
    waste("food_eat", "Eat the leftovers", ["eat leftovers", "leftovers", "save leftovers"], 0.0, "400 g of food", "No disposal if the food is eaten. The original production footprint is outside this waste prompt.", "The lowest-carbon fate for food is not wasting it.", confidence="high")
    waste("bin_landfill", "Black bag to landfill", ["landfill", "black bag", "general waste landfill"], residual_landfill * residual_kg / 1000, "1 kg household residual waste", note, "A kilogram of mixed rubbish to landfill is dominated by methane in the DESNZ factor.")
    waste("bin_burn", "Black bag to energy recovery", ["incinerator", "energy from waste", "black bag incineration"], residual_burn * residual_kg / 1000, "1 kg household residual waste", note, "DESNZ incineration factors for residual waste are much lower than landfill because they focus on the disposal process used for reporting.")
    waste("paper_recycle", "Recycle paper", ["recycle paper", "paper recycling", "paper bin"], paper_recycle * paper_kg / 1000, "200 g paper", note, "Paper recycling's DESNZ disposal factor is mostly collection. Landfilling paper is much higher because paper can emit methane.")
    waste("paper_landfill", "Paper in the landfill bin", ["bin paper", "landfill paper"], paper_landfill * paper_kg / 1000, "200 g paper", note, "Paper in landfill has one of the highest disposal factors in the DESNZ set.")
    waste("plastic_recycle", "Recycle plastic", ["recycle plastic", "plastic recycling"], plastic_recycle * plastic_kg / 1000, "50 g plastic", note, "Plastic recycling is scored here on the DESNZ disposal factor, which is mainly collection.")
    waste("plastic_landfill", "Plastic in the landfill bin", ["bin plastic", "landfill plastic"], plastic_landfill * plastic_kg / 1000, "50 g plastic", note, "Landfilling plastic is higher than recycling on these disposal factors, though plastic's bigger footprint is usually in production.")
    waste("glass_recycle", "Recycle glass", ["recycle glass", "bottle bank"], glass_recycle * glass_kg / 1000, "one glass bottle", note, "Glass recycling keeps a heavy material in circulation.")
    waste("glass_landfill", "Glass in the landfill bin", ["bin glass", "landfill glass"], glass_landfill * glass_kg / 1000, "one glass bottle", note, "Glass does not rot into methane, so its landfill disposal factor is lower than paper or food.")
    waste("can_recycle", "Recycle a drink can", ["recycle can", "can recycling"], can_recycle * can_kg / 1000, "one aluminium can", note, "Recycling the can matters most because primary aluminium is so energy-intensive; that saving sits mostly outside this disposal factor.")
    waste("can_landfill", "Drink can in the landfill bin", ["bin can", "landfill can"], can_landfill * can_kg / 1000, "one aluminium can", note, "Throwing the can away misses the chance to avoid new aluminium production.")
    waste("clothes_reuse", "Pass clothes on", ["donate clothes", "charity shop", "pass on clothes", "reuse clothes"], cloth_recycle * clothing_kg / 1000, "400 g clothing", note, "Reuse is scored with the closed-loop clothing disposal factor. The avoided new garment is a shopping benefit, not counted twice here.")
    waste("clothes_landfill", "Clothes in the landfill bin", ["bin clothes", "throw away clothes"], cloth_landfill * clothing_kg / 1000, "400 g clothing", note, "Clothing in landfill has a high DESNZ factor, and the garment's production is wasted too.")
    waste("weee_recycle", "Recycle a small electrical", ["recycle electronics", "weee", "recycle phone", "e-waste recycling"], weee_recycle * weee_kg / 1000, "300 g small electrical", note, "Small electricals should go to a WEEE route, not the residual bin.")
    waste("weee_landfill", "Small electrical in the bin", ["bin electronics", "throw away phone"], weee_landfill * weee_kg / 1000, "300 g small electrical", note, "Landfilling electronics loses metals and can leak hazardous materials; the DESNZ factor here is the disposal factor only.")
    waste("garden_compost", "Compost garden waste", ["compost leaves", "garden compost"], garden_compost * 1.0 / 1000, "1 kg garden waste", note, "Garden waste composts at a much lower disposal factor than landfill.")
    waste("garden_landfill", "Garden waste to landfill", ["bin garden waste", "landfill leaves"], garden_landfill * 1.0 / 1000, "1 kg garden waste", note, "Garden waste in landfill can produce methane, similar to food waste.")
    waste("litter", "Drop litter", ["litter", "drop rubbish"], residual_landfill * 0.05 / 1000 + 0.01, "one small item", note + " Adds a small cleanup allowance.", "Litter is a small mass, but it is still residual waste plus a cleanup burden.", confidence="low")
    return items


def build_digital_items(desnz_rows, grid_kg, grid_year) -> list[dict]:
    office_hw = desnz_factor(desnz_rows, level1="Homeworking", level2="Office Equipment")
    items = []

    def digital(item_id, label, aliases, kwh, unit, fact, extra_kg=0.0, confidence="medium", notes_extra=""):
        kg = kwh * grid_kg + extra_kg
        items.append(
            item(
                id=item_id,
                label=label,
                aliases=aliases,
                category="digital",
                unit=unit,
                kg_co2e=kg,
                source="ember_via_owid",
                source_url=OWID_GRID_URL,
                confidence=confidence,
                notes=f"Device electricity {kwh} kWh × world grid {grid_kg:.5f} kg/kWh ({grid_year}). {notes_extra}".strip(),
                fact=fact,
            )
        )

    digital("phone_scroll", "Scrolling on a phone", ["phone", "scroll", "social media", "tiktok", "instagram"], 0.006, "one hour", "An hour on a phone is one of the smallest digital footprints, unless it replaces nothing and the charger stays warm all day.", extra_kg=0.01, notes_extra="Adds 0.01 kg as a low-confidence network and data-centre allowance.")
    digital("video_call_phone", "Video call on a phone", ["video call phone", "facetime"], 0.008, "one hour", "A phone video call stays small because the screen and radio are modest.", extra_kg=0.02, notes_extra="Adds 0.02 kg for network and servers, low-confidence.")
    digital("laptop_browse", "Browsing on a laptop", ["laptop browse", "web", "email", "laptop"], 0.05, "one hour", "Email and browsing on a laptop are low-carbon hours compared with heating or travel.", extra_kg=0.01, notes_extra="Adds 0.01 kg network allowance.")
    digital("video_call_laptop", "Video call on a laptop", ["video call", "zoom", "teams", "meet"], 0.06, "one hour", "The call itself is usually small; the bigger question is whether it replaced a trip.", extra_kg=0.03, notes_extra="Adds 0.03 kg network and server allowance.")
    digital("stream_hd_tv", "HD streaming on a TV", ["netflix", "streaming", "tv stream", "youtube tv"], 0.12, "one hour", "The television is usually a bigger share of a streaming hour than the data centre.", extra_kg=0.04, confidence="low", notes_extra="Adds 0.04 kg for network and servers. Streaming studies disagree, so this is an estimate.")
    digital("stream_4k", "4K streaming on a large TV", ["4k", "4k stream", "ultra hd"], 0.20, "one hour", "A large bright TV and a 4K stream raise both device power and data.", extra_kg=0.07, confidence="low", notes_extra="Adds 0.07 kg network and server allowance.")
    digital("stream_phone", "Streaming on a phone", ["phone stream", "youtube phone"], 0.007, "one hour", "Watching on a phone uses less device electricity than a large TV.", extra_kg=0.03, confidence="low", notes_extra="Adds 0.03 kg network allowance.")
    digital("desktop_work", "Desktop computer work", ["desktop", "office pc"], 0.20, "one hour", "A desktop hour is larger than a laptop hour because the machine draws more power.", extra_kg=0.01)
    digital("gaming_pc", "Gaming PC", ["gaming pc", "pc gaming"], 0.40, "one hour", "A gaming PC can draw several times a laptop, so an evening of play becomes visible.", extra_kg=0.02, confidence="medium")
    digital("console_tv", "Console on a TV", ["console gaming", "xbox", "playstation"], 0.22, "one hour", "Console plus TV is higher than the console alone.", extra_kg=0.02)
    digital("download_game", "Download a large game", ["download game", "game download"], 0.05, "one 50 GB download", "A large download uses network energy; installing once is smaller than buying a disc plus shipping in many comparisons, but figures vary.", extra_kg=0.08, confidence="low", notes_extra="Network allowance dominates this estimate.")
    digital("cloud_backup", "Cloud photo backup", ["cloud backup", "photo backup", "icloud"], 0.01, "one evening backup", "A backup uses a little device and server energy; the footprint is small next to buying new hardware.", extra_kg=0.02, confidence="low")
    digital("crypto_browse", "Leave a crypto miner running", ["crypto", "mining"], 1.5, "one hour", "Proof-of-work mining is an outlier digital load: hundreds of watts, sometimes more, for an hour.", confidence="low", notes_extra="Assumes a 1.5 kW consumer mining load. Hardware varies widely.")
    digital("ai_query", "A batch of AI image or chat queries", ["chatgpt", "ai", "ai images", "chatbot"], 0.01, "one short session", "A short AI session is still being measured; treat this as a low-confidence estimate, not a product claim.", extra_kg=0.02, confidence="low", notes_extra="Device plus a small server allowance.")
    digital("ebook", "Read an e-book", ["ebook", "kindle", "e-reader"], 0.002, "one hour", "An e-reader sips power. The climate question is usually how many paper books it replaces.", extra_kg=0.0)
    digital("print_pages", "Print 20 pages", ["print", "printing"], 0.05, "20 pages", "Printing adds paper and a short burst of printer energy.", extra_kg=0.04, confidence="low", notes_extra="Paper allowance uses a small share of a DESNZ paper factor.")
    digital("smart_speaker", "Smart speaker idle and queries", ["smart speaker", "alexa", "google home"], 0.003, "one hour", "A speaker's query is tiny; leaving it powered all day is the larger habit.", extra_kg=0.002, confidence="low")
    digital("router_day", "Home router left on", ["router", "wifi"], 0.01, "one hour", "A router is small per hour and large only because it never sleeps.", extra_kg=0.0)
    digital("offline_evening", "Offline evening, devices down", ["offline", "no screens", "devices off"], 0.0, "one hour", "An hour with the devices off is the zero-carbon digital answer.", extra_kg=0.0, confidence="high", notes_extra="Defined zero for this prompt.")
    items.append(
        item(
            id="home_office_desnz",
            label="UK home-office equipment hour",
            aliases=["home office hour", "wfh computer"],
            category="digital",
            unit="one hour",
            kg_co2e=office_hw,
            source="desnz_2025",
            source_url=DESNZ_URL,
            confidence="medium",
            notes=f"DESNZ 2025 homeworking office equipment {office_hw} kg CO2e per hour. UK-specific.",
            fact="The DESNZ homeworking equipment factor is a useful check on the device-by-device estimates.",
        )
    )
    digital("two_screens", "Laptop plus second monitor", ["second screen", "dual monitor"], 0.09, "one hour", "A second screen adds a steady load on top of the laptop.", extra_kg=0.01)
    digital("hotspot", "Phone hotspot and laptop", ["hotspot", "tether"], 0.06, "one hour", "Tethering adds radio power on top of the laptop.", extra_kg=0.02, confidence="low")
    return items


def build_wildcard_items(desnz_rows) -> list[dict]:
    hotel_uk = desnz_factor(desnz_rows, level1="Hotel stay", level3="UK", uom="Room per night")
    hotel_fr = desnz_factor(desnz_rows, level1="Hotel stay", level3="France", uom="Room per night")
    hotel_us = None
    # US is not in the first sample; look it up if present.
    try:
        hotel_us = desnz_factor(desnz_rows, level1="Hotel stay", level3="United States", uom="Room per night")
    except SystemExit:
        hotel_us = desnz_factor(desnz_rows, level1="Hotel stay", level3="USA", uom="Room per night") if any(r["level3"] == "USA" for r in desnz_rows) else 16.0

    items = []
    items.append(item(id="hotel_uk", label="UK hotel night", aliases=["hotel", "hotel night", "uk hotel"], category="wildcard", unit="one room night", kg_co2e=hotel_uk, source="desnz_2025", source_url=DESNZ_URL, confidence="high", notes=f"DESNZ 2025 UK hotel stay {hotel_uk} kg CO2e per room night.", fact="A hotel night bundles heating, laundry and building energy into one room."))
    items.append(item(id="hotel_france", label="Hotel night in France", aliases=["france hotel", "paris hotel"], category="wildcard", unit="one room night", kg_co2e=hotel_fr, source="desnz_2025", source_url=DESNZ_URL, confidence="high", notes=f"DESNZ 2025 France hotel stay {hotel_fr} kg CO2e per room night.", fact="Hotel footprints vary a lot by country because grids and heating differ."))
    items.append(item(id="hotel_us", label="Hotel night in the United States", aliases=["us hotel", "american hotel"], category="wildcard", unit="one room night", kg_co2e=hotel_us, source="desnz_2025" if hotel_us != 16.0 else "estimate_low_confidence", source_url=DESNZ_URL, confidence="medium" if hotel_us != 16.0 else "low", notes="DESNZ 2025 hotel factor where the country row exists.", fact="A US hotel night is often higher than a French one on these reporting factors."))
    items.append(item(id="camp", label="Camping in a tent", aliases=["camp", "camping", "tent"], category="wildcard", unit="one night", kg_co2e=0.4, source="estimate_low_confidence", source_url=DESNZ_URL, confidence="low", notes="Estimate covering travel excluded; tent night only, with a small allowance for cooking fuel.", fact="A tent night is usually far below a hotel night if you do not count the journey."))
    items.append(item(id="stay_home", label="Stay at home", aliases=["stay home", "home night", "sleep at home"], category="wildcard", unit="one night", kg_co2e=1.5, source="estimate_low_confidence", source_url=OWID_GRID_URL, confidence="low", notes="Rough household overnight energy for one person, not a full home inventory.", fact="Staying home avoids a hotel, but the house still uses energy overnight."))
    return items


PROMPTS = [
    # food
    {"id": "food_dinner_protein", "category": "food", "text": "What is the main protein on your dinner plate?", "unit": "one dinner portion", "accepted_items": ["beef_herd", "beef_dairy", "lamb", "pig_meat", "poultry", "fish_farmed", "prawns", "tofu", "pulses", "eggs", "cheese"], "priors": {"poultry": 0.28, "beef_herd": 0.16, "pig_meat": 0.12, "fish_farmed": 0.10, "eggs": 0.08, "cheese": 0.07, "pulses": 0.06, "tofu": 0.04, "lamb": 0.04, "prawns": 0.03, "beef_dairy": 0.02}},
    {"id": "food_comfort", "category": "food", "text": "What comfort food are you eating tonight?", "unit": "one dinner plate", "accepted_items": ["beef_burger", "cheese_toastie", "chicken_sandwich", "pizza_placeholder", "fish_and_potatoes", "lentil_soup", "pork_stir_fry", "veggie_bowl", "prawn_pasta", "lamb_dinner"], "priors": {}},
    {"id": "food_breakfast", "category": "food", "text": "What did breakfast look like?", "unit": "one breakfast", "accepted_items": ["oatmeal", "yogurt_oats", "plant_porridge", "eggs", "omelette_plate", "wheat", "banana", "berries"], "priors": {"wheat": 0.24, "eggs": 0.18, "yogurt_oats": 0.16, "oatmeal": 0.12, "omelette_plate": 0.10, "banana": 0.08, "plant_porridge": 0.07, "berries": 0.05}},
    {"id": "food_side", "category": "food", "text": "Which side fills the rest of the plate?", "unit": "one side serving", "accepted_items": ["potatoes", "rice", "wheat", "other_vegetables", "brassicas", "root_veg", "peas", "pulses", "maize"], "priors": {"potatoes": 0.22, "rice": 0.20, "wheat": 0.14, "other_vegetables": 0.12, "brassicas": 0.10, "root_veg": 0.08, "peas": 0.06, "maize": 0.04, "pulses": 0.04}},
    {"id": "food_drink", "category": "food", "text": "What are you drinking with the meal?", "unit": "one glass or cup", "accepted_items": ["milk", "soy_milk", "wine", "coffee"], "priors": {"milk": 0.34, "coffee": 0.30, "wine": 0.22, "soy_milk": 0.14}},
    {"id": "food_snack", "category": "food", "text": "What snack do you reach for?", "unit": "one snack serving", "accepted_items": ["dark_chocolate", "nuts", "groundnuts", "apple", "banana", "cheese", "wheat"], "priors": {"apple": 0.18, "banana": 0.16, "dark_chocolate": 0.16, "wheat": 0.14, "nuts": 0.12, "cheese": 0.12, "groundnuts": 0.12}},
    {"id": "food_lunch", "category": "food", "text": "What is in your lunch today?", "unit": "one lunch", "accepted_items": ["chicken_sandwich", "cheese_toastie", "veggie_bowl", "lentil_soup", "beef_burger", "prawn_pasta", "pork_stir_fry", "eggs"], "priors": {"chicken_sandwich": 0.24, "cheese_toastie": 0.16, "beef_burger": 0.14, "veggie_bowl": 0.12, "lentil_soup": 0.10, "pork_stir_fry": 0.10, "eggs": 0.08, "prawn_pasta": 0.06}},
    {"id": "food_roast", "category": "food", "text": "If this were a Sunday roast, what is the centre of the plate?", "unit": "one dinner portion", "accepted_items": ["poultry", "beef_herd", "lamb", "pig_meat", "tofu", "pulses", "fish_farmed"], "priors": {"poultry": 0.36, "beef_herd": 0.24, "pig_meat": 0.12, "lamb": 0.10, "fish_farmed": 0.08, "pulses": 0.06, "tofu": 0.04}},
    # transport
    {"id": "transport_cross_town", "category": "transport", "text": "How do you make a 10 km trip across town?", "unit": "one 10 km trip", "accepted_items": ["walk", "cycle", "ebike", "bus", "underground", "tram", "national_rail", "petrol_car", "diesel_car", "electric_car", "hybrid_car", "motorbike", "taxi", "car_share_2", "car_share_4", "us_passenger_car", "us_light_truck", "us_bus", "us_motorcycle"], "priors": {"petrol_car": 0.23, "bus": 0.12, "cycle": 0.09, "walk": 0.07, "underground": 0.07, "diesel_car": 0.06, "electric_car": 0.05, "car_share_2": 0.05, "us_passenger_car": 0.05, "us_light_truck": 0.05, "taxi": 0.04, "national_rail": 0.03, "hybrid_car": 0.03, "us_bus": 0.02, "motorbike": 0.02, "us_motorcycle": 0.01, "tram": 0.005, "ebike": 0.005}},
    {"id": "transport_commute", "category": "transport", "text": "How did you cover a 10 km commute?", "unit": "one 10 km trip", "accepted_items": ["petrol_car", "bus", "national_rail", "cycle", "underground", "electric_car", "walk", "car_share_2", "motorbike", "ebike", "hybrid_car", "us_passenger_car", "us_light_truck"], "priors": {"petrol_car": 0.28, "bus": 0.14, "national_rail": 0.11, "cycle": 0.09, "underground": 0.07, "electric_car": 0.06, "us_passenger_car": 0.05, "us_light_truck": 0.05, "car_share_2": 0.05, "walk": 0.04, "hybrid_car": 0.03, "motorbike": 0.02, "ebike": 0.01}},
    {"id": "transport_station", "category": "transport", "text": "How do you get to a station 10 km away?", "unit": "one 10 km trip", "accepted_items": ["bus", "cycle", "walk", "taxi", "petrol_car", "underground", "car_share_2", "ebike"], "priors": {"bus": 0.28, "petrol_car": 0.22, "taxi": 0.14, "cycle": 0.12, "walk": 0.08, "car_share_2": 0.08, "underground": 0.05, "ebike": 0.03}},
    {"id": "transport_errand", "category": "transport", "text": "A 10 km errand needs doing. How do you go?", "unit": "one 10 km trip", "accepted_items": ["petrol_car", "cycle", "bus", "walk", "electric_car", "car_share_2", "taxi", "ebike", "diesel_car", "us_light_truck"], "priors": {"petrol_car": 0.30, "cycle": 0.13, "bus": 0.13, "walk": 0.09, "car_share_2": 0.07, "electric_car": 0.06, "us_light_truck": 0.06, "taxi": 0.06, "diesel_car": 0.04, "ebike": 0.03}},
    {"id": "transport_night", "category": "transport", "text": "It is late, and home is 10 km away. How do you travel?", "unit": "one 10 km trip", "accepted_items": ["taxi", "bus", "petrol_car", "underground", "walk", "cycle", "car_share_2", "black_cab"], "priors": {"taxi": 0.26, "petrol_car": 0.24, "bus": 0.16, "underground": 0.12, "car_share_2": 0.10, "walk": 0.05, "cycle": 0.04, "black_cab": 0.03}},
    {"id": "transport_intercity", "category": "transport", "text": "For a longer hop, which 10 km slice of the journey is this?", "unit": "one 10 km trip", "accepted_items": ["national_rail", "coach", "petrol_car", "domestic_flight", "short_haul_flight", "electric_car", "car_share_4", "eurostar", "helicopter", "us_intercity_rail", "us_light_truck"], "priors": {"petrol_car": 0.26, "national_rail": 0.20, "coach": 0.12, "car_share_4": 0.09, "electric_car": 0.07, "us_intercity_rail": 0.06, "us_light_truck": 0.05, "short_haul_flight": 0.06, "domestic_flight": 0.04, "eurostar": 0.03, "helicopter": 0.02}},
    {"id": "transport_school", "category": "transport", "text": "How does a 10 km school or college run happen?", "unit": "one 10 km trip", "accepted_items": ["bus", "petrol_car", "walk", "cycle", "car_share_2", "car_share_4", "underground"], "priors": {"bus": 0.28, "petrol_car": 0.26, "walk": 0.16, "cycle": 0.12, "car_share_2": 0.08, "car_share_4": 0.06, "underground": 0.04}},
    {"id": "transport_airport", "category": "transport", "text": "The airport is 10 km from the city centre. How do you cover that leg?", "unit": "one 10 km trip", "accepted_items": ["national_rail", "underground", "coach", "bus", "taxi", "petrol_car", "car_share_2", "us_light_truck", "us_transit_rail"], "priors": {"taxi": 0.20, "national_rail": 0.18, "petrol_car": 0.14, "underground": 0.12, "bus": 0.09, "coach": 0.07, "car_share_2": 0.07, "us_light_truck": 0.07, "us_transit_rail": 0.06}},
    # home
    {"id": "home_heat_hour", "category": "home", "text": "What heats your home for one evening hour?", "unit": "one hour of space heating", "accepted_items": ["heat_gas", "heat_oil", "heat_coal", "heat_lpg", "heat_electric", "heat_pump", "heat_wood", "heat_off", "heat_homeworking_uk", "us_grid_hour_heat"], "priors": {"heat_gas": 0.38, "heat_electric": 0.12, "heat_pump": 0.10, "heat_off": 0.10, "heat_oil": 0.07, "heat_homeworking_uk": 0.06, "us_grid_hour_heat": 0.05, "heat_wood": 0.05, "heat_lpg": 0.04, "heat_coal": 0.03}},
    {"id": "home_light", "category": "home", "text": "What lights one room for an evening hour?", "unit": "one hour of lighting one room", "accepted_items": ["led_bulb", "incandescent"], "priors": {"led_bulb": 0.78, "incandescent": 0.22}},
    {"id": "home_laundry_wash", "category": "home", "text": "How do you wash today's clothes?", "unit": "one wash cycle", "accepted_items": ["washing_30", "washing_60"], "priors": {"washing_30": 0.55, "washing_60": 0.45}},
    {"id": "home_laundry_dry", "category": "home", "text": "How do the clothes dry?", "unit": "one load dried", "accepted_items": ["tumble_dryer", "line_dry"], "priors": {"line_dry": 0.48, "tumble_dryer": 0.52}},
    {"id": "home_hot_drink", "category": "home", "text": "How do you boil water for a hot drink?", "unit": "one drink of boiled water", "accepted_items": ["kettle_boil", "kettle_cup", "microwave"], "priors": {"kettle_boil": 0.62, "kettle_cup": 0.28, "microwave": 0.10}},
    {"id": "home_wash_body", "category": "home", "text": "How do you wash this evening?", "unit": "one wash", "accepted_items": ["shower_electric", "shower_gas", "bath"], "priors": {"shower_gas": 0.48, "shower_electric": 0.32, "bath": 0.20}},
    {"id": "home_cook", "category": "home", "text": "How do you cook dinner?", "unit": "one cooking session", "accepted_items": ["oven_hour", "microwave", "hob_induction", "hob_gas"], "priors": {"hob_gas": 0.30, "oven_hour": 0.28, "hob_induction": 0.22, "microwave": 0.20}},
    {"id": "home_evening_screen", "category": "home", "text": "Which home device is on for an evening hour?", "unit": "one hour of use", "accepted_items": ["tv_home", "laptop_home", "desktop_home", "games_console", "standby"], "priors": {"tv_home": 0.40, "laptop_home": 0.24, "games_console": 0.14, "desktop_home": 0.12, "standby": 0.10}},
    # shopping
    {"id": "shop_top", "category": "shopping", "text": "You need a top to wear. What do you get?", "unit": "one garment", "accepted_items": ["tshirt_new", "tshirt_secondhand", "jumper_new", "repair_clothes", "nothing_new"], "priors": {"tshirt_new": 0.34, "nothing_new": 0.22, "tshirt_secondhand": 0.16, "jumper_new": 0.16, "repair_clothes": 0.12}},
    {"id": "shop_trousers", "category": "shopping", "text": "You need trousers. What do you choose?", "unit": "one pair", "accepted_items": ["jeans_new", "jeans_secondhand", "repair_clothes", "nothing_new"], "priors": {"jeans_new": 0.40, "nothing_new": 0.24, "jeans_secondhand": 0.22, "repair_clothes": 0.14}},
    {"id": "shop_coat", "category": "shopping", "text": "Winter is coming. How do you get a coat?", "unit": "one coat", "accepted_items": ["coat_new", "coat_secondhand", "repair_clothes", "nothing_new"], "priors": {"coat_new": 0.38, "nothing_new": 0.28, "coat_secondhand": 0.22, "repair_clothes": 0.12}},
    {"id": "shop_phone", "category": "shopping", "text": "Your phone is struggling. What do you do?", "unit": "one phone decision", "accepted_items": ["phone_new", "phone_refurbished", "repair_clothes", "nothing_new"], "priors": {"nothing_new": 0.34, "phone_new": 0.30, "phone_refurbished": 0.20, "repair_clothes": 0.16}},
    {"id": "shop_read", "category": "shopping", "text": "You want something new to read. How do you get it?", "unit": "one book", "accepted_items": ["book_new", "book_library", "book_secondhand", "ebook", "nothing_new"], "priors": {"book_new": 0.24, "book_library": 0.22, "ebook": 0.20, "book_secondhand": 0.18, "nothing_new": 0.16}},
    {"id": "shop_drink_pack", "category": "shopping", "text": "How is today's cold drink packaged?", "unit": "one drink container", "accepted_items": ["plastic_bottle", "aluminium_can", "aluminium_can_recycled", "glass_bottle", "reusable_bag"], "priors": {"plastic_bottle": 0.34, "aluminium_can": 0.28, "glass_bottle": 0.16, "aluminium_can_recycled": 0.12, "reusable_bag": 0.10}},
    {"id": "shop_bag", "category": "shopping", "text": "How do you carry the shopping home?", "unit": "one shopping trip", "accepted_items": ["plastic_bag", "reusable_bag", "cardboard_box"], "priors": {"reusable_bag": 0.52, "plastic_bag": 0.34, "cardboard_box": 0.14}},
    {"id": "shop_upgrade", "category": "shopping", "text": "A gadget at home has caught your eye. What happens?", "unit": "one purchase decision", "accepted_items": ["headphones", "laptop_new", "tablet_new", "tv_new", "nothing_new", "battery_pack"], "priors": {"nothing_new": 0.36, "headphones": 0.18, "tablet_new": 0.12, "laptop_new": 0.12, "tv_new": 0.10, "battery_pack": 0.12}},
    # waste
    {"id": "waste_food", "category": "waste", "text": "Dinner left 400 g of scraps. Where do they go?", "unit": "400 g of food waste", "accepted_items": ["food_landfill", "food_compost", "food_ad", "food_burn", "food_eat", "epa_food_landfill", "epa_food_compost"], "priors": {"food_landfill": 0.28, "food_ad": 0.18, "food_compost": 0.14, "food_eat": 0.14, "food_burn": 0.08, "epa_food_landfill": 0.10, "epa_food_compost": 0.08}},
    {"id": "waste_bag", "category": "waste", "text": "The kitchen bag is full. How is 1 kg of mixed rubbish handled?", "unit": "1 kg household residual waste", "accepted_items": ["bin_landfill", "bin_burn", "epa_msw_landfill", "epa_msw_burn"], "priors": {"bin_landfill": 0.30, "bin_burn": 0.34, "epa_msw_landfill": 0.18, "epa_msw_burn": 0.18}},
    {"id": "waste_paper", "category": "waste", "text": "You have 200 g of paper to get rid of. What do you do?", "unit": "200 g paper", "accepted_items": ["paper_recycle", "paper_landfill", "epa_paper_recycle", "epa_paper_landfill"], "priors": {"paper_recycle": 0.52, "paper_landfill": 0.20, "epa_paper_recycle": 0.18, "epa_paper_landfill": 0.10}},
    {"id": "waste_plastic", "category": "waste", "text": "A handful of plastic packaging is left. Where does it go?", "unit": "50 g plastic", "accepted_items": ["plastic_recycle", "plastic_landfill"], "priors": {"plastic_recycle": 0.64, "plastic_landfill": 0.36}},
    {"id": "waste_bottle", "category": "waste", "text": "The glass bottle is empty. What next?", "unit": "one glass bottle", "accepted_items": ["glass_recycle", "glass_landfill", "epa_glass_recycle"], "priors": {"glass_recycle": 0.58, "glass_landfill": 0.22, "epa_glass_recycle": 0.20}},
    {"id": "waste_can", "category": "waste", "text": "You finish a drink from a can. Where does the can go?", "unit": "one aluminium can", "accepted_items": ["can_recycle", "can_landfill", "epa_can_recycle"], "priors": {"can_recycle": 0.58, "can_landfill": 0.22, "epa_can_recycle": 0.20}},
    {"id": "waste_clothes", "category": "waste", "text": "A worn garment is leaving your wardrobe. What happens to it?", "unit": "400 g clothing", "accepted_items": ["clothes_reuse", "clothes_landfill", "repair_clothes"], "priors": {"clothes_reuse": 0.48, "repair_clothes": 0.22, "clothes_landfill": 0.30}},
    {"id": "waste_gadget", "category": "waste", "text": "A small dead gadget is in the drawer. How do you dispose of it?", "unit": "300 g small electrical", "accepted_items": ["weee_recycle", "weee_landfill"], "priors": {"weee_recycle": 0.58, "weee_landfill": 0.42}},
    # digital
    {"id": "digital_evening", "category": "digital", "text": "How do you spend a digital hour this evening?", "unit": "one hour", "accepted_items": ["phone_scroll", "stream_hd_tv", "stream_phone", "laptop_browse", "gaming_pc", "console_tv", "offline_evening", "video_call_laptop"], "priors": {"phone_scroll": 0.26, "stream_hd_tv": 0.22, "laptop_browse": 0.14, "stream_phone": 0.10, "console_tv": 0.08, "video_call_laptop": 0.08, "offline_evening": 0.07, "gaming_pc": 0.05}},
    {"id": "digital_watch", "category": "digital", "text": "You want to watch something for an hour. On what?", "unit": "one hour", "accepted_items": ["stream_hd_tv", "stream_4k", "stream_phone", "laptop_browse", "offline_evening"], "priors": {"stream_hd_tv": 0.40, "stream_phone": 0.22, "stream_4k": 0.16, "laptop_browse": 0.14, "offline_evening": 0.08}},
    {"id": "digital_call", "category": "digital", "text": "You need to talk with someone for an hour. How?", "unit": "one hour", "accepted_items": ["video_call_laptop", "video_call_phone", "phone_scroll", "offline_evening"], "priors": {"video_call_phone": 0.36, "video_call_laptop": 0.34, "phone_scroll": 0.22, "offline_evening": 0.08}},
    {"id": "digital_work", "category": "digital", "text": "Which setup handles an hour of desk work?", "unit": "one hour", "accepted_items": ["laptop_browse", "desktop_work", "two_screens", "home_office_desnz", "hotspot"], "priors": {"laptop_browse": 0.40, "two_screens": 0.20, "desktop_work": 0.18, "home_office_desnz": 0.14, "hotspot": 0.08}},
    {"id": "digital_play", "category": "digital", "text": "An hour of play. Which machine is on?", "unit": "one hour", "accepted_items": ["gaming_pc", "console_tv", "phone_scroll", "offline_evening", "laptop_browse"], "priors": {"console_tv": 0.28, "phone_scroll": 0.26, "gaming_pc": 0.18, "laptop_browse": 0.16, "offline_evening": 0.12}},
    {"id": "digital_read", "category": "digital", "text": "How do you read for an hour?", "unit": "one hour", "accepted_items": ["ebook", "phone_scroll", "laptop_browse", "print_pages", "offline_evening"], "priors": {"phone_scroll": 0.28, "offline_evening": 0.24, "ebook": 0.20, "laptop_browse": 0.18, "print_pages": 0.10}},
    {"id": "digital_background", "category": "digital", "text": "What is quietly running in the background for an hour?", "unit": "one hour", "accepted_items": ["router_day", "smart_speaker", "cloud_backup", "crypto_browse", "offline_evening"], "priors": {"router_day": 0.46, "smart_speaker": 0.22, "cloud_backup": 0.16, "offline_evening": 0.12, "crypto_browse": 0.04}},
    {"id": "digital_download", "category": "digital", "text": "Something large needs to arrive on a device. What is it?", "unit": "one download or session", "accepted_items": ["download_game", "cloud_backup", "ai_query", "stream_hd_tv", "laptop_browse"], "priors": {"stream_hd_tv": 0.30, "laptop_browse": 0.24, "ai_query": 0.16, "cloud_backup": 0.16, "download_game": 0.14}},
    # wildcard
    {"id": "wild_night", "category": "wildcard", "text": "Where do you spend the night?", "unit": "one night", "accepted_items": ["stay_home", "hotel_uk", "hotel_france", "hotel_us", "camp"], "priors": {"stay_home": 0.62, "hotel_uk": 0.16, "camp": 0.08, "hotel_france": 0.08, "hotel_us": 0.06}},
    {"id": "wild_treat", "category": "wildcard", "text": "What small treat ends the day?", "unit": "one treat", "accepted_items": ["dark_chocolate", "wine", "cheese", "berries", "apple", "coffee"], "priors": {"dark_chocolate": 0.24, "coffee": 0.18, "wine": 0.16, "apple": 0.16, "cheese": 0.14, "berries": 0.12}},
    {"id": "wild_extra_trip", "category": "wildcard", "text": "One more 10 km trip comes up. How do you do it?", "unit": "one 10 km trip", "accepted_items": ["cycle", "bus", "petrol_car", "walk", "taxi", "electric_car", "helicopter", "us_light_truck"], "priors": {"petrol_car": 0.26, "bus": 0.20, "cycle": 0.14, "walk": 0.11, "taxi": 0.09, "electric_car": 0.07, "us_light_truck": 0.07, "helicopter": 0.02}},
    {"id": "wild_heat_or_layer", "category": "wildcard", "text": "The room feels cool. What do you do for the next hour?", "unit": "one hour", "accepted_items": ["heat_gas", "heat_pump", "heat_electric", "heat_off", "jumper_new"], "priors": {"heat_gas": 0.40, "heat_off": 0.24, "heat_electric": 0.14, "heat_pump": 0.12, "jumper_new": 0.10}},
    {"id": "wild_parcel", "category": "wildcard", "text": "A parcel arrives. What is the most climate-relevant thing in your hands?", "unit": "one item", "accepted_items": ["cardboard_box", "tshirt_new", "book_new", "phone_new", "shoes_new"], "priors": {"cardboard_box": 0.28, "tshirt_new": 0.22, "book_new": 0.20, "shoes_new": 0.16, "phone_new": 0.14}},
    {"id": "wild_leftover", "category": "wildcard", "text": "There is food left after the meal. What do you do?", "unit": "one leftover decision", "accepted_items": ["food_eat", "food_compost", "food_landfill", "food_ad"], "priors": {"food_eat": 0.40, "food_landfill": 0.24, "food_ad": 0.20, "food_compost": 0.16}},
    {"id": "wild_screen_off", "category": "wildcard", "text": "The day is done. What is still drawing power?", "unit": "one hour", "accepted_items": ["tv_home", "router_day", "standby", "games_console", "offline_evening", "fridge_day"], "priors": {"router_day": 0.24, "fridge_day": 0.22, "standby": 0.18, "tv_home": 0.16, "offline_evening": 0.12, "games_console": 0.08}},
    {"id": "wild_gift", "category": "wildcard", "text": "You are choosing a small gift. What is it?", "unit": "one gift", "accepted_items": ["book_new", "dark_chocolate", "headphones", "tshirt_new", "book_secondhand", "nothing_new"], "priors": {"dark_chocolate": 0.24, "book_new": 0.20, "tshirt_new": 0.16, "headphones": 0.14, "book_secondhand": 0.14, "nothing_new": 0.12}},
]


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 1.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * p
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return ordered[low]
    weight = rank - low
    return ordered[low] * (1 - weight) + ordered[high] * weight


def normalize_priors(raw: dict, accepted: list[str]) -> dict:
    weights = {item_id: float(raw.get(item_id, 0.0)) for item_id in accepted}
    missing = [item_id for item_id, weight in weights.items() if weight <= 0]
    leftover = 1.0 - sum(weights.values())
    if missing:
        # Give unspecified accepted answers a small shared remainder.
        fill = max(leftover, 0.02 * len(missing))
        each = fill / len(missing)
        for item_id in missing:
            weights[item_id] = each
    total = sum(weights.values())
    return {item_id: round(weight / total, 6) for item_id, weight in weights.items()}


def seeded_shuffle(ids: list[str], seed: str) -> list[str]:
    # Deterministic LCG shuffle so a missing schedule date still yields the same Dive for everyone.
    state = 2166136261
    for char in seed:
        state ^= ord(char)
        state = (state * 16777619) & 0xFFFFFFFF
    items = list(ids)
    for index in range(len(items) - 1, 0, -1):
        state = (1664525 * state + 1013904223) & 0xFFFFFFFF
        swap = state % (index + 1)
        items[index], items[swap] = items[swap], items[index]
    return items


def build_schedule(prompts: list[dict]) -> dict:
    by_category = {category: [prompt["id"] for prompt in prompts if prompt["category"] == category] for category in CATEGORIES}
    schedule = {}
    previous = {}
    for offset in range(SCHEDULE_DAYS):
        day = SCHEDULE_START + timedelta(days=offset)
        key = day.isoformat()
        chosen = []
        for category in CATEGORIES:
            options = seeded_shuffle(by_category[category], f"{key}:{category}")
            pick = options[0]
            if previous.get(category) == pick and len(options) > 1:
                pick = options[1]
            previous[category] = pick
            chosen.append(pick)
        schedule[key] = chosen
    return schedule


def build_epa_items() -> list[dict]:
    epa = load_epa()
    items = []

    def travel(item_id, label, aliases, row_name, fact):
        row = epa[row_name]
        kg_km = epa_travel_kg_per_km(row)
        items.append(
            item(
                id=item_id,
                label=label,
                aliases=aliases,
                category="transport",
                unit="one 10 km trip",
                kg_co2e=kg_km * 10,
                source="epa_2025",
                source_url=EPA_URL,
                confidence="high",
                notes=(
                    f"US EPA GHG Emission Factors Hub 2025, {row['table']}, {row_name}: "
                    f"{row['co2']} kg CO2 plus CH4 and N2O converted with AR5 GWPs, per {row['unit']}. "
                    f"Scaled from miles to a 10 km trip. {row['notes']}"
                ),
                fact=fact,
            )
        )

    travel("us_passenger_car", "US passenger car", ["us car", "american car", "sedan"], "Passenger Car", "The EPA passenger-car factor is a US average, and it differs from the UK petrol-car figure used elsewhere in the game.")
    travel("us_light_truck", "SUV or pickup truck", ["suv", "pickup", "pickup truck", "light truck", "4x4"], "Light-Duty Truck", "SUVs and pickups are scored with the EPA light-duty truck factor, which is higher than a passenger car.")
    travel("us_motorcycle", "US motorcycle", ["us motorcycle", "harley"], "Motorcycle", "The EPA motorcycle factor is a US fleet average and is not the same as the UK motorbike figure.")
    travel("us_bus", "US bus", ["us bus", "city bus", "transit bus"], "Bus", "The EPA bus factor is per passenger-mile, so a fuller bus is already reflected in the average.")
    travel("us_transit_rail", "US subway or tram", ["us subway", "us metro", "transit rail"], "Transit Rail", "US transit rail is a separate EPA factor from the London Underground figure.")
    travel("us_intercity_rail", "US intercity rail", ["amtrak", "us train"], "Intercity Rail National Average", "US intercity rail is higher-carbon per kilometre than UK national rail on these published factors.")

    grid = epa_electricity_kg_per_kwh(epa["US Average electricity"])
    items.append(
        item(
            id="us_grid_hour_heat",
            label="US grid electric heating",
            aliases=["us electric heat", "american electric heating"],
            category="home",
            unit="one hour of space heating",
            kg_co2e=2.5 * grid,
            source="epa_2025",
            source_url=EPA_URL,
            confidence="medium",
            notes=f"2.5 kWh of resistance heat × EPA eGRID US average {grid:.5f} kg CO2e/kWh, converted from Table 6 with AR5 GWPs. The rest of the game uses the world grid.",
            fact="The US average grid is lower-carbon than the world average used for most electricity answers, and higher than the UK grid.",
        )
    )

    def waste(item_id, label, aliases, row_name, kg_material, unit, fact):
        row = epa[row_name]
        items.append(
            item(
                id=item_id,
                label=label,
                aliases=aliases,
                category="waste",
                unit=unit,
                kg_co2e=epa_waste_kg(row, kg_material),
                source="epa_2025",
                source_url=EPA_URL,
                confidence="medium",
                notes=(
                    f"US EPA Emission Factors Hub 2025, Table 9, {row_name}: {row['co2']} metric tons CO2e per short ton, "
                    f"scaled to {kg_material} kg. {row['notes']} Avoided emissions are not included."
                ),
                fact=fact,
            )
        )

    waste("epa_food_landfill", "US food waste to landfill", ["us food landfill"], "Food Waste landfill", 0.40, "400 g of food waste", "EPA's US food-waste landfill factor is a second published estimate beside the UK DESNZ figure.")
    waste("epa_food_compost", "US compost food scraps", ["us compost"], "Food Waste compost", 0.40, "400 g of food waste", "On the EPA factors, composting food waste is lower than sending it to landfill.")
    waste("epa_msw_landfill", "US mixed rubbish to landfill", ["us landfill", "american landfill"], "Mixed MSW landfill", 1.0, "1 kg household residual waste", "EPA mixed municipal waste to landfill is a US disposal factor, separate from the UK residual-waste factor.")
    waste("epa_msw_burn", "US mixed rubbish to combustion", ["us incinerator", "waste to energy us"], "Mixed MSW combusted", 1.0, "1 kg household residual waste", "EPA combustion factors exclude avoided electricity, so they are not a full credit for energy recovery.")
    waste("epa_paper_recycle", "US recycle paper", ["us paper recycling"], "Mixed Paper recycled", 0.20, "200 g paper", "EPA recycling factors cover transport and sorting, not the avoided production of new paper.")
    waste("epa_paper_landfill", "US paper to landfill", ["us paper landfill"], "Mixed Paper landfill", 0.20, "200 g paper", "Paper in a US landfill has a much higher EPA factor than paper sent for recycling.")
    waste("epa_glass_recycle", "US recycle glass", ["us glass recycling"], "Glass recycled", 0.40, "one glass bottle", "EPA glass recycling is scored on collection and sorting.")
    waste("epa_can_recycle", "US recycle a drink can", ["us can recycling"], "Aluminum Cans recycled", 0.015, "one aluminium can", "EPA aluminium recycling here does not include the large saving from avoiding new aluminium.")
    return items


def attach_protein_crosscheck(items: list[dict]) -> None:
    protein = {row["Entity"]: float(row["Greenhouse gas emissions per 100g protein"]) for row in read_csv(RAW / "owid-food-ghg-per-100g-protein.csv")}
    id_by_entity = {entity: meta[0] for entity, meta in FOOD_SERVINGS.items()}
    by_id = {entry["id"]: entry for entry in items}
    for entity, value in protein.items():
        item_id = id_by_entity.get(entity)
        if not item_id or item_id not in by_id:
            continue
        by_id[item_id]["notes"] += (
            f" Cross-check: {value:.2f} kg CO2e per 100 g protein, Poore & Nemecek via Our World in Data ({OWID_PROTEIN_URL})."
        )


def main() -> None:
    desnz_rows = load_desnz()
    grid_kg, grid_year = world_grid_kg_per_kwh()

    items = []
    items.extend(build_food_items())
    items.extend(build_transport_items(desnz_rows))
    items.extend(build_home_items(desnz_rows, grid_kg, grid_year))
    items.extend(build_shopping_items(desnz_rows))
    items.extend(build_waste_items(desnz_rows))
    items.extend(build_digital_items(desnz_rows, grid_kg, grid_year))
    items.extend(build_wildcard_items(desnz_rows))
    items.extend(build_epa_items())
    attach_protein_crosscheck(items)

    # Comfort prompt referenced a pizza item that is just a cheese toastie alias target; drop the placeholder.
    by_id = {}
    for entry in items:
        if entry["id"] in by_id:
            raise SystemExit(f"Duplicate item id {entry['id']}")
        by_id[entry["id"]] = entry

    prompts = []
    priors = {}
    for prompt in PROMPTS:
        accepted = [item_id for item_id in prompt["accepted_items"] if item_id != "pizza_placeholder"]
        missing = [item_id for item_id in accepted if item_id not in by_id]
        if missing:
            raise SystemExit(f"Prompt {prompt['id']} references missing items: {missing}")
        values = [by_id[item_id]["kg_co2e"] for item_id in accepted]
        # 95th percentile is the spec ceiling, but with a short answer list it can
        # fall below the highest accepted item and force that answer to 0 impact.
        # Keep the cap just above the heaviest accepted answer so only values
        # beyond the prompt's own range collapse to zero.
        kg_cap = round(max(percentile(values, 0.95), max(values)) * 1.05, 6)
        if kg_cap <= 0:
            kg_cap = 0.05
        prompt_priors = normalize_priors(prompt.get("priors") or {}, accepted)
        prompts.append(
            {
                "id": prompt["id"],
                "category": prompt["category"],
                "text": prompt["text"],
                "unit": prompt["unit"],
                "kg_cap": kg_cap,
                "accepted_items": accepted,
            }
        )
        priors[prompt["id"]] = prompt_priors

    aliases = {entry["id"]: sorted(set([entry["label"].lower(), *entry["aliases"]])) for entry in items}
    schedule = build_schedule(prompts)

    # Strip helper fields not in the public schema, but keep fact for the reveal.
    public_items = []
    for entry in items:
        public_items.append(
            {
                "id": entry["id"],
                "label": entry["label"],
                "aliases": entry["aliases"],
                "category": entry["category"],
                "unit": entry["unit"],
                "kg_co2e": entry["kg_co2e"],
                "source": entry["source"],
                "source_url": entry["source_url"],
                "confidence": entry["confidence"],
                "notes": entry["notes"],
                "fact": entry["fact"],
            }
        )

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "items.json").write_text(json.dumps(public_items, indent=2) + "\n", encoding="utf-8")
    (OUT / "aliases.json").write_text(json.dumps(aliases, indent=2) + "\n", encoding="utf-8")
    (OUT / "prompts.json").write_text(json.dumps(prompts, indent=2) + "\n", encoding="utf-8")
    (OUT / "schedule.json").write_text(json.dumps(schedule, indent=2) + "\n", encoding="utf-8")
    (OUT / "rarity_priors.json").write_text(json.dumps(priors, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(public_items)} items, {len(prompts)} prompts, {len(schedule)} schedule days")
    print(f"World grid {grid_year}: {grid_kg:.5f} kg CO2e/kWh")


if __name__ == "__main__":
    main()
