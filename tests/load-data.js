import { DatabaseSync } from "node:sqlite";

const db = new DatabaseSync(new URL("../data/treevia.sqlite", import.meta.url).pathname);

function rows(sql) {
  return db.prepare(sql).all();
}

export function loadTestData() {
  const items = rows("SELECT id, label, category, unit, kg_co2e, source, source_url, confidence, notes, fact FROM items");
  const aliases = {};
  for (const row of rows("SELECT item_id, alias FROM aliases")) {
    if (!aliases[row.item_id]) aliases[row.item_id] = [];
    aliases[row.item_id].push(row.alias);
  }
  for (const item of items) item.aliases = aliases[item.id] || [];

  const accepted = {};
  for (const row of rows("SELECT prompt_id, item_id FROM prompt_items ORDER BY position")) {
    if (!accepted[row.prompt_id]) accepted[row.prompt_id] = [];
    accepted[row.prompt_id].push(row.item_id);
  }
  const prompts = rows("SELECT id, category, text, unit, kg_cap FROM prompts").map((prompt) => ({
    ...prompt,
    accepted_items: accepted[prompt.id] || [],
  }));
  const schedule = {};
  for (const row of rows("SELECT day, prompt_id FROM schedule ORDER BY day, slot")) {
    if (!schedule[row.day]) schedule[row.day] = [];
    schedule[row.day].push(row.prompt_id);
  }
  return { items, aliases, prompts, schedule };
}
