import test from "node:test";
import assert from "node:assert/strict";
import { answerPoints, impactScore, rarityScore, tierFor, tileFor, weightedMedian } from "../src/scoring.js";

test("rarity and impact stay inside 0..1", () => {
  assert.equal(rarityScore(0.25), 0.75);
  assert.equal(impactScore(5, 10), 0.5);
  assert.equal(impactScore(20, 10), 0);
  assert.equal(impactScore(0, 10), 1);
});

test("rare high-carbon answers score near zero and common low-carbon answers stay modest", () => {
  const helicopter = answerPoints({ share: 0.01, kg: 24, kgCap: 8 });
  const walk = answerPoints({ share: 0.08, kg: 0, kgCap: 4 });
  const commonCar = answerPoints({ share: 0.3, kg: 1.7, kgCap: 4 });
  assert.equal(helicopter, 0);
  assert.ok(walk > commonCar);
  assert.ok(commonCar > 0 && commonCar < 80);
});

test("repeat answers score half", () => {
  const full = answerPoints({ share: 0.1, kg: 1, kgCap: 10 });
  const half = answerPoints({ share: 0.1, kg: 1, kgCap: 10, repeated: true });
  assert.equal(half, Math.round(full * 0.5));
});

test("weighted median follows the heavier half of the prior", () => {
  const median = weightedMedian([
    { kg: 1, weight: 0.2 },
    { kg: 3, weight: 0.5 },
    { kg: 9, weight: 0.3 },
  ]);
  assert.equal(median, 3);
});

test("tiers match the spec bands", () => {
  assert.equal(tierFor(0).name, "Seedling");
  assert.equal(tierFor(149).name, "Seedling");
  assert.equal(tierFor(150).name, "Sapling");
  assert.equal(tierFor(300).name, "Grove Keeper");
  assert.equal(tierFor(450).name, "Old Growth");
  assert.equal(tierFor(600).name, "Ancient Giant");
  assert.equal(tierFor(700).stage, "Huge glowing tree");
});

test("share tiles never depend on the answer text", () => {
  assert.equal(tileFor(0, false), "🥀");
  assert.equal(tileFor(90, true), "🌲");
});
