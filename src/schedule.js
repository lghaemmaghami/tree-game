import { CATEGORIES, CONFIG } from "./config.js";

export function utcDateString(now = new Date()) {
  return now.toISOString().slice(0, 10);
}

export function diveNumber(dateString, epoch = CONFIG.epoch) {
  const start = Date.parse(`${epoch}T00:00:00Z`);
  const day = Date.parse(`${dateString}T00:00:00Z`);
  return Math.floor((day - start) / 86400000) + 1;
}

export function msUntilNextUtcMidnight(now = new Date()) {
  const next = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() + 1);
  return next - now.getTime();
}

export function formatCountdown(ms) {
  const total = Math.max(0, Math.floor(ms / 1000));
  const hours = String(Math.floor(total / 3600)).padStart(2, "0");
  const minutes = String(Math.floor((total % 3600) / 60)).padStart(2, "0");
  const seconds = String(total % 60).padStart(2, "0");
  return `${hours}:${minutes}:${seconds}`;
}

function hashSeed(text) {
  let state = 2166136261;
  for (let i = 0; i < text.length; i += 1) {
    state ^= text.charCodeAt(i);
    state = Math.imul(state, 16777619) >>> 0;
  }
  return state >>> 0;
}

export function seededShuffle(ids, seed) {
  let state = hashSeed(seed);
  const items = [...ids];
  for (let index = items.length - 1; index > 0; index -= 1) {
    state = (Math.imul(1664525, state) + 1013904223) >>> 0;
    const swap = state % (index + 1);
    [items[index], items[swap]] = [items[swap], items[index]];
  }
  return items;
}

export function promptsForDate(dateString, schedule, prompts) {
  const byId = Object.fromEntries(prompts.map((prompt) => [prompt.id, prompt]));
  const scheduled = schedule[dateString];
  if (scheduled?.length === CONFIG.promptCount) {
    return scheduled.map((id) => byId[id]).filter(Boolean);
  }
  const chosen = [];
  for (const category of CATEGORIES) {
    const options = prompts.filter((prompt) => prompt.category === category.id).map((prompt) => prompt.id);
    const shuffled = seededShuffle(options, `${dateString}:${category.id}`);
    const pick = byId[shuffled[0]];
    if (pick) chosen.push(pick);
  }
  return chosen;
}
