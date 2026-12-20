import initSqlJs from "sql.js";
import wasmUrl from "sql.js/dist/sql-wasm.wasm?url";

function rows(db, sql) {
  const result = db.exec(sql);
  if (!result.length) return [];
  const { columns, values } = result[0];
  return values.map((value) => Object.fromEntries(columns.map((column, index) => [column, value[index]])));
}

export async function loadGameData() {
  const SQL = await initSqlJs({ locateFile: () => wasmUrl });
  const response = await fetch(new URL("./data/treevia.sqlite", location.href));
  if (!response.ok) throw new Error("Could not load the answer database");
  const db = new SQL.Database(new Uint8Array(await response.arrayBuffer()));

  const items = rows(
    db,
    "SELECT id, label, category, unit, kg_co2e, source, source_url, confidence, notes, fact FROM items",
  );
  const aliases = {};
  for (const row of rows(db, "SELECT item_id, alias FROM aliases")) {
    if (!aliases[row.item_id]) aliases[row.item_id] = [];
    aliases[row.item_id].push(row.alias);
  }
  for (const item of items) item.aliases = aliases[item.id] || [];

  const accepted = {};
  for (const row of rows(db, "SELECT prompt_id, item_id FROM prompt_items ORDER BY position")) {
    if (!accepted[row.prompt_id]) accepted[row.prompt_id] = [];
    accepted[row.prompt_id].push(row.item_id);
  }
  const prompts = rows(db, "SELECT id, category, text, unit, kg_cap FROM prompts").map((prompt) => ({
    ...prompt,
    accepted_items: accepted[prompt.id] || [],
  }));

  const schedule = {};
  for (const row of rows(db, "SELECT day, prompt_id FROM schedule ORDER BY day, slot")) {
    if (!schedule[row.day]) schedule[row.day] = [];
    schedule[row.day].push(row.prompt_id);
  }

  const priors = {};
  for (const row of rows(db, "SELECT prompt_id, item_id, weight FROM rarity_priors")) {
    if (!priors[row.prompt_id]) priors[row.prompt_id] = {};
    priors[row.prompt_id][row.item_id] = row.weight;
  }

  db.close();
  return { items, aliases, prompts, schedule, priors };
}
