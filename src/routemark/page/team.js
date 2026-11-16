/* TEAM-2's only writes: check/complete a connection, and remove it. No browser storage. */
(function () {
"use strict";
var csrf = null, staged = null;
var reading = false, refreshAgain = false, changing = false, generation = 0, removeButtons = [];
// What the connection cards were last drawn from, and which of their folds the reader opened: an
// unchanged read draws nothing, so an open fold and the keyboard's focus survive the poll.
var drawn = null, opened = {};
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
function date(value) { return value ? new Date(value).toLocaleString() : "unknown"; }
function count(value) { return typeof value === "number" && isFinite(value) ? value : 0; }
// The console's own choice of theme, read from the cookie the overview keeps. Nothing is written here.
(function () {
  var root = document.documentElement, cookie = "";
  try { cookie = String(document.cookie || ""); } catch (ignored) { cookie = ""; }
  var chosen = /(?:^|;\s*)routemark_console_theme=(light|dark)(?:;|$)/.exec(cookie);
  if (root && chosen) { root.setAttribute("data-theme", chosen[1]); }
}());
// The console refuses a write without its token, and the page is given the token in a read's answer and
// nowhere else. Until a read has answered, then, the Check key button cannot send a check: it is off, and
// on the moment the page holds the token. The key box is never touched for it: what is typed stays.
function controls() {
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
function say(text) {
  var message = byId("message");
  message.textContent = text; message.hidden = !text;
  if (text && typeof message.scrollIntoView === "function") { message.scrollIntoView({block: "nearest"}); }
}
function post(path, value) {
  return fetch(path, {method: "POST", credentials: "same-origin", headers: {
    "Content-Type": "application/json", "X-Routemark-CSRF": csrf
  }, body: JSON.stringify(value)}).then(function (reply) { if (!reply.ok) { throw new Error(); } return reply.json(); });
}
function fact(label, value, extra) {
  var box = node("div", "", "fact");
  box.appendChild(node("p", label, "label"));
  box.appendChild(node("p", String(value), "fact-value num" + (extra ? " " + extra : "")));
  return box;
}
function card(row) {
  var section = node("section", "", "card org-card");
  var head = node("div", "", "card-head"); head.appendChild(node("h2", row.organisation)); section.appendChild(head);
  if (row.machine_label !== null) {
    var label = node("p", "", "card-sub"); label.appendChild(node("span", "Machine label", "label"));
    label.appendChild(node("span", " " + row.machine_label)); section.appendChild(label);
  }
  var figures = node("div", "", "org-facts");
  figures.appendChild(fact("Eligible to send", count(row.eligible)));
  figures.appendChild(fact("Waiting for receipt", count(row.pending), row.pending ? "tone-text-waiting" : ""));
  figures.appendChild(fact("Last confirmed receipt", date(row.acknowledged), "org-when"));
  section.appendChild(figures);
  // The explanation is one click down; what is pending, and what that count is, stay in view.
  var body = node("div", "", "org-fold-body");
  if (!row.eligible) { section.appendChild(node("p", "No finished tasks are eligible to send for this organisation. Lines of runs that wait on a review or an answer are sent as well.")); }
  else if (row.pending) {
    section.appendChild(node("p", row.pending + " tasks are waiting for confirmed receipt."));
    section.appendChild(node("p", UNCONFIRMED, "card-note"));
    body.appendChild(node("p", "Waiting since: " + date(row.waiting_since) + ".", "card-note"));
    body.appendChild(node("p", "Routemark checks for pending changes every 30 seconds while this console is running. With the console stopped, the next attempt's end, judgement, question, answer, task carried on, merge, abandon, attribution or verdict triggers another attempt. Your local work does not wait for sending.", "card-note"));
  } else { section.appendChild(node("p", "No tasks are waiting for confirmed receipt. Last confirmed receipt: " + date(row.acknowledged) + ".")); }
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
  if (body.children.length) {
    var fold = node("details", "", "fold fold-more");
    fold.appendChild(node("summary", "How sending works", "fold-summary"));
    fold.appendChild(body);
    fold.open = Boolean(opened[row.organisation]);
    fold.addEventListener("toggle", function () { opened[row.organisation] = fold.open; });
    section.appendChild(fold);
  }
  // What removal does not do stays in view beside the button that does it.
  var foot = node("div", "", "card-foot org-foot");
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
    }).catch(function () { say("Key removal was not confirmed. Try again."); })
      .finally(function () { idle(button, line); endChange(); });
  });
  removeButtons.push(button); actions.appendChild(button); actions.appendChild(line);
  foot.appendChild(actions); section.appendChild(foot);
  return section;
}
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
    csrf = data.csrf; byId("create").href = data.create;
    anAnswerIsShown();
    var now = JSON.stringify(data.organisations);
    if (now !== drawn) {
      drawn = now;
      var parent = byId("connections"); parent.replaceChildren(); removeButtons = [];
      data.organisations.forEach(function (row) { parent.appendChild(card(row)); });
    }
    controls();
  }).catch(function () {
    if (showError && started === generation && !changing) {
      anAnswerIsShown();
      say("The console could not read organisation connections. Try again.");
    }
  }).finally(function () {
    reading = false;
    if (refreshAgain) { refreshAgain = false; refresh(); }
  });
}
// The preview as a reader would say it: the person, the label as it is typed now, how many ended attempts'
// numbers it holds (M4b), how many lines its `waiting` section carries (M6: one for each thing a run waits
// on, a review or an answer), and each project with the finished tasks it would send. The complete document
// under it is what the key check returned.
function drawPreview() {
  if (!staged) { return; }
  var box = byId("preview-summary"); box.replaceChildren();
  var held = staged.preview && typeof staged.preview === "object" ? staged.preview : {};
  var tasks = Array.isArray(held.tasks) ? held.tasks : null;
  var attempts = Array.isArray(held.attempts) ? held.attempts : [];
  var waiting = Array.isArray(held.waiting) ? held.waiting : [];
  var direct = held.direct && typeof held.direct === "object" ? count(held.direct.total) : 0;
  var figures = node("div", "", "org-facts");
  figures.appendChild(fact("Person", staged.person, "org-when"));
  figures.appendChild(fact("Machine label", byId("label").value || "Absent", "org-when"));
  figures.appendChild(fact("Finished tasks", tasks ? tasks.length : 0));
  figures.appendChild(fact("Ended attempts", attempts.length));
  figures.appendChild(fact("Waiting on a review or an answer", waiting.length));
  box.appendChild(figures);
  if (tasks && !tasks.length && !direct) {
    box.appendChild(node("p", "No finished tasks or direct work are eligible for organisation \"" + staged.organisation +
      "\" in this document; it may still hold ended attempts' numbers or lines of runs that wait on a review or an answer. A project names its organisation with the line org = \"" + staged.organisation +
      "\" at the top of its routemark.toml, above [checks].", "empty"));
  }
  var projects = Array.isArray(held.projects) ? held.projects : [];
  if (projects.length) {
    var list = node("ul", "", "org-projects");
    projects.forEach(function (project) {
      var tasksOf = count(project && project.tasks);
      var item = node("li", "");
      item.appendChild(node("span", String(project && project.name), "org-project"));
      item.appendChild(node("span", tasksOf + (tasksOf === 1 ? " finished task" : " finished tasks"), "num muted"));
      list.appendChild(item);
    });
    box.appendChild(list);
  }
}
byId("check").addEventListener("click", function () {
  if (!csrf || !beginChange()) { return; }
  busy(byId("check"), byId("check-status"), CHECKING);
  staged = null; byId("checked").hidden = true;
  var key = byId("key").value; byId("key").value = "";
  post("/api/organisation/connect", {action: "check", key: key}).then(function (data) {
    staged = data; byId("identity").textContent = "This key is for " + data.person + " at " + data.organisation + ".";
    byId("sending").textContent = "Connecting starts automatic sending of summaries for projects whose own files name " + data.organisation + ": their finished tasks, including earlier ones, with the facts of each merge; the numbers of every attempt that has ended; and one line for each run that is waiting on a review or on an answer. Finished means merged or abandoned.";
    byId("preview").textContent = JSON.stringify(data.preview, null, 2);
    drawPreview();
    byId("claim-question").textContent = data.earlier + " earlier finished tasks have no recorded person. Were these yours?";
    byId("earlier").hidden = !data.earlier;
    document.querySelectorAll('input[name="claim"]').forEach(function (input) { input.checked = false; });
    byId("checked").hidden = false; say("");
    // What the check offers comes into view, the keyboard's focus on its first field.
    if (typeof byId("checked").scrollIntoView === "function") { byId("checked").scrollIntoView({block: "start"}); }
    if (typeof byId("label").focus === "function") { byId("label").focus({preventScroll: true}); }
  }).catch(function () { say("The console did not confirm the key check. Check the key and try again."); })
    .finally(function () { idle(byId("check"), byId("check-status")); endChange(); });
});
byId("label").addEventListener("input", drawPreview);
document.querySelectorAll('input[name="claim"]').forEach(function (input) {
  input.addEventListener("change", controls);
});
byId("connect").addEventListener("click", function () {
  var claim = document.querySelector('input[name="claim"]:checked');
  if (!staged || (staged.earlier && !claim) || !beginChange()) { return; }
  busy(byId("connect"), byId("connect-status"), CONNECTING);
  post("/api/organisation/connect", {action: "connect", ticket: staged.ticket,
    machine_label: byId("label").value, claim: Boolean(claim && claim.value === "yes")
  }).then(function () { staged = null; byId("checked").hidden = true; say(""); })
    .catch(function () { say("The console did not confirm the connection. Check the key and try again. Your local work is unaffected."); })
    .finally(function () { idle(byId("connect"), byId("connect-status")); endChange(); });
});
readingSaid(READING);
controls();
refresh(true);
setInterval(function () { refresh(); }, 5000);
}());
