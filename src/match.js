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

export function editDistance(left, right) {
  const a = String(left);
  const b = String(right);
  const rows = a.length + 1;
  const cols = b.length + 1;
  const prev = Array.from({ length: cols }, (_, index) => index);
  for (let i = 1; i < rows; i += 1) {
    let previousDiagonal = prev[0];
    prev[0] = i;
    for (let j = 1; j < cols; j += 1) {
      const current = prev[j];
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      prev[j] = Math.min(prev[j] + 1, prev[j - 1] + 1, previousDiagonal + cost);
      previousDiagonal = current;
    }
  }
  return prev[b.length];
}

function typoLimit(text) {
  const compact = text.replace(/\s/g, "");
  if (compact.length <= 3) return 0;
  if (compact.length <= 6) return 1;
  return 2;
}

function containsPhrase(haystack, needle) {
  if (!haystack || !needle) return false;
  const escaped = needle.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return new RegExp(`(?:^|\\s)${escaped}(?:\\s|$)`).test(haystack);
}

export function createMatcher(items, aliases) {
  const byId = Object.fromEntries(items.map((item) => [item.id, item]));
  const records = recordsFor(items, aliases);

  function poolFor(allowedIds) {
    const allowed = allowedIds ? new Set(allowedIds) : null;
    return {
      allowed,
      records: records.filter((record) => !allowed || allowed.has(record.id)),
    };
  }

  function exact(text, pool) {
    return pool.find((record) => record.text === text) || null;
  }

  function closestTypo(text, pool) {
    const limit = typoLimit(text);
    if (limit <= 0) return null;
    let best = null;
    for (const record of pool) {
      const distance = editDistance(text, record.text);
      if (distance === 0 || distance > limit) continue;
      // Short aliases should not absorb a longer unrelated word.
      if (Math.abs(record.text.length - text.length) > limit) continue;
      if (!best || distance < best.distance || (distance === best.distance && record.text.length < best.record.text.length)) {
        best = { record, distance };
      }
    }
    return best?.record || null;
  }

  function search(query, allowedIds) {
    const text = normalizeText(query);
    if (!text) return null;
    const { records: pool } = poolFor(allowedIds);
    const direct = exact(text, pool);
    if (direct) return byId[direct.id];

    const typo = closestTypo(text, pool);
    if (typo) return byId[typo.id];

    const fuse = new Fuse(pool, {
      keys: ["text"],
      includeScore: true,
      threshold: 0.38,
      ignoreLocation: true,
      minMatchCharLength: 2,
    });
    const hits = fuse.search(text);
    const best = hits[0];
    if (!best || best.score > 0.38) return null;
    const contained = hits.find((hit) => containsPhrase(hit.item.text, text) || containsPhrase(text, hit.item.text));
    const chosen = contained && contained.score <= best.score + 0.08 ? contained : best;
    // A short word must not match just because those letters sit inside a longer word.
    if (!contained && text.length <= 4 && !chosen.item.text.split(/\s+/).some((word) => word === text || editDistance(word, text) <= typoLimit(text))) {
      return null;
    }
    return byId[chosen.item.id] || null;
  }

  function suggest(query, allowedIds, limit = 6) {
    const text = normalizeText(query);
    const { records: pool } = poolFor(allowedIds);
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
    const ranked = pool
      .map((record) => ({ record, distance: editDistance(text, record.text), prefix: record.text.startsWith(text) || text.startsWith(record.text) }))
      .sort((left, right) => {
        if (left.prefix !== right.prefix) return left.prefix ? -1 : 1;
        return left.distance - right.distance;
      });
    const seen = new Set();
    const out = [];
    for (const entry of ranked) {
      if (seen.has(entry.record.id)) continue;
      if (!entry.prefix && entry.distance > typoLimit(text) + 1 && !entry.record.text.includes(text)) continue;
      seen.add(entry.record.id);
      out.push(byId[entry.record.id]);
      if (out.length >= limit) break;
    }
    return out;
  }

  return { search, suggest, byId };
}
