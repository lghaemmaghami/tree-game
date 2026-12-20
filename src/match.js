import Fuse from "fuse.js";
import { normalizeText } from "./profanity.js";

function recordsFor(items, aliases) {
  const records = [];
  for (const item of items) {
    const names = new Set([item.label, item.id.replaceAll("_", " "), ...(aliases[item.id] || []), ...(item.aliases || [])]);
    for (const name of names) {
      const text = normalizeText(name);
      if (text) records.push({ id: item.id, text, category: item.category });
    }
  }
  return records;
}

export function createMatcher(items, aliases) {
  const byId = Object.fromEntries(items.map((item) => [item.id, item]));
  const records = recordsFor(items, aliases);
  const fuse = new Fuse(records, {
    keys: ["text"],
    includeScore: true,
    threshold: 0.34,
    ignoreLocation: true,
    minMatchCharLength: 2,
  });

  function exact(text, allowed) {
    return records.find((record) => record.text === text && (!allowed || allowed.has(record.id))) || null;
  }

  function search(query, allowedIds) {
    const text = normalizeText(query);
    if (!text) return null;
    const allowed = allowedIds ? new Set(allowedIds) : null;
    const direct = exact(text, allowed) || (!allowed ? exact(text, null) : null);
    if (direct) return byId[direct.id];

    const hits = fuse.search(text).filter((hit) => !allowed || allowed.has(hit.item.id));
    const best = hits[0];
    if (!best || best.score > 0.34) return null;
    // Prefer a hit that contains the query or is contained by it when scores are close.
    const contained = hits.find((hit) => hit.item.text.includes(text) || text.includes(hit.item.text));
    const chosen = contained && contained.score <= (best.score + 0.08) ? contained : best;
    return byId[chosen.item.id] || null;
  }

  function suggest(query, allowedIds, limit = 6) {
    const text = normalizeText(query);
    const allowed = allowedIds ? new Set(allowedIds) : null;
    const pool = records.filter((record) => !allowed || allowed.has(record.id));
    if (!text) {
      const seen = new Set();
      const labels = [];
      for (const record of pool) {
        if (seen.has(record.id)) continue;
        seen.add(record.id);
        labels.push(byId[record.id]);
        if (labels.length >= limit) break;
      }
      return labels;
    }
    const local = new Fuse(pool, { keys: ["text"], includeScore: true, threshold: 0.45, ignoreLocation: true });
    const seen = new Set();
    const out = [];
    for (const hit of local.search(text)) {
      if (seen.has(hit.item.id)) continue;
      seen.add(hit.item.id);
      out.push(byId[hit.item.id]);
      if (out.length >= limit) break;
    }
    return out;
  }

  return { search, suggest, byId };
}
