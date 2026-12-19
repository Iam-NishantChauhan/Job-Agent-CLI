"use strict";
const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const config = JSON.parse($("#config").textContent);
const view = {status: "new", page: 1, order: "best", q: ""};
let renderSequence = 0, pollTimer, running = false, version = -1, discovering = false;
let openedJob, toastTimer, tailoring = 0, shownPage = "";

const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
const motion = $("#motion");
function pauseLandscape(paused) {
  $(".heading").classList.toggle("paused", paused);
  motion.title = paused ? "Play landscape" : "Pause landscape";
  motion.setAttribute("aria-label", motion.title);
}
// The control also works in private windows that block local storage.
try { pauseLandscape(localStorage.getItem("landscapePaused") === "true"); } catch {}
motion.hidden = false;
motion.onclick = () => {
  const paused = !$(".heading").classList.contains("paused");
  pauseLandscape(paused);
  try { localStorage.setItem("landscapePaused", String(paused)); } catch {}
};

function animate(element, frames, duration, fill = "none") {
  if (reducedMotion.matches || !element?.animate) return;
  return element.animate(frames, {duration, easing: "ease-out", fill});
}

function alignTab() {
  const tabs = $("#tabs");
  const active = $('[aria-pressed="true"]', tabs);
  tabs.style.setProperty("--tab-x", active.offsetLeft + "px");
  tabs.style.setProperty("--tab-width", active.offsetWidth + "px");
}
window.addEventListener("resize", alignTab);
alignTab();

// Keep matching and search keys unchanged while displaying familiar spelling.
const skillNames = new Map([
  ["node", "Node.js"], ["react", "React"], ["typescript", "TypeScript"],
  ["javascript", "JavaScript"], ["postgres", "PostgreSQL"], ["mongodb", "MongoDB"],
  ["next.js", "Next.js"], ["mysql", "MySQL"], ["github", "GitHub"], ["git", "Git"],
  ...["AWS", "SQL", "GCP", "HTML", "CSS", "REST", "CI/CD", "LLM", "PHP", "C++", "C#",
      "Python", "Java", "Azure", "Docker", "Kubernetes", "Redis", "Express", "Figma"]
    .map(name => [name.toLowerCase(), name])
]);
function labelSkills(root) {
  for (const chip of $$(".chips span", root)) {
    const label = skillNames.get(chip.textContent);
    if (label) chip.textContent = label;
  }
}
labelSkills($("aside"));

function message(element, text, error = false) {
  element.textContent = text;
  element.classList.toggle("error", error);
  if (element.id === "notice") element.hidden = !text;
}
function warn(error) {
  message($("#notice"), error.message || "Could not reach JobAgent. Try again.", true);
}
async function api(path, options = {}) {
  const response = await fetch(path, {cache: "no-store", ...options});
  const data = response.headers.get("Content-Type")?.includes("application/json")
    ? await response.json() : await response.text();
  if (!response.ok) throw new Error(data.error || "Request failed. Please try again.");
  return data;
}
const post = (path, body) => api(path, {method: "POST", body});

async function renderJobs() {
  const seq = ++renderSequence;
  const data = await api("/jobs?" + new URLSearchParams(view));
  if (seq !== renderSequence) return;
  view.page = data.page;
  // Background polling and typing in search should never replay the entrance.
  const pageKey = view.status + "/" + view.page;
  const results = $("#results");
  results.classList.toggle("entering", pageKey !== shownPage);
  shownPage = pageKey;
  results.innerHTML = data.html;
  labelSkills(results);
  for (const tab of $$("#tabs button")) {
    const status = tab.dataset.status;
    tab.setAttribute("aria-pressed", status === view.status);
    $("span", tab).textContent = data.counts[status].toLocaleString();
  }
  alignTab();
  for (const el of $$(".avatar")) {
    let hash = 0;
    for (const char of el.dataset.seed) hash = (hash * 31 + char.charCodeAt(0)) % 5;
    el.dataset.tone = hash;
  }
  if (running && $("#emptyTitle")) {
    $("#emptyTitle").textContent = "Looking for matches";
    $("#emptyNote").textContent = "Jobs will appear here as boards respond. You can keep browsing.";
  }
}

async function loadReport() {
  $("#report").innerHTML = await api("/sources");
  $("#boardCount").textContent = $("#report .table").dataset.count;
}
function showDialog(name) {
  const dialog = $("#" + name);
  dialog.showModal();
  if (name === "sources") loadReport().catch(e => message($("#report"), e.message, true));
}
function schedulePoll(ms) {
  clearTimeout(pollTimer);
  pollTimer = setTimeout(() => api("/status").then(update).catch(e => {
    warn(e);
    schedulePoll(8000);
  }), ms);
}
function update(state) {
  const wasRunning = running;
  running = state.running;
  $("#fetch").disabled = running;
  $("#fetch span").textContent = running ? "Fetching…" : "Fetch jobs";
  $("#progress").hidden = !running;
  if (running) {
    $("#progress b").style.width = Math.max(1, 100 * state.done / (state.total || 1)) + "%";
    $("#activity").textContent = state.total
      ? state.done + " / " + state.total + " sources · " + state.new + " new"
      : "Starting fetch…";
  } else if (state.last) {
    $("#activity").textContent = state.last === "No fetch yet" ? "Ready to fetch" : "Updated " + state.last;
  }
  if (state.error) message($("#notice"), state.error, true);
  else if (wasRunning && !running) {
    message($("#notice"), "Fetch complete. " + state.new + " new matches from " +
      state.raw.toLocaleString() + " postings. See Sources for details.");
    loadReport().catch(warn);
  }
  const d = state.discovery;
  if (discovering && !d.running) {
    message($("#companyForm .feedback"), "Found " + d.found + " new company boards.");
    loadReport().catch(warn);
  }
  discovering = d.running;
  $("#discover").disabled = discovering;
  $("#discover").textContent = discovering ? "Checking " + d.done + " / " + d.total + " companies…" : "Discover companies";
  if (version !== state.version || running !== wasRunning || !running) {
    version = state.version;
    renderJobs().catch(warn);
  }
  schedulePoll(running || discovering ? 2500 : 60000);
}
async function startFetch(auto = false) {
  if (!config.profile && !auto) return showDialog("settings");
  $("#fetch").disabled = true;
  message($("#notice"), "");
  try {
    update(await post("/fetch" + (auto ? "?auto=1" : "")));
  } catch (e) {
    $("#fetch").disabled = false;
    renderJobs().catch(warn);
    warn(e);
    schedulePoll(5000);
  }
}

async function mark(id, s) {
  const card = $$(".job").find(el => el.dataset.id === id);
  if (card?.inert) return;
  if (card) card.inert = true;
  let exit;
  try {
    await api("/mark", {method: "POST", headers: {"Content-Type": "application/json"},
                        body: JSON.stringify({id, s})});
    $("#toast").hidden = true;
    openedJob = null;
    exit = animate(card, [
      {opacity: 1, transform: "none"},
      {opacity: 0, transform: "translateX(" + (s === "skip" ? "-28px" : "28px") + ") scale(.97)"}
    ], 210, "forwards");
    await exit?.finished;
    await renderJobs();
    animate($('#tabs [data-status="' + s + '"] span'), [
      {scale: 1}, {scale: 1.3, backgroundColor: "#bbd4ff"}, {scale: 1}
    ], 380);
  } finally {
    exit?.cancel();
    if (card) card.inert = false;
  }
}
function confirmApply() {
  if (!openedJob || document.hidden) return;
  $("#toast span").textContent = "Did you apply at " + openedJob.company + "?";
  $("#toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { $("#toast").hidden = true; openedJob = null; }, 20000);
}
window.addEventListener("focus", confirmApply);
document.addEventListener("visibilitychange", confirmApply);
$("#confirm").onclick = () => openedJob && mark(openedJob.id, "applied").catch(warn);

async function tailor(id) {
  if (config.ai && !confirm("Send your saved resume and this job description to Anthropic for tailoring?")) return;
  const seq = ++tailoring;
  const feedback = $("#tailor .feedback");
  $("#tailorBody").hidden = true;
  message(feedback, "Preparing your resume…");
  showDialog("tailor");
  try {
    const result = await api("/tailor?id=" + encodeURIComponent(id));
    if (seq !== tailoring) return;
    message(feedback, result.note);
    $("#tailorBody").hidden = false;
    $("#matched").textContent = result.matched.join(", ") || "None detected";
    $("#missing").textContent = result.missing.join(", ") || "None detected";
    const output = result.text || result.prompt;
    $("#prompt").value = output;
    $("#prompt").hidden = $("#copy").hidden = !output;
    $("#download").hidden = !result.text;
    $("#copy").textContent = result.text ? "Copy" : "Copy prompt";
  } catch (e) { message(feedback, e.message, true); }
}
$("#copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText($("#prompt").value);
    $("#copy").textContent = "Copied";
  } catch {
    $("#prompt").select();
    message($("#tailor .feedback"), "Use your keyboard shortcut to copy the selected text.");
  }
};
$("#download").onclick = () => {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([$("#prompt").value], {type:"text/plain"}));
  link.download = "tailored_resume.txt";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};

document.addEventListener("click", e => {
  const el = e.target.closest("button,a");
  if (!el) return;
  if (el.matches("button,.outline")) {
    const frames = {scale: [1, .93, 1.035, 1]};
    if (el.matches(".primary,.outline,.icon,#motion")) {
      frames.boxShadow = ["0 0 0 0 #285ac055", "0 0 0 9px #285ac000"];
    }
    animate(el, frames, 320);
  }
  if (el.classList.contains("close")) {
    if (el.closest("dialog")) el.closest("dialog").close();
    else { $("#toast").hidden = true; openedJob = null; }
  }
  if (el.dataset.open) showDialog(el.dataset.open);
  if (el.dataset.status || el.dataset.page || el.id === "clear") {
    view.status = el.dataset.status || view.status;
    view.page = Number(el.dataset.page || 1);
    if (el.id === "clear") view.q = $("#search").value = "";
    renderJobs().catch(warn);
    if (el.dataset.page) $(".tabs").scrollIntoView();
  }
  if (el.id === "more" || el.classList.contains("allSkills")) {
    for (const chip of $$("span[hidden]", el.parentNode)) {
      chip.hidden = false;
      animate(chip, {opacity: [0, 1], transform: ["translateY(6px)", "none"]}, 240);
    }
    el.hidden = true;
  }
  const job = el.closest(".job");
  if (!job) return;
  if (el.dataset.mark) mark(job.dataset.id, el.dataset.mark).catch(warn);
  if (el.dataset.action === "tailor") tailor(job.dataset.id);
  if (el.classList.contains("open") && view.status === "new") {
    openedJob = {id: job.dataset.id, company: $(".avatar", job).dataset.seed};
  }
});
$("#fetch").onclick = () => startFetch();
$("#order").onchange = e => {
  view.order = e.target.value;
  view.page = 1;
  renderJobs().catch(warn);
};
let searchTimer;
$("#search").oninput = e => {
  view.q = e.target.value;
  view.page = 1;
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => renderJobs().catch(warn), 180);
};

const profile = $("#profileForm");
const modes = $$('#workModes input[type="checkbox"][name="work_modes"]');
const allModes = $("#allModes");
function syncModes() {
  const selected = modes.filter(box => box.checked).length;
  allModes.checked = selected === modes.length;
  allModes.indeterminate = selected > 0 && selected < modes.length;
  modes[0].setCustomValidity(selected ? "" : "Choose at least one work arrangement.");
}
if (allModes) {
  allModes.onchange = () => {
    for (const box of modes) box.checked = allModes.checked;
    syncModes();
  };
  for (const box of modes) box.onchange = syncModes;
  syncModes();
}
$("#resume").onchange = async e => {
  const file = e.target.files[0];
  if (!file) return;
  const feedback = $(".feedback", profile);
  const submit = $("button", profile);
  const data = new FormData();
  data.append("resume", file);
  submit.disabled = true;
  e.target.disabled = true;
  message(feedback, "Reading resume…");
  try {
    const parsed = await post("/parse", data);
    $("#fileLabel").textContent = file.name;
    $("#skills").value = parsed.skills.join(", ");
    $("#years").value = parsed.years;
    message(feedback, "Review the detected skills and years before saving.");
  } catch (err) {
    e.target.value = "";
    message(feedback, err.message, true);
  } finally {
    submit.disabled = e.target.disabled = false;
  }
};
profile.onsubmit = async e => {
  e.preventDefault();
  const submit = $("button", profile);
  submit.disabled = true;
  try {
    await post("/profile", new FormData(profile));
    location.reload();
  } catch (err) {
    message($(".feedback", profile), err.message, true);
    submit.disabled = false;
  }
};
$("#companyForm").onsubmit = async e => {
  e.preventDefault();
  const form = e.target, feedback = $(".feedback", form), submit = $("button", form);
  submit.disabled = true;
  message(feedback, "Checking career boards…");
  try {
    const r = await post("/company", new FormData(form));
    const msgs = [];
    if (r.added.length) msgs.push("Tracking " + r.added.join(", ") + ".");
    if (r.failed.length) msgs.push("No supported board found for " + r.failed.join(", ") + ".");
    message(feedback, msgs.join("\n"), !r.added.length);
    if (r.added.length) { form.reset(); schedulePoll(100); await loadReport(); }
  } catch (err) { message(feedback, err.message, true); }
  finally { submit.disabled = false; }
};
$("#discover").onclick = async () => {
  if (!confirm("Check the built-in company list against public career boards? This may take several minutes.")) return;
  try {
    await post("/discover");
    schedulePoll(100);
  } catch (e) { message($("#companyForm .feedback"), e.message, true); }
};
$("#test").onclick = async e => {
  e.target.disabled = true;
  try {
    const r = await post("/tgtest");
    message($("#alerts .feedback"), r.msg, !r.ok);
  } catch (err) { message($("#alerts .feedback"), err.message, true); }
  finally { e.target.disabled = false; }
};
startFetch(true);
