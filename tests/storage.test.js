import test from "node:test";
import assert from "node:assert/strict";
import { streakLength } from "../src/storage.js";

test("streak counts back from today or yesterday", () => {
  const history = {
    "2026-12-18": { completed: true },
    "2026-12-19": { completed: true },
    "2026-12-20": { completed: true },
  };
  assert.equal(streakLength(history, "2026-12-20"), 3);
  assert.equal(streakLength({ "2026-12-19": { completed: true } }, "2026-12-20"), 1);
  assert.equal(streakLength({}, "2026-12-20"), 0);
});
