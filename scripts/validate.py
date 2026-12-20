#!/usr/bin/env python3
"""Validate Treevia datasets."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CATEGORIES = ["food", "transport", "home", "shopping", "waste", "digital", "wildcard"]
SOURCES = {
    "poore_nemecek_2018",
    "desnz_via_owid_travel",
    "desnz_2025",
    "ember_via_owid",
    "owid_travel_discussion",
    "estimate_low_confidence",
    "defined_zero",
    "epa_2025",
}


def load(name: str):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def main() -> int:
    errors: list[str] = []
    items = load("items.json")
    aliases = load("aliases.json")
    prompts = load("prompts.json")
    schedule = load("schedule.json")
    priors = load("rarity_priors.json")

    if len(items) < 150:
        errors.append(f"Expected at least 150 items, found {len(items)}")

    ids = []
    for entry in items:
        ids.append(entry["id"])
        for field in ("id", "label", "aliases", "category", "unit", "kg_co2e", "source", "source_url", "confidence"):
            if field not in entry or entry[field] in ("", None):
                errors.append(f"Item {entry.get('id')} missing {field}")
        if entry.get("source") not in SOURCES:
            errors.append(f"Item {entry['id']} has unknown source {entry.get('source')}")
        if entry.get("confidence") not in {"high", "medium", "low"}:
            errors.append(f"Item {entry['id']} has bad confidence")
        if not isinstance(entry.get("kg_co2e"), (int, float)) or entry["kg_co2e"] < 0:
            errors.append(f"Item {entry['id']} has invalid kg_co2e")
        if entry["id"] not in aliases:
            errors.append(f"No aliases for {entry['id']}")
    if len(ids) != len(set(ids)):
        errors.append("Duplicate item ids")

    prompt_ids = []
    by_category = {category: 0 for category in CATEGORIES}
    item_ids = set(ids)
    for prompt in prompts:
        prompt_ids.append(prompt["id"])
        for field in ("id", "category", "text", "unit", "kg_cap", "accepted_items"):
            if field not in prompt:
                errors.append(f"Prompt {prompt.get('id')} missing {field}")
        if prompt.get("category") not in CATEGORIES:
            errors.append(f"Prompt {prompt['id']} has bad category")
        else:
            by_category[prompt["category"]] += 1
        if prompt.get("kg_cap", 0) <= 0:
            errors.append(f"Prompt {prompt['id']} kg_cap must be positive")
        else:
            item_map = {entry["id"]: entry for entry in items}
            heaviest = max(item_map[item_id]["kg_co2e"] for item_id in prompt.get("accepted_items") or [None] if item_id in item_map) if prompt.get("accepted_items") else 0
            if prompt["kg_cap"] <= heaviest:
                errors.append(f"Prompt {prompt['id']} kg_cap {prompt['kg_cap']} is not above its heaviest answer {heaviest}")
        accepted = prompt.get("accepted_items") or []
        if len(accepted) < 2:
            errors.append(f"Prompt {prompt['id']} needs at least two accepted items")
        for item_id in accepted:
            if item_id not in item_ids:
                errors.append(f"Prompt {prompt['id']} references missing item {item_id}")
        weights = priors.get(prompt["id"])
        if not weights:
            errors.append(f"Missing rarity priors for {prompt['id']}")
        else:
            if set(weights) != set(accepted):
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

    if errors:
        print("Validation failed:")
        for error in errors:
            print(f" - {error}")
        return 1
    print(f"OK: {len(items)} items, {len(prompts)} prompts, {len(schedule)} days")
    return 0


if __name__ == "__main__":
    sys.exit(main())
