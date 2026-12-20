import { CATEGORIES, CONFIG } from "./config.js";
import { createMatcher } from "./match.js";
import { isRejectedInput } from "./profanity.js";
import { diveNumber, formatCountdown, msUntilNextUtcMidnight, promptsForDate, utcDateString } from "./schedule.js";
import { answerPoints, formatKg, tierFor, tileFor, typicalKg } from "./scoring.js";
import { buildShareText, shareResult } from "./share.js";
import { loadState, saveState, streakLength } from "./storage.js";
import { renderTree } from "./tree.js";

const app = document.querySelector("#app");
const live = document.querySelector("#live");

const state = {
  data: null,
  matcher: null,
  store: loadState(),
  route: "home",
  reveal: null,
  timerId: null,
  secondsLeft: CONFIG.timerSeconds,
  query: "",
  message: "",
};

function today() {
  return utcDateString();
}

function persist() {
  saveState(state.store);
}

function announce(text) {
  live.textContent = text;
}

function routeFromHash() {
  const hash = location.hash.replace(/^#\/?/, "");
  if (["play", "results", "forest", "about"].includes(hash)) return hash;
  return "home";
}

function go(route) {
  location.hash = route === "home" ? "#/" : `#/${route}`;
}

function completedToday() {
  return Boolean(state.store.history[today()]?.completed);
}

function currentDive() {
  return promptsForDate(today(), state.data.schedule, state.data.prompts);
}

function ensureActive() {
  const date = today();
  if (state.store.active?.date === date) return state.store.active;
  state.store.active = {
    date,
    index: 0,
    answers: [],
    kg: 0,
    score: 0,
    used: [],
  };
  persist();
  return state.store.active;
}

function stopTimer() {
  if (state.timerId) {
    clearInterval(state.timerId);
    state.timerId = null;
  }
}

function startTimer() {
  stopTimer();
  if (state.store.settings.relaxed || state.reveal) return;
  state.secondsLeft = CONFIG.timerSeconds;
  state.timerId = setInterval(() => {
    state.secondsLeft -= 1;
    const ring = document.querySelector("[data-timer]");
    if (ring) ring.textContent = String(Math.max(0, state.secondsLeft));
    const arc = document.querySelector("[data-timer-arc]");
    if (arc) arc.style.strokeDashoffset = String(100 - (state.secondsLeft / CONFIG.timerSeconds) * 100);
    if (state.secondsLeft <= 0) {
      stopTimer();
      submitAnswer("", { skipped: true });
    }
  }, 1000);
}

function branchState(answers) {
  return CATEGORIES.map((category, index) => ({
    category: category.id,
    points: answers[index]?.points || 0,
  }));
}

function finishDive(active) {
  const tier = tierFor(active.score);
  const record = {
    completed: true,
    answers: active.answers,
    score: active.score,
    kg: active.kg,
    tier: tier.name,
    stage: tier.stage,
    netZero: active.kg <= CONFIG.budgetKg,
  };
  state.store.history[active.date] = record;
  state.store.active = null;
  persist();
  state.reveal = null;
  go("results");
}

function submitAnswer(raw, { skipped = false } = {}) {
  const active = ensureActive();
  const prompts = currentDive();
  const prompt = prompts[active.index];
  if (!prompt || state.reveal) return;

  if (!skipped) {
    if (isRejectedInput(raw)) {
      state.message = "Try a different answer.";
      announce(state.message);
      render();
      return;
    }
  }

  const item = skipped ? null : state.matcher.search(raw, prompt.accepted_items);
  if (!skipped && !item) {
    state.store.unmatched.push({ date: today(), prompt_id: prompt.id, text: raw.trim().slice(0, 80) });
    state.store.unmatched = state.store.unmatched.slice(-100);
  }

  const repeated = Boolean(item && active.used.includes(item.id));
  const share = item ? state.data.priors[prompt.id]?.[item.id] ?? 0.02 : 0;
  const points = item
    ? answerPoints({ share, kg: item.kg_co2e, kgCap: prompt.kg_cap, repeated })
    : 0;
  const typical = typicalKg(prompt, state.matcher.byId, state.data.priors);
  const answer = {
    prompt_id: prompt.id,
    category: prompt.category,
    input: skipped ? "" : raw.trim(),
    item_id: item?.id || null,
    label: item?.label || (skipped ? "Skipped" : "Not in database"),
    kg: item ? item.kg_co2e : 0,
    typical,
    points,
    matched: Boolean(item),
    skipped,
    repeated,
    fact: item?.fact || (skipped ? "The timer ran out, so this branch stays bare." : "That answer is not in the database yet, so it scores nothing today."),
    confidence: item?.confidence || null,
    source: item?.source || null,
    source_url: item?.source_url || null,
    unit: item?.unit || prompt.unit,
    notes: item?.notes || "",
  };

  active.answers.push(answer);
  active.kg = Number((active.kg + answer.kg).toFixed(4));
  active.score += points;
  if (item) active.used.push(item.id);
  persist();
  stopTimer();
  state.reveal = answer;
  state.query = "";
  state.message = "";
  announce(
    item
      ? `Your answer: ${formatKg(answer.kg)} kilograms. Typical answer: ${formatKg(typical)} kilograms. ${points} points.`
      : answer.fact,
  );
  render();
}

function advance() {
  const active = state.store.active;
  if (!active) return;
  state.reveal = null;
  active.index += 1;
  persist();
  if (active.index >= CONFIG.promptCount) {
    finishDive(active);
    return;
  }
  render();
  startTimer();
  document.querySelector("#answer")?.focus();
}

function nav(active) {
  return `
    <nav class="nav" aria-label="Main">
      <a href="#/" class="${active === "home" ? "is-active" : ""}">Home</a>
      <a href="#/forest" class="${active === "forest" ? "is-active" : ""}">Forest</a>
      <a href="#/about" class="${active === "about" ? "is-active" : ""}">About</a>
    </nav>
  `;
}

function budgetBar(kg) {
  const remaining = Math.max(0, CONFIG.budgetKg - kg);
  const pct = Math.max(0, Math.min(100, (remaining / CONFIG.budgetKg) * 100));
  const over = kg > CONFIG.budgetKg;
  return `
    <div class="budget ${over ? "is-over" : ""}">
      <div class="budget-label">
        <span>Daily budget</span>
        <strong>${formatKg(kg)} / ${CONFIG.budgetKg} kg CO2e</strong>
      </div>
      <div class="budget-track" role="meter" aria-valuemin="0" aria-valuemax="${CONFIG.budgetKg}" aria-valuenow="${Math.min(kg, CONFIG.budgetKg)}" aria-label="Carbon budget used">
        <div class="budget-fill" style="width:${pct}%"></div>
      </div>
      <p class="budget-note">${over ? "Over budget" : `${formatKg(remaining)} kg left`}</p>
    </div>
  `;
}

function renderHome() {
  const date = today();
  const done = state.store.history[date];
  const streak = streakLength(state.store.history, date);
  const number = diveNumber(date);
  const inProgress = state.store.active?.date === date && state.store.active.answers.length > 0;
  app.innerHTML = `
    <header class="top">
      <p class="eyebrow">Daily climate trivia</p>
      <h1>Footprint Dive</h1>
      <p class="lede">Seven everyday prompts. See the carbon, grow the tree.</p>
    </header>
    ${nav("home")}
    <section class="card home-card">
      <div>
        <p class="kicker">Dive #${number} · ${date} UTC</p>
        <h2>${done?.completed ? "Today's tree is planted" : inProgress ? "Continue today's Dive" : "Today's Dive is open"}</h2>
        <p>${done?.completed ? `${done.tier} · ${done.score}/700 · ${formatKg(done.kg)} kg` : "Same seven prompts for everyone until midnight UTC."}</p>
        <p class="countdown">Next Dive in <strong data-countdown>${formatCountdown(msUntilNextUtcMidnight())}</strong></p>
        <p>Streak: <strong>${streak}</strong> day${streak === 1 ? "" : "s"}</p>
        <div class="actions">
          ${
            done?.completed
              ? `<button class="primary" data-go="results">See today's results</button>`
              : `<button class="primary" data-go="play">${inProgress ? "Continue" : "Start Dive"}</button>`
          }
        </div>
        <label class="toggle">
          <input type="checkbox" data-relaxed ${state.store.settings.relaxed ? "checked" : ""} />
          Relaxed mode, no timer
        </label>
      </div>
      <div class="tree-panel" data-tree></div>
    </section>
    <p class="fine">Figures are averages for learning, not a personal audit. <a href="#/about">Sources and caveats</a>.</p>
  `;
  const history = done?.answers || state.store.active?.answers || [];
  renderTree(app.querySelector("[data-tree]"), {
    points: done?.score || state.store.active?.score || 0,
    branches: branchState(history),
    streak,
  });
}

function renderPlay() {
  if (completedToday()) {
    go("results");
    return;
  }
  const active = ensureActive();
  if (!state.reveal && active.answers.length > active.index) {
    state.reveal = active.answers[active.answers.length - 1];
  }
  const prompts = currentDive();
  const prompt = prompts[active.index];
  if (!prompt) {
    finishDive(active);
    return;
  }
  const category = CATEGORIES.find((entry) => entry.id === prompt.category);
  const suggestions = state.matcher.suggest(state.query, prompt.accepted_items, 6);
  const reveal = state.reveal;

  app.innerHTML = `
    ${nav("play")}
    ${budgetBar(active.kg)}
    <div class="play-layout">
      <section class="card play-card">
        <div class="play-head">
          <p class="kicker">${category.label} · ${active.index + 1} of 7</p>
          ${
            state.store.settings.relaxed
              ? `<span class="pill">Relaxed</span>`
              : `<div class="timer" aria-label="Seconds remaining"><svg viewBox="0 0 36 36" aria-hidden="true"><circle cx="18" cy="18" r="15.5" class="timer-bg"/><circle cx="18" cy="18" r="15.5" class="timer-arc" data-timer-arc pathLength="100" style="stroke-dashoffset:${100 - (state.secondsLeft / CONFIG.timerSeconds) * 100}"/></svg><span data-timer>${state.secondsLeft}</span></div>`
          }
        </div>
        <h2>${prompt.text}</h2>
        <p class="unit">Compared as ${prompt.unit}.</p>
        ${
          reveal
            ? renderReveal(reveal)
            : `
          <form class="answer-form" data-answer-form>
            <label for="answer">Your answer</label>
            <input id="answer" name="answer" autocomplete="off" spellcheck="false" value="${escapeAttr(state.query)}" placeholder="Type an answer" />
            <div class="suggest" role="listbox" aria-label="Suggestions">
              ${suggestions
                .map((item) => `<button type="button" class="chip" data-suggest="${escapeAttr(item.label)}">${escapeHtml(item.label)}</button>`)
                .join("")}
            </div>
            <p class="form-message" role="status">${escapeHtml(state.message)}</p>
            <button class="primary" type="submit">Reveal footprint</button>
          </form>`
        }
      </section>
      <aside class="card tree-card">
        <p class="kicker">Today's tree · ${active.score} pts</p>
        <div data-tree></div>
      </aside>
    </div>
  `;
  renderTree(app.querySelector("[data-tree]"), {
    points: active.score,
    branches: branchState(active.answers),
    streak: streakLength(state.store.history, today()),
  });
  if (!reveal) {
    const input = document.querySelector("#answer");
    input?.focus();
    input?.addEventListener("input", (event) => {
      state.query = event.target.value;
      const box = document.querySelector(".suggest");
      if (!box) return;
      const next = state.matcher.suggest(state.query, prompt.accepted_items, 6);
      box.innerHTML = next
        .map((item) => `<button type="button" class="chip" data-suggest="${escapeAttr(item.label)}">${escapeHtml(item.label)}</button>`)
        .join("");
    });
  }
}

function renderReveal(answer) {
  const diff = answer.kg - answer.typical;
  const diffLabel = `${diff > 0 ? "+" : ""}${formatKg(diff)} kg vs typical`;
  const high = answer.kg > answer.typical;
  return `
    <div class="reveal" aria-live="polite">
      <p class="kicker">${escapeHtml(answer.label)}</p>
      <p class="kg-line"><span>Your answer</span> <strong>${answer.matched ? `${formatKg(answer.kg)} kg` : "—"}</strong></p>
      <p class="kg-line"><span>Typical answer</span> <strong>${formatKg(answer.typical)} kg</strong></p>
      <p class="diff ${high ? "is-high" : "is-low"}">${answer.matched ? diffLabel : "No footprint scored"} · ${answer.points} points${answer.repeated ? " · repeat, half score" : ""}</p>
      ${answer.confidence === "low" ? `<p class="badge">Estimate</p>` : ""}
      <p>${escapeHtml(answer.fact)}</p>
      ${answer.source_url ? `<p class="fine"><a href="${escapeAttr(answer.source_url)}" target="_blank" rel="noreferrer">Source</a> · ${escapeHtml(answer.unit || "")}</p>` : ""}
      <button class="primary" data-next>Next</button>
    </div>
  `;
}

function renderResults() {
  const record = state.store.history[today()];
  if (!record?.completed) {
    go(completedToday() ? "home" : "play");
    return;
  }
  const tier = tierFor(record.score);
  app.innerHTML = `
    ${nav("results")}
    ${budgetBar(record.kg)}
    <section class="card results-card">
      <div>
        <p class="kicker">Dive #${diveNumber(today())}</p>
        <h2>${tier.name}</h2>
        <p>${tier.stage} · ${record.score} / 700</p>
        ${record.netZero ? `<p class="hero">Net Zero Hero · stayed within ${CONFIG.budgetKg} kg</p>` : `<p>${formatKg(record.kg)} kg across seven answers.</p>`}
        <pre class="share-grid" data-share-text></pre>
        <div class="actions">
          <button class="primary" data-share>Share grid</button>
          <button class="ghost" data-go="forest">Open forest</button>
        </div>
        <p class="form-message" data-share-status></p>
      </div>
      <div class="tree-panel" data-tree></div>
    </section>
    <ol class="answer-list">
      ${record.answers
        .map((answer, index) => {
          const label = CATEGORIES[index]?.label || "";
          return `<li><span>${tileFor(answer.points, answer.matched)}</span> <strong>${label}</strong> ${escapeHtml(answer.label)} · ${answer.matched ? `${formatKg(answer.kg)} kg` : "no match"} · ${answer.points} pts</li>`;
        })
        .join("")}
    </ol>
  `;
  renderTree(app.querySelector("[data-tree]"), {
    points: record.score,
    branches: branchState(record.answers),
    streak: streakLength(state.store.history, today()),
  });
  const text = shareText(record);
  app.querySelector("[data-share-text]").textContent = text;
}

function shareText(record) {
  const tier = tierFor(record.score);
  const url = `${location.origin}${location.pathname}`;
  return buildShareText({
    diveNumber: diveNumber(today()),
    tierName: tier.name,
    score: record.score,
    kg: record.kg,
    answers: record.answers,
    siteUrl: url,
  });
}

function renderForest() {
  const days = Object.entries(state.store.history)
    .filter(([, record]) => record.completed)
    .sort(([a], [b]) => a.localeCompare(b));
  const streak = streakLength(state.store.history, today());
  app.innerHTML = `
    ${nav("forest")}
    <section class="card">
      <p class="kicker">Forest</p>
      <h2>${days.length} tree${days.length === 1 ? "" : "s"} planted</h2>
      <p>Each finished Dive adds a tree. Streaks add rings. Current streak: ${streak}.</p>
    </section>
    <div class="forest">
      ${
        days.length
          ? days
              .map(
                ([date, record]) => `
            <article class="forest-tree">
              <div data-forest="${date}"></div>
              <p>${date}</p>
              <p>${record.tier} · ${record.score}</p>
            </article>`,
              )
              .join("")
          : `<p class="fine">Finish a Dive and its tree will stand here.</p>`
      }
    </div>
  `;
  for (const [date, record] of days) {
    const node = app.querySelector(`[data-forest="${date}"]`);
    renderTree(node, { points: record.score, branches: branchState(record.answers), streak: 0, compact: true });
  }
}

function renderAbout() {
  app.innerHTML = `
    ${nav("about")}
    <section class="card prose">
      <p class="kicker">About</p>
      <h2>What this Dive measures</h2>
      <p>Footprint Dive compares everyday answers with published average footprints. It is educational, not a personal carbon audit. Figures vary by region, season, and how something was made.</p>
      <h3>Sources</h3>
      <ul>
        <li>Food: Poore &amp; Nemecek (2018), via Our World in Data, CC BY.</li>
        <li>Travel: Our World in Data travel chart, based on UK DESNZ factors, CC BY. Walking and cycling notes come from the same article.</li>
        <li>Electricity: Ember world grid intensity, via Our World in Data, CC BY. The game uses the latest world average, not a local grid.</li>
        <li>Fuels, waste, materials, hotels, and some travel factors: UK DESNZ greenhouse gas conversion factors 2025, Open Government Licence.</li>
      </ul>
      <p>Low-confidence items show an Estimate badge. Helicopter, some appliance cycles, and refurbished goods are order-of-magnitude estimates and are labelled that way.</p>
      <h3>How scoring works</h3>
      <p>Each answer earns up to 100 points from rarity and carbon impact. Rare high-carbon answers score near zero. The daily budget is ${CONFIG.budgetKg} kg CO2e. Staying inside it earns Net Zero Hero.</p>
      <p>Rarity in this version comes from curated priors, not live player counts. Nothing you type is sent to a server. Progress stays in this browser.</p>
      <p>Unmatched answers logged on this device: ${state.store.unmatched.length}.</p>
      <h3>Defaults for open questions</h3>
      <p>The budget is a fixed 10 kg each day. Answers are free text with suggestions. Footprints are global averages until a later region pack.</p>
    </section>
  `;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function escapeAttr(value) {
  return escapeHtml(value).replaceAll("'", "&#39;");
}

function render() {
  state.route = routeFromHash();
  if (!state.data) {
    app.innerHTML = `<p class="lede">Loading today's Dive…</p>`;
    return;
  }
  if (state.route === "play") renderPlay();
  else if (state.route === "results") renderResults();
  else if (state.route === "forest") renderForest();
  else if (state.route === "about") renderAbout();
  else renderHome();
}

function onClick(event) {
  const goTarget = event.target.closest("[data-go]");
  if (goTarget) {
    go(goTarget.getAttribute("data-go"));
    return;
  }
  const suggest = event.target.closest("[data-suggest]");
  if (suggest) {
    state.query = suggest.getAttribute("data-suggest");
    const input = document.querySelector("#answer");
    if (input) input.value = state.query;
    submitAnswer(state.query);
    return;
  }
  if (event.target.closest("[data-next]")) {
    advance();
    return;
  }
  if (event.target.closest("[data-share]")) {
    const record = state.store.history[today()];
    shareResult(shareText(record)).then((result) => {
      const status = document.querySelector("[data-share-status]");
      if (status) status.textContent = result === "copied" ? "Copied to clipboard." : result === "shared" ? "Share sheet opened." : "";
    });
  }
}

function onSubmit(event) {
  const form = event.target.closest("[data-answer-form]");
  if (!form) return;
  event.preventDefault();
  const value = new FormData(form).get("answer");
  submitAnswer(String(value || ""));
}

function onChange(event) {
  if (event.target.matches("[data-relaxed]")) {
    state.store.settings.relaxed = event.target.checked;
    persist();
  }
}

async function loadData() {
  const base = new URL("./data/", location.href);
  const names = ["items", "aliases", "prompts", "schedule", "rarity_priors"];
  const entries = await Promise.all(
    names.map(async (name) => {
      const response = await fetch(new URL(`${name}.json`, base));
      if (!response.ok) throw new Error(`Could not load ${name}.json`);
      return [name, await response.json()];
    }),
  );
  const data = Object.fromEntries(entries);
  state.data = {
    items: data.items,
    aliases: data.aliases,
    prompts: data.prompts,
    schedule: data.schedule,
    priors: data.rarity_priors,
  };
  state.matcher = createMatcher(state.data.items, state.data.aliases);
}

function tickCountdown() {
  const node = document.querySelector("[data-countdown]");
  if (node) node.textContent = formatCountdown(msUntilNextUtcMidnight());
}

export async function start() {
  window.addEventListener("hashchange", () => {
    stopTimer();
    state.reveal = null;
    render();
    if (routeFromHash() === "play" && !completedToday()) startTimer();
  });
  app.addEventListener("click", onClick);
  app.addEventListener("submit", onSubmit);
  app.addEventListener("change", onChange);
  setInterval(tickCountdown, 1000);

  try {
    await loadData();
  } catch (error) {
    app.innerHTML = `<p class="lede">Today's Dive could not load. ${escapeHtml(error.message)}</p>`;
    return;
  }

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("./sw.js").catch(() => {});
  }

  render();
  if (routeFromHash() === "play" && !completedToday()) startTimer();
}
