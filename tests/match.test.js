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
  assert.equal(matcher.search("car", purchase.accepted_items), null);
  assert.equal(matcher.search("cardboard", purchase.accepted_items)?.id, "cardboard_box");
  assert.equal(matcher.search("box", purchase.accepted_items)?.id, "cardboard_box");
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
