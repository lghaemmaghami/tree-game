import { CATEGORIES, CONFIG } from "./config.js";
import { createMatcher } from "./match.js";
import { isRejectedInput } from "./profanity.js";
import { diveNumber, formatCountdown, msUntilNextUtcMidnight, promptsForDate, utcDateString } from "./schedule.js";
import { answerPoints, formatKg, tierFor, tileFor, typicalKg } from "./scoring.js";
import { buildShareText, shareResult } from "./share.js";
import { loadGameData } from "./db.js";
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
    const text = raw.trim();
    if (text) {
      state.store.unmatched.push({ date: today(), prompt_id: prompt.id, text: text.slice(0, 80) });
      state.store.unmatched = state.store.unmatched.slice(-100);
      persist();
    }
    state.query = text;
    state.message = text
      ? "That answer is not in the database. Try another one."
      : "Type an answer.";
    announce(state.message);
    render();
    return;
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

function growthBar(score) {
  const pct = Math.max(0, Math.min(100, (score / 700) * 100));
  return `
    <div class="growth">
      <div class="growth-label">
        <span>Grow the tree</span>
        <strong>${score} / 700</strong>
      </div>
      <div class="growth-track" role="meter" aria-valuemin="0" aria-valuemax="700" aria-valuenow="${score}" aria-label="Tree growth">
        <div class="growth-fill" style="width:${pct}%"></div>
      </div>
      <p class="growth-note">Higher score, taller tree.</p>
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
      <h1>Treevia</h1>
      <p class="lede">Seven everyday prompts. See the carbon, and grow the tree as tall as you can.</p>
    </header>
    ${nav("home")}
    <section class="card home-card">
      <div>
        <p class="kicker">Treevia #${number} · ${date} UTC</p>
        <h2>${done?.completed ? "Today's tree is planted" : inProgress ? "Continue today's Treevia" : "Today's Treevia is open"}</h2>
        <p>${done?.completed ? `${done.tier} · ${done.score}/700 · ${formatKg(done.kg)} kg` : "Same seven prompts for everyone until midnight UTC."}</p>
        <p class="countdown">Next round in <strong data-countdown>${formatCountdown(msUntilNextUtcMidnight())}</strong></p>
        <p>Streak: <strong>${streak}</strong> day${streak === 1 ? "" : "s"}</p>
        <div class="actions">
          ${
            done?.completed
              ? `<button class="primary" data-go="results">See today's results</button>`
              : `<button class="primary" data-go="play">${inProgress ? "Continue" : "Start Treevia"}</button>`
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
  const reveal = state.reveal;

  app.innerHTML = `
    ${nav("play")}
    ${growthBar(active.score)}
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
            <input id="answer" name="answer" autocomplete="off" autocapitalize="none" spellcheck="false" enterkeyhint="go" value="${escapeAttr(state.query)}" placeholder="Type an answer" />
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
  if (reveal) {
    document.querySelector("[data-next]")?.focus();
  } else {
    const input = document.querySelector("#answer");
    input?.focus();
    input?.addEventListener("input", (event) => {
      state.query = event.target.value;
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
      ${answer.source_url ? `<p class="fine"><a href="${escapeAttr(answer.source_url)}" target="_blank" rel="noreferrer">Source</a> · ${escapeHtml(sourceLabel(answer.source))} · ${escapeHtml(answer.unit || "")}</p>` : ""}
      <button class="primary" data-next>Next</button>
      <p class="fine">Press Enter for the next question.</p>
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
    ${growthBar(record.score)}
    <section class="card results-card">
      <div>
        <p class="kicker">Treevia #${diveNumber(today())}</p>
        <h2>${tier.name}</h2>
        <p>${tier.stage} · ${record.score} / 700</p>
        <p>${formatKg(record.kg)} kg across seven answers.</p>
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
        .map((answer, index) => renderResultAnswer(answer, index))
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

function promptTextFor(answer) {
  return state.data?.prompts.find((prompt) => prompt.id === answer.prompt_id)?.text || "";
}

function renderResultAnswer(answer, index) {
  const category = CATEGORIES[index]?.label || "";
  const question = promptTextFor(answer);
  const typed = answer.input ? escapeHtml(answer.input) : "";
  const matchedLabel = escapeHtml(answer.label);
  const footprint = answer.matched ? `${formatKg(answer.kg)} kg` : answer.skipped ? "Skipped" : "No match";
  return `
    <li class="answer-row">
      <div class="answer-row-top">
        <span class="answer-tile" aria-hidden="true">${tileFor(answer.points, answer.matched)}</span>
        <div class="answer-row-copy">
          <p class="kicker">${escapeHtml(category)} · ${index + 1} of 7</p>
          <h3>${escapeHtml(question)}</h3>
        </div>
        <p class="answer-points"><strong>${answer.points}</strong><span>pts</span></p>
      </div>
      <dl class="answer-facts">
        <div>
          <dt>You typed</dt>
          <dd>${typed || (answer.skipped ? "Nothing, the timer ran out" : "—")}</dd>
        </div>
        <div>
          <dt>Matched as</dt>
          <dd>${matchedLabel}</dd>
        </div>
        <div>
          <dt>Footprint</dt>
          <dd>${footprint}</dd>
        </div>
      </dl>
    </li>
  `;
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
      <p>Each finished round adds a tree. Streaks add rings. Current streak: ${streak}.</p>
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
          : `<p class="fine">Finish a round and its tree will stand here.</p>`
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
      <h2>What this round measures</h2>
      <p>Treevia compares everyday answers with published average footprints. It is educational, not a personal carbon audit. Figures vary by region, season, and how something was made.</p>
      <h3>Sources</h3>
      <ul>
        <li>Food: Poore &amp; Nemecek (2018), via Our World in Data, CC BY. Protein footprints from the same study are stored as a cross-check. More foods use Agribalyse 3.1 from ADEME, scaled to a stated serving.</li>
        <li>Travel: Our World in Data travel chart, based on UK DESNZ factors, CC BY. Walking and cycling notes come from the same article.</li>
        <li>US travel, waste, and grid: EPA GHG Emission Factors Hub 2025, including eGRID electricity and WARM-based waste factors. US government work.</li>
        <li>Electricity: Ember world grid intensity, via Our World in Data, CC BY. Most electricity answers use the latest world average, not a local grid.</li>
        <li>Fuels, waste, materials, hotels, and some travel factors: UK DESNZ greenhouse gas conversion factors 2025, Open Government Licence.</li>
      </ul>
      <p>Answers are matched without regard to capital letters, and close typos are accepted.</p>
      <p>Low-confidence items show an Estimate badge. Helicopter, some appliance cycles, and refurbished goods are order-of-magnitude estimates and are labelled that way.</p>
      <h3>How scoring works</h3>
      <p>Each answer earns up to 100 points from rarity and carbon impact. Rare high-carbon answers score near zero. Those points grow the tree. The goal is to grow it as tall as possible, up to 700.</p>
      <p>Rarity in this version comes from curated priors, not live player counts. Nothing you type is sent to a server. Progress stays in this browser.</p>
      <p>Unmatched answers logged on this device: ${state.store.unmatched.length}.</p>
      <h3>Defaults for open questions</h3>
      <p>Answers are typed in. Nothing is offered as a multiple-choice list. Most footprints are global averages. Some travel, waste, and heating answers use US EPA factors, and those items say so on the reveal.</p>
    </section>
  `;
}

function sourceLabel(source) {
  const labels = {
    poore_nemecek_2018: "Poore & Nemecek 2018",
    agribalyse_31: "Agribalyse 3.1",
    desnz_2025: "UK DESNZ 2025",
    ember_via_owid: "Ember via Our World in Data",
    desnz_via_owid_travel: "UK DESNZ via Our World in Data",
    epa_2025: "US EPA 2025",
    estimate_low_confidence: "Estimate",
    owid_travel_discussion: "Our World in Data",
    defined_zero: "No operating emissions",
    icct_2025: "ICCT 2025",
    dolci_2024: "Dolci et al. 2024",
    which_2024: "Which? 2024",
    base_carbone: "ADEME Base Carbone",
  };
  return labels[source] || source || "";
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
    app.innerHTML = `<p class="lede">Loading today's Treevia…</p>`;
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

function onKeyDown(event) {
  if (event.key !== "Enter" || event.repeat || event.isComposing || event.defaultPrevented) return;
  if (routeFromHash() !== "play" || !state.reveal) return;
  const target = event.target;
  if (target instanceof HTMLElement) {
    if (target.closest("input, textarea, select, a")) return;
    if (target.closest("button") && !target.closest("[data-next]")) return;
  }
  event.preventDefault();
  advance();
}

async function loadData() {
  const data = await loadGameData();
  state.data = data;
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
  window.addEventListener("keydown", onKeyDown);
  setInterval(tickCountdown, 1000);

  try {
    await loadData();
  } catch (error) {
    app.innerHTML = `<p class="lede">Today's Treevia could not load. ${escapeHtml(error.message)}</p>`;
    return;
  }

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("./sw.js").catch(() => {});
  }

  render();
  if (routeFromHash() === "play" && !completedToday()) startTimer();
}
