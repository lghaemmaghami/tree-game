#!/usr/bin/env python3
"""Validate the Treevia SQLite answer database."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "treevia.sqlite"
CATEGORIES = ["food", "transport", "home", "shopping", "waste", "digital", "wildcard"]
SOURCES = {
    "poore_nemecek_2018",
    "agribalyse_31",
    "desnz_via_owid_travel",
    "desnz_2025",
    "ember_via_owid",
    "owid_travel_discussion",
    "estimate_low_confidence",
    "defined_zero",
    "epa_2025",
    "icct_2025",
    "dolci_2024",
    "which_2024",
    "base_carbone",
}


def main() -> int:
    errors: list[str] = []
    if not DB.exists():
        print(f"Missing database {DB}")
        return 1
    connection = sqlite3.connect(DB)
    connection.row_factory = sqlite3.Row

    items = list(connection.execute("SELECT * FROM items"))
    factors = list(connection.execute("SELECT * FROM factors"))
    prompts = list(connection.execute("SELECT * FROM prompts"))
    aliases = {}
    for row in connection.execute("SELECT item_id, alias FROM aliases"):
        aliases.setdefault(row["item_id"], []).append(row["alias"])
    accepted = {}
    for row in connection.execute("SELECT prompt_id, item_id FROM prompt_items ORDER BY position"):
        accepted.setdefault(row["prompt_id"], []).append(row["item_id"])
    priors = {}
    for row in connection.execute("SELECT prompt_id, item_id, weight FROM rarity_priors"):
        priors.setdefault(row["prompt_id"], {})[row["item_id"]] = row["weight"]
    schedule = {}
    for row in connection.execute("SELECT day, prompt_id FROM schedule ORDER BY day, slot"):
        schedule.setdefault(row["day"], []).append(row["prompt_id"])

    if len(items) < 1000:
        errors.append(f"Expected at least 1000 items, found {len(items)}")
    if len(factors) < 4000:
        errors.append(f"Expected at least 4000 researched factors, found {len(factors)}")

    ids = []
    item_map = {}
    for entry in items:
        ids.append(entry["id"])
        item_map[entry["id"]] = entry
        for field in ("id", "label", "category", "unit", "kg_co2e", "source", "source_url", "confidence"):
            if entry[field] in ("", None):
                errors.append(f"Item {entry['id']} missing {field}")
        if entry["source"] not in SOURCES:
            errors.append(f"Item {entry['id']} has unknown source {entry['source']}")
        if entry["confidence"] not in {"high", "medium", "low"}:
            errors.append(f"Item {entry['id']} has bad confidence")
        if not isinstance(entry["kg_co2e"], (int, float)) or entry["kg_co2e"] < 0:
            errors.append(f"Item {entry['id']} has invalid kg_co2e")
        if entry["id"] not in aliases:
            errors.append(f"No aliases for {entry['id']}")
        if not entry["source_url"]:
            errors.append(f"Item {entry['id']} has no source URL")
    if len(ids) != len(set(ids)):
        errors.append("Duplicate item ids")

    factor_ids = [row["id"] for row in factors]
    if len(factor_ids) != len(set(factor_ids)):
        errors.append("Duplicate factor ids")
    for row in factors:
        if row["kg_co2e"] is None or not row["source_id"] or not row["unit"]:
            errors.append(f"Factor {row['id']} is incomplete")

    prompt_ids = []
    by_category = {category: 0 for category in CATEGORIES}
    item_ids = set(ids)
    for prompt in prompts:
        prompt_ids.append(prompt["id"])
        prompt_accepted = accepted.get(prompt["id"]) or []
        if prompt["category"] not in CATEGORIES:
            errors.append(f"Prompt {prompt['id']} has bad category")
        else:
            by_category[prompt["category"]] += 1
        if prompt["kg_cap"] <= 0:
            errors.append(f"Prompt {prompt['id']} kg_cap must be positive")
        elif prompt_accepted:
            heaviest = max(item_map[item_id]["kg_co2e"] for item_id in prompt_accepted if item_id in item_map)
            if prompt["kg_cap"] <= heaviest:
                errors.append(f"Prompt {prompt['id']} kg_cap {prompt['kg_cap']} is not above its heaviest answer {heaviest}")
        if len(prompt_accepted) < 2:
            errors.append(f"Prompt {prompt['id']} needs at least two accepted items")
        for item_id in prompt_accepted:
            if item_id not in item_ids:
                errors.append(f"Prompt {prompt['id']} references missing item {item_id}")
        weights = priors.get(prompt["id"])
        if not weights:
            errors.append(f"Missing rarity priors for {prompt['id']}")
        else:
            if set(weights) != set(prompt_accepted):
                errors.append(f"Priors for {prompt['id']} do not match accepted items")
            total = sum(weights.values())
            if abs(total - 1) > 0.02:
                errors.append(f"Priors for {prompt['id']} sum to {total}")
    if len(prompt_ids) != len(set(prompt_ids)):
        errors.append("Duplicate prompt ids")
    for category, count in by_category.items():
        if count < 1:
            errors.append(f"No prompts for category {category}")

    prompt_by_id = {prompt["id"]: prompt for prompt in prompts}
    if len(schedule) < 90:
        errors.append(f"Schedule has {len(schedule)} days, expected 90")
    for day, prompt_list in schedule.items():
        if len(prompt_list) != 7:
            errors.append(f"{day} does not have 7 prompts")
            continue
        categories = []
        for prompt_id in prompt_list:
            prompt = prompt_by_id.get(prompt_id)
            if not prompt:
                errors.append(f"{day} references missing prompt {prompt_id}")
            else:
                categories.append(prompt["category"])
        if categories != CATEGORIES:
            errors.append(f"{day} category slots are {categories}")

    connection.close()
    if errors:
        print("Validation failed:")
        for error in errors[:40]:
            print(f" - {error}")
        if len(errors) > 40:
            print(f" - ... {len(errors) - 40} more")
        return 1
    print(f"OK: {len(items)} items, {len(factors)} factors, {len(prompts)} prompts, {len(schedule)} days")
    return 0


if __name__ == "__main__":
    sys.exit(main())
