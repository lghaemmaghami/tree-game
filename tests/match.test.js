import test from "node:test";
import assert from "node:assert/strict";
import { createMatcher } from "../src/match.js";
import { isRejectedInput } from "../src/profanity.js";
import { buildShareText } from "../src/share.js";
import { loadTestData } from "./load-data.js";

const { items, aliases, prompts } = loadTestData();
const matcher = createMatcher(items, aliases);

test("aliases resolve to the intended item inside a prompt", () => {
  const prompt = prompts.find((entry) => entry.id === "food_dinner_protein");
  assert.equal(matcher.search("steak", prompt.accepted_items)?.id, "beef_herd");
  assert.equal(matcher.search("chicken", prompt.accepted_items)?.id, "poultry");
  assert.equal(matcher.search("lentils", prompt.accepted_items)?.id, "pulses");
});

test("matching ignores case", () => {
  const prompt = prompts.find((entry) => entry.id === "food_dinner_protein");
  assert.equal(matcher.search("STEAK", prompt.accepted_items)?.id, "beef_herd");
  assert.equal(matcher.search("Chicken", prompt.accepted_items)?.id, "poultry");
});

test("close typos still match", () => {
  const food = prompts.find((entry) => entry.id === "food_dinner_protein");
  const travel = prompts.find((entry) => entry.id === "transport_cross_town");
  assert.equal(matcher.search("chiken", food.accepted_items)?.id, "poultry");
  assert.equal(matcher.search("bycicle", travel.accepted_items)?.id, "cycle");
  assert.equal(matcher.search("SUVV", travel.accepted_items)?.id, "us_light_truck");
});

test("everyday names match the wider answer bank", () => {
  const dinner = prompts.find((entry) => entry.id === "food_dinner_protein");
  const drink = prompts.find((entry) => entry.id === "food_drink");
  const night = prompts.find((entry) => entry.id === "wild_night");
  assert.equal(matcher.search("pizza", dinner.accepted_items)?.id, "cheese_pizza");
  assert.equal(matcher.search("water", drink.accepted_items)?.id, "tap_water");
  assert.equal(matcher.search("hotel in Japan", night.accepted_items)?.id, "hotel_japan");
});

test("unknown answers do not match", () => {
  const prompt = prompts.find((entry) => entry.id === "transport_cross_town");
  assert.equal(matcher.search("teleporter", prompt.accepted_items), null);
});

test("common typed answers hit the intended item", () => {
  const purchase = prompts.find((entry) => entry.id === "wild_parcel");
  const drink = prompts.find((entry) => entry.id === "food_drink");
  const snack = prompts.find((entry) => entry.id === "food_snack");
  const travel = prompts.find((entry) => entry.id === "transport_cross_town");
  const cook = prompts.find((entry) => entry.id === "home_cook");
  assert.equal(matcher.search("car", purchase.accepted_items)?.id, "new_petrol_car");
  assert.equal(matcher.search("car", travel.accepted_items)?.id, "petrol_car");
  assert.equal(matcher.search("coke", drink.accepted_items)?.id, "agb_18018");
  assert.equal(matcher.search("soda", drink.accepted_items)?.id, "agb_18018");
  assert.equal(matcher.search("chips", snack.accepted_items)?.id, "agb_4004");
  assert.equal(matcher.search("air fryer", cook.accepted_items)?.id, "air_fryer");
  assert.ok(matcher.search("car", purchase.accepted_items).kg_co2e > 1000);
});

test("most prompts accept at least a hundred answers", () => {
  const thin = new Set([
    "shop_phone", "shop_trousers", "shop_bag", "shop_drink_pack", "shop_read", "shop_coat", "shop_top", "shop_upgrade",
    "waste_clothes", "waste_bottle", "waste_gadget", "waste_can", "waste_paper", "waste_food", "waste_plastic",
    "wild_leftover", "wild_night",
  ]);
  for (const prompt of prompts) {
    if (thin.has(prompt.id)) continue;
    assert.ok(prompt.accepted_items.length >= 100, `${prompt.id} has ${prompt.accepted_items.length}`);
  }
  assert.ok(prompts.find((entry) => entry.id === "transport_cross_town").accepted_items.length >= 100);
  assert.ok(prompts.find((entry) => entry.id === "wild_parcel").accepted_items.length >= 100);
});

test("researched answers are in the database with scores", () => {
  const dinner = prompts.find((entry) => entry.id === "food_dinner_protein");
  const drink = prompts.find((entry) => entry.id === "food_drink");
  const travel = prompts.find((entry) => entry.id === "transport_cross_town");
  assert.equal(matcher.search("cheeseburger", dinner.accepted_items)?.id, "agb_25414");
  assert.equal(matcher.search("beer", drink.accepted_items)?.id, "agb_5001");
  assert.equal(matcher.search("suv", travel.accepted_items)?.id, "us_light_truck");
  assert.ok(items.length > 1000);
  assert.ok(items.every((entry) => entry.kg_co2e >= 0 && entry.source_url));
});

test("a short word does not match a longer unrelated word", () => {
  const purchase = prompts.find((entry) => entry.id === "wild_parcel");
  assert.equal(matcher.search("car", purchase.accepted_items)?.id, "new_petrol_car");
  assert.notEqual(matcher.search("car", purchase.accepted_items)?.id, "cardboard_box");
  assert.equal(matcher.search("cardboard", purchase.accepted_items)?.id, "cardboard_box");
  assert.equal(matcher.search("box", purchase.accepted_items)?.id, "cardboard_box");
  assert.equal(matcher.search("xyz", purchase.accepted_items), null);
});

test("profanity and gibberish are rejected before scoring", () => {
  assert.equal(isRejectedInput("shit"), true);
  assert.equal(isRejectedInput("aaaa"), true);
  assert.equal(isRejectedInput("chicken"), false);
});

test("share text hides the player's answers", () => {
  const text = buildShareText({
    diveNumber: 1,
    tierName: "Sapling",
    score: 220,
    kg: 7.8,
    answers: Array.from({ length: 7 }, (_, index) => ({ points: index * 15, matched: true, label: "secret steak" })),
    siteUrl: "https://example.test/dive",
  });
  assert.match(text, /Treevia #1/);
  assert.match(text, /Carbon: 7.8 kg/);
  assert.doesNotMatch(text, /10 kg/);
  assert.doesNotMatch(text, /secret steak/);
  assert.match(text, /Food/);
});
