import { CONFIG, TIERS } from "./config.js";

export function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

export function rarityScore(share) {
  return clamp(1 - share, 0, 1);
}

export function impactScore(kg, kgCap) {
  if (!(kgCap > 0)) return 0;
  return 1 - clamp(kg / kgCap, 0, 1);
}

export function answerPoints({ share, kg, kgCap, repeated = false, a = CONFIG.rarityExponent, b = CONFIG.impactExponent }) {
  const rarity = rarityScore(share);
  const impact = impactScore(kg, kgCap);
  let points = Math.round(100 * rarity ** a * impact ** b);
  if (repeated) points = Math.round(points * CONFIG.repeatMultiplier);
  return clamp(points, 0, 100);
}

export function weightedMedian(entries) {
  const usable = entries
    .filter((entry) => entry.weight > 0 && Number.isFinite(entry.kg))
    .sort((left, right) => left.kg - right.kg);
  const total = usable.reduce((sum, entry) => sum + entry.weight, 0);
  if (!usable.length || total <= 0) return 0;
  let seen = 0;
  for (const entry of usable) {
    seen += entry.weight;
    if (seen >= total / 2) return entry.kg;
  }
  return usable[usable.length - 1].kg;
}

export function typicalKg(prompt, itemsById, priors) {
  const weights = priors[prompt.id] || {};
  return weightedMedian(
    prompt.accepted_items.map((id) => ({
      kg: itemsById[id]?.kg_co2e ?? 0,
      weight: weights[id] ?? 0,
    })),
  );
}

export function tierFor(score) {
  const safe = clamp(score, 0, 700);
  return TIERS.find((tier) => safe >= tier.min && safe <= tier.max) || TIERS[0];
}

export function formatKg(kg) {
  if (!Number.isFinite(kg)) return "0";
  if (Math.abs(kg) >= 10) return kg.toFixed(1);
  if (Math.abs(kg) >= 1) return kg.toFixed(2).replace(/0$/, "").replace(/\.$/, "");
  if (Math.abs(kg) >= 0.1) return kg.toFixed(2);
  return kg.toFixed(3).replace(/0+$/, "").replace(/\.$/, "");
}

export function tileFor(points, matched) {
  if (!matched || points <= 0) return "🥀";
  if (points < 25) return "🌱";
  if (points < 50) return "🌿";
  if (points < 75) return "🌳";
  return "🌲";
}
