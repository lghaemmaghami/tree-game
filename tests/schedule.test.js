import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { diveNumber, promptsForDate, seededShuffle, utcDateString } from "../src/schedule.js";

const prompts = JSON.parse(readFileSync(new URL("../data/prompts.json", import.meta.url)));
const schedule = JSON.parse(readFileSync(new URL("../data/schedule.json", import.meta.url)));

test("UTC date ignores the local timezone offset in the ISO string", () => {
  assert.equal(utcDateString(new Date("2026-12-20T00:30:00Z")), "2026-12-20");
  assert.equal(utcDateString(new Date("2026-12-20T23:30:00Z")), "2026-12-20");
});

test("dive numbers start at the epoch", () => {
  assert.equal(diveNumber("2026-12-20"), 1);
  assert.equal(diveNumber("2026-12-21"), 2);
});

test("scheduled dives have the seven category slots", () => {
  const dive = promptsForDate("2026-12-20", schedule, prompts);
  assert.equal(dive.length, 7);
  assert.deepEqual(
    dive.map((prompt) => prompt.category),
    ["food", "transport", "home", "shopping", "waste", "digital", "wildcard"],
  );
});

test("missing dates fall back to a deterministic shuffle", () => {
  const first = promptsForDate("2099-01-01", schedule, prompts).map((prompt) => prompt.id);
  const second = promptsForDate("2099-01-01", schedule, prompts).map((prompt) => prompt.id);
  assert.deepEqual(first, second);
  assert.equal(first.length, 7);
});

test("seeded shuffle is stable", () => {
  assert.deepEqual(seededShuffle(["a", "b", "c", "d"], "seed"), seededShuffle(["a", "b", "c", "d"], "seed"));
});
