"use strict";

const byId = id => document.getElementById(id);
const gearForm = byId("gear-form");
const journalForm = byId("practice-form");
const goalForm = byId("goal-form");
let state;
let saving = false;
let stale = false;

function add(parent, tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  parent.append(node);
  return node;
}

async function request(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) {
    const error = new Error(data.error || "The local guide could not complete the request.");
    error.status = response.status;
    throw error;
  }
  return data;
}

function lockButtons() {
  for (const form of [goalForm, gearForm, journalForm]) {
    form.querySelector("button[type=submit]").disabled = !state || saving || stale;
  }
  for (const button of document.querySelectorAll(".entries button")) {
    button.disabled = saving || stale;
  }
}

function addAction(parent, text, action, label) {
  const button = add(parent, "button", text, "secondary");
  button.type = "button";
  button.setAttribute("aria-label", label);
  button.addEventListener("click", action);
}

function dateToday() {
  const date = new Date();
  return [date.getFullYear(), String(date.getMonth() + 1).padStart(2, "0"), String(date.getDate()).padStart(2, "0")].join("-");
}

function resetEditor(kind) {
  const form = kind === "gear" ? gearForm : journalForm;
  form.reset();
  delete form.dataset.id;
  if (kind === "practice") byId("practice-date").value = dateToday();
  byId(kind + "-details").open = false;
}

function edit(kind, item) {
  const form = kind === "gear" ? gearForm : journalForm;
  form.dataset.id = String(item.id);
  for (const control of form.elements) {
    if (!control.name || !(control.name in item)) continue;
    if (control.type === "checkbox") control.checked = item[control.name];
    else control.value = item[control.name];
  }
  byId(kind + "-details").open = true;
  form.elements[0].focus();
}

function optionLabel(element, value) {
  return Array.from(element.options).find(option => option.value === value)?.text || value;
}

function listItems(kind, items) {
  const list = byId(kind + "-list");
  list.replaceChildren();
  const gear = kind === "gear";
  for (const item of items) {
    const row = document.createElement("li");
    list.append(row);
    const title = gear ? item.name : optionLabel(byId("practice-topic"), item.topic);
    add(row, "strong", title);
    if (gear) {
      const category = optionLabel(byId("gear-category"), item.category);
      add(row, "p", item.model ? category + " · " + item.model : category, "meta");
    } else {
      add(row, "p", item.practiced_on + " · " + optionLabel(byId("practice-setting"), item.setting) + " · Self-reported", "meta");
      add(row, "p", item.note);
    }
    const actions = add(row, "div", "", "actions");
    addAction(actions, "Edit", () => edit(kind, item), "Edit " + title);
    addAction(actions, "Remove", async () => {
      if (!window.confirm("Remove “" + title + "” from this notebook?")) return;
      if (await change({action: gear ? "remove_equipment" : "remove_practice", id:item.id}, "Entry removed.")) {
        const form = gear ? gearForm : journalForm;
        if (Number(form.dataset.id) === item.id) resetEditor(kind);
      }
    }, "Remove " + title);
  }
  if (!items.length) add(list, "li", gear ? "No equipment recorded yet." : "Your notes will appear here.", "meta");
}

function render(profile, syncGoal) {
  state = profile;
  if (syncGoal) {
    byId("goal-select").value = profile.goal;
    byId("goal-note").value = profile.goal_note;
  }
  listItems("gear", profile.equipment);
  listItems("practice", profile.practice);
  byId("suggestion-text").textContent = profile.suggestion.prompt;
  byId("suggestion-basis").textContent = profile.suggestion.basis;
  const link = byId("suggestion-link");
  link.hidden = !profile.suggestion.lesson_id;
  if (!link.hidden) link.href = "/#lesson-" + encodeURIComponent(profile.suggestion.lesson_id);
  lockButtons();
}

async function load() {
  const status = byId("notebook-status");
  try {
    const profile = await request("/api/learner");
    stale = false;
    resetEditor("gear");
    resetEditor("practice");
    render(profile, true);
    byId("reload-notebook").hidden = true;
    status.textContent = "";
  } catch (error) {
    stale = true;
    lockButtons();
    status.textContent = "Could not load your notebook. " + error.message;
    byId("reload-notebook").hidden = false;
  }
}

async function change(edit, message) {
  if (!state || stale || saving) return false;
  saving = true;
  lockButtons();
  try {
    const updated = await request("/api/learner", {method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({...edit, version:state.version, consent:true})});
    render(updated, edit.action === "set_goal");
    byId("notebook-status").textContent = message;
    return true;
  } catch (error) {
    byId("notebook-status").textContent = error.message;
    if (error.status === 409) {
      stale = true;
      byId("reload-notebook").hidden = false;
      byId("reload-notebook").focus();
    }
    return false;
  } finally {
    saving = false;
    lockButtons();
  }
}

goalForm.addEventListener("submit", async event => {
  event.preventDefault();
  await change({action:"set_goal", ...Object.fromEntries(new FormData(goalForm))}, "Learning goal saved.");
});

for (const [kind, form] of [["gear", gearForm], ["practice", journalForm]]) {
  form.addEventListener("submit", async event => {
    event.preventDefault();
    const entry = Object.fromEntries(new FormData(form));
    if (form.dataset.id) entry.id = Number(form.dataset.id);
    if (kind === "gear") entry.confirmed = byId("gear-confirmed").checked;
    entry.action = kind === "gear" ? "upsert_equipment" : "upsert_practice";
    if (await change(entry, kind === "gear" ? "Equipment saved." : "Practice note saved.")) {
      resetEditor(kind);
      byId(kind + "-details").querySelector("summary").focus();
    }
  });
  byId(kind + "-cancel").addEventListener("click", () => resetEditor(kind));
}

function timeLabel(value) {
  if (!value) return "";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? String(value) :
    date.toLocaleString(undefined, {dateStyle:"medium", timeStyle:"short", timeZone:"America/Los_Angeles"}) + " Pacific";
}

function renderConditions(data) {
  const target = byId("conditions-results");
  target.replaceChildren();
  const labels = {current:"Current", stale:"Expired or stale", reference:"Reference", unavailable:"Unavailable"};
  for (const source of data.sources) {
    const section = add(target, "article", "", "source");
    add(section, "h3", source.title);
    add(section, "p", [source.issuer, labels[source.status] || source.status].filter(Boolean).join(" · "), "meta");
    if (source.scope) add(section, "p", source.scope, "meta");
    if (source.summary) add(section, "p", source.summary);
    for (const [key, label] of [["issued_at","Issued"],["valid_from","Valid from"],["valid_until","Valid through"],["fetched_at","Checked"]]) {
      if (source[key]) add(section, "p", label + " " + timeLabel(source[key]), "meta");
    }
    if (typeof source.url === "string" && source.url.startsWith("https://")) {
      const link = add(section, "a", "Open official source ↗");
      Object.assign(link, {href:source.url, target:"_blank", rel:"noopener"});
    }
  }
  if (data.limitation) add(target, "p", data.limitation);
  if (data.preparation?.length) {
    add(target, "h3", "Questions for your group");
    const questions = add(target, "ul", "");
    for (const question of data.preparation) add(questions, "li", question);
  }
}

async function loadAreas() {
  const select = byId("area");
  try {
    const data = await request("/api/areas");
    for (const area of data.areas) {
      const option = document.createElement("option");
      option.value = area.id;
      option.textContent = area.name;
      select.append(option);
    }
    if (!select.options.length) throw Error("No study areas are available.");
    select.disabled = false;
    byId("load-conditions").disabled = false;
  } catch (error) {
    byId("conditions-status").textContent = "Could not load study areas. " + error.message;
  }
}

byId("area").addEventListener("change", () => {
  byId("conditions-results").replaceChildren();
  byId("conditions-status").textContent = "";
});

byId("conditions-form").addEventListener("submit", async event => {
  event.preventDefault();
  const select = byId("area");
  const button = byId("load-conditions");
  const status = byId("conditions-status");
  select.disabled = button.disabled = true;
  byId("conditions-results").replaceChildren();
  status.textContent = "Checking official sources…";
  try {
    const data = await request("/api/advisories?area=" + encodeURIComponent(select.value));
    renderConditions(data);
    status.textContent = data.location.name + " · Checked " + timeLabel(data.fetched_at);
  } catch (error) {
    status.textContent = "Could not load official sources. " + error.message;
  } finally {
    select.disabled = button.disabled = false;
  }
});

byId("reload-notebook").addEventListener("click", load);
load();
loadAreas();
