/* TEAM-2's only writes: check/complete a connection, and remove it. Only the theme goes in a cookie. */
(function () {
"use strict";
var csrf = null, staged = null;
var reading = false, refreshAgain = false, changing = false, generation = 0, removeButtons = [];
// What the connection cards were last drawn from, and which of their folds the reader opened: an
// unchanged read draws nothing, so an open fold and the keyboard's focus survive the poll.
var drawn = null, opened = Object.create(null);
var CHECKING = "Checking the key…", CONNECTING = "Connecting…", REMOVING = "Removing the key…";
// The page's first read of this machine's organisations can take seconds: each card's counts are a whole
// summary. Until the page has shown what a read answered (cards, or none) or has said a read failed, the
// place where the cards will appear says it is reading, the way the console says it of its records, so
// that an empty page is not read as "none is connected". Said once: no later read brings the line back,
// and the key box is never touched for it (its button waits for the token: `controls`).
var READING = "Reading the organisations this machine is connected to…", shown = false;
var UNCONFIRMED = "This counts tasks whose current facts the service has not yet confirmed receiving. Each " +
  "receipt covers facts the tasks share, such as totals, so one newly finished task can put earlier tasks back in " +
  "this count.";
var byId = function (id) { return document.getElementById(id); };
function node(tag, text, className) {
  var result = document.createElement(tag); result.textContent = text;
  if (className) { result.className = className; }
  return result;
}
function date(value) {
  if (!value) { return "unknown"; }
  var at = new Date(value);
  var year = at.getFullYear() !== new Date().getFullYear() ? "numeric" : undefined;
  return at.toLocaleString("en-GB", {day: "numeric", month: "short", year: year, hour: "2-digit", minute: "2-digit"});
}

// Only the console's fixed date parameters travel back to the local views.
// The fragment is never submitted with a connection request.
function carryDates() {
  if (typeof location === "undefined") { return; }
  var tail = location.hash.slice(1);
  var preset = /^window=(this-month|this-quarter|year-to-date|last-(30|60|90)-days)$/;
  var days = /^(from=\d{4}-\d{2}-\d{2}(&to=\d{4}-\d{2}-\d{2})?|to=\d{4}-\d{2}-\d{2})$/;
  var suffix = preset.test(tail) || days.test(tail) ? "&" + tail : "";
  document.querySelectorAll('a[href^="/#"], a.brand').forEach(function (link) {
    var base = link.classList.contains("brand") ? "/#overview" : link.getAttribute("href").split("&")[0];
    link.setAttribute("href", base + suffix);
  });
}
carryDates();
var menu = document.querySelector && document.querySelector(".tab-menu");
if (menu) {
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && (menu.contains(event.target) || menu.matches(":hover"))) {
      if (menu.contains(event.target)) {
        menu.querySelector("a").focus();
      }
      menu.classList.add("dismissed");
    } else if (event.key === "ArrowDown" && menu.contains(event.target)) {
      event.preventDefault();
      menu.classList.remove("dismissed");
      menu.querySelector(".menu a").focus();
    }
  });
  menu.addEventListener("focusin", function () { menu.classList.remove("dismissed"); });
  menu.addEventListener("mouseenter", function () { menu.classList.remove("dismissed"); });
}

// This separate page shares the console's theme cookie and switch order.
(function () {
  var button = byId("theme"), root = document.documentElement, cookie = "";
  try { cookie = String(document.cookie || ""); } catch (ignored) { cookie = ""; }
  var chosen = /(?:^|;\s*)routemark_console_theme=(light|dark)(?:;|$)/.exec(cookie);
  var theme = chosen ? chosen[1] : "system";
  var next = {system: "light", light: "dark", dark: "system"};
  var words = {system: "System", light: "Light", dark: "Dark"};
  function show() {
    if (theme === "system") { root.removeAttribute("data-theme"); }
    else { root.setAttribute("data-theme", theme); }
    var paths = {
      system: "M12 12m-8 0a8 8 0 1 0 16 0a8 8 0 1 0 -16 0 M12 4v16",
      light: "M12 12m-4 0a4 4 0 1 0 8 0a4 4 0 1 0 -8 0 M12 2v2.5 M12 19.5V22 M2 12h2.5 M19.5 12H22 M4.9 4.9l1.8 1.8 M17.3 17.3l1.8 1.8 M4.9 19.1l1.8-1.8 M17.3 6.7l1.8-1.8",
      dark: "M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"
    };
    button.replaceChildren();
    button.appendChild(icon(paths[theme]));
    button.appendChild(node("span", words[theme], "theme-word"));
    button.setAttribute("title", "Theme: " + words[theme]);
    button.setAttribute("aria-label", "Theme: " + words[theme] + ". Changes to " + words[next[theme]] + ".");
  }
  show();
  button.addEventListener("click", function () {
    theme = next[theme];
    show();
    try { document.cookie = "routemark_console_theme=" + theme + "; Max-Age=31536000; SameSite=Strict; Path=/"; }
    catch (ignored) { return; }
  });
}());
// The first read is distinct from an empty list. Polling can refresh the list
// while the user types, but must never change the step or replace an input.
var total = null, adding = false, confirming = false;
var READ_ERROR = "The console could not read organisation connections. Try again.";
function focusOn(id) {
  var target = byId(id);
  if (target.focus) { target.focus(); }
}
function layout() {
  var checking = !staged && (adding || (total === 0 && !confirming));
  var editing = checking || Boolean(staged);
  byId("title").textContent = staged ? "Review connection" : "Organisations";
  byId("count").hidden = adding || Boolean(staged) || !shown;
  var count = confirming ? "Connected. Refreshing connections…" :
      total === null ? "Connections unavailable" : total === 0 ? "No connections on this machine" :
      total + " connected on this machine";
  if (byId("count").textContent !== count) { byId("count").textContent = count; }
  byId("delivery").hidden = shown && (editing || !total);
  byId("columns").hidden = byId("help").hidden = !total;
  byId("add").hidden = editing;
  byId("cancel").hidden = !adding && !staged;
  byId("entry").hidden = !checking;
  byId("entry-title").textContent = total === 0 ? "Connect your first organisation" : "Add organisation";
  byId("checked").hidden = !staged;
  byId("sharing").hidden = Boolean(staged);
}
function clearPreview() {
  staged = null;
  byId("key").value = byId("label").value = "";
  byId("document").open = false;
  byId("preview-summary").replaceChildren();
  ["destination", "verified", "identity", "sending", "label-value", "claim-question", "preview"].forEach(function (id) {
    byId(id).textContent = "";
  });
  document.querySelectorAll('input[name="claim"]').forEach(function (radio) { radio.checked = false; });
}
byId("add").addEventListener("click", function () {
  adding = true;
  say("");
  layout();
  focusOn("key");
});
byId("cancel").addEventListener("click", function () {
  if (changing) { return; }
  adding = false;
  clearPreview();
  say("");
  layout();
  controls();
  focusOn(total === 0 ? "key" : "add");
});

// The console refuses a write without its token, and the page is given the token in a read's answer and
// nowhere else. Until a read has answered, then, the Check key button cannot send a check: it is off, and
// on the moment the page holds the token. The key box is never touched for it: what is typed stays.
function controls() {
  byId("add").disabled = changing || (shown && !csrf);
  byId("cancel").disabled = changing;
  byId("key").disabled = byId("label").disabled = changing;
  document.querySelectorAll('input[name="claim"]').forEach(function (input) { input.disabled = changing; });
  byId("check").disabled = changing || !csrf;
  byId("connect").disabled = changing || !staged || Boolean(staged.earlier && !document.querySelector('input[name="claim"]:checked'));
  removeButtons.forEach(function (button) { button.disabled = changing; });
}
function beginChange() {
  if (changing) { return false; }
  changing = true; generation += 1; controls(); return true;
}
function endChange() {
  changing = false; controls(); refresh(false, true);
}
// A request is out: the button says so and a short line beside it names what is under way.
function busy(button, line, words) { button.setAttribute("aria-busy", "true"); line.textContent = words; }
function idle(button, line) { button.removeAttribute("aria-busy"); line.textContent = ""; }
function readingSaid(words) {
  var line = byId("reading"); line.replaceChildren();
  if (words) { line.appendChild(node("span", "", "skeleton")); line.appendChild(node("span", words)); }
  line.hidden = !words;
}
// Before anything is drawn in the place of the cards, which takes the line itself away.
function anAnswerIsShown() { if (!shown) { shown = true; readingSaid(""); } }
function say(text, failed) {
  var message = byId("message");
  message.className = failed ? "org-message org-error" : "org-message";
  message.textContent = text; message.hidden = !text;
  if (text && typeof message.scrollIntoView === "function") { message.scrollIntoView({block: "nearest"}); }
}
function post(path, value) {
  return fetch(path, {method: "POST", credentials: "same-origin", headers: {
    "Content-Type": "application/json", "X-Routemark-CSRF": csrf
  }, body: JSON.stringify(value)}).then(function (reply) { if (!reply.ok) { throw new Error(); } return reply.json(); });
}
function icon(path) {
  var ns = "http://www.w3.org/2000/svg";
  var svg = document.createElementNS(ns, "svg");
  svg.setAttribute("class", "icon");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  var shape = document.createElementNS(ns, "path");
  shape.setAttribute("d", path);
  svg.appendChild(shape);
  return svg;
}
function receipt(row) {
  var label, tone, path;
  if (row.failure) {
    label = row.failure.reason === "not subscribed" ? "Not subscribed" : "Send failed";
    tone = "failed";
    path = "M12 3 2 21h20ZM12 10v4m0 3h.01";
  } else if (!row.eligible) {
    label = "No finished tasks";
    tone = "quiet";
  } else if (row.pending) {
    label = row.pending + " pending";
    tone = "waiting";
    path = "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2";
  } else {
    label = "All confirmed";
    tone = "merged";
    path = "M4 12l5 5L20 6";
  }
  var badge = node("span", "", "org-state tone-" + tone);
  if (path) { badge.appendChild(icon(path)); }
  badge.appendChild(node("span", label));
  return badge;
}
function connectionSummary(row) {
  var summary = node("summary", "", "org-columns org-summary");
  var name = summary.appendChild(node("span", "", "org-name"));
  var mark = name.appendChild(node("span", "", "org-icon"));
  mark.appendChild(icon("M3 21h18M5 21V4h9v17M14 10h5v11M8 8h3M8 12h3M8 16h3M16 14h1M16 17h1"));
  var who = name.appendChild(node("span", ""));
  who.appendChild(node("strong", row.organisation));
  who.appendChild(node("span", row.machine_label || "No machine label"));
  var badge = receipt(row);
  summary.appendChild(node("span", "", "org-badge")).appendChild(badge);
  var tasks = summary.appendChild(node("span", "", "org-number"));
  tasks.appendChild(node("span", "Eligible tasks", "org-mobile"));
  tasks.appendChild(node("strong", String(row.eligible), "num"));
  var when = summary.appendChild(node("span", "", "org-when"));
  when.appendChild(node("span", "Last receipt", "org-mobile"));
  var stamp = row.acknowledged ? date(row.acknowledged) : "None yet";
  when.appendChild(node("span", stamp));
  var manage = summary.appendChild(node("span", "", "org-manage"));
  manage.appendChild(node("span", "Details"));
  manage.appendChild(node("span", "", "org-chevron"));
  summary.setAttribute("aria-label", row.organisation + ", " + (row.machine_label || "no machine label") +
      ", task receipts " + badge.textContent + ", " + row.eligible + " eligible tasks, last receipt " +
      stamp + ". Details");
  return summary;
}
function card(row) {
  var section = node("article", "", "org-card");
  var details = section.appendChild(node("details", ""));
  details.appendChild(connectionSummary(row));
  var settings = details.appendChild(node("div", "", "org-settings"));
  var body = settings.appendChild(node("div", ""));
  body.appendChild(node("h2", "Delivery details"));
  if (!row.eligible) {
    body.appendChild(node("p", "No finished tasks are eligible to send for this organisation. Ended attempts and lines of runs waiting on a review or an answer may still be sent."));
  } else if (row.pending) {
    body.appendChild(node("p", row.pending + (row.pending === 1 ? " task is" : " tasks are") +
        " waiting for confirmed receipt."));
    body.appendChild(node("p", UNCONFIRMED));
    body.appendChild(node("p", "Waiting since: " + date(row.waiting_since) + "."));
  } else {
    body.appendChild(node("p", "The service confirmed the current facts for all eligible finished tasks."));
  }
  if (row.acknowledged) {
    body.appendChild(node("p", "Last confirmed receipt · " + date(row.acknowledged)));
  }
  var how = body.appendChild(node("details", "", "brief-fold"));
  how.appendChild(node("summary", "", "fold-summary")).appendChild(node("span", "How sending works", "brief-title"));
  how.appendChild(node("p", "Routemark checks for pending changes every 30 seconds while this console is running. With the console stopped, the next attempt's end, judgement, question, answer, task carried on, merge, abandon, attribution or verdict triggers another attempt. Your local work does not wait for sending."));
  var state = opened[row.organisation] || {};
  details.open = Boolean(state.details);
  how.open = Boolean(state.how);
  function remember() {
    opened[row.organisation] = {details: details.open, how: how.open};
  }
  details.addEventListener("toggle", remember);
  how.addEventListener("toggle", remember);

  if (row.failure) {
    // The sender's words are data: said under a label, never as the explanation. Routemark names no cause.
    var failure = node("div", "", "org-failure");
    if (row.failure.reason === "not subscribed") {
      // TEAM-4 (M7): the service's one fixed answer, kept on the machine as these two words, said in one
      // sentence. No link, no instruction, no cause.
      failure.appendChild(node("p", row.organisation + " is not subscribed to the team service, which refused " +
        "this machine's last send on " + date(row.failure.at) + ". Nothing on this machine is affected: its rows " +
        "stay here and go by themselves if the organisation subscribes again."));
    } else {
      failure.appendChild(node("p", "Last send attempt: " + date(row.failure.at) + ". Receipt was not confirmed."));
      if (row.pending) {
        failure.appendChild(node("p", row.pending + (row.pending === 1 ? " task still needs" : " tasks still need") +
          " a receipt. Local work can continue."));
      }
      var said = node("p", "The sender said: ", "org-said"); said.appendChild(node("code", String(row.failure.reason)));
      failure.appendChild(said);
      // The founder's 5.8 of 2026-10-18: the service's one line, which the sender kept through the remover only
      // when the refusal was of its known shape, in one sentence. Nothing new without it.
      if (typeof row.failure.said === "string" && row.failure.said) {
        // Its own period only where the line does not end its sentence already (the F11 rule `attribute` uses).
        var ended = /[.!?]$/.test(row.failure.said) ? "" : ".";
        failure.appendChild(node("p", "The service said: " + row.failure.said + ended));
      }
    }
    section.appendChild(failure);
  }
  // The limit stays beside the action in the same disclosure.
  var foot = node("div", "", "org-foot");
  foot.appendChild(node("h2", "Disconnect this machine"));
  foot.appendChild(node("p", "Removing this key stops new sends for this organisation from this Routemark home. A request already sent may still arrive. This does not remove facts already received by the service or revoke the key on your other machines.", "card-note"));
  var actions = node("div", "", "org-row");
  var button = node("button", "Remove key", "org-button org-remove"); button.type = "button";
  var line = node("span", "", "org-busy"); line.setAttribute("role", "status"); line.setAttribute("data-busy-for", "remove");
  button.addEventListener("click", function () {
    if (!beginChange()) { return; }
    busy(button, line, REMOVING);
    post("/api/organisation/remove", {organisation: row.organisation}).then(function () {
      say("Key removed. No new sends will start for this organisation until you connect again. Your local work is unaffected.");
      section.remove(); drawn = null;
      delete opened[row.organisation];
      total = byId("connections").children.length;
      layout();
      focusOn("title");
    }).catch(function () { say("Key removal was not confirmed. Try again.", true); })
      .finally(function () { idle(button, line); endChange(); });
  });
  removeButtons.push(button); actions.appendChild(button); actions.appendChild(line);
  foot.appendChild(actions); settings.appendChild(foot);
  return section;
}
var receiptsAt = null;
function refresh(showError, afterChange) {
  if (changing) { return; }
  if (reading) { refreshAgain = refreshAgain || Boolean(afterChange); return; }
  reading = true;
  var started = generation;
  return fetch("/api/organisations", {credentials: "same-origin", cache: "no-store"}).then(function (r) {
    if (!r.ok) { throw new Error(); } return r.json();
  }).then(function (data) {
    // A read started before a connection operation cannot describe its result.
    if (started !== generation || changing) { return; }
    receiptsAt = Date.now();
    byId("receipt-status").hidden = true;
    csrf = data.csrf; byId("create").href = data.create;
    byId("create").hidden = !data.create;
    if (byId("message").textContent === READ_ERROR) { say(""); }
    confirming = false;
    anAnswerIsShown();
    var now = JSON.stringify(data.organisations);
    if (now !== drawn) {
      drawn = now;
      byId("quiet").hidden = data.organisations.some(function (row) { return row.eligible > 0; });
      var parent = byId("connections"); parent.replaceChildren(); removeButtons = [];
      data.organisations.forEach(function (row) { parent.appendChild(card(row)); });
    }
    if (total === 0 && data.organisations.length && byId("key").value) { adding = true; }
    total = data.organisations.length;
    layout();
    controls();
  }).catch(function () {
    if (started !== generation || changing) { return; }
    if (receiptsAt !== null) {
      var warning = byId("receipt-status");
      warning.textContent = "Connections could not be refreshed. Last updated " + date(receiptsAt) +
                            ". Retrying automatically.";
      warning.hidden = false;
    }
    if (showError) {
      anAnswerIsShown();
      say(READ_ERROR, true);
      layout();
      controls();
    } else if (confirming) {
      byId("count").textContent = "Connected. Waiting for the updated list.";
    }
  }).finally(function () {
    reading = false;
    if (refreshAgain) { refreshAgain = false; refresh(); }
  });
}
// Count only text actually present in this document. Distinct projects may
// have the same display name, and an opted-in task can still have no text.
function projectRows(projects, tasks) {
  var byName = Object.create(null);
  projects.forEach(function (project) {
    var name = project.name;
    if (byName[name]) { byName[name].ambiguous = true; }
    else { byName[name] = {rows: 0, text: 0, opted: 0}; }
  });
  (tasks || []).forEach(function (task) {
    if (!task || typeof task.project !== "string" || !byName[task.project]) { return; }
    var entry = byName[task.project];
    entry.rows += 1;
    if (Object.prototype.hasOwnProperty.call(task, "task")) { entry.opted += 1; }
    if (typeof task.task === "string" && task.task.length) { entry.text += 1; }
  });
  var table = node("table", "", "org-projects");
  var header = table.appendChild(node("thead", "")).appendChild(node("tr", ""));
  ["Project", "Finished tasks", "Task text in preview"].forEach(function (label) {
    header.appendChild(node("th", label));
  });
  var body = table.appendChild(node("tbody", ""));
  projects.forEach(function (project) {
    var entry = byName[project.name];
    var row = body.appendChild(node("tr", ""));
    row.appendChild(node("th", project.name)).setAttribute("scope", "row");
    row.appendChild(node("td", String(project.tasks), "num"));
    var label = entry.ambiguous || entry.rows !== project.tasks ? "See document" :
        entry.text === 0 ? (entry.opted ? "No text" : "Excluded") :
        entry.text === entry.rows ? "Included" : "Included for " + entry.text + " of " + entry.rows;
    row.appendChild(node("td", label, entry.text ? "tone-text-waiting" : ""));
  });
  return table;
}

function drawPreview() {
  var box = byId("preview-summary");
  box.replaceChildren();
  var held = staged.preview || {};
  var tasks = Array.isArray(held.tasks) ? held.tasks : null;
  var attempts = Array.isArray(held.attempts) ? held.attempts : [];
  var waiting = Array.isArray(held.waiting) ? held.waiting : [];
  var direct = held.direct && held.direct.total;
  var figures = box.appendChild(node("div", "", "org-metrics"));
  function metric(label, value) {
    var cell = figures.appendChild(node("div", ""));
    cell.appendChild(node("span", label));
    cell.appendChild(node("strong", String(value), "num"));
  }
  metric("Finished tasks", tasks ? tasks.length : "Unknown");
  metric("Ended attempts", attempts.length);
  metric("Waiting on a review or an answer", waiting.length);
  if (direct) { metric("Direct runs", direct); }
  if (tasks && !tasks.length && direct === 0) {
    box.appendChild(node("p", "No finished tasks or direct work are eligible for organisation \"" + staged.organisation +
      "\" in this document; it may still hold ended attempts' numbers or lines of runs that wait on a review or an answer. A project names its organisation with the line org = \"" + staged.organisation +
      "\" at the top of its routemark.toml, above [checks].", "empty"));
  }
  if (Array.isArray(held.projects) && held.projects.length) {
    box.appendChild(projectRows(held.projects, tasks));
  }
}
function showLabel() {
  byId("label-value").textContent = byId("label").value.trim() || "Absent";
}

byId("check").addEventListener("click", function () {
  if (!csrf || !beginChange()) { return; }
  busy(byId("check"), byId("check-status"), CHECKING);
  var key = byId("key").value;
  clearPreview();
  layout();
  post("/api/organisation/connect", {action: "check", key: key}).then(function (data) {
    staged = data;
    byId("identity").textContent = "Connect as " + data.person;
    byId("verified").textContent = "Key checked for " + data.person + " at " + data.organisation;
    byId("destination").textContent = "What will be shared with " + data.organisation;
    byId("sending").textContent = "Connecting starts automatic sending of summaries for projects whose own files name " + data.organisation + ": their finished tasks, including earlier ones, with the facts of each merge; the numbers of every attempt that has ended; and one line for each run that is waiting on a review or on an answer. Finished means merged or abandoned.";
    byId("preview").textContent = JSON.stringify(data.preview, null, 2);
    drawPreview();
    showLabel();
    byId("claim-question").textContent = data.earlier === 1 ? "Was this earlier task yours?" :
        "Were these " + data.earlier + " earlier tasks yours?";
    byId("earlier").hidden = !data.earlier;
    say("");
    layout();
    focusOn("destination");
  }).catch(function () { say("The console did not confirm the key check. Check the key and try again.", true); })
    .finally(function () { idle(byId("check"), byId("check-status")); endChange(); });
});
byId("label").addEventListener("input", showLabel);
document.querySelectorAll('input[name="claim"]').forEach(function (input) {
  input.addEventListener("change", controls);
});
byId("connect").addEventListener("click", function () {
  var claim = document.querySelector('input[name="claim"]:checked');
  if (!staged || (staged.earlier && !claim) || !beginChange()) { return; }
  busy(byId("connect"), byId("connect-status"), CONNECTING);
  post("/api/organisation/connect", {action: "connect", ticket: staged.ticket,
    machine_label: byId("label").value, claim: Boolean(claim && claim.value === "yes")
  }).then(function () {
    clearPreview();
    adding = false;
    confirming = true;
    say("");
    layout();
    focusOn("title");
  })
    .catch(function () { say("The console did not confirm the connection. Check the key and try again. Your local work is unaffected.", true); })
    .finally(function () { idle(byId("connect"), byId("connect-status")); endChange(); });
});
layout();
readingSaid(READING);
controls();
refresh(true);
setInterval(function () { refresh(); }, 5000);
}());
