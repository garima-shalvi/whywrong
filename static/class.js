"use strict";
// The whole-class view. Uses the helpers and state defined in app.js.
let classVersion = 0;

async function loadClass(data) {
  const version = ++classVersion;
  document.getElementById("class-error").textContent = "";
  const students = data.rows.map(r => ({
    name: r.name, answers: data.sums.map((q, i) => ({ q, a: r.cells[i] })).filter(x => x.a != null),
  })).filter(s => s.answers.length);
  try {
    const result = await api("/api/class", { topic: state.topic, students });
    if (version !== classVersion) return false;
    Object.assign(state, { classData: data, classResult: result });
    render();
    return true;
  } catch (e) {
    if (version === classVersion) $("class-error").textContent = e.message;
    return false;
  }
}

/* ---------- reading a pasted table ---------- */
function parseSum(text) {
  const m = text.match(isSub() ? /^\s*(\d+)\s*[-−–]\s*(\d+)\s*=?\s*$/
    : /^\s*(\d+)\s*\/\s*(\d+)\s*\+\s*(\d+)\s*\/\s*(\d+)\s*=?\s*$/);
  return m && m.slice(1).map(Number);
}
function parseCell(text) {
  if (isSub()) return whole(text);
  const m = text.match(/^\s*(\d{1,5})\s*\/\s*(\d{1,5})\s*$/);
  return m && Number(m[2]) > 0 ? [Number(m[1]), Number(m[2])] : null;
}
function parseClass(text) {
  const lines = text.replace(/^\uFEFF/, "").split(/\r?\n/).filter(l => l.replace(/[\s,;]/g, ""));
  if (lines.length < 2) throw new Error("Add a first row of sums, then one row for each student.");
  const mark = lines[0].includes("\t") ? "\t" : lines[0].includes(";") ? ";" : ",";
  const cells = l => l.split(mark).map(c => c.trim().replace(/^"|"$/g, "").trim());
  const head = cells(lines[0]).slice(1);
  while (head.length && !head[head.length - 1]) head.pop();
  if (!head.length) throw new Error("The first row needs at least one sum after the student column.");
  const example = isSub() ? "52-27" : "1/2+1/3";
  const sums = head.map(c => {
    const q = parseSum(c);
    if (!q) throw new Error(`“${c || "empty"}” in the first row isn’t a sum. Write it like ${example}.`);
    if (isSub() && q[0] < q[1]) throw new Error(`In ${c}, put the larger number first.`);
    return q;
  });
  if (new Set(sums.map(String)).size < sums.length) throw new Error("The same sum is in the first row twice. Remove one.");
  if (sums.length > 15) throw new Error("Use up to 15 sums.");
  if (lines.length > 61) throw new Error("Use up to 60 students at a time.");
  const rows = lines.slice(1).map((l, n) => {
    const [name, ...rest] = cells(l);
    return { name: (name || `Row ${n + 2}`).slice(0, 40), cells: sums.map((_, i) => {
      if (!rest[i]) return null;  // left blank
      const a = parseCell(rest[i]);
      if (a == null) throw new Error(`“${rest[i]}” for ${name || `row ${n + 2}`} isn’t an answer. Use ${isSub() ? "a whole number, like 35" : "a fraction, like 2/5"}, or leave it blank.`);
      return a;
    }) };
  });
  return { sums, rows };
}
async function groupPasted() {
  $("class-error").textContent = "";
  let data;
  try { data = parseClass($("class-text").value); } catch (e) { $("class-error").textContent = e.message; return; }
  data.own = data.typed = true;
  if (await loadClass(data)) { $("class-paste").open = false; editing(false); showBoard(); }
}
document.getElementById("class-go").addEventListener("click", groupPasted);
document.getElementById("class-file").addEventListener("change", async e => {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  if (file.size > 100000) { $("class-error").textContent = "That file is too large. Use a CSV with up to 60 students."; return; }
  $("class-text").value = await file.text();
  groupPasted();
});
document.getElementById("class-sample").addEventListener("click", () => {
  loadClass(state.config.classes[state.topic]).then(ok => ok && editing(false));
});
for (const b of document.getElementById("modes").children) {
  b.addEventListener("click", () => { state.mode = b.dataset.mode; state.fromClass = false; render(); });
}

/* ---------- typing a class in ---------- */
function editing(on) {
  $("class-error").textContent = "";
  state.editing = on;
  render();
}
function gridRow(n) {
  const input = (label, cls) => h("input", { class: cls, "aria-label": label, maxlength: cls ? 40 : 11, inputmode: isSub() && !cls ? "numeric" : "text" });
  const name = input(`Student ${n} number or initials`, "who");
  name.value = `S${n}`;
  return h("tr", {}, h("td", {}, name), state.config.quizzes[state.topic].map(q => h("td", {}, input(`Student ${n}, ${sayQuestion(q)}`))));
}
function buildGrid() {
  $("class-grid").replaceChildren(h("table", {},
    h("thead", {}, h("tr", {}, h("th", { scope: "col" }, "Student"), state.config.quizzes[state.topic].map(q => h("th", { scope: "col" }, sumText(q))))),
    h("tbody", {}, Array.from({ length: 10 }, (_, i) => gridRow(i + 1)))));
}
const gridRows = () => [...$("class-grid").querySelectorAll("tbody tr")];
const boxes = row => [...row.querySelectorAll("input")];
function addRows(count) {
  const body = $("class-grid").querySelector("tbody");
  while (count-- > 0 && body.children.length < 60) body.append(gridRow(body.children.length + 1));
}
function markBox(box) {  // colour a box as soon as it is filled in
  const i = boxes(box.closest("tr")).indexOf(box) - 1;
  if (i < 0) return;
  const q = state.config.quizzes[state.topic][i], text = box.value.trim(), a = text ? parseCell(text) : null;
  box.classList.toggle("bad", a != null && !same(a, rightAnswer(q)));
  if (text && a == null) box.setAttribute("aria-invalid", "true"); else box.removeAttribute("aria-invalid");
}
function moveTo(box, down, across) {
  const all = gridRows(), r = all.indexOf(box.closest("tr")), c = boxes(all[r]).indexOf(box);
  let row = r + down, col = c + across;
  if (across > 0 && col >= boxes(all[r]).length) { row++; col = 1; }  // on to the next student
  if (row >= all.length) addRows(1);
  const next = gridRows()[row] && boxes(gridRows()[row])[col];
  if (next) { next.focus(); next.select(); }
}
const grid = document.getElementById("class-grid");
grid.addEventListener("keydown", e => {
  if (!e.target.matches("input")) return;
  const move = { Enter: [0, 1], ArrowDown: [1, 0], ArrowUp: [-1, 0] }[e.key];
  if (move) { e.preventDefault(); moveTo(e.target, ...move); }
});
grid.addEventListener("focusout", e => { if (e.target.matches("input")) markBox(e.target); });
grid.addEventListener("input", e => { e.target.classList.remove("bad"); e.target.removeAttribute("aria-invalid"); });
grid.addEventListener("paste", e => {
  const text = e.clipboardData.getData("text").replace(/\r/g, "").replace(/\n+$/, "");
  if (!/[\t\n]/.test(text)) return;
  e.preventDefault();
  const lines = text.split("\n").map(l => l.split("\t"));
  const top = gridRows().indexOf(e.target.closest("tr")), left = boxes(e.target.closest("tr")).indexOf(e.target);
  addRows(top + lines.length - gridRows().length);
  lines.forEach((cells, r) => cells.forEach((v, c) => {
    const box = gridRows()[top + r] && boxes(gridRows()[top + r])[left + c];
    if (box) { box.value = v.trim(); markBox(box); }
  }));
  if (top + lines.length > 60) $("class-error").textContent = "Only the first 60 students fit.";
});
async function groupGrid() {
  $("class-error").textContent = "";
  const rows = [];
  for (const [n, tr] of gridRows().entries()) {
    const [who, ...answers] = boxes(tr);
    answers.forEach(markBox);
    const wrongKind = answers.find(b => b.hasAttribute("aria-invalid"));
    if (wrongKind) {
      $("class-error").textContent = `“${wrongKind.value}” isn’t an answer. Use ${isSub() ? "a whole number, like 35" : "a fraction, like 2/5"}, or leave the box empty.`;
      wrongKind.focus();
      return;
    }
    const cells = answers.map(b => b.value.trim() ? parseCell(b.value) : null);
    if (cells.some(a => a != null)) rows.push({ name: who.value.trim() || `Row ${n + 1}`, cells });
  }
  if (!rows.length) { $("class-error").textContent = "Enter at least one student’s answers first."; return; }
  if (new Set(rows.map(r => r.name)).size < rows.length) { $("class-error").textContent = "Two students have the same number or initials. Change one."; return; }
  if (await loadClass({ sums: state.config.quizzes[state.topic], rows, own: true })) { editing(false); showBoard(); }
}
document.getElementById("grid-go").addEventListener("click", groupGrid);
document.getElementById("grid-more").addEventListener("click", () => {
  const n = gridRows().length;
  addRows(5);
  if (gridRows()[n]) boxes(gridRows()[n])[1].focus(); else $("class-error").textContent = "You can enter up to 60 students at a time.";
});
function enterAnswers() {
  editing(true);
  scrollTo(0, 0);
  if (state.classData && state.classData.typed) $("class-paste").open = true;
  else boxes(gridRows()[0])[1].focus({ preventScroll: true });
}
document.getElementById("step-enter").addEventListener("click", enterAnswers);
document.getElementById("step-groups").addEventListener("click", () => editing(false));
document.getElementById("print-quiz").addEventListener("click", () => {
  $("worksheet").replaceChildren(h("p", { class: "who-line" }, "Student number: ____________"),
    h("ol", {}, state.config.quizzes[state.topic].map(q => h("li", {}, questionNodes(q), " ="))));
  document.body.classList.add("print-quiz");
  print();
  document.body.classList.remove("print-quiz");
});

/* ---------- drawing ---------- */
const sumText = q => isSub() ? `${q[0]} − ${q[1]}` : `${q[0]}/${q[1]} + ${q[2]}/${q[3]}`;
const rightAnswer = q => isSub() ? q[0] - q[1] : [q[0] * q[3] + q[2] * q[1], q[1] * q[3]];

function openStudent(name) {
  const row = state.classData.rows.find(r => r.name === name);
  state.mode = "one";
  state.fromClass = name;
  reset(state.classData.sums.map((q, i) => ({ q, a: row.cells[i] })).filter(x => x.a != null))
    .then(() => { scrollTo(0, 0); showBoard(); });
}
const studentButton = s => h("button", { type: "button", class: "student", "aria-label": `Open ${s.name}`, onclick: () => openStudent(s.name) }, s.name);

function backToClass() {
  return state.fromClass && h("p", { class: "back" }, h("button", { type: "button", class: "ghost",
    onclick: () => { state.mode = "class"; state.fromClass = false; render(); } }, "Back to the class"), ` Looking at ${state.fromClass}`);
}

function renderClassPage() {
  $("quiz").replaceChildren(...state.config.quizzes[state.topic].map(q => h("li", {}, questionNodes(q))));
  $("class-text").placeholder = isSub() ? "Student, 52-27, 71-38, 403-158\nS1, 35, 47, 355\nS2, 25, 33, 345"
    : "Student, 1/2+1/3, 1/4+2/5\nS1, 2/5, 3/9\nS2, 5/6, 13/20";
  document.body.classList.toggle("from-class", !!state.fromClass);
  document.body.dataset.step = state.editing ? "enter" : "groups";
  $("step-enter").setAttribute("aria-pressed", String(state.editing));
  $("step-groups").setAttribute("aria-pressed", String(!state.editing));
}
function answersTable() {
  const d = state.classData;
  return h("div", { class: "table-wrap", tabindex: "0", role: "region", "aria-label": "Table of answers" }, h("table", {},
    h("thead", {}, h("tr", {}, h("th", { scope: "col" }, "Student"), d.sums.map(q => h("th", { scope: "col" }, sumText(q))))),
    h("tbody", {}, d.rows.map(r => h("tr", {}, h("th", { scope: "row" }, r.name), r.cells.map((a, i) => {
      const bad = a != null && !same(a, rightAnswer(d.sums[i]));
      return h("td", { class: bad ? "bad" : "" }, a == null ? "" : answerText(a), bad && h("span", { class: "sr" }, " wrong"));
    }))))));
}

const OTHER = {
  follow_up: ["Ask one more question", "More than one rule fits, or there is only one mistake to go on. Each student needs the sum beside their name."],
  unknown: ["No known rule fits", "These may be careless slips, or a rule we haven’t seen. Open a student to look closer or search with AI."],
  correct: ["No mistakes", "Ready for something harder, or to explain their method to someone else."],
};
function classBoard() {
  const r = state.classResult;
  if (!r) return [h("h2", {}, "Add your class’s answers"), h("p", {}, "WhyWrong will group students by the reason behind their mistakes.")];
  const rules = r.groups.filter(g => g.kind === "rule");
  const named = rules.reduce((n, g) => n + g.students.length, 0);
  const head = !rules.length ? "No shared rule found in this class"
    : `${named} student${named === 1 ? "" : "s"}, ${rules.length} wrong rule${rules.length === 1 ? "" : "s"}`;
  const own = state.classData.own;
  return [h("div", { class: "summary" }, h("div", {}, h("h2", {}, head),
      h("p", {}, `${own ? "Your class" : "A made-up class"} of ${r.total}. `,
        rules.length > 1 && "Each group needs a different lesson, even where the marks are the same.")),
    h("div", { class: "no-print buttons" },
      h("button", { type: "button", class: "chalk", onclick: enterAnswers }, own ? "Edit answers" : "Enter my class"),
      h("button", { type: "button", class: "ghost", onclick: () => print() }, "Print this plan"))),
    h("div", { class: "groups" }, r.groups.map(g => {
      const [name, why] = g.kind === "rule" ? [g.name, g.why] : OTHER[g.kind];
      return h("section", { class: "group " + g.kind }, h("div", { class: "count" }, String(g.students.length)), h("div", {},
        h("h3", {}, name), h("p", { class: "soft" }, why),
        g.teach && h("p", {}, h("b", {}, "Do next: "), g.teach),
        g.kind === "follow_up" ? h("ul", { class: "follow" }, g.students.map(s => h("li", {}, studentButton(s), s.question && h("span", {}, sumText(s.question)))))
          : h("div", { class: "students" }, g.students.map(studentButton))));
    })),
    h("p", { class: "soft print-note" }, "Groups come from a short quiz. Check with the student before deciding."),
    h("details", { class: "no-print" }, h("summary", {}, "See everyone’s answers"), answersTable())];
}
