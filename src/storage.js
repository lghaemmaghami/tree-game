import { CONFIG } from "./config.js";

const EMPTY = {
  settings: { relaxed: false },
  history: {},
  unmatched: [],
  active: null,
};

export function loadState(storage = globalThis.localStorage) {
  try {
    const raw = storage?.getItem(CONFIG.storageKey) || storage?.getItem(CONFIG.legacyStorageKey);
    if (!raw) return structuredClone(EMPTY);
    const parsed = JSON.parse(raw);
    return {
      settings: { relaxed: Boolean(parsed.settings?.relaxed) },
      history: parsed.history && typeof parsed.history === "object" ? parsed.history : {},
      unmatched: Array.isArray(parsed.unmatched) ? parsed.unmatched : [],
      active: parsed.active || null,
    };
  } catch {
    return structuredClone(EMPTY);
  }
}

export function saveState(state, storage = globalThis.localStorage) {
  storage?.setItem(CONFIG.storageKey, JSON.stringify(state));
}

export function streakLength(history, today) {
  let streak = 0;
  let cursor = Date.parse(`${today}T00:00:00Z`);
  if (!history[today]?.completed) cursor -= 86400000;
  while (true) {
    const key = new Date(cursor).toISOString().slice(0, 10);
    if (!history[key]?.completed) break;
    streak += 1;
    cursor -= 86400000;
  }
  return streak;
}
