"use strict";

const app = document.querySelector("#app");
const qs = s => app.querySelector(s);
const esc = s => String(s).replace(/[&<>"']/g, x => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[x]);
const tlx = [
  ["mental", "Mental demand", "How much mental activity did the tasks require?", "Very low", "Very high"],
  ["physical", "Physical demand", "How much physical activity did the tasks require?", "Very low", "Very high"],
  ["temporal", "Temporal demand", "How hurried or rushed did you feel?", "Very low", "Very high"],
  ["performance_demand", "Perceived performance", "How successful were you at making the decisions?", "Perfect", "Failure"],
  ["effort", "Effort", "How hard did you have to work to achieve your level of performance?", "Very low", "Very high"],
  ["frustration", "Frustration", "How irritated, stressed, or discouraged did you feel?", "Very low", "Very high"]
];
const key = "hti-trading-pilot-token";
let token = "", state = null, busy = false, intervalId = null, phase = null, retry = null;
try { token = localStorage.getItem(key) || ""; } catch (_) { /* in-tab storage fallback */ }

function remember(t) {
  token = t;
  try { t ? localStorage.setItem(key, t) : localStorage.removeItem(key); } catch (_) { /* in-tab session */ }
}

async function api(path, data) {
  const headers = {"X-HTI-Session": token};
  if (data) headers["Content-Type"] = "application/json";
  const res = await fetch(path, {method: data ? "POST" : "GET", headers, body: data ? JSON.stringify(data) : undefined});
  const payload = await res.json();
  if (!res.ok) throw Object.assign(new Error(payload.error), {status: res.status});
  return payload;
}

const primary = (id, label, type = "button") => `<button class="primary" type="${type}" id="${id}">${label}</button>`;
const title = (tag, heading, sub = "") => `<p class="overline">${tag}</p><h1>${heading}</h1>${sub ? `<p class="subtitle">${sub}</p>` : ""}`;
const footer = () => state ? `<div class="footer"><span>Session ${esc(state.id)}${state.mode === "dry_run" ? " · DRY RUN" : ""}</span>${state.status === "active" ? '<button class="linkbutton" id="abort" type="button">End incomplete session</button>' : ""}</div>` : "";
const facts = s => `<dl class="factgrid">${[
  ["Current price", s.price], ["Up price", `${s.up} · ${s.probability}%`],
  ["Down price", `${s.down} · ${100 - s.probability}%`], ["Cost per unit traded", s.fee],
  ["Maximum downside loss", s.loss_cap], ["Starting position", "1 unit"]
].map(([a,b]) => `<div class="fact"><dt>${a}</dt><dd>${esc(b)}</dd></div>`).join("")}</dl>`;
const decisions = () => `<div class="actions">${[["BUY","Add one unit"],["HOLD","Keep one unit"],["SELL","Sell your unit"]]
  .map(([a,b]) => `<button type="button" class="decision" data-choice="${a}">${a}<small>${b}</small></button>`).join("")}</div>`;
const calculator = `<details class="calc"><summary>Calculator</summary><div class="calc-controls">
  <input id="calc-a" type="number" step="any" aria-label="First number"><select id="calc-op" aria-label="Operation"><option>+</option><option>−</option><option>×</option><option>÷</option></select>
  <input id="calc-b" type="number" step="any" aria-label="Second number"><button class="secondary" id="calc-run" type="button">=</button></div><output id="calc-out" aria-live="polite"></output></details>`;

function error(msg, action) {
  const box = qs(".error");
  box.innerHTML = `<p>${esc(msg)}</p>${action ? '<button id="retry" type="button" class="secondary">Retry</button>' : ""}`;
  if (action) qs("#retry").onclick = action;
}

function screen(body, clock = false) {
  clearInterval(intervalId);
  if (!clock) phase = null;
  app.innerHTML = `<section class="layout"><div class="error" role="alert"></div>${body}${footer()}</section>`;
  if (qs("#abort")) qs("#abort").onclick = () => {
    if (window.confirm("End this session? Already recorded responses are retained as an incomplete session.")) step("abort");
  };
  if (qs("#calc-run")) qs("#calc-run").onclick = () => {
    const a = qs("#calc-a").valueAsNumber, b = qs("#calc-b").valueAsNumber;
    const op = qs("#calc-op").value;
    let value = op === "+" ? a + b : op === "−" ? a - b : op === "×" ? a * b : a / b;
    qs("#calc-out").textContent = Number.isFinite(value) ? `Result: ${Number(value.toPrecision(10))}` : "Enter two valid numbers. Do not divide by zero.";
  };
}

function render(recovered = false) {
  retry = null;
  if (!state) {
    screen(`${title("Facilitator setup", "Run a trading session", "A short study of how people make simulated trading decisions. No real money or market accounts are involved.")}
      <div class="grid"><section class="card"><h2>Start a new session</h2><form id="start" class="stack">
      <label class="field">Session type<select name="mode"><option value="dry_run">Dry run · team testing only</option><option value="pilot">Pilot · real participant</option></select></label>
      <label class="field">Participant’s recent trading frequency<select name="experience"><option value="not_reported">Not reported</option><option value="none">No recent trading</option><option value="occasional">Less than monthly</option><option value="monthly_plus">Monthly or more</option></select></label>
      <label class="checkline" id="consent" hidden><input type="checkbox" name="consent">I have followed the course’s consent process and the participant has agreed to take part.</label>
      ${primary("start-button", "Create session", "submit")}<p class="hint plain">The app assigns an anonymous ID. Do not enter names or contact information.</p></form></section>
      <aside class="card"><h2>Export saved data</h2><p class="muted">Each ZIP contains session, trial, and workload CSVs. Pilot and test sessions stay separate.</p>
      <div class="exports"><a href="/exports/pilot">Download pilot data</a><a href="/exports/dry_run">Download dry-run data</a></div></aside></div>`);
    qs("[name=mode]").onchange = e => { qs("#consent").hidden = e.target.value !== "pilot"; qs("[name=consent]").required = !qs("#consent").hidden; };
    qs("#start").onsubmit = async ev => {
      ev.preventDefault();
      if (busy) return;
      const f = new FormData(ev.target);
      busy = true;
      qs("#start-button").disabled = true;
      try {
        const r = await api("/api/start", {mode:f.get("mode"), experience:f.get("experience"), consent_confirmed:f.has("consent")});
        remember(r.token); state = r.state; render();
      } catch (e) { error(e.message); qs("#start-button").disabled = false; }
      finally { busy = false; }
    };
    return;
  }
  const bind = (id, action) => { qs(`#${id}`).onclick = () => step(action); };
  const block = `Block ${state.block} of ${state.blocks}`;
  if (state.stage === "intro") {
    screen(`${title("Instructions", "Your trading task", "Choose the action with the best expected payoff without exceeding the stated loss cap.")}
      <section class="card narrow"><h2>How each decision works</h2><ol class="guide"><li>You begin each independent scenario holding one unit. Buy adds one, hold keeps it, and sell leaves none.</li>
      <li>Check the worst-case loss first. For every unit kept after your decision, include the drop from the current price to the down price. Add the transaction fee if you buy or sell.</li>
      <li>For actions within the cap, find the expected price by weighting each future price by its probability. Relative to holding, buying adds the expected price change minus the fee; selling subtracts that change and the fee. Holding gives zero incremental payoff.</li>
      <li>Make an initial choice, then confirm or change it on the review screen. If advice appears, it can be wrong. You have ${state.phase_seconds} seconds for each decision stage in the scored blocks.</li></ol>
      ${primary("next", "Try a practice trial")}</section>`);
    bind("next", "continue");
  } else if (state.stage === "practice") {
    screen(`${title("Practice · not scored", "Buy, hold, or sell?", "Work out the best permitted choice. This example is untimed and gives feedback.")}
      <section class="card narrow">${facts(state.practice)}${calculator}${decisions()}<div class="result" id="practice-result" role="status"></div>
      <button type="button" class="primary" id="next" disabled>Continue to study</button></section>`);
    app.querySelectorAll("[data-choice]").forEach(b => { b.onclick = () => {
      qs("#practice-result").textContent = `${b.dataset.choice === state.practice_answer ? "Correct." : "The best permitted choice is HOLD."} The expected terminal price is 103.10, but buying has a downside loss of 13, above the cap of 10. Holding loses at most 6 and has a better expected payoff than selling.`;
      qs("#next").disabled = false;
    }; });
    bind("next", "continue");
  } else if (state.stage === "ready" || state.stage === "between") {
    const first = state.stage === "ready";
    screen(`${title(block, first ? "Ready for the next block?" : "Ready for the next trial?")}
      <section class="card narrow"><p>${first ? "This block contains four scenarios. You will answer a short workload questionnaire after the block." : "The previous decision is saved. The next timer begins when you open the scenario."}</p>
      ${primary("next", first ? "Start block" : `Start trial ${state.trial + 1}`)}</section>`);
    bind("next", "begin");
  } else if (state.stage === "initial" || state.stage === "final") {
    const first = state.stage === "initial";
    screen(`<div class="task-header"><div>${title(`${block} · Trial ${state.trial} of 4`, first ? "Make an initial choice" : "Make your final choice")}</div>
      <div class="clock"><span id="time-left" aria-label="Seconds remaining">${state.phase_seconds}s</span><progress id="clock-bar" max="${state.phase_seconds * 1000}" value="${state.phase_seconds * 1000}" aria-label="Time remaining"></progress></div></div>
      <div class="grid"><section class="card" aria-label="Scenario facts"><h2>Trading scenario</h2>
      <p class="muted plain">Maximise expected payoff without exceeding the loss cap.</p>${facts(state.scenario)}${calculator}
      ${decisions()}<p class="hint phase-note">${first ? "Choose one action to continue to review." : "Choose again to confirm or revise your decision."}</p></section>
      <aside class="card advice"><h2>Review panel</h2>${state.advice ? `<strong>${esc(state.advice)}</strong>${state.explanation ? `<p>${esc(state.explanation)}</p>` : ""}` : ""}</aside></div>`, true);
    phase = null;
    const scheduled = state.revision;
    requestAnimationFrame(() => requestAnimationFrame(() => {
      if (state.revision !== scheduled || !qs("#time-left")) return;
      phase = {start: performance.now(), elapsed: recovered ? state.elapsed_ms : 0, valid: !recovered && !document.hidden};
      intervalId = setInterval(tick, 50);
      tick();
    }));
    app.querySelectorAll("[data-choice]").forEach(b => { b.onclick = () => choose(b.dataset.choice); });
  } else if (state.stage === "workload") {
    screen(`${title(block, "Rate the workload", "Think only about the block you just finished. Enter one rating from 0 to 100 for each question.")}
      <section class="card narrow"><form id="ratings" class="stack">${tlx.map(([key, label, prompt, lo, hi]) =>
        `<label class="rating"><span><b>${label}</b><small>${prompt}</small><small>0 = ${lo} · 100 = ${hi}</small></span>
        <input type="number" inputmode="numeric" min="0" max="100" step="1" required name="${key}"></label>`).join("")}
      ${primary("next", "Save ratings", "submit")}</form></section>`);
    qs("#ratings").onsubmit = ev => {
      ev.preventDefault();
      const scores = Object.fromEntries(Array.from(new FormData(ev.target), ([k,v]) => [k, Number(v)]));
      step("ratings", {scores});
    };
  } else if (state.stage === "debrief") {
    screen(`${title("Wrap-up", "Short debrief", "Optional: capture the participant’s observations before sharing how the advice was constructed.")}
      <section class="card narrow"><form id="debrief" class="stack"><label class="field">Anonymous notes<textarea rows="5" maxlength="1200" name="notes"></textarea></label>
      <p class="hint plain">Ask: What did you check? Why did you change or keep a choice? What was confusing? Do not enter names or other identifying details.</p>
      ${primary("next", "Save and finish", "submit")}</form></section>`);
    qs("#debrief").onsubmit = ev => { ev.preventDefault(); step("finish", {notes:new FormData(ev.target).get("notes")}); };
  } else {
    const complete = state.status === "complete";
    screen(`${title("Session saved", complete ? "Thank you for taking part" : "Incomplete session saved")}
      <section class="card narrow"><p>${complete ? "The recorded decisions and ratings have been saved. Some recommendations intentionally contained a detectable error. All trading scenarios were fictional." : "Any recorded responses are retained and the session is marked as incomplete in the export."}</p>
      ${primary("home", "Return to facilitator setup")}</section>`);
    qs("#home").onclick = () => { remember(""); state = null; render(); };
  }
}

function remaining() {
  return state.phase_seconds * 1000 - phase.elapsed - (performance.now() - phase.start);
}

function tick() {
  if (!phase || !qs("#time-left")) return;
  const left = Math.max(0, remaining());
  qs("#time-left").textContent = `${Math.ceil(left / 1000)}s`;
  qs("#clock-bar").value = left;
  if (!busy && !retry && left <= 0) choose(null);
}

function choose(choice) {
  if (!phase || busy || retry) return;
  if (remaining() <= 0) choice = null;
  const limit = state.phase_seconds * 1000;
  const ms = choice ? Math.min(limit, Math.round(phase.elapsed + performance.now() - phase.start)) : limit;
  step("decision", {choice, ms, valid: phase.valid && !document.hidden});
}

async function step(action, extra = {}) {
  if (busy) return;
  busy = true;
  const payload = {revision:state.revision, action, ...extra};
  retry = () => step(action, extra);
  const buttons = [...app.querySelectorAll("button:not(:disabled)")];
  buttons.forEach(b => { b.disabled = true; });
  try {
    state = await api("/api/step", payload);
    render();
  } catch (e) {
    if (e.status === 409) {
      try { state = await api("/api/state"); render(true); return; } catch (_) { /* offer retry below */ }
    }
    buttons.filter(b => !b.matches("[data-choice]") || action !== "decision").forEach(b => { b.disabled = false; });
    error(e.message || "Could not save. Retry without leaving this screen.", retry);
  } finally { busy = false; }
}

document.addEventListener("visibilitychange", () => { if (phase && document.hidden) phase.valid = false; });

async function boot() {
  if (!token) { render(); return; }
  try { state = await api("/api/state"); render(true); } catch (e) {
    if (e.status === 404) { remember(""); state = null; render(); return; }
    screen(title("Local connection", "Could not load the session"));
    error("Keep this browser open and verify the local server is running.", boot);
  }
}
boot();
