"use strict";
const $ = id => document.getElementById(id);

// Small element builder. Text is always set as text, never as HTML.
function h(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "class") e.className = v;
    else if (v === true) e.setAttribute(k, "");
    else if (v !== false && v != null) e.setAttribute(k, v);
  }
  e.append(...kids.flat().filter(x => x != null && x !== false));
  return e;
}

const state = {
  mode: "class", classData: null, classResult: null, editing: false, fromClass: false,
  config: null, topic: "subtraction", sample: null, answers: [], result: null,
  aiRules: [], tries: null, aiNote: "", busy: false,
  hits: 0, guesses: 0, opened: null, version: 0,
};
const isSub = () => state.topic === "subtraction";
const frac = (n, d) => h("span", { class: "frac" }, h("i", {}, String(n)), h("i", {}, String(d)));
const same = (a, b) => isSub() ? a === b : a && b && a[0] * b[1] === b[0] * a[1];
const answerText = a => a == null ? "no answer" : isSub() ? String(a) : `${a[0]}/${a[1]}`;
const answerNode = a => a == null ? "?" : isSub() ? String(a) : frac(...a);
const questionNodes = q => isSub() ? [`${q[0]} − ${q[1]}`] : [frac(q[0], q[1]), "+", frac(q[2], q[3])];
const sayQuestion = q => isSub() ? `${q[0]} minus ${q[1]}` : `${q[0]} over ${q[1]} plus ${q[2]} over ${q[3]}`;

async function api(path, body) {
  let r;
  try {
    r = await fetch(path, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch { throw new Error("Can’t reach WhyWrong. Check your connection and try again."); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Those answers can’t be read. Use whole numbers only.");
  return data;
}
const payload = () => ({ topic: state.topic, answers: state.answers, ai_rules: state.aiRules });

async function update() {
  const version = ++state.version;
  $("error").textContent = "";
  if (!state.answers.length) { state.result = null; render(); return; }
  try {
    const result = await api("/api/diagnose", payload());
    if (version !== state.version) return;
    state.result = result;
  } catch (e) {
    if (version !== state.version) return;
    state.result = null;
    $("error").textContent = e.message;
  }
  render();
}

// On a phone the board sits below the page, so bring it into view.
function showBoard() {
  if (matchMedia("(max-width:900px)").matches) $("board").parentElement.scrollIntoView({ block: "start" });
}
function reset(answers = [], sample = null) {
  Object.assign(state, { answers: answers.map(x => ({ q: [...x.q], a: x.a })), sample, result: null, aiRules: [], tries: null,
    aiNote: "", hits: 0, guesses: 0, opened: null });
  return update();
}

/* ---------- reading answers ---------- */
function whole(text) {
  const t = text.trim();
  return /^\d{1,5}$/.test(t) ? Number(t) : null;
}
function check(q, a) {
  if ([...q, ...[a].flat()].some(x => x == null)) return "Fill every box with a whole number.";
  if (isSub() && q[0] < q[1]) return "Put the larger number first.";
  if (isSub() && q[0] > 9999) return "Use numbers up to 9999.";
  if (!isSub() && q.some(x => x < 1 || x > 99)) return "Use numbers from 1 to 99 in each fraction.";
  if (!isSub() && a[1] < 1) return "The bottom of a fraction can’t be 0.";
  if (state.answers.some(x => x.q.join() === q.join())) return "That sum is already on the page. Remove it first to change the answer.";
  if (state.answers.length >= 30) return "One page holds 30 answers. Remove some first.";
  return "";
}
function box(label) {
  return h("input", { inputmode: "numeric", maxlength: 5, "aria-label": label, required: true });
}
function answerInputs() {
  return isSub() ? box("Student’s answer")
    : h("span", { class: "frac" }, box("Top of the student’s answer"), box("Bottom of the student’s answer"));
}
const readAnswer = inputs => isSub() ? whole(inputs[0].value) : inputs.map(i => whole(i.value));

function buildEntry() {
  const f = $("fields");
  if (isSub()) f.replaceChildren(box("Top number"), "−", box("Number taken away"), "=", answerInputs());
  else f.replaceChildren(
    h("span", { class: "frac" }, box("First fraction, top"), box("First fraction, bottom")), "+",
    h("span", { class: "frac" }, box("Second fraction, top"), box("Second fraction, bottom")), "=", answerInputs());
  $("bulk-label").textContent = isSub() ? "One per line, like 52 - 27 = 35" : "One per line, like 1/2 + 1/3 = 2/5";
}

$("entry").addEventListener("submit", e => {
  e.preventDefault();
  const inputs = [...$("fields").querySelectorAll("input")];
  const n = isSub() ? 2 : 4;
  const q = inputs.slice(0, n).map(i => whole(i.value)), a = readAnswer(inputs.slice(n));
  const problem = check(q, a);
  if (problem) { $("error").textContent = problem; return; }
  state.answers.push({ q, a });
  state.opened = null;
  inputs.forEach(i => { i.value = ""; });
  inputs[0].focus({ preventScroll: true });
  update();
});

$("bulk-add").addEventListener("click", async () => {
  const lines = $("bulk").value.split("\n").filter(l => l.trim());
  const pattern = isSub() ? /^\s*(\d+)\s*[-−–]\s*(\d+)\s*=\s*(\d+)\s*$/
    : /^\s*(\d+)\s*\/\s*(\d+)\s*\+\s*(\d+)\s*\/\s*(\d+)\s*=\s*(\d+)\s*\/\s*(\d+)\s*$/;
  const skipped = [];
  for (const line of lines) {
    const m = line.match(pattern);
    const v = m && m.slice(1).map(whole);
    const q = v && v.slice(0, isSub() ? 2 : 4), a = v && (isSub() ? v[2] : v.slice(4));
    if (!v || check(q, a)) skipped.push(line.trim());
    else state.answers.push({ q, a });
  }
  $("bulk").value = skipped.join("\n");
  state.opened = null;
  await update();
  if (skipped.length) $("error").textContent = `Couldn’t add ${skipped.length} line${skipped.length > 1 ? "s" : ""}. They’re still in the box to fix.`;
});
$("clear").addEventListener("click", () => { state.fromClass = false; reset(); });

/* ---------- the student's page ---------- */
function columnSum(x) {
  const [a, b] = x.q.map(String), ans = String(x.a);
  const w = Math.max(a.length, b.length + 1, ans.length);
  const cells = (s, cls) => [...s.padStart(w, " ")].map(c => h("span", { class: cls || "" }, c.trim()));
  const bottom = cells(b, "last");
  bottom[0].textContent = "−";
  return h("div", { class: "digits", style: `grid-template-columns:repeat(${w},var(--cell))` },
    cells(a), bottom, cells(ans, "given"));
}
function renderPage() {
  const r = state.result;
  const lead = r && (r.status === "identified" || r.status === "needs_more") ? r.rules[0] : null;
  $("sums").replaceChildren(...state.answers.map((x, i) => {
    const m = r && r.marks[i];
    const said = h("span", { class: "given" }, answerNode(x.a));
    const marks = m && h("div", { class: "mark" },
      h("p", { class: m.ok ? "yes" : "no" }, m.ok ? "Correct" : `Should be ${answerText(m.correct)}`),
      lead && h("p", {}, lead.miss.includes(i) ? `Rule gives ${answerText(lead.outs[i])}, so this may be a slip`
        : `Rule also gives ${answerText(lead.outs[i])}`));
    return h("div", { class: "sum" + (m && !m.ok ? " wrong" : ""), role: "group",
      "aria-label": `${sayQuestion(x.q)}. Student wrote ${answerText(x.a)}` },
      isSub() ? columnSum(x) : h("div", { class: "fraction-sum" }, questionNodes(x.q), "=", said), marks,
      h("button", { type: "button", class: "remove", "aria-label": `Remove ${sayQuestion(x.q)}`,
        onclick: () => { state.answers.splice(i, 1); state.aiRules = []; state.tries = null; state.opened = null; update(); } }, "×"));
  }));
  $("samples").replaceChildren(...state.config.samples[state.topic].map(s =>
    h("button", { type: "button", "aria-pressed": String(state.sample === s.name), onclick: () => { state.fromClass = false; reset(s.answers, s.name).then(showBoard); } },
      h("b", {}, s.name), h("span", {}, s.hint))));
  $("topics").replaceChildren(...Object.entries(state.config.topics).map(([id, t]) =>
    h("button", { type: "button", "aria-pressed": String(id === state.topic), onclick: () => {
      if (id === state.topic) return;
      state.topic = id; state.fromClass = false; buildEntry(); $("bulk").value = "";
      $("class-text").value = ""; $("class-paste").open = false;
      // Old answers belong to the other topic, so clear them before drawing
      Object.assign(state, { answers: [], result: null, classData: null, classResult: null, tries: null, opened: null });
      buildGrid(); editing(false);
      loadClass(state.config.classes[id]);
      const first = state.config.samples[id][0];
      reset(first.answers, first.name);
    } }, t.title)));
}

/* ---------- the teacher's board ---------- */
function nextForm(button, sealed) {
  const { q, predictions } = state.result.question;
  const err = h("p", { role: "alert" });
  return h("div", {}, h("form", { autocomplete: "off", novalidate: true, onsubmit: e => {
    e.preventDefault();
    const a = readAnswer([...e.target.querySelectorAll("input")]);
    const problem = check(q, a);
    if (problem) { err.textContent = problem; return; }
    state.opened = null;
    if (sealed) {
      const guess = predictions[0].a, hit = same(guess, a);
      state.guesses++; if (hit) state.hits++;
      state.opened = { q, guess, a, hit };
    }
    state.answers.push({ q, a });
    update();
  } }, h("span", { class: "question" }, questionNodes(q), " ="), answerInputs(), h("button", { class: "chalk" }, button)), err);
}
const slip = (guess, open) => h("div", { class: "slip" + (open ? " open" : "") },
  h("div", { class: "inside" }, h("span", open ? {} : { "aria-hidden": "true" }, answerNode(guess)),
    h("div", { class: "flap", "aria-hidden": String(!!open) }, "Prediction sealed inside")));

function openedSlip() {
  const o = state.opened;
  if (!o) return null;
  const s = slip(o.guess, false);
  requestAnimationFrame(() => requestAnimationFrame(() => s.classList.add("open")));
  return h("div", { class: "next" },
    h("h3", {}, "Our prediction for ", h("span", {}, isSub() ? `${o.q[0]} − ${o.q[1]}` : `${o.q[0]}/${o.q[1]} + ${o.q[2]}/${o.q[3]}`)), s,
    h("p", { class: "verdict" + (o.hit ? " hit" : "") }, o.hit ? `Right. The student wrote ${answerText(o.a)} too.`
      : `Not this time. The student wrote ${answerText(o.a)}.`),
    h("p", { class: "soft" }, `${state.hits} of ${state.guesses} predictions right for this student.`));
}
function ruleDetails(r) {
  return [
    r.origin === "ai" && h("p", { class: "soft" }, r.hidden != null
      ? "Proposed by AI, then tested by running it. It also got an answer right that the AI was never shown."
      : "Proposed by AI, then tested by running it. There were too few mistakes to hide one, so treat it with care until a prediction comes true."),
    r.teach && h("h3", {}, "Try this with the student"), r.teach && h("p", { class: "teach" }, r.teach),
    h("details", {}, h("summary", {}, "See the rule as code"), h("pre", { tabindex: "0" }, r.source)),
  ];
}
function tries() {
  if (!state.tries || !state.tries.length) return null;
  return h("details", { open: !state.aiRules.length }, h("summary", {}, `What the AI tried (${state.tries.length})`),
    h("ul", { class: "tries" }, state.tries.map(t => h("li", {}, h("b", {}, t.name), h("span", { class: "soft" }, t.detail + ".")))));
}
async function searchWithAI() {
  const version = state.version;
  state.busy = true; state.aiNote = ""; state.tries = null; state.opened = null; render();
  const started = Date.now();
  const clock = setInterval(() => {
    const e = $("ai-clock"), n = Math.round((Date.now() - started) / 1000);
    if (e) e.textContent = `${n} second${n === 1 ? "" : "s"}. ${n > 20 ? "The AI service is busy or limiting us. Still trying." : "This often takes up to a minute."}`;
  }, 1000);
  let found = null, note = "";
  try { found = await api("/api/discover", { ...payload(), ai_rules: [] }); } catch (e) { note = e.message; }
  clearInterval(clock);
  state.busy = false;
  if (version !== state.version) { render(); return; }  // the page changed while we searched
  state.aiNote = note;
  if (found) {
    state.tries = found.tried;
    state.aiRules = found.found.map(({ id, name, why, teach, source, hidden }) => ({ id, name, why, teach, source, hidden }));
    if (!state.aiRules.length) state.aiNote = "None of the AI’s ideas reproduced the answers, so we won’t guess.";
  }
  update();
}
function aiPanel() {
  const n = state.result.wrong;
  if (!state.config.ai) return h("div", { class: "next" }, h("h3", {}, "AI search is switched off"),
    h("p", {}, "With an AI key, WhyWrong can propose new rules and test them. The README explains how to add one."));
  return h("div", { class: "next" }, h("h3", {}, "Look for a rule we haven’t seen"),
    h("p", {}, "AI proposes new rules. Each one is run against the answers, and only rules that reproduce all of them are kept."),
    n < 2 ? h("p", {}, "Add one more wrong answer to start.")
      : h("p", {}, h("button", { type: "button", class: "chalk", disabled: state.busy, onclick: searchWithAI },
        state.busy ? "Asking AI and testing its ideas…" : "Search with AI")),
    state.busy && h("p", { class: "soft", id: "ai-clock", "aria-live": "off" }, "This often takes up to a minute."),
    state.aiNote && h("p", { role: "alert" }, state.aiNote));
}

function boardContent() {
  const r = state.result;
  if (!r) return [h("h2", {}, "Wrong answers usually follow a rule"),
    h("p", {}, "Add a student’s answers on the left, or pick a made-up student."),
    h("p", {}, "You can also play the student. Choose a wrong way to do these sums, stick to it, and see if WhyWrong works it out.")];
  const lead = r.rules[0];
  if (r.status === "all_correct") return [openedSlip(), h("h2", {}, "No mistakes yet"),
    h("p", {}, "Every answer is right, so there is nothing to explain."),
    r.question && h("div", { class: "next" }, h("h3", {}, "Ask this next"), h("p", { class: "soft" }, "It catches the widest range of common mistakes."), nextForm("Add answer"))];
  if (r.status === "no_fit") return [openedSlip(), h("h2", {}, "Not enough evidence to name a rule"),
    h("p", {}, `We ran ${r.tested} wrong rules. None reproduces these answers.`),
    h("p", { class: "soft" }, "The student may be using a rule we don’t know, or making careless slips."), aiPanel(), tries(),
    r.near.length && h("details", {}, h("summary", {}, "Closest rules"), h("ul", { class: "tries" }, r.near.map(n =>
      h("li", {}, h("b", {}, n.name), h("span", { class: "soft" }, `Explains ${n.explained} of ${r.wrong} wrong answers.`)))))];
  if (r.status === "ambiguous") {
    const says = Object.fromEntries(r.question ? r.question.predictions.map(p => [p.id, p.a]) : []);
    return [openedSlip(), h("h2", {}, `${r.rules.length} different rules explain this`),
      h("p", {}, "The same wrong answers, for different reasons. One more question can tell them apart."),
      r.question && h("div", { class: "next" }, h("h3", {}, "Ask the student this"), nextForm("Add answer")),
      h("h3", {}, "What each answer would mean"),
      h("ul", { class: "rivals" }, r.rules.map(x => h("li", {}, h("span", { class: "says" }, answerNode(says[x.id])),
        h("div", {}, h("b", {}, x.name), h("span", { class: "soft" }, x.why))))), tries()];
  }
  const sure = r.status === "identified";
  return [openedSlip(), h("h2", {}, sure ? lead.name : `Maybe: ${lead.name[0].toLowerCase()}${lead.name.slice(1)}`),
    h("p", {}, lead.why),
    h("p", { class: "soft" }, sure ? `Reproduces ${lead.explained} of ${r.wrong} wrong answers. The other rules we tested don’t fit.`
      : "Only one wrong answer supports this, so check with another question."),
    r.question && h("div", { class: "next" }, h("h3", {}, state.opened ? "Test it again" : "Test it: we’ve predicted the next answer"),
      nextForm("Open the prediction", true), slip(r.question.predictions[0].a, false)),
    ruleDetails(lead), tries()];
}
function render() {
  renderPage();
  document.body.dataset.mode = state.mode;
  for (const b of $("modes").children) b.setAttribute("aria-pressed", String(b.dataset.mode === state.mode));
  renderClassPage();
  $("board").replaceChildren(...(state.mode === "class" ? classBoard() : [backToClass(), ...boardContent()]).flat().filter(Boolean));
}

(async () => {
  try {
    state.config = await api("/api/config");
  } catch (e) { $("error").textContent = e.message; return; }
  buildEntry();
  buildGrid();
  const first = state.config.samples[state.topic][0];
  await Promise.all([reset(first.answers, first.name), loadClass(state.config.classes[state.topic])]);
})();
