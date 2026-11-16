"use strict";

// The Routemark console's page.
//
// It reads four documents the console serves: /api/attention, /api/runs, /api/report and /api/disk.
// A run's own view also asks for /api/run/<id>, and says plainly when the console does not serve it.
// The page holds nothing of its own and runs nothing. Every action is a command shown filled in, with
// whose it is to run and a Copy button. Every figure is a fact from a document; a cause is the
// Controller's, and the page says so.
//
// The shape of this file: the words; pure functions from the documents to a view model (`view` and
// the helpers under it: plain data, testable in Node with no DOM); `draw`, which puts a view model on
// the page with textContent and createElementNS only; the loop that reads the documents. Lists are
// shown in the order the documents give them: nothing here reorders a list.

// ================================================================ words

var ENDED_LINE = "The console has ended, or cannot be reached. Run `routemark console` again.";

var IN_PERSON = "yours, in person, in a terminal of your own";
var CONTROLLER = "the Controller's";

// Whose a command is, as the server's entry says it. Anything else is said as nothing: the page never
// works it out from an entry's shape.
var WHOSE_SAID = {"you, in person": "person", "the Controller's": "controller"};
var WHOSE_WORDS = {person: IN_PERSON, controller: CONTROLLER};

var READING = "Reading the records\u2026";
var NOTHING_RUNNING = "Nothing is running.";
var NOTHING_WAITING = "Nothing is waiting on you.";
var COPY_FAILED = "This browser would not copy. The command is selected: press \u2318C.";
var NO_FIGURE = "There is no figure for the tokens moved to the delegate's plan.";
var NO_RUN_DOCUMENT = "When each attempt started, its steps, its checks and its review are in a run " +
  "document the console does not serve yet (/api/run/<id>). This view shows what the other documents say.";
var AS_ATTRIBUTED = "as your Controller attributed it";
var SEP = " ·  ";

// What each stop on a run's route means, in plain words.
var STOP_LEGEND = [
  ["started", "Started", "the delegate's harness began, in a copy of the project of its own"],
  ["asked", "Asked", "the delegate asked a question, or asked permission to use a tool"],
  ["ended", "Ended", "the harness stopped; its exit code is shown"],
  ["judged", "Judged", "Routemark ran the project's checks and its credential scan on what was left"],
  ["reviewed", "Reviewed", "your Controller recorded its verdict on the judged tree"],
  ["merged", "Merged", "the judged tree was merged onto the branch"]
];

var THEMES = ["system", "light", "dark"];
var THEME_WORDS = {system: "System", light: "Light", dark: "Dark"};
var VALUE_NEVER_SHOWN = "The value itself is never shown.";

var ATTRIBUTION = {
  delegate: {label: "The delegate", owner: "The delegate's", short: "delegate", tone: "ink"},
  routemark: {label: "Routemark", owner: "Routemark's", short: "Routemark", tone: "failed"},
  contract: {label: "The contract", owner: "The contract's", short: "contract", tone: "failed"},
  environment: {label: "The environment", owner: "The environment's", short: "environment", tone: "ink"},
  unattributed: {label: "Not yet attributed", owner: "Not yet attributed", short: "not attributed",
                 tone: "unattributed"}
};

var ALIVE = {
  "alive": "Process alive",
  "not alive": "Process not alive",
  "cannot tell": "Whether its process is alive: cannot tell (this machine would not say)"
};

var VIEW_TITLES = {overview: "Overview", waiting: "Waiting on you", runs: "Runs", run: "Run",
                   projects: "Projects", project: "Project", delegates: "Delegates",
                   delegate: "Delegate", machine: "This machine", missing: "Not found"};
var NAV_OF = {overview: "overview", runs: "runs", run: "runs", projects: "projects",
              project: "projects", delegates: "delegates", delegate: "delegates", machine: "machine"};

var WATCH_EVERY_MS = 5000;
var COUNT_EVERY_MS = 60000;
var COPIED_FOR_MS = 2000;
var FINISHED_FIRST = 10;
var DAYS_AT_LEAST = 7;
var DAYS_AT_MOST = 31;
var PIPS_AT_MOST = 12;

var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
var NUMBER_WORDS = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"];

// ================================================================ small facts

function nn(value) {
  return value === null || value === undefined ? "not recorded" : String(value);
}

function list(value) {
  return Array.isArray(value) ? value : [];
}

function obj(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value) ? value : {};
}

function isObject(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function isNumber(value) {
  return typeof value === "number" && isFinite(value);
}

function has(object, key) {
  return isObject(object) && Object.prototype.hasOwnProperty.call(object, key);
}

function text(value) {
  return typeof value === "string" && value !== "" ? value : null;
}

function sentence(words) {
  words = String(words);
  return words.charAt(0).toUpperCase() + words.slice(1);
}

function plural(count, one, many) {
  return count + " " + (count === 1 ? one : many);
}

function countWord(count) {
  return count >= 0 && count < NUMBER_WORDS.length && count === Math.floor(count)
      ? NUMBER_WORDS[count] : String(count);
}

// F11: a reason the Controller gave ends a sentence the page closes with its own full stop.
function withoutItsStop(why) {
  return String(why).replace(/\.+\s*$/, "");
}

// The console's one door sends a line feed as the two characters backslash and n (F27).
function asWritten(words) {
  return String(words).split("\\n").join("\n");
}

function firstLine(words) {
  return String(words).split("\\n")[0];
}

function joinedWords(parts) {
  var kept = [];
  for (var i = 0; i < parts.length; i++) {
    if (parts[i]) {
      kept.push(parts[i]);
    }
  }
  if (kept.length < 2) {
    return kept.join("");
  }
  return kept.slice(0, -1).join(", ") + " and " + kept[kept.length - 1];
}

// A value fit for the address bar: letters, digits, dot, underscore, tilde and hyphen only.
var BARE = /^[A-Za-z0-9._~-]+$/;

function bareToken(value) {
  var token = String(value).replace(/[^A-Za-z0-9._~-]/g, "_");
  return token || "_";
}

function runHref(run) {
  return typeof run === "string" && BARE.test(run) ? "run-" + run : null;
}

function lastSegment(path) {
  var trimmed = String(path).replace(/\/+$/, "");
  var at = trimmed.lastIndexOf("/");
  return at >= 0 && at < trimmed.length - 1 ? trimmed.slice(at + 1) : trimmed;
}

function providerModel(entry) {
  entry = obj(entry);
  return nn(entry.provider) + "/" + nn(entry.model);
}

function shortSha(sha) {
  return typeof sha === "string" ? sha.slice(0, 7) : nn(sha);
}

function branchName(ref) {
  return typeof ref === "string" ? ref.replace(/^refs\/heads\//, "") : nn(ref);
}

// ================================================================ figures

function grouped(number) {
  return Number(number).toLocaleString("en-US");
}

function threeFigures(value) {
  return value >= 100 ? value.toFixed(0) : value >= 10 ? value.toFixed(1) : value.toFixed(2);
}

// A token count as the designs say it: 950, 871k, 4.33M.
function tokensShort(count) {
  if (!isNumber(count)) {
    return null;
  }
  var size = Math.abs(count);
  if (size < 1000) {
    return String(Math.round(count));
  }
  if (size < 999500) {
    return Math.round(count / 1000) + "k";
  }
  if (size < 999500000) {
    return threeFigures(count / 1000000) + "M";
  }
  return threeFigures(count / 1000000000) + "B";
}

function room(bytes) {
  var units = [["GB", 1000000000], ["MB", 1000000], ["kB", 1000]];
  for (var i = 0; i < units.length; i++) {
    if (bytes >= units[i][1]) {
      return (bytes / units[i][1]).toFixed(1) + " " + units[i][0];
    }
  }
  return bytes + " B";
}

function percent(share) {
  return Math.round(share * 100) + "%";
}

function oneDecimal(value) {
  return isNumber(value) ? value.toFixed(1) : null;
}

// ================================================================ durations and times

function roughly(seconds) {
  if (!isNumber(seconds) || seconds < 0) {
    return null;
  }
  if (seconds < 90) {
    return Math.round(seconds) + " s";
  }
  if (seconds < 5400) {
    return Math.round(seconds / 60) + " min";
  }
  if (seconds < 172800) {
    return (seconds / 3600).toFixed(1) + " hours";
  }
  return Math.round(seconds / 86400) + " days";
}

function exactly(seconds) {
  if (!isNumber(seconds) || seconds < 0) {
    return null;
  }
  var whole = Math.round(seconds);
  if (whole < 60) {
    return whole + " s";
  }
  var minutes = Math.floor(whole / 60);
  if (minutes < 60) {
    return minutes + " min " + (whole % 60) + " s";
  }
  return Math.floor(minutes / 60) + " h " + (minutes % 60) + " min";
}

function pad(number) {
  return number < 10 ? "0" + number : String(number);
}

var formatters = Object.create(null);

function formatterFor(zone) {
  var key = zone || "";
  if (!formatters[key]) {
    var options = {year: "numeric", month: "numeric", day: "numeric", hour: "numeric",
                   minute: "numeric", hourCycle: "h23"};
    if (zone) {
      options.timeZone = zone;
    }
    try {
      formatters[key] = new Intl.DateTimeFormat("en-US", options);
    } catch (error) {
      delete options.timeZone;
      formatters[key] = new Intl.DateTimeFormat("en-US", options);
    }
  }
  return formatters[key];
}

// One time, in the reader's time zone (or the zone given): its calendar day and its clock.
function moment(iso, zone) {
  if (typeof iso !== "string") {
    return null;
  }
  var at = Date.parse(iso);
  if (isNaN(at)) {
    return null;
  }
  var parts = {};
  var got = formatterFor(zone).formatToParts(new Date(at));
  for (var i = 0; i < got.length; i++) {
    parts[got[i].type] = got[i].value;
  }
  var year = Number(parts.year);
  var month = Number(parts.month);
  var day = Number(parts.day);
  return {t: at, year: year, month: month, date: day,
          day: year + "-" + pad(month) + "-" + pad(day),
          clock: pad(Number(parts.hour) % 24) + ":" + pad(Number(parts.minute))};
}

function dayShift(day, days) {
  return new Date(Date.parse(day + "T00:00:00Z") + days * 86400000).toISOString().slice(0, 10);
}

function daysBetween(first, last) {
  return Math.round((Date.parse(last + "T00:00:00Z") - Date.parse(first + "T00:00:00Z")) / 86400000);
}

function dayWords(day) {
  var year = Number(day.slice(0, 4));
  var month = Number(day.slice(5, 7));
  var date = Number(day.slice(8, 10));
  return {date: date, month: MONTHS[month - 1], year: year};
}

// "today, 14:19", "yesterday, 14:19", "25 Sep, 16:02", "25 Sep 2025, 16:02".
function stamp(iso, ctx) {
  var at = moment(iso, ctx.zone);
  if (!at) {
    return nn(iso);
  }
  var today = ctx.today;
  if (today && at.day === today.day) {
    return "today, " + at.clock;
  }
  if (today && at.day === dayShift(today.day, -1)) {
    return "yesterday, " + at.clock;
  }
  var year = today && today.year !== at.year ? " " + at.year : "";
  return at.date + " " + MONTHS[at.month - 1] + year + ", " + at.clock;
}

function clockOf(iso, ctx) {
  var at = moment(iso, ctx.zone);
  return at ? at.clock : nn(iso);
}

function dayOf(iso, ctx) {
  var at = moment(iso, ctx.zone);
  if (!at) {
    return nn(iso);
  }
  if (ctx.today && at.day === ctx.today.day) {
    return "today";
  }
  if (ctx.today && at.day === dayShift(ctx.today.day, -1)) {
    return "yesterday";
  }
  return at.date + " " + MONTHS[at.month - 1];
}

function secondsSince(iso, ctx) {
  var at = typeof iso === "string" ? Date.parse(iso) : NaN;
  if (isNaN(at) || isNaN(ctx.nowT)) {
    return null;
  }
  return Math.max(0, (ctx.nowT - at) / 1000);
}

// ================================================================ the address bar

// A view is named by a bare token after the #: overview, waiting, runs, projects, delegates,
// machine; run-<id>, project-<key>, delegate-<provider>~<model>, waiting-<key>; and the overview
// narrowed to one delegate, overview~<provider>~<model>.
function parseRoute(hash) {
  var token = typeof hash === "string" ? hash.replace(/^#/, "") : "";
  if (token === "") {
    return {name: "overview", key: null};
  }
  if (!BARE.test(token)) {
    return {name: "missing", key: null};
  }
  if (has(VIEW_TITLES, token) && token !== "run" && token !== "project" && token !== "delegate" &&
      token !== "missing") {
    return {name: token, key: null};
  }
  var narrowed = /^overview~(.+)$/.exec(token);
  if (narrowed) {
    return {name: "overview", key: narrowed[1]};
  }
  var found = /^(run|project|delegate|waiting)-(.+)$/.exec(token);
  if (found) {
    return {name: found[1], key: found[2]};
  }
  return {name: "missing", key: token};
}

// ================================================================ what the documents hold, indexed

function context(documents, lastLooked, now, options) {
  var d = obj(documents);
  options = obj(options);
  var ctx = {
    attention: isObject(d.attention) ? d.attention : null,
    runs: isObject(d.runs) ? d.runs : null,
    report: isObject(d.report) ? d.report : null,
    disk: Array.isArray(d.disk) ? d.disk : null,
    runDocuments: isObject(d.run) ? d.run : {},
    example: d.fixture === true,
    zone: text(options.zone) || undefined,
    now: typeof now === "string" ? now : null,
    lastLooked: typeof lastLooked === "string" ? lastLooked : null
  };
  ctx.nowT = ctx.now === null ? NaN : Date.parse(ctx.now);
  ctx.today = moment(ctx.now, ctx.zone);
  var delegated = ctx.report ? obj(ctx.report.delegated) : {};
  ctx.tasks = list(delegated.tasks);
  ctx.finished = ctx.attention ? list(ctx.attention.finished) : [];
  ctx.live = ctx.runs ? list(ctx.runs.runs) : [];
  ctx.finishedByRun = Object.create(null);
  ctx.liveByRun = Object.create(null);
  ctx.taskByRun = Object.create(null);
  ctx.forward = Object.create(null);
  ctx.backward = Object.create(null);
  var i;
  for (i = 0; i < ctx.finished.length; i++) {
    var entry = obj(ctx.finished[i]);
    if (typeof entry.run === "string" && !ctx.finishedByRun[entry.run]) {
      ctx.finishedByRun[entry.run] = entry;
      if (typeof entry.carried_on_by === "string") {
        ctx.forward[entry.run] = entry.carried_on_by;
      }
    }
  }
  for (i = 0; i < ctx.live.length; i++) {
    var run = obj(ctx.live[i]);
    if (typeof run.run === "string" && !ctx.liveByRun[run.run]) {
      ctx.liveByRun[run.run] = run;
      if (typeof run.after === "string" && !ctx.forward[run.after]) {
        ctx.forward[run.after] = run.run;
      }
    }
  }
  for (var from in ctx.forward) {
    if (!ctx.backward[ctx.forward[from]]) {
      ctx.backward[ctx.forward[from]] = from;
    }
  }
  for (i = 0; i < ctx.tasks.length; i++) {
    var task = obj(ctx.tasks[i]);
    if (typeof task.run === "string" && !ctx.taskByRun[task.run]) {
      ctx.taskByRun[task.run] = task;
    }
  }
  ctx.projects = projectIndex(ctx);
  ctx.delegates = delegateIndex(ctx);
  return ctx;
}

// A project is one that has a run (CON-1). Each gets a key for the address bar from the last part of
// its path; a second project with the same last part gets ~2, and so on, in the order met.
function projectIndex(ctx) {
  var paths = [];
  var seen = Object.create(null);
  function take(path) {
    if (typeof path === "string" && !seen[path]) {
      seen[path] = true;
      paths.push(path);
    }
  }
  var i;
  var reported = ctx.report ? list(ctx.report.projects) : [];
  for (i = 0; i < reported.length; i++) {
    take(obj(reported[i]).project);
  }
  var failures = ctx.attention ? list(ctx.attention.failures_by_project) : [];
  for (i = 0; i < failures.length; i++) {
    take(obj(failures[i]).project);
  }
  var held = ctx.disk || [];
  for (i = 0; i < held.length; i++) {
    take(obj(held[i]).project);
  }
  for (i = 0; i < ctx.live.length; i++) {
    take(obj(ctx.live[i]).project);
  }
  for (i = 0; i < ctx.finished.length; i++) {
    take(obj(ctx.finished[i]).project);
  }
  var index = {list: [], byPath: Object.create(null), byKey: Object.create(null)};
  for (i = 0; i < paths.length; i++) {
    var base = bareToken(lastSegment(paths[i]));
    var key = base;
    for (var n = 2; index.byKey[key]; n++) {
      key = base + "~" + n;
    }
    var ref = {path: paths[i], key: key, name: lastSegment(paths[i])};
    index.list.push(ref);
    index.byPath[paths[i]] = ref;
    index.byKey[key] = ref;
  }
  return index;
}

function projectRef(ctx, path) {
  if (typeof path === "string" && ctx.projects.byPath[path]) {
    return ctx.projects.byPath[path];
  }
  return {path: nn(path), key: null, name: typeof path === "string" ? lastSegment(path) : nn(path)};
}

function delegateName(row) {
  row = obj(row);
  return nn(row.harness) + "|" + nn(row.provider) + "|" + nn(row.model);
}

// A delegate is a harness, provider and model, keyed <provider>~<model>; the harness is added only
// when two harnesses ran the same model.
function delegateIndex(ctx) {
  var rows = [];
  var seen = Object.create(null);
  function take(row) {
    var name = delegateName(row);
    if (!seen[name]) {
      seen[name] = true;
      rows.push({harness: obj(row).harness, provider: obj(row).provider, model: obj(row).model});
    }
  }
  var i;
  var track = ctx.report ? list(obj(ctx.report.track_record).by_delegate) : [];
  for (i = 0; i < track.length; i++) {
    take(track[i]);
  }
  var used = ctx.attention ? list(ctx.attention.used) : [];
  for (i = 0; i < used.length; i++) {
    take(used[i]);
  }
  for (i = 0; i < ctx.tasks.length; i++) {
    take(ctx.tasks[i]);
  }
  var index = {list: [], byName: Object.create(null), byKey: Object.create(null)};
  for (i = 0; i < rows.length; i++) {
    var base = bareToken(nn(rows[i].provider)) + "~" + bareToken(nn(rows[i].model));
    var key = base;
    if (index.byKey[key]) {
      key = base + "~" + bareToken(nn(rows[i].harness));
    }
    for (var n = 2; index.byKey[key]; n++) {
      key = base + "~" + n;
    }
    var ref = {harness: rows[i].harness, provider: rows[i].provider, model: rows[i].model, key: key};
    index.list.push(ref);
    index.byName[delegateName(rows[i])] = ref;
    index.byKey[key] = ref;
  }
  return index;
}

function delegateHref(ctx, row) {
  var ref = ctx.delegates.byName[delegateName(row)];
  return ref ? "delegate-" + ref.key : null;
}

function taskOf(ctx, run) {
  var seen = Object.create(null);
  var id = run;
  for (var step = 0; step < 200 && typeof id === "string" && !seen[id]; step++) {
    seen[id] = true;
    if (ctx.taskByRun[id]) {
      return ctx.taskByRun[id];
    }
    id = ctx.forward[id];
  }
  return null;
}

// The attempts of one task, first to last, through each finished run's `carried_on_by` and each live
// run's `after`.
function chainOf(ctx, run) {
  var seen = Object.create(null);
  seen[run] = true;
  var chain = [run];
  var id = run;
  for (var back = 0; back < 200 && ctx.backward[id] && !seen[ctx.backward[id]]; back++) {
    id = ctx.backward[id];
    seen[id] = true;
    chain.unshift(id);
  }
  id = run;
  for (var on = 0; on < 200 && ctx.forward[id] && !seen[ctx.forward[id]]; on++) {
    id = ctx.forward[id];
    seen[id] = true;
    chain.push(id);
  }
  return chain;
}

function couldNotSay(ctx) {
  var lines = ctx.attention ? list(ctx.attention.could_not_say) : [];
  var out = [];
  for (var i = 0; i < lines.length; i++) {
    out.push(String(lines[i]));
  }
  return out;
}

function isExample(ctx, entry) {
  return ctx.example && obj(entry).example === true;
}

// ================================================================ commands

function command(key, words, whose, purpose) {
  if (typeof words !== "string") {
    return null;
  }
  var said = whose && has(WHOSE_WORDS, whose) ? WHOSE_WORDS[whose] : null;
  var label = null;
  if (said && purpose) {
    label = sentence(said) + ": " + purpose;
  } else if (said) {
    label = sentence(said);
  } else if (purpose) {
    label = sentence(purpose);
  }
  return {key: key, text: words, whose: said ? whose : null, label: label};
}

function commands(parts) {
  var out = [];
  for (var i = 0; i < parts.length; i++) {
    if (parts[i]) {
      out.push(parts[i]);
    }
  }
  return out;
}

// ================================================================ waiting on you

// An empty question file, in the words `progress.empty_question_said` uses (F37): never a quoted "".
function emptyQuestion(number) {
  return "Question " + nn(number) + "'s file is there and empty: still being written, or a write that failed.";
}

// The one line of fact about which tree a credential finding's numbers are of, or null when they are
// the judged tree's and its branch has not moved.
function whichTree(finding) {
  if (finding.on === "combined") {
    return "Its branch has moved since the run started, to " + nn(finding.onto) +
           "; these findings are numbered on the combined tree " + nn(finding.tree) +
           ", the judged change on top of it, which is what would merge.";
  }
  if (!Array.isArray(finding.findings)) {
    return null;
  }
  if (finding.branch_moved === true) {
    return "Its branch has moved since the run started; these findings are the judged tree's. " +
           "The merge builds the combined tree and prints the command that clears its findings.";
  }
  if (finding.branch_moved === null) {
    return "Whether its branch has moved could not be read; these findings are the judged tree's. " +
           "The merge reads it, and prints the command that clears the findings of what would merge.";
  }
  return null;
}

// Every entry that waits on the reader, in the order the documents give them.
function waitingEntries(ctx) {
  var out = [];
  var taken = Object.create(null);
  function add(kind, key, entry) {
    var unique = key;
    for (var n = 2; taken[unique]; n++) {
      unique = key + "~" + n;
    }
    taken[unique] = true;
    out.push({kind: kind, key: unique, entry: obj(entry)});
  }
  var a = ctx.attention;
  var i;
  if (a) {
    var asking = list(a.asking);
    for (i = 0; i < asking.length; i++) {
      var q = obj(asking[i]);
      add("question", "question~" + bareToken(nn(q.run)) + "~" + bareToken(nn(q.number)), q);
    }
    var findings = list(a.credential_findings);
    for (i = 0; i < findings.length; i++) {
      add("credential", "credential~" + bareToken(nn(obj(findings[i]).run)), findings[i]);
    }
    var reviews = list(a.review);
    for (i = 0; i < reviews.length; i++) {
      add("review", "review~" + bareToken(nn(obj(reviews[i]).run)), reviews[i]);
    }
    var moved = list(a.branch_moved);
    for (i = 0; i < moved.length; i++) {
      add("moved", "moved~" + bareToken(nn(obj(moved[i]).run)), moved[i]);
    }
  }
  if (ctx.runs) {
    var together = list(ctx.runs.live_together);
    for (i = 0; i < together.length; i++) {
      var told = obj(together[i]);
      if (list(told.between).length) {
        add("overlap", "overlap~" + bareToken(lastSegment(nn(told.project))), told);
      }
    }
  }
  if (a && a.skills && typeof a.skills.said === "string") {
    add("skills", "skills", a.skills);
  }
  return out;
}

var WAITING_PILLS = {question: "Question", credential: "Credential", review: "Review",
                     moved: "Branch moved", overlap: "Overlap", skills: "Skills"};

function findingsCount(entry) {
  return Array.isArray(entry.findings) ? entry.findings.length : null;
}

function findingsWords(entry) {
  var count = findingsCount(entry);
  if (count === null) {
    return "its credential scan could not be read";
  }
  var tree = entry.on === "combined" ? "combined" : "judged";
  return (count === 1 ? "one finding" : countWord(count).toLowerCase() + " findings") +
         " on the " + tree + " tree";
}

// The file a credential finding names, from the words `judge.how_a_finding_reads` gives it.
function findingFile(said) {
  var words = String(said);
  var at = words.search(/, line \d|: /);
  return at > 0 ? words.slice(0, at) : words;
}

// One line for an entry in the waiting bar: the question's opening words, the finding's file, the fact.
function waitingSummary(kind, e) {
  if (kind === "question") {
    return e.empty === true ? "its question file is empty" : typeof e.question === "string" ? firstLine(e.question) : "a question";
  }
  if (kind === "credential") {
    var first = Array.isArray(e.findings) && e.findings.length ? obj(e.findings[0]) : null;
    if (!Array.isArray(e.findings)) {
      return "its scan could not be read";
    }
    return first && typeof first.said === "string" ? findingFile(first.said) +
           (e.findings.length > 1 ? " and " + (e.findings.length - 1) + " more" : "") : "a finding";
  }
  if (kind === "review") {
    return e.fact === "fail" ? "its review said fail" : "no review yet";
  }
  if (kind === "moved") {
    return "its branch moved after the review";
  }
  if (kind === "overlap") {
    return "live runs overlap";
  }
  return "not this version's";
}

// One entry waiting on the reader, as a line in a list.
function waitingItem(waiting, ctx) {
  var e = waiting.entry;
  var project = projectRef(ctx, e.project);
  var item = {key: waiting.key, href: "waiting-" + waiting.key, kind: waiting.kind,
              pill: WAITING_PILLS[waiting.kind], project: project.name, projectKey: project.key,
              run: typeof e.run === "string" ? e.run : null, title: "", detail: null, whose: null,
              since: null, age: null, seconds: null, example: isExample(ctx, e)};
  if (waiting.kind === "question") {
    item.title = project.name + " \u00b7 the delegate asked question " + nn(e.number);
    item.detail = e.empty === true ? emptyQuestion(e.number)
                : typeof e.question === "string" ? firstLine(e.question) : null;
    item.whose = e.run_ended === true ? "The run has ended without an answer" : "The delegate is waiting";
    item.since = e.at;
  } else if (waiting.kind === "credential") {
    item.title = project.name + " \u00b7 " + findingsWords(e);
    var first = Array.isArray(e.findings) && e.findings.length ? obj(e.findings[0]) : null;
    item.detail = first && typeof first.said === "string"
        ? first.said + (e.findings.length > 1 ? " (and " + (e.findings.length - 1) + " more)" : "")
        : null;
    var whose = WHOSE_SAID[e.whose];
    item.whose = whose === "person" ? sentence(IN_PERSON) : whose === "controller" ? sentence(CONTROLLER) : null;
    item.since = e.judged;
  } else if (waiting.kind === "review") {
    item.title = project.name + " \u00b7 " + (e.fact === "fail" ? "its review said fail"
               : e.fact === "no review" ? "judged, no review yet" : nn(e.fact));
    item.detail = e.fact === "fail" ? "The judged tree's review said fail."
                : "The judged tree waits for a verdict.";
    item.whose = "The Controller's to review, or yours, in person, to waive";
    item.since = e.fact === "fail" && typeof e.recorded === "string" ? e.recorded : e.judged;
  } else if (waiting.kind === "moved") {
    item.title = project.name + " \u00b7 reviewed, and its branch has moved";
    item.detail = "Its branch " + nn(e.branch) + " moved from " + shortSha(e.started_from) + " to " +
                  shortSha(e.now_at) + "; its review said " + nn(e.verdict) + ".";
  } else if (waiting.kind === "overlap") {
    item.title = project.name + " \u00b7 live runs overlap";
    item.detail = plural(list(e.between).length, "overlap", "overlaps") + " between runs going now.";
  } else if (waiting.kind === "skills") {
    item.title = "The skills copy is not this version's";
    item.detail = firstLine(e.said);
  }
  item.summary = waitingSummary(waiting.kind, e);
  item.seconds = secondsSince(item.since, ctx);
  item.age = roughly(item.seconds);
  return item;
}

function waitingItems(ctx) {
  var entries = waitingEntries(ctx);
  var items = [];
  for (var i = 0; i < entries.length; i++) {
    items.push(waitingItem(entries[i], ctx));
  }
  return items;
}

function overlapLines(told) {
  var lines = [];
  var between = list(told.between);
  for (var p = 0; p < between.length; p++) {
    var pair = obj(between[p]);
    var pairRuns = list(pair.runs);
    if (pair.whole_project === true) {
      lines.push("Runs " + nn(pairRuns[0]) + " and " + nn(pairRuns[1]) +
                 " overlap: one of them intends the whole project.");
    } else {
      var paths = list(pair.paths).join(", ");
      if (pair.paths_more > 0) {
        paths += " and " + pair.paths_more + " more";
      }
      lines.push("Runs " + nn(pairRuns[0]) + " and " + nn(pairRuns[1]) +
                 " overlap in their intended scopes at " + paths + ".");
    }
  }
  return lines;
}

// Everything the waiting view says about one entry: the facts, and every command with whose it is.
function waitingDetail(waiting, ctx) {
  var e = waiting.entry;
  var item = waitingItem(waiting, ctx);
  var project = projectRef(ctx, e.project);
  var detail = {key: waiting.key, kind: waiting.kind, pill: item.pill, chip: null,
                runHref: runHref(e.run), heading: "", facts: [], findings: [], quote: null,
                notes: [], commands: [], afterword: null, example: item.example};
  var key = waiting.key;
  if (waiting.kind === "question") {
    detail.heading = project.name + ": the delegate asked question " + nn(e.number);
    detail.facts.push("Run " + nn(e.run) + ", asked " + stamp(e.at, ctx) + ". " +
                      (e.run_ended === true ? "The run has ended." : "The run is still going."));
    if (e.empty === true) {
      detail.notes.push(emptyQuestion(e.number));
    } else if (typeof e.question === "string") {
      detail.quote = {text: asWritten(e.question), cut: e.cut === true};
    }
    detail.notes.push(e.run_ended === true
        ? "The run ended with this question unanswered. The command carries the work on, with the answer as its instruction."
        : "The delegate is waiting. The command gives it the answer from a file.");
    detail.commands = commands([command(key + "~0", e.command, null, null)]);
  } else if (waiting.kind === "credential") {
    var whose = WHOSE_SAID[e.whose] || null;
    detail.chip = whose === "person" ? {label: "Yours, in person", person: true}
                : whose === "controller" ? {label: "The Controller's", person: false} : null;
    detail.heading = project.name + ": " + findingsWords(e);
    detail.facts.push("Run " + nn(e.run) + ", judged " + stamp(e.judged, ctx) + ".");
    var where = whichTree(e);
    if (where !== null) {
      detail.facts.push(where);
    } else if (e.branch_moved === false && Array.isArray(e.findings)) {
      detail.facts.push("Its branch has not moved, so these are the findings a merge would read.");
    }
    var numbered = list(e.findings);
    for (var n = 0; n < numbered.length; n++) {
      var one = obj(numbered[n]);
      if (typeof one.said !== "string") {
        continue;
      }
      var cut = one.said.indexOf(": ");
      detail.findings.push({number: isNumber(one.number) ? one.number : n + 1,
                            where: cut > 0 ? one.said.slice(0, cut) : one.said,
                            what: cut > 0 ? sentence(one.said.slice(cut + 2)) : null});
    }
    if (detail.findings.length) {
      detail.notes.push(VALUE_NEVER_SHOWN);
    }
    if (whose === "person") {
      detail.notes.push("Only you can clear a credential finding, and your Controller cannot run this " +
                        "for you. If the value is not a secret, run the command in a terminal of your " +
                        "own, with your reason in place of the words in angle brackets.");
      detail.afterword = "If it is a real secret, your Controller abandons the run, or sends the work " +
                         "back with an instruction.";
    } else if (!Array.isArray(e.findings)) {
      detail.notes.push("The record of its credential scan could not be read.");
    }
    detail.commands = commands([command(key + "~0", e.command, whose, null)]);
  } else if (waiting.kind === "review") {
    detail.heading = project.name + ": " + (e.fact === "fail" ? "its review said fail"
                   : e.fact === "no review" ? "judged, no review yet" : nn(e.fact));
    detail.facts.push("Run " + nn(e.run) + ", judged " + stamp(e.judged, ctx) + "." +
                      (e.fact === "fail" ? " Its review said fail, recorded " + stamp(e.recorded, ctx) + "." : ""));
    detail.facts.push("The judged tree: " + nn(e.tree));
    detail.commands = commands([
      command(key + "~0", e.controller_command, "controller", "record its review"),
      command(key + "~1", e.waiver_command, "person", "merge without a review"),
      command(key + "~2", e.abandon_command, "controller", "let it go")
    ]);
  } else if (waiting.kind === "moved") {
    detail.heading = project.name + ": reviewed, and its branch has moved";
    detail.facts.push("Run " + nn(e.run) + ": its branch " + nn(e.branch) + " moved from " +
                      nn(e.started_from) + " to " + nn(e.now_at) + "; its review said " +
                      nn(e.verdict) + ".");
    detail.notes.push("The merge catches up on its own.");
    detail.commands = commands([command(key + "~0", e.command, null, null)]);
  } else if (waiting.kind === "overlap") {
    detail.heading = project.name + ": live runs overlap";
    detail.facts = overlapLines(e);
  } else if (waiting.kind === "skills") {
    detail.heading = "The skills copy is not this version's";
    detail.facts.push(String(e.said));
    detail.commands = commands([command(key + "~0", e.command, null, null)]);
  }
  return detail;
}

// ================================================================ running now

function waitingOnLine(waiting) {
  return "Routemark's launcher has been waiting " + (roughly(Number(waiting.seconds) || 0) || "0 s") +
         " to read " + nn(waiting.directory) + ". macOS may be asking you to allow " +
         nn(waiting.interpreter) + " to read this folder (Privacy & Security, Files and Folders); " +
         "the dialog names that program, not Routemark. Once it is allowed, the run carries on.";
}

function runningRow(run, ctx) {
  run = obj(run);
  var project = projectRef(ctx, run.project);
  var waiting = list(run.waiting);
  var empties = list(run.waiting_empty);
  var asked = [];
  for (var w = 0; w < waiting.length; w++) {
    asked.push(empties.indexOf(waiting[w]) >= 0 ? emptyQuestion(waiting[w]) + " It has no answer yet."
               : "It asked question " + waiting[w] + " and it has no answer yet.");
  }
  var direct = run.direct === true;
  var alive = has(ALIVE, run.alive) ? ALIVE[run.alive] : null;
  return {
    run: nn(run.run), href: runHref(run.run), project: project.name, projectKey: project.key,
    direct: direct, elapsed: roughly(secondsSince(run.started, ctx)), started: stamp(run.started, ctx),
    controller: nn(run.controller),
    delegate: direct ? null : nn(run.harness) + " \u00b7 " + providerModel(run),
    said: direct ? "Work the Controller is doing itself: no harness, no private copy, no process to watch."
        : run.since_last_said === null || run.since_last_said === undefined ? "It has said nothing yet"
        : "Last said something " + roughly(run.since_last_said) + " ago",
    alive: direct ? null : alive, notAlive: run.alive === "not alive",
    asked: asked, waitingOn: isObject(run.waiting_on) ? waitingOnLine(run.waiting_on) : null,
    after: typeof run.after === "string" ? {run: run.after, href: runHref(run.after)} : null,
    stage: waiting.length ? "asked" : run.alive === "not alive" ? "quiet" : "working",
    example: isExample(ctx, run)
  };
}

function runningCard(ctx, scope) {
  var live = scope ? scope.live : ctx.live;
  var rows = [];
  for (var i = 0; i < live.length; i++) {
    rows.push(runningRow(live[i], ctx));
  }
  var unreadable = ctx.runs ? list(ctx.runs.unreadable) : [];
  var lines = [];
  for (var u = 0; u < unreadable.length; u++) {
    lines.push("The record of run " + nn(unreadable[u]) + " could not be read.");
  }
  return {loaded: ctx.runs !== null, rows: rows, unreadable: lines,
          count: ctx.runs !== null ? rows.length + " running" : null,
          empty: ctx.runs !== null && !rows.length ? NOTHING_RUNNING : null};
}

// ================================================================ finished

function failureOf(whose, why, by) {
  if (!whose || whose === "unattributed") {
    return {whose: "unattributed", owner: "Not yet attributed", text: null, by: null, tone: "unattributed"};
  }
  var known = has(ATTRIBUTION, whose) ? ATTRIBUTION[whose]
            : {owner: sentence(nn(whose)) + "'s", tone: "ink"};
  return {whose: whose, owner: known.owner, text: why ? withoutItsStop(why) : null,
          by: typeof by === "string" ? by : null, tone: known.tone};
}

function finishedPill(entry) {
  switch (entry.what) {
    case "merged":
      return {tone: "merged", label: "Merged"};
    case "abandoned":
      return {tone: "neutral", label: "Abandoned"};
    case "stopped":
      return {tone: "neutral", label: "Stopped"};
    case "interrupted":
      return {tone: "neutral", label: "Interrupted"};
    case "ended":
      if (entry.failed === true) {
        return {tone: "failed", label: "Failed"};
      }
      if (typeof entry.carried_on_by === "string") {
        return {tone: "neutral", label: "Carried on"};
      }
      return {tone: "quiet", label: typeof entry.next === "string" ? "Ended, not judged" : "Ended"};
    default:
      return {tone: "quiet", label: sentence(nn(entry.what))};
  }
}

function finishedRow(entry, ctx) {
  entry = obj(entry);
  var project = projectRef(ctx, entry.project);
  var task = taskOf(ctx, entry.run);
  var note = null;
  if (task && task.run === entry.run && isNumber(task.attempts)) {
    note = plural(task.attempts, "attempt", "attempts");
  } else if (typeof entry.carried_on_by === "string") {
    note = "Carried on";
  }
  return {
    run: nn(entry.run), href: runHref(entry.run), pill: finishedPill(entry), project: project.name,
    projectKey: project.key, kind: task && typeof task.kind === "string" ? task.kind : null,
    model: providerModel(entry), note: note, at: stamp(entry.at, ctx),
    by: entry.by !== null && entry.by !== undefined ? "By " + entry.by : null,
    failure: entry.failed === true ? failureOf(entry.whose, entry.why, entry.attributed_by) : null,
    next: typeof entry.next === "string" ? command("next~" + bareToken(nn(entry.run)), entry.next, null, null) : null,
    example: isExample(ctx, entry)
  };
}

// What finished since the reader last looked, by the rule the page has always kept: newer than the
// last-looked time; with nothing newer, say so and show the newest; never looked, the newest ten.
function finishedCard(ctx, scope) {
  var attention = ctx.attention;
  if (!attention || !Array.isArray(attention.finished)) {
    return {loaded: false, mode: null, rows: [], more: 0};
  }
  var narrowed = Boolean(scope && scope.narrowed);
  var finished = narrowed ? scope.finished : attention.finished;
  var beyond = !narrowed && isNumber(attention.finished_more) ? attention.finished_more : 0;
  if (!finished.length) {
    return {loaded: true, mode: "empty", rows: [], more: 0,
            empty: narrowed ? "Nothing of this delegate's has finished yet." : "Nothing has finished yet."};
  }
  var entries;
  var mode;
  var more;
  var looked = ctx.lastLooked === null ? NaN : Date.parse(ctx.lastLooked);
  if (isNaN(looked)) {
    mode = "never";
    entries = finished.slice(0, FINISHED_FIRST);
    more = finished.length - entries.length + beyond;
  } else {
    var newer = [];
    for (var i = 0; i < finished.length; i++) {
      var at = Date.parse(obj(finished[i]).at);
      if (!isNaN(at) && at >= looked) {
        newer.push(finished[i]);
      }
    }
    if (newer.length) {
      mode = "since";
      entries = newer.slice(0, FINISHED_FIRST);
      more = newer.length - entries.length + (newer.length === finished.length ? beyond : 0);
    } else {
      mode = "none-since";
      entries = finished.slice(0, FINISHED_FIRST);
      more = finished.length - entries.length + beyond;
    }
  }
  var rows = [];
  for (var e = 0; e < entries.length; e++) {
    rows.push(finishedRow(entries[e], ctx));
  }
  var count = mode === "since" ? entries.length + more : null;
  var sub;
  if (mode === "never") {
    sub = "You have not looked from this browser before: the newest " + entries.length + " of " +
          (finished.length + beyond);
  } else if (mode === "since") {
    sub = count + " \u00b7 you last looked " + stamp(ctx.lastLooked, ctx);
  } else {
    sub = "Nothing has finished since you last looked, " + stamp(ctx.lastLooked, ctx) + ". Earlier:";
  }
  return {loaded: true, mode: mode, rows: rows, more: more, sub: sub,
          count: mode === "since" ? count + " finished" : mode === "none-since" ? "none since" : null};
}

// ================================================================ the overview's tiles and charts

var WAITING_CHIP = {question: ["question", "questions"], credential: ["finding", "findings"],
                    review: ["review", "reviews"], moved: ["branch moved", "branches moved"],
                    overlap: ["overlap", "overlaps"], skills: ["skills note", "skills notes"]};

function kindsOf(items) {
  var counts = Object.create(null);
  var order = [];
  for (var i = 0; i < items.length; i++) {
    if (!counts[items[i].kind]) {
      counts[items[i].kind] = 0;
      order.push(items[i].kind);
    }
    counts[items[i].kind] += 1;
  }
  return {counts: counts, order: order};
}

var WAITING_CHIPS_SHOWN = 6;

function waitingBar(items) {
  if (!items.length) {
    return null;
  }
  var chips = [];
  for (var i = 0; i < items.length && i < WAITING_CHIPS_SHOWN; i++) {
    chips.push({href: items[i].href, pill: items[i].pill,
                words: (items[i].kind === "skills" ? "" : items[i].project + SEP) + items[i].summary,
                example: items[i].example});
  }
  var count = items.length;
  return {count: count, href: "waiting", chips: chips, more: count - chips.length,
          headline: countWord(count) + (count === 1 ? " thing is waiting on you" : " things are waiting on you")};
}

// ================================================================ narrowing the overview to one delegate

// The overview narrowed to one delegate (#overview~<provider>~<model>) counts, over that delegate's
// rows alone, what the documents hold per harness, provider and model: the report's task rows, the
// live runs, the finished entries, and its own track-record entry for whose its failures were.
function scopeOf(ctx, key) {
  var scope = {narrowed: false, ref: null, missing: null, tasks: ctx.tasks, live: ctx.live,
               finished: ctx.finished, track: null};
  if (key === null || key === undefined) {
    return scope;
  }
  var ref = ctx.delegates.byKey[key];
  if (!ref) {
    scope.missing = key;
    return scope;
  }
  var name = delegateName(ref);
  function mine(row) {
    return delegateName(row) === name;
  }
  var track = ctx.report ? list(obj(ctx.report.track_record).by_delegate) : [];
  for (var i = 0; i < track.length; i++) {
    if (mine(track[i])) {
      scope.track = obj(track[i]);
    }
  }
  scope.narrowed = true;
  scope.ref = ref;
  scope.tasks = ctx.tasks.filter(mine);
  scope.live = ctx.live.filter(mine);
  scope.finished = ctx.finished.filter(mine);
  return scope;
}

function setAsideWords(count) {
  return count + " more set aside, not counted";
}

// Routemark's and the contract's share of the attributed failures, from counts by attribution.
function attributedShare(by) {
  by = obj(by);
  var attributed = 0;
  for (var key in by) {
    if (has(by, key) && key !== "unattributed" && isNumber(by[key])) {
      attributed += by[key];
    }
  }
  var theirs = (isNumber(by.routemark) ? by.routemark : 0) + (isNumber(by.contract) ? by.contract : 0);
  return {attributed: attributed, together: theirs, share: attributed ? theirs / attributed : null};
}

function waitingTile(items, ctx, scope) {
  if (!ctx.attention) {
    return {loaded: false};
  }
  var kinds = kindsOf(items);
  var chips = [];
  for (var i = 0; i < kinds.order.length; i++) {
    var count = kinds.counts[kinds.order[i]];
    chips.push(count + " " + WAITING_CHIP[kinds.order[i]][count === 1 ? 0 : 1]);
  }
  var oldest = null;
  for (var j = 0; j < items.length; j++) {
    if (items[j].seconds !== null && (oldest === null || items[j].seconds > oldest)) {
      oldest = items[j].seconds;
    }
  }
  var unsaid = couldNotSay(ctx);
  return {loaded: true, count: items.length,
          side: scope.narrowed ? "all delegates" : oldest === null ? null : "oldest " + roughly(oldest),
          chips: chips,
          empty: items.length ? null : unsaid.length ? "Some records could not be read." : NOTHING_WAITING};
}

function runningTile(ctx, scope) {
  if (!ctx.runs) {
    return {loaded: false};
  }
  var names = [];
  var seen = Object.create(null);
  var longest = null;
  for (var i = 0; i < scope.live.length; i++) {
    var run = obj(scope.live[i]);
    var name = projectRef(ctx, run.project).name;
    if (!seen[name]) {
      seen[name] = true;
      names.push(name);
    }
    var seconds = secondsSince(run.started, ctx);
    if (seconds !== null && (longest === null || seconds > longest)) {
      longest = seconds;
    }
  }
  return {loaded: true, count: scope.live.length, live: scope.live.length > 0,
          where: !names.length ? NOTHING_RUNNING : names.length > 3 ? "On " + names.length + " projects"
               : "On " + joinedWords(names),
          side: longest === null ? null : "longest " + roughly(longest)};
}

function mergedTile(ctx, scope) {
  if (!ctx.report) {
    return {loaded: false};
  }
  var total;
  var merged;
  var abandoned;
  var inFlight;
  var setAside = 0;
  if (scope.narrowed) {
    var track = scope.track || {};
    total = isNumber(track.tasks) ? track.tasks : 0;
    merged = isNumber(track.merged) ? track.merged : 0;
    abandoned = isNumber(track.abandoned) ? track.abandoned : 0;
    inFlight = isNumber(track.in_flight) ? track.in_flight : 0;
    setAside = isNumber(track.set_aside) ? track.set_aside : 0;
  } else {
    var delegated = obj(ctx.report.delegated);
    total = isNumber(delegated.chains_total) ? delegated.chains_total : 0;
    merged = isNumber(delegated.merged) ? delegated.merged : 0;
    abandoned = isNumber(delegated.abandoned) ? delegated.abandoned : 0;
    inFlight = isNumber(delegated.in_flight) ? delegated.in_flight : 0;
  }
  if (!total) {
    return {loaded: true, total: 0, side: null,
            empty: scope.narrowed ? "No counted task" + (setAside ? SEP + setAsideWords(setAside) : "") + "."
                                  : "No task has been delegated yet."};
  }
  var parts = ["of " + plural(total, "task", "tasks")];
  if (abandoned) {
    parts.push(abandoned + " abandoned");
  }
  if (inFlight) {
    parts.push(inFlight + " in flight");
  }
  if (setAside) {
    parts.push(setAsideWords(setAside));
  }
  return {loaded: true, total: total, merged: merged, share: merged / total,
          side: percent(merged / total) + " merged", line: parts.join(SEP),
          label: merged + " of " + total + " tasks merged"};
}

// How many tasks took one attempt, two, and three or more, from each task's own count.
function attemptsSplit(tasks) {
  var one = 0;
  var two = 0;
  var three = 0;
  var most = 0;
  for (var i = 0; i < tasks.length; i++) {
    var attempts = obj(tasks[i]).attempts;
    if (!isNumber(attempts) || attempts < 1) {
      continue;
    }
    if (attempts === 1) {
      one += 1;
    } else if (attempts === 2) {
      two += 1;
    } else {
      three += 1;
    }
    most = Math.max(most, attempts);
  }
  var parts = [{count: one, tone: "merged", words: one + " in one attempt"},
               {count: two, tone: "merged-2", words: two + " in two"},
               {count: three, tone: "merged-3", words: three + (most > 3 ? " in three or more" : " in three")}];
  return {parts: parts, counted: one + two + three};
}

function attemptsTile(ctx, scope) {
  if (!ctx.report) {
    return {loaded: false};
  }
  var tasks;
  var attempts;
  var setAside = 0;
  if (scope.narrowed) {
    var track = scope.track || {};
    tasks = isNumber(track.tasks) ? track.tasks : 0;
    attempts = isNumber(track.attempts) ? track.attempts : null;
    setAside = isNumber(track.set_aside) ? track.set_aside : 0;
  } else {
    var delegated = obj(ctx.report.delegated);
    tasks = isNumber(delegated.chains_total) ? delegated.chains_total : 0;
    attempts = isNumber(delegated.attempts_total) ? delegated.attempts_total : null;
  }
  if (!tasks || attempts === null) {
    return {loaded: true, empty: "No attempt has been recorded yet.", side: null};
  }
  // The split by one, two and three attempts is counted from task rows, which a delegate's track
  // record does not break down; narrowed, it is not shown, so the tile agrees with the record.
  var split = scope.narrowed ? {parts: [], counted: 0} : attemptsSplit(scope.tasks);
  var words = [];
  for (var i = 0; i < split.parts.length; i++) {
    words.push(split.parts[i].words);
  }
  return {loaded: true, perTask: oneDecimal(attempts / tasks), side: plural(attempts, "attempt", "attempts"),
          line: "per task, over " + plural(tasks, "task", "tasks") + (setAside ? SEP + setAsideWords(setAside) : ""),
          split: split.counted ? split.parts : [], splitLine: split.counted ? words.join(SEP) : null};
}

function estimateWords(estimate, estimateTasks, figureTasks) {
  if (!isNumber(estimate)) {
    return "No estimate of doing it itself was recorded.";
  }
  var over = isNumber(estimateTasks) && isNumber(figureTasks) && estimateTasks < figureTasks
      ? " doing " + estimateTasks + " of them itself" : " doing them itself";
  return "Your Controller estimated " + tokensShort(estimate) + over + ".";
}

function movedTile(ctx, scope) {
  if (!ctx.report) {
    return {loaded: false};
  }
  var approximate = text(ctx.report.approximate);
  var moved;
  var movedTasks;
  var estimate;
  var estimateTasks;
  if (scope.narrowed) {
    var track = scope.track || {};
    moved = track.tokens_moved_to_delegate;
    movedTasks = isNumber(track.tokens_moved_to_delegate_tasks) ? track.tokens_moved_to_delegate_tasks : 0;
    estimate = track.controller_estimate;
    estimateTasks = track.controller_estimate_tasks;
  } else {
    var totals = obj(obj(ctx.report.delegated).merged_totals);
    moved = totals.tokens_moved_to_delegate;
    movedTasks = isNumber(totals.tokens_moved_to_delegate_tasks) ? totals.tokens_moved_to_delegate_tasks : 0;
    estimate = totals.controller_estimate;
    estimateTasks = totals.controller_estimate_tasks;
  }
  if (!isNumber(moved)) {
    return {loaded: true, empty: NO_FIGURE, approximate: approximate, side: null};
  }
  return {loaded: true, figure: tokensShort(moved), exact: grouped(moved),
          side: "on " + plural(movedTasks, "merged task", "merged tasks"),
          line: "tokens",
          estimate: estimateWords(estimate, estimateTasks, movedTasks) + " Approximate.",
          approximate: approximate};
}

// "under 10%" and the like, as a share; null when it cannot be read, and then no tick is drawn.
function targetOf(words) {
  if (typeof words !== "string") {
    return null;
  }
  var found = /^\s*(?:under|below|less than|at most|<)?\s*(\d+(?:\.\d+)?)\s*%\s*$/i.exec(words);
  if (!found) {
    return null;
  }
  var share = Number(found[1]) / 100;
  return share > 0 && share <= 1 ? share : null;
}

function shareTile(ctx, scope) {
  if (!ctx.report) {
    return {loaded: false};
  }
  var failures = obj(ctx.report.failures);
  var targetWords = text(failures.target);
  var target = targetOf(targetWords);
  var share = scope.narrowed
      ? attributedShare(scope.track ? scope.track.failed_by : {}).share
      : failures.share_routemark_or_contract;
  var side = targetWords ? "target " + targetWords : null;
  if (!isNumber(share)) {
    return {loaded: true, side: side,
            empty: scope.narrowed ? "None of its failures has been attributed." : "No failure has been attributed yet."};
  }
  return {loaded: true, share: Math.max(0, Math.min(1, share)), percent: percent(share),
          target: target, over: target !== null && share > target, side: side,
          line: "of attributed failures were Routemark's or the contract's",
          label: percent(share) + " of attributed failures were Routemark's or the contract's" +
                 (targetWords ? "; the target is " + targetWords : "")};
}

// Tasks by the calendar day their last attempt finished, over the days from the first to today.
function byDay(ctx, scope) {
  if (!ctx.report) {
    return {loaded: false};
  }
  var counts = Object.create(null);
  var first = null;
  var last = ctx.today ? ctx.today.day : null;
  for (var i = 0; i < scope.tasks.length; i++) {
    var task = obj(scope.tasks[i]);
    if (task.outcome !== "merged" && task.outcome !== "abandoned") {
      continue;
    }
    var at = moment(task.when, ctx.zone);
    if (!at) {
      continue;
    }
    if (!counts[at.day]) {
      counts[at.day] = {merged: 0, abandoned: 0};
    }
    counts[at.day][task.outcome] += 1;
    if (first === null || at.day < first) {
      first = at.day;
    }
    if (last === null || (!ctx.today && at.day > last)) {
      last = at.day;
    }
  }
  var running = ctx.runs ? scope.live.length : 0;
  if (last === null) {
    return {loaded: true, empty: "No task has finished yet.", days: []};
  }
  if (first === null || first > last) {
    first = last;
  }
  var truncated = false;
  if (daysBetween(first, last) + 1 < DAYS_AT_LEAST) {
    first = dayShift(last, -(DAYS_AT_LEAST - 1));
  }
  if (daysBetween(first, last) + 1 > DAYS_AT_MOST) {
    first = dayShift(last, -(DAYS_AT_MOST - 1));
    truncated = true;
  }
  var days = [];
  var most = 0;
  var total = 0;
  var span = daysBetween(first, last) + 1;
  for (var d = 0; d < span; d++) {
    var day = dayShift(first, d);
    var c = counts[day] || {merged: 0, abandoned: 0};
    var isToday = ctx.today !== null && day === ctx.today.day;
    var live = isToday ? running : 0;
    var words = dayWords(day);
    var labelled = span <= 16 || isToday || (span - 1 - d) % 7 === 0;
    days.push({day: day, label: isToday ? "Today" : labelled ? String(words.date) : "", today: isToday,
               thin: !isToday && (span - 1 - d) % 2 === 1,
               merged: c.merged, abandoned: c.abandoned, running: live,
               title: words.date + " " + words.month + ": " + c.merged + " merged, " + c.abandoned +
                      " abandoned" + (live ? ", " + live + " running" : "")});
    most = Math.max(most, c.merged + c.abandoned + live);
    total += c.merged + c.abandoned;
  }
  var from = dayWords(first);
  var to = dayWords(last);
  var range = from.month === to.month && from.year === to.year
      ? from.date + "\u2013" + to.date + " " + to.month
      : from.date + " " + from.month + " \u2013 " + to.date + " " + to.month;
  var scale = niceScale(most);
  var note = null;
  if (scope.narrowed && scope.track) {
    var finishedRows = 0;
    for (var r = 0; r < scope.tasks.length; r++) {
      var outcome = obj(scope.tasks[r]).outcome;
      finishedRows += outcome === "merged" || outcome === "abandoned" ? 1 : 0;
    }
    var counted = (isNumber(scope.track.merged) ? scope.track.merged : 0) +
                  (isNumber(scope.track.abandoned) ? scope.track.abandoned : 0);
    if (finishedRows > counted) {
      note = "Counts every task row, including " + (finishedRows - counted) + " its track record sets aside.";
    }
  }
  return {loaded: true, days: days, top: scale.top, ticks: scale.ticks, range: range,
          truncated: truncated, running: running > 0, total: total, count: plural(total, "task", "tasks"), note: note,
          empty: total === 0 && running === 0 ? "No task finished in these days." : null,
          label: "Tasks merged and abandoned each day, " + range};
}

function niceScale(most) {
  var steps = [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000];
  var step = steps[steps.length - 1];
  for (var i = 0; i < steps.length; i++) {
    if (Math.ceil(Math.max(most, 1) / steps[i]) <= 4) {
      step = steps[i];
      break;
    }
  }
  var top = step * Math.max(1, Math.ceil(most / step));
  var ticks = [];
  for (var t = 0; t <= top; t += step) {
    ticks.push(t);
  }
  return {top: top, ticks: ticks};
}

// Whose the failed attempts were, in the report's own order of its attributions.
function attributionRows(by) {
  by = obj(by);
  var rows = [];
  var most = 0;
  for (var key in by) {
    if (has(by, key) && isNumber(by[key])) {
      var known = has(ATTRIBUTION, key) ? ATTRIBUTION[key]
                : {label: sentence(key), short: key, tone: "ink"};
      rows.push({key: key, label: known.label, short: known.short, n: by[key], tone: known.tone});
      most = Math.max(most, by[key]);
    }
  }
  for (var i = 0; i < rows.length; i++) {
    rows[i].share = most ? rows[i].n / most : 0;
  }
  return rows;
}

function attributionWords(rows) {
  var words = [];
  for (var i = 0; i < rows.length; i++) {
    if (rows[i].n > 0) {
      words.push((words.length ? rows[i].short : sentence(rows[i].short)) + " " + rows[i].n);
    }
  }
  return words.join(" \u00b7 ");
}

function whoseCard(ctx, scope) {
  if (!ctx.report) {
    return {loaded: false};
  }
  var failures = obj(ctx.report.failures);
  var by;
  var counted;
  var parts;
  if (scope.narrowed) {
    by = scope.track ? obj(scope.track.failed_by) : {};
    counted = scope.track && isNumber(scope.track.failed) ? scope.track.failed : 0;
    parts = attributedShare(by);
  } else {
    by = obj(failures.by_attribution);
    counted = isNumber(failures.counted) ? failures.counted : 0;
    parts = {attributed: isNumber(failures.attributed) ? failures.attributed : attributedShare(by).attributed,
             together: attributedShare(by).together, share: failures.share_routemark_or_contract};
  }
  var rows = attributionRows(by);
  var footer = null;
  if (parts.attributed > 0 && isNumber(parts.share)) {
    footer = "Routemark and the contract together: " + parts.together + " of the " + parts.attributed +
             " attributed, " + percent(parts.share) + "." +
             (text(failures.target) ? " The target is " + failures.target + "." : "");
  }
  return {loaded: true, rows: counted ? rows : [], counted: counted,
          centre: String(counted), centreWords: counted === 1 ? ["failed", "attempt"] : ["failed", "attempts"],
          count: parts.attributed + " attributed",
          label: plural(counted, "failed attempt", "failed attempts") + ", " + AS_ATTRIBUTED.replace(" it", " them"),
          footer: footer, definition: text(failures.definition),
          empty: counted ? null : "No attempt has failed."};
}

// ================================================================ delegates and projects

function delegateRow(row, ctx, href) {
  row = obj(row);
  var tasks = isNumber(row.tasks) ? row.tasks : 0;
  var merged = isNumber(row.merged) ? row.merged : 0;
  return {href: href || delegateHref(ctx, row), model: providerModel(row), via: nn(row.harness), tasks: tasks,
          share: tasks ? merged / tasks : null, merged: tasks ? percent(merged / tasks) : "\u2014",
          mergedOf: merged + " of " + tasks,
          attempts: tasks && isNumber(row.attempts) ? oneDecimal(row.attempts / tasks) : "\u2014",
          failed: isNumber(row.failed) ? row.failed : 0,
          moved: tokensShort(row.tokens_moved_to_delegate) || "\u2014",
          setAside: isNumber(row.set_aside) ? row.set_aside : 0,
          tooFew: row.too_few_to_compare === true};
}

function delegateRows(ctx, scope, narrowing) {
  if (!ctx.report) {
    return {loaded: false, rows: []};
  }
  var track = list(obj(ctx.report.track_record).by_delegate);
  var rows = [];
  for (var i = 0; i < track.length; i++) {
    var ref = ctx.delegates.byName[delegateName(track[i])];
    var row = delegateRow(track[i], ctx, narrowing && ref ? "overview~" + ref.key : null);
    row.selected = Boolean(narrowing && ref && scope && scope.ref && scope.ref.key === ref.key);
    rows.push(row);
  }
  return {loaded: true, rows: rows, count: plural(rows.length, "delegate", "delegates"),
          narrowing: Boolean(narrowing), empty: rows.length ? null : "No delegate has been used yet."};
}

function findByProject(rows, path) {
  for (var i = 0; i < rows.length; i++) {
    if (obj(rows[i]).project === path) {
      return obj(rows[i]);
    }
  }
  return null;
}

function projectRow(ref, ctx) {
  var rep = findByProject(ctx.report ? list(ctx.report.projects) : [], ref.path) || {};
  var held = findByProject(ctx.disk || [], ref.path);
  var failures = findByProject(ctx.attention ? list(ctx.attention.failures_by_project) : [], ref.path);
  var total = isNumber(rep.chains_total) ? rep.chains_total : 0;
  var merged = isNumber(rep.merged) ? rep.merged : 0;
  var abandoned = isNumber(rep.abandoned) ? rep.abandoned : 0;
  var inFlight = isNumber(rep.in_flight) ? rep.in_flight : 0;
  return {href: "project-" + ref.key, name: ref.name, path: ref.path, total: total, merged: merged,
          abandoned: abandoned, inFlight: inFlight,
          label: total ? merged + " of " + total + " merged" : "No task yet",
          moved: tokensShort(rep.tokens_moved_to_delegate) || "\u2014",
          estimate: tokensShort(rep.controller_estimate) || "\u2014",
          disk: held && isNumber(held.bytes) ? room(held.bytes) : "\u2014",
          diskRuns: held && isNumber(held.runs) ? held.runs : null,
          failed: failures && isNumber(failures.counted) ? failures.counted : null};
}

function projectRows(ctx) {
  var rows = [];
  var most = 0;
  for (var i = 0; i < ctx.projects.list.length; i++) {
    var row = projectRow(ctx.projects.list[i], ctx);
    rows.push(row);
    most = Math.max(most, row.total);
  }
  for (var j = 0; j < rows.length; j++) {
    rows[j].scale = most ? rows[j].total / most : 0;
  }
  var loaded = ctx.report !== null;
  return {loaded: loaded, rows: rows, count: loaded ? plural(rows.length, "project", "projects") : null,
          empty: loaded && !rows.length ? "No project has a run yet." : null, sub: null};
}

// ================================================================ the overview

function overviewPage(ctx, route) {
  var scope = scopeOf(ctx, route.key);
  var items = waitingItems(ctx);
  var unsaid = couldNotSay(ctx);
  var projects = projectRows(ctx);
  if (scope.narrowed) {
    projects.sub = "For all delegates: a project's figures are not kept per delegate.";
  }
  var narrow = null;
  if (scope.narrowed) {
    narrow = {label: "Showing " + providerModel(scope.ref) + " only", clear: "overview",
              page: "delegate-" + scope.ref.key};
  } else if (scope.missing !== null) {
    narrow = {missing: "No delegate " + scope.missing + " is in the records the console reads.", clear: "overview"};
  }
  return {
    kind: "overview",
    narrow: narrow,
    bar: waitingBar(items),
    tiles: {waiting: waitingTile(items, ctx, scope), running: runningTile(ctx, scope),
            merged: mergedTile(ctx, scope), attempts: attemptsTile(ctx, scope),
            moved: movedTile(ctx, scope), share: shareTile(ctx, scope)},
    days: byDay(ctx, scope),
    whose: whoseCard(ctx, scope),
    running: runningCard(ctx, scope),
    waiting: {loaded: ctx.attention !== null, items: items, unsaid: unsaid,
              count: ctx.attention !== null ? items.length + " waiting on you" : null,
              sub: scope.narrowed ? "For all delegates." : null,
              empty: ctx.attention !== null && !items.length && !unsaid.length ? NOTHING_WAITING : null},
    delegates: delegateRows(ctx, scope, true),
    projects: projects,
    finished: finishedCard(ctx, scope)
  };
}

// ================================================================ waiting on you, the view

function waitingPage(route, ctx) {
  var entries = waitingEntries(ctx);
  var items = [];
  var chosen = null;
  for (var i = 0; i < entries.length; i++) {
    items.push(waitingItem(entries[i], ctx));
    if (route.key !== null && entries[i].key === route.key) {
      chosen = entries[i];
    }
  }
  if (chosen === null && entries.length) {
    chosen = entries[0];
  }
  var unsaid = couldNotSay(ctx);
  return {kind: "waiting", loaded: ctx.attention !== null, items: items,
          selected: chosen ? chosen.key : null, gone: route.key !== null && chosen !== null && chosen.key !== route.key,
          detail: chosen ? waitingDetail(chosen, ctx) : null, unsaid: unsaid,
          empty: ctx.attention !== null && !items.length ? (unsaid.length ? null : NOTHING_WAITING) : null};
}

// ================================================================ runs

function runsPage(ctx) {
  var card = runningCard(ctx);
  var decisions = [];
  var waiting = ctx.runs ? list(ctx.runs.waiting_for_a_decision) : [];
  for (var i = 0; i < waiting.length; i++) {
    var e = obj(waiting[i]);
    decisions.push(waitingItem({kind: "review", key: "review~" + bareToken(nn(e.run)), entry: e}, ctx));
  }
  var rows = [];
  for (var f = 0; f < ctx.finished.length; f++) {
    rows.push(finishedRow(ctx.finished[f], ctx));
  }
  var more = ctx.attention && isNumber(ctx.attention.finished_more) ? ctx.attention.finished_more : 0;
  var direct = ctx.report ? obj(ctx.report.direct) : null;
  return {kind: "runs", running: card, decisions: decisions,
          finished: {loaded: ctx.attention !== null, rows: rows, more: more,
                     empty: ctx.attention !== null && !rows.length ? "Nothing has finished yet." : null},
          direct: direct && isNumber(direct.total) && direct.total > 0
              ? plural(direct.total, "piece of work", "pieces of work") + " your Controller did itself, not delegated." : null};
}

// ================================================================ one run

// A run's own document: the document, null when the console does not serve it, undefined while it is
// being asked for.
function runDocumentFor(ctx, id) {
  if (!has(ctx.runDocuments, id) || ctx.runDocuments[id] === undefined) {
    return undefined;
  }
  return isObject(ctx.runDocuments[id]) ? ctx.runDocuments[id] : null;
}

function verdictWords(verdict) {
  return verdict === "pass-with-findings" ? "pass with findings" : nn(verdict);
}

function judgedLine(attempt) {
  var checks = list(attempt.checks);
  var passed = 0;
  for (var i = 0; i < checks.length; i++) {
    if (obj(checks[i]).exit_code === 0) {
      passed += 1;
    }
  }
  var scan = !isNumber(attempt.credential_findings) ? null
           : attempt.credential_findings === 0 ? "the credential scan was clean"
           : "the credential scan had " + plural(attempt.credential_findings, "finding", "findings");
  var parts = [];
  if (checks.length) {
    parts.push(passed + " of " + plural(checks.length, "check", "checks") + " passed");
  }
  if (scan) {
    parts.push(scan);
  }
  return "Judged" + (parts.length ? ": " + parts.join("; ") : "");
}

function whenSpan(started, ended, ctx) {
  if (!started && !ended) {
    return null;
  }
  var from = started ? stamp(started, ctx) : null;
  var to = ended ? clockOf(ended, ctx) : null;
  if (from && to) {
    var a = moment(started, ctx.zone);
    var b = moment(ended, ctx.zone);
    return a && b && a.day !== b.day ? from + " \u2013 " + stamp(ended, ctx) : from + " \u2013 " + to;
  }
  return from ? "started " + from : "ended " + stamp(ended, ctx);
}

function legFromAttempt(attempt, index, attempts, ctx) {
  attempt = obj(attempt);
  var review = isObject(attempt.review) ? attempt.review : null;
  var stops = [];
  var earlier = -1;
  for (var i = 0; i < attempts.length; i++) {
    if (obj(attempts[i]).run === attempt.after) {
      earlier = i;
    }
  }
  stops.push({kind: "started", at: clockOf(attempt.started, ctx),
              text: earlier >= 0 ? "Carried on from attempt " + (earlier + 1) : "Started"});
  var asked = list(attempt.asked);
  for (var q = 0; q < asked.length; q++) {
    stops.push({kind: "asked", at: clockOf(obj(asked[q]).at, ctx), text: "Asked permission: " + nn(obj(asked[q]).tool)});
  }
  if (attempt.ended) {
    stops.push({kind: "ended", at: clockOf(attempt.ended, ctx),
                text: "Ended" + (isNumber(attempt.exit_code) ? ", exit code " + attempt.exit_code : "")});
  }
  if (attempt.judged) {
    stops.push({kind: "judged", at: clockOf(attempt.judged, ctx), text: judgedLine(attempt)});
  }
  if (review && typeof review.recorded === "string") {
    stops.push({kind: "reviewed", at: clockOf(review.recorded, ctx),
                text: "Reviewed by " + nn(review.model)});
  }
  var checks = list(attempt.checks);
  var passed = 0;
  for (var c = 0; c < checks.length; c++) {
    passed += obj(checks[c]).exit_code === 0 ? 1 : 0;
  }
  var usage = obj(attempt.delegate_usage);
  var facts = [];
  if (isNumber(attempt.seconds)) {
    facts.push({label: "working", value: exactly(attempt.seconds)});
  }
  if (isNumber(attempt.steps)) {
    facts.push({label: attempt.steps === 1 ? "step" : "steps", value: grouped(attempt.steps)});
  }
  if (isNumber(usage.moved)) {
    facts.push({label: "moved", value: tokensShort(usage.moved)});
  }
  if (checks.length) {
    facts.push({label: "checks", value: passed + " of " + checks.length});
  }
  var verdict = null;
  var square = "other";
  if (review) {
    var failed = review.verdict === "fail";
    square = failed ? "failed" : "other";
    var by = [nn(review.model)];
    if (isNumber(review.findings)) {
      by.push(plural(review.findings, "finding", "findings"));
    }
    verdict = {tone: failed ? "failed" : "merged", label: "Review: " + verdictWords(review.verdict), by: by.join(SEP)};
  } else if (attempt.judged) {
    verdict = {tone: "quiet", label: "No review yet", by: null};
  } else if (!attempt.ended) {
    verdict = {tone: "route", label: "Running", by: null};
    square = "live";
  }
  var attributed = isObject(attempt.attributed) ? attempt.attributed : null;
  return {run: nn(attempt.run), href: runHref(attempt.run), number: index + 1, name: "Attempt " + (index + 1),
          square: square, when: whenSpan(attempt.started, attempt.ended, ctx),
          shape: attempt.resumed === true ? "Resumed its session" : null,
          facts: facts, stops: stops, verdict: verdict,
          why: attributed ? failureOf(attributed.whose, attributed.why, attributed.by) : null};
}

function askedOf(ctx, run) {
  var asked = ctx.report ? list(ctx.report.asked) : [];
  for (var i = 0; i < asked.length; i++) {
    if (obj(asked[i]).run === run) {
      return list(obj(asked[i]).asked);
    }
  }
  return [];
}

function questionsOf(ctx, run) {
  var questions = ctx.report ? list(ctx.report.questions) : [];
  for (var i = 0; i < questions.length; i++) {
    if (obj(questions[i]).run === run) {
      return list(obj(questions[i]).questions);
    }
  }
  return [];
}

function legFromRecords(run, index, ctx) {
  var entry = ctx.finishedByRun[run] || null;
  var live = ctx.liveByRun[run] || null;
  var stops = [];
  var asked = askedOf(ctx, run);
  for (var a = 0; a < asked.length; a++) {
    stops.push({kind: "asked", at: clockOf(obj(asked[a]).at, ctx), text: "Asked permission: " + nn(obj(asked[a]).tool)});
  }
  var questions = questionsOf(ctx, run);
  for (var q = 0; q < questions.length; q++) {
    var one = obj(questions[q]);
    stops.push({kind: "asked", at: clockOf(one.at, ctx), text: "Asked question " + nn(one.number)});
    if (typeof one.answered_at === "string") {
      stops.push({kind: "asked", at: clockOf(one.answered_at, ctx), text: "Question " + nn(one.number) + " answered"});
    }
  }
  var leg = {run: run, href: runHref(run), number: index + 1, name: "Attempt " + (index + 1), square: "other",
             when: null, shape: null, facts: [], stops: stops, verdict: null, why: null};
  if (entry) {
    var pill = finishedPill(entry);
    stops.push({kind: entry.what === "merged" ? "merged" : "ended", at: clockOf(entry.at, ctx),
                text: sentence(nn(entry.what)) + (entry.by !== null && entry.by !== undefined ? ", by " + entry.by : "")});
    leg.when = sentence(nn(entry.what)) + " " + stamp(entry.at, ctx);
    if (entry.did_work === true || entry.did_work === false) {
      leg.facts.push({label: "work", value: entry.did_work ? "did work" : "did none"});
    }
    if (isNumber(entry.exit_code)) {
      leg.facts.push({label: "exit code", value: String(entry.exit_code)});
    }
    leg.verdict = {tone: pill.tone, label: pill.label, by: null};
    leg.square = entry.failed === true ? "failed" : entry.what === "merged" ? "merged" : "other";
    leg.why = entry.failed === true ? failureOf(entry.whose, entry.why, entry.attributed_by) : null;
  } else if (live) {
    var row = runningRow(live, ctx);
    leg.when = "Started " + row.started;
    stops.unshift({kind: "started", at: clockOf(live.started, ctx), text: "Started"});
    leg.facts.push({label: "said", value: row.said});
    leg.verdict = {tone: "route", label: "Running", by: row.alive};
    leg.square = "live";
  }
  return leg;
}

function waitingFor(ctx, runs) {
  var entries = waitingEntries(ctx);
  var out = [];
  for (var i = 0; i < entries.length; i++) {
    if (runs.indexOf(entries[i].entry.run) >= 0) {
      out.push(waitingItem(entries[i], ctx));
    }
  }
  return out;
}

function runPage(route, ctx) {
  var id = route.key;
  var doc = runDocumentFor(ctx, id);
  var docState = doc;
  var chain = [];
  var i;
  if (doc) {
    var attempts = list(doc.attempts);
    for (i = 0; i < attempts.length; i++) {
      chain.push(nn(obj(attempts[i]).run));
    }
    if (chain.indexOf(id) < 0 && doc.task_run !== id) {
      doc = null;
      docState = null;
    }
  }
  if (!doc) {
    chain = chainOf(ctx, id);
  }
  var task = null;
  for (i = chain.length - 1; i >= 0 && !task; i--) {
    task = ctx.taskByRun[chain[i]] || null;
  }
  var entry = ctx.finishedByRun[id] || null;
  var live = ctx.liveByRun[id] || null;
  var waiting = waitingFor(ctx, chain);
  var loaded = ctx.attention !== null && ctx.runs !== null && ctx.report !== null;
  if (!doc && !entry && !live && !task && !waiting.length) {
    return loaded ? missingPage("run", id) : {kind: "reading"};
  }
  var lastId = chain[chain.length - 1];
  var last = ctx.finishedByRun[lastId] || null;
  var lastLive = ctx.liveByRun[lastId] || null;
  var projectPath = (doc && doc.project) || (entry && entry.project) || (live && live.project) ||
                    (task && task.project) || null;
  if (!projectPath && waiting.length) {
    var firstWaiting = waitingEntries(ctx);
    for (i = 0; i < firstWaiting.length; i++) {
      if (chain.indexOf(firstWaiting[i].entry.run) >= 0 && typeof firstWaiting[i].entry.project === "string") {
        projectPath = firstWaiting[i].entry.project;
      }
    }
  }
  var project = projectRef(ctx, projectPath);
  var named = obj(doc || task || entry || live);
  var kind = (doc && text(doc.kind)) || (task && text(task.kind)) || null;
  var page = {kind: "run", id: id, example: isExample(ctx, entry || live) || waiting.some(function (w) { return w.example; }),
              crumbs: [{label: "Runs", href: "runs"},
                       {label: project.name, href: project.key ? "project-" + project.key : null},
                       {label: id, href: null, mono: true}],
              title: kind || "Run " + id, isKind: kind !== null, status: null, sub: null, position: null,
              onlyWaiting: null,
              facts: [], route: null, live: live ? runningRow(live, ctx) : null, waiting: waiting,
              questions: [], spend: null, commands: [], stop: null};

  // Where the task stands, from its last attempt.
  if (doc && isObject(doc.merge)) {
    page.status = {tone: "merged", label: "Merged \u00b7 " + stamp(doc.merge.at, ctx)};
  } else if (lastLive) {
    page.status = {tone: "route", label: "Running"};
  } else if (waiting.length) {
    page.status = {tone: "waiting", label: "Waiting on you"};
  } else if (last) {
    var pill = finishedPill(last);
    page.status = {tone: pill.tone, label: pill.label + " \u00b7 " + stamp(last.at, ctx)};
  }
  var subParts = [project.name];
  if (doc && isObject(doc.merge)) {
    subParts.push("onto " + branchName(doc.merge.branch) + " at " + shortSha(doc.merge.commit));
  }
  var controller = (doc && doc.controller) || (entry && entry.controller) || (live && live.controller) || null;
  if (controller) {
    subParts.push("Controller " + controller);
  }
  page.sub = subParts.join(" \u00b7 ");
  var at = chain.indexOf(id);
  if (chain.length > 1 && at >= 0) {
    page.position = at === chain.length - 1
        ? {words: "The last of " + chain.length + " attempts at this task.", href: null, run: null}
        : {words: "Attempt " + (at + 1) + " of " + chain.length + ". The task's latest attempt is",
           href: runHref(lastId), run: lastId};
  }

  // A run the documents know only as waiting on the reader: nothing more is said until it finishes.
  if (!doc && !entry && !live && !task) {
    page.onlyWaiting = "The documents the console reads say only that this run is waiting on you. " +
                       "Its record says more: the first command below prints it.";
    page.commands = commands([
      command("progress~" + bareToken(id), "routemark progress --run " + id, null,
              "everything Routemark recorded about this run")
    ]);
    return page;
  }

  // The facts strip.
  var delegateFact = {label: "Delegate", value: nn(named.model), sub: nn(named.provider) + ", through " + nn(named.harness), mono: true};
  if (doc) {
    var docAttempts = list(doc.attempts);
    var seconds = 0;
    var steps = 0;
    var resumed = 0;
    var reviewers = [];
    var checksPassedEvery = true;
    var lastChecks = null;
    for (i = 0; i < docAttempts.length; i++) {
      var attempt = obj(docAttempts[i]);
      seconds += isNumber(attempt.seconds) ? attempt.seconds : 0;
      steps += isNumber(attempt.steps) ? attempt.steps : 0;
      resumed += attempt.resumed === true ? 1 : 0;
      if (isObject(attempt.review) && reviewers.indexOf(nn(attempt.review.model)) < 0) {
        reviewers.push(nn(attempt.review.model));
      }
      var checks = list(attempt.checks);
      var passed = 0;
      for (var c = 0; c < checks.length; c++) {
        passed += obj(checks[c]).exit_code === 0 ? 1 : 0;
      }
      if (passed !== checks.length) {
        checksPassedEvery = false;
      }
      lastChecks = {passed: passed, of: checks.length};
    }
    page.facts = [
      delegateFact,
      {label: "Controller", value: nn(doc.controller),
       sub: reviewers.length ? "reviews by " + reviewers.join(", ") : "no review recorded", mono: false},
      {label: "Attempts", value: String(docAttempts.length),
       sub: resumed ? "resumed its session " + (resumed === 1 ? "once" : resumed === 2 ? "twice" : resumed + " times")
          : "each in its own session", mono: false},
      {label: "Working time", value: exactly(seconds) || "\u2014", sub: plural(steps, "step", "steps") + " in all", mono: false},
      {label: "Moved to delegate", value: tokensShort(doc.tokens_moved_to_delegate) || "\u2014",
       sub: "tokens, approximate", mono: false},
      {label: "Checks", value: lastChecks ? lastChecks.passed + " of " + lastChecks.of : "\u2014",
       sub: lastChecks && checksPassedEvery ? "passed on every attempt" : "on the last attempt", mono: false}
    ];
  } else {
    var usage = task ? obj(task.delegate_usage) : {};
    page.facts = [
      delegateFact,
      {label: "Controller", value: controller ? nn(controller) : "\u2014", sub: "started the task", mono: false},
      {label: "Attempts", value: task && isNumber(task.attempts) ? String(task.attempts) : String(chain.length),
       sub: task && isNumber(task.attempts) && task.attempts !== chain.length
          ? chain.length + " of them in the documents the console reads" : "in this task", mono: false},
      {label: "Steps", value: isNumber(usage.steps) ? grouped(usage.steps) : "\u2014", sub: "over all attempts", mono: false},
      {label: "Moved to delegate", value: task ? tokensShort(task.tokens_moved_to_delegate) || "\u2014" : "\u2014",
       sub: task && isNumber(task.tokens_moved_to_delegate) ? "tokens, approximate" : "counted on merged tasks only", mono: false},
      {label: "Controller's estimate", value: task ? tokensShort(task.controller_estimate) || "\u2014" : "\u2014",
       sub: "of doing it itself", mono: false}
    ];
  }

  // The route this task took.
  var legs = [];
  if (doc) {
    var all = list(doc.attempts);
    for (i = 0; i < all.length; i++) {
      legs.push(legFromAttempt(all[i], i, all, ctx));
    }
  } else {
    for (i = 0; i < chain.length; i++) {
      legs.push(legFromRecords(chain[i], i, ctx));
    }
  }
  for (i = 0; i < legs.length; i++) {
    legs[i].here = legs[i].run === id;
  }
  if (doc && isObject(doc.merge) && legs.length) {
    legs[legs.length - 1].square = "merged";
  }
  var squares = [];
  for (i = 0; i < legs.length; i++) {
    squares.push(legs[i].square);
  }
  for (i = 0; i < page.facts.length; i++) {
    if (page.facts[i].label === "Attempts") {
      page.facts[i].squares = squares;
    }
  }
  var end;
  if (doc && isObject(doc.merge)) {
    var accepted = isNumber(doc.merge.accepted) && doc.merge.accepted > 0
        ? plural(doc.merge.accepted, "finding of the review", "findings of the review") + " accepted at merge" : null;
    end = {tone: "merged", title: "Merged", at: stamp(doc.merge.at, ctx),
           commit: shortSha(doc.merge.commit), branch: branchName(doc.merge.branch),
           lines: [accepted], command: null};
  } else if (lastLive) {
    end = {tone: "route", title: "Running", at: null, lines: ["Still going"], command: null};
  } else if (last && last.what === "merged") {
    end = {tone: "merged", title: "Merged", at: stamp(last.at, ctx), lines: [], command: null};
  } else if (last && (last.what === "abandoned" || last.what === "stopped" || last.what === "interrupted")) {
    end = {tone: "neutral", title: sentence(last.what), at: stamp(last.at, ctx),
           lines: [last.by ? "By " + last.by : null], command: null};
  } else if (waiting.length) {
    end = {tone: "waiting", title: "Waiting on you", at: null, lines: [], command: null};
  } else if (last) {
    end = {tone: "quiet", title: finishedPill(last).label, at: stamp(last.at, ctx), lines: [],
           command: typeof last.next === "string" ? command("next~" + bareToken(lastId), last.next, null, "what comes next") : null};
  } else {
    end = {tone: "quiet", title: "Not finished", at: null, lines: [], command: null};
  }
  var caption;
  if (doc) {
    var reviewed = 0;
    for (i = 0; i < legs.length; i++) {
      reviewed += legs[i].verdict && legs[i].verdict.label.indexOf("Review") === 0 ? 1 : 0;
    }
    caption = plural(legs.length, "attempt", "attempts") + ", " + reviewed + " reviewed" +
              (isObject(doc.merge) ? ", the last merged" : "");
  } else {
    caption = plural(legs.length, "attempt", "attempts") + " in the documents the console reads";
  }
  var legend = [];
  for (i = 0; i < STOP_LEGEND.length; i++) {
    legend.push({kind: STOP_LEGEND[i][0], word: STOP_LEGEND[i][1], meaning: STOP_LEGEND[i][2]});
  }
  page.route = {caption: caption, legs: legs, end: end, legend: legend,
                note: doc ? null : docState === undefined ? "Asking the console for this run's own document\u2026" : NO_RUN_DOCUMENT};

  // Questions the delegate asked through its ask folder, with the answers given.
  for (i = 0; i < chain.length; i++) {
    var asked = questionsOf(ctx, chain[i]);
    for (var n = 0; n < asked.length; n++) {
      var question = obj(asked[n]);
      page.questions.push({run: chain[i], href: runHref(chain[i]), attempt: i + 1,
                           number: nn(question.number), at: stamp(question.at, ctx),
                           question: typeof question.question === "string" ? asWritten(question.question) : null,
                           answer: typeof question.answer === "string" ? asWritten(question.answer) : null,
                           answeredAt: typeof question.answered_at === "string" ? stamp(question.answered_at, ctx) : null});
    }
  }

  // What the delegate spent.
  if (doc) {
    var rows = [];
    var most = 0;
    var docLegs = list(doc.attempts);
    for (i = 0; i < docLegs.length; i++) {
      var spent = obj(obj(docLegs[i]).delegate_usage);
      if (isNumber(spent.moved)) {
        most = Math.max(most, spent.moved);
      }
    }
    for (i = 0; i < docLegs.length; i++) {
      var used = obj(obj(docLegs[i]).delegate_usage);
      rows.push({name: "Attempt " + (i + 1), share: most && isNumber(used.moved) ? used.moved / most : 0,
                 label: (tokensShort(used.moved) || "\u2014") +
                        (isNumber(used.cache_read) ? " \u00b7 cache reads " + tokensShort(used.cache_read) : "")});
    }
    page.spend = {rows: rows, total: tokensShort(doc.tokens_moved_to_delegate),
                  estimate: tokensShort(doc.controller_estimate), usage: null};
  } else if (task) {
    var usageNow = obj(task.delegate_usage);
    var cache = obj(usageNow.cache);
    var parts = [];
    if (isNumber(usageNow.input)) {
      parts.push("input " + grouped(usageNow.input));
    }
    if (isNumber(usageNow.output)) {
      parts.push("output " + grouped(usageNow.output));
    }
    if (isNumber(usageNow.reasoning) && usageNow.reasoning > 0) {
      parts.push("reasoning " + grouped(usageNow.reasoning));
    }
    if (isNumber(cache.read)) {
      parts.push("cache reads " + tokensShort(cache.read));
    }
    page.spend = {rows: [], total: tokensShort(task.tokens_moved_to_delegate),
                  estimate: tokensShort(task.controller_estimate),
                  usage: parts.length ? "Over all its attempts: " + parts.join(" \u00b7 ") + "." : null};
  }

  page.commands = commands([
    command("progress~" + bareToken(id), "routemark progress --run " + id, null,
            "everything Routemark recorded about this run"),
    doc ? command("read~" + bareToken(id), doc.read_command, null,
                  "the harness's own record of the session, outlined; long, and Copy gives all of it") : null,
    command("report", "routemark report --json", null, "the whole machine's report, as JSON")
  ]);
  if (live && live.alive === "alive") {
    page.stop = command("stop~" + bareToken(id), "routemark stop --run " + id, null, "stops it");
  }
  return page;
}

// ================================================================ projects

function projectsPage(ctx) {
  var rows = projectRows(ctx);
  return {kind: "projects", table: rows};
}

function taskDots(task, ctx) {
  var chain = chainOf(ctx, task.run);
  var attempts = isNumber(task.attempts) ? task.attempts : chain.length;
  var dots = [];
  for (var missing = attempts - chain.length; missing > 0; missing--) {
    dots.push({tone: "unknown", title: "An attempt the documents do not name"});
  }
  for (var i = 0; i < chain.length; i++) {
    var entry = ctx.finishedByRun[chain[i]];
    if (i === chain.length - 1) {
      dots.push(task.outcome === "merged" ? {tone: "merged", title: "The attempt that merged"}
                : {tone: "abandoned", title: "The last attempt, abandoned"});
    } else if (entry && entry.failed === true) {
      dots.push({tone: "failed", title: "An attempt that failed"});
    } else {
      dots.push({tone: "carried", title: "An attempt carried on"});
    }
  }
  return dots;
}

function taskRow(task, ctx, withProject) {
  task = obj(task);
  var outcome = task.outcome === "merged" ? {tone: "merged", label: "Merged"}
              : task.outcome === "abandoned" ? {tone: "neutral", label: "Abandoned"}
              : {tone: "quiet", label: sentence(nn(task.outcome))};
  var project = projectRef(ctx, task.project);
  return {href: runHref(task.run), kind: text(task.kind) || "No kind given", hasKind: text(task.kind) !== null,
          model: providerModel(task), project: project.name, projectHref: project.key ? "project-" + project.key : null,
          withProject: withProject === true,
          dots: taskDots(task, ctx), outcome: outcome,
          moved: tokensShort(task.tokens_moved_to_delegate) || "\u2014",
          estimate: tokensShort(task.controller_estimate) || "\u2014", at: stamp(task.when, ctx)};
}

function projectPage(route, ctx) {
  var ref = ctx.projects.byKey[route.key];
  if (!ref) {
    return ctx.report !== null && ctx.attention !== null ? missingPage("project", route.key) : {kind: "reading"};
  }
  var row = projectRow(ref, ctx);
  var rep = findByProject(ctx.report ? list(ctx.report.projects) : [], ref.path) || {};
  var failures = findByProject(ctx.attention ? list(ctx.attention.failures_by_project) : [], ref.path);
  var tasks = [];
  var attempts = 0;
  var oneAttempt = 0;
  var first = null;
  var last = null;
  var i;
  for (i = 0; i < ctx.tasks.length; i++) {
    var task = obj(ctx.tasks[i]);
    if (task.project !== ref.path) {
      continue;
    }
    tasks.push(taskRow(task, ctx, false));
    if (isNumber(task.attempts)) {
      attempts += task.attempts;
      oneAttempt += task.attempts === 1 ? 1 : 0;
    }
    var when = moment(task.when, ctx.zone);
    if (when) {
      if (first === null || when.t < first.t) {
        first = {t: when.t, iso: task.when, day: when.day};
      }
      if (last === null || when.t > last.t) {
        last = {t: when.t, iso: task.when, day: when.day};
      }
    }
  }
  var running = [];
  for (i = 0; i < ctx.live.length; i++) {
    if (obj(ctx.live[i]).project === ref.path) {
      running.push(runningRow(ctx.live[i], ctx));
    }
  }
  var span = null;
  if (first && last) {
    span = plural(tasks.length, "task", "tasks") + " " + (first.day === last.day
        ? "between " + clockOf(first.iso, ctx) + " and " + clockOf(last.iso, ctx) + " on " + dayOf(last.iso, ctx)
        : "between " + dayOf(first.iso, ctx) + " and " + dayOf(last.iso, ctx));
  }
  var total = row.total;
  var outcomeWords = !total ? "No task yet"
      : row.merged === total ? (total === 1 ? "It merged" : "All " + countWord(total).toLowerCase() + " merged")
      : [row.merged + " merged", row.abandoned + " abandoned", row.inFlight ? row.inFlight + " in flight" : null]
          .filter(Boolean).join(" \u00b7 ");
  var split = failures ? attributionRows(failures.by_attribution) : [];
  var recent = failures ? list(failures.recent) : [];
  var failed = [];
  for (i = 0; i < recent.length; i++) {
    var one = obj(recent[i]);
    var failure = failureOf(one.whose, one.why, null);
    failed.push({href: runHref(one.run), run: nn(one.run), whose: failure.whose === "unattributed"
                 ? "Not attributed" : has(ATTRIBUTION, one.whose) ? sentence(ATTRIBUTION[one.whose].short) : sentence(nn(one.whose)),
                 tone: failure.tone, at: stamp(one.at, ctx), why: failure.text || "No reason recorded."});
  }
  return {
    kind: "project", key: ref.key, name: ref.name, path: ref.path,
    span: [span, running.length ? plural(running.length, "run", "runs") + " going now" : "nothing running"]
          .filter(Boolean).join(" \u00b7 "),
    tiles: {
      tasks: {figure: String(total), line: outcomeWords},
      attempts: {figure: String(attempts),
                 line: tasks.length ? oneDecimal(attempts / tasks.length) + " per task \u00b7 " +
                       (oneAttempt ? oneAttempt + " in one attempt" : "none in one attempt") : "No task yet"},
      failed: {figure: failures && isNumber(failures.counted) ? String(failures.counted) : "\u2014",
               split: split, line: attributionWords(split) || "None"},
      moved: {figure: row.moved,
              line: isNumber(rep.controller_estimate) ? "Controller's estimate: " + tokensShort(rep.controller_estimate) +
                    (isNumber(rep.controller_estimate_tasks) && isNumber(rep.tokens_moved_to_delegate_tasks) &&
                     rep.controller_estimate_tasks < rep.tokens_moved_to_delegate_tasks
                     ? ", over " + rep.controller_estimate_tasks + " of " + rep.tokens_moved_to_delegate_tasks + " tasks" : "")
                    : isNumber(rep.tokens_moved_to_delegate) ? "No estimate was recorded" : NO_FIGURE},
      disk: {figure: row.disk, line: row.diskRuns !== null ? "Kept for " + plural(row.diskRuns, "run", "runs") : "Nothing kept"}
    },
    running: running,
    waiting: waitingForProject(ctx, ref.path),
    tasks: {rows: tasks, empty: tasks.length ? null : "No task on this project has finished yet."},
    failures: {rows: failed, more: failures && isNumber(failures.recent_more) ? failures.recent_more : 0,
               empty: failed.length ? null : "No attempt on this project has failed."}
  };
}

function waitingForProject(ctx, path) {
  var entries = waitingEntries(ctx);
  var out = [];
  for (var i = 0; i < entries.length; i++) {
    if (entries[i].entry.project === path) {
      out.push(waitingItem(entries[i], ctx));
    }
  }
  return out;
}

// ================================================================ delegates

function delegatesPage(ctx) {
  var table = delegateRows(ctx, null, false);
  var used = ctx.attention ? list(ctx.attention.used) : [];
  for (var i = 0; i < table.rows.length; i++) {
    table.rows[i].lastUsed = "\u2014";
  }
  var track = ctx.report ? list(obj(ctx.report.track_record).by_delegate) : [];
  for (var t = 0; t < track.length && t < table.rows.length; t++) {
    for (var u = 0; u < used.length; u++) {
      if (delegateName(used[u]) === delegateName(track[t])) {
        table.rows[t].lastUsed = stamp(obj(used[u]).last_used, ctx);
      }
    }
  }
  var record = ctx.report ? obj(ctx.report.track_record) : {};
  return {kind: "delegates", table: table, basis: text(record.basis),
          tooFewUnder: isNumber(record.too_few_under) ? record.too_few_under : null};
}

function pipsFor(attempts, failed) {
  var pips = [];
  var shown = Math.min(attempts, PIPS_AT_MOST);
  for (var i = 0; i < shown; i++) {
    pips.push(i < failed ? "failed" : "other");
  }
  return {pips: pips, more: attempts > shown ? attempts - shown : 0};
}

function delegatePage(route, ctx) {
  var ref = ctx.delegates.byKey[route.key];
  if (!ref) {
    return ctx.report !== null && ctx.attention !== null ? missingPage("delegate", route.key) : {kind: "reading"};
  }
  var name = delegateName(ref);
  var track = ctx.report ? list(obj(ctx.report.track_record).by_delegate) : [];
  var row = null;
  var i;
  for (i = 0; i < track.length; i++) {
    if (delegateName(track[i]) === name) {
      row = obj(track[i]);
    }
  }
  var used = ctx.attention ? list(ctx.attention.used) : [];
  var lastUsed = null;
  for (i = 0; i < used.length; i++) {
    if (delegateName(used[i]) === name) {
      lastUsed = "last used " + stamp(obj(used[i]).last_used, ctx);
    }
  }
  var tasks = [];
  for (i = 0; i < ctx.tasks.length; i++) {
    if (delegateName(ctx.tasks[i]) === name) {
      tasks.push(taskRow(ctx.tasks[i], ctx, true));
    }
  }
  var page = {kind: "delegate", key: ref.key, model: nn(ref.model), provider: nn(ref.provider),
              harness: nn(ref.harness), lastUsed: lastUsed, recorded: row !== null, tiles: null, kinds: [],
              tasks: {rows: tasks, empty: tasks.length ? null : "No task it did is in the report."},
              note: "Counted under the model Routemark was asked to start. A harness that routed the work to " +
                    "another model would still be counted here: Routemark records no other name."};
  if (row) {
    var d = delegateRow(row, ctx);
    var split = attributionRows(row.failed_by);
    var estimateTasks = row.controller_estimate_tasks;
    page.tiles = {
      tasks: {figure: String(d.tasks), line: d.setAside ? d.setAside + " more set aside, not counted" : "None set aside"},
      merged: {figure: String(isNumber(row.merged) ? row.merged : 0),
               line: !d.tasks ? "No counted task"
                   : row.merged === d.tasks ? "Every counted task"
                   : [isNumber(row.abandoned) ? row.abandoned + " abandoned" : null,
                      isNumber(row.in_flight) && row.in_flight ? row.in_flight + " in flight" : null].filter(Boolean).join(" \u00b7 ")},
      attempts: {figure: d.attempts, line: plural(isNumber(row.attempts) ? row.attempts : 0, "attempt", "attempts")},
      failed: {figure: String(d.failed), split: split, line: attributionWords(split) || "None"},
      moved: {figure: d.moved,
              line: isNumber(row.controller_estimate)
                  ? "Controller's estimate: " + tokensShort(row.controller_estimate) +
                    (isNumber(estimateTasks) && isNumber(row.tokens_moved_to_delegate_tasks) &&
                     estimateTasks < row.tokens_moved_to_delegate_tasks
                     ? ", over " + estimateTasks + " of " + row.tokens_moved_to_delegate_tasks + " tasks" : "")
                  : isNumber(row.tokens_moved_to_delegate) ? "No estimate was recorded" : NO_FIGURE}
    };
    var kinds = list(row.by_kind);
    for (i = 0; i < kinds.length; i++) {
      var kind = obj(kinds[i]);
      var kindSplit = attributionRows(kind.failed_by);
      var attempts = isNumber(kind.attempts) ? kind.attempts : 0;
      var failed = isNumber(kind.failed) ? kind.failed : 0;
      var pips = pipsFor(attempts, failed);
      page.kinds.push({kind: text(kind.kind) || "No kind given", hasKind: text(kind.kind) !== null,
                       tooFew: kind.too_few_to_compare === true,
                       tasks: isNumber(kind.tasks) ? kind.tasks : 0, attempts: attempts,
                       pips: pips.pips, morePips: pips.more, failed: failed,
                       whose: attributionWords(kindSplit).toLowerCase() || "\u2014",
                       moved: tokensShort(kind.tokens_moved_to_delegate) || "\u2014",
                       estimate: tokensShort(kind.controller_estimate) || "\u2014"});
    }
  }
  return page;
}

// ================================================================ this machine

function machinePage(ctx) {
  var a = ctx.attention;
  var used = [];
  var usedList = a ? a.used : undefined;
  if (Array.isArray(usedList)) {
    for (var i = 0; i < usedList.length; i++) {
      var one = obj(usedList[i]);
      used.push({harness: nn(one.harness), model: providerModel(one), href: delegateHref(ctx, one),
                 lastUsed: stamp(one.last_used, ctx)});
    }
  }
  var disk = [];
  var most = 0;
  var total = 0;
  var held = ctx.disk || [];
  for (var j = 0; j < held.length; j++) {
    var h = obj(held[j]);
    if (isNumber(h.bytes)) {
      most = Math.max(most, h.bytes);
      total += h.bytes;
    }
  }
  for (j = 0; j < held.length; j++) {
    var row = obj(held[j]);
    var ref = projectRef(ctx, row.project);
    disk.push({name: ref.name, path: nn(row.project), href: ref.key ? "project-" + ref.key : null,
               size: isNumber(row.bytes) ? room(row.bytes) : "\u2014",
               share: most && isNumber(row.bytes) ? row.bytes / most : 0,
               runs: isNumber(row.runs) ? plural(row.runs, "run", "runs") : "\u2014"});
  }
  var reviewers = ctx.report ? obj(ctx.report.reviewers) : {};
  var reviewerRows = [];
  var by = list(reviewers.by_reviewer);
  for (var r = 0; r < by.length; r++) {
    var reviewer = obj(by[r]);
    reviewerRows.push({harness: nn(reviewer.harness), model: nn(reviewer.model),
                       reviews: isNumber(reviewer.reviews) ? reviewer.reviews : 0,
                       rejected: isNumber(reviewer.rejected) ? reviewer.rejected : 0,
                       adversarial: isNumber(reviewer.adversarial) ? reviewer.adversarial : 0});
  }
  var report = ctx.report || {};
  var definitions = [];
  var failures = obj(report.failures);
  if (text(failures.definition)) {
    definitions.push({title: "What counts as a failed attempt", text: failures.definition});
  }
  if (text(report.approximate)) {
    definitions.push({title: "What the token figures are", text: report.approximate});
  }
  if (text(obj(report.track_record).basis)) {
    definitions.push({title: "How the track record is counted", text: obj(report.track_record).basis});
  }
  if (text(reviewers.basis)) {
    definitions.push({title: "How reviews are counted", text: reviewers.basis});
  }
  var direct = obj(report.direct);
  var delegated = obj(report.delegated);
  var facts = [];
  if (isNumber(direct.total)) {
    facts.push(plural(direct.total, "piece of work", "pieces of work") + " your Controller did itself, not delegated" +
               (isNumber(direct.ended) ? "; " + direct.ended + " ended" : "") + ".");
  }
  if (isNumber(delegated.abandoned_set_aside) && delegated.abandoned_set_aside > 0) {
    facts.push(plural(delegated.abandoned_set_aside, "abandoned task is", "abandoned tasks are") +
               " set aside from the track record: stopped by a person, asked and not continued, or never did work.");
  }
  var leftOut = obj(report.left_out);
  if (isNumber(leftOut.unreadable_records) && leftOut.unreadable_records > 0) {
    facts.push(plural(leftOut.unreadable_records, "record", "records") + " could not be read and are left out of the report.");
  }
  var unreadable = ctx.runs ? list(ctx.runs.unreadable) : [];
  for (var u = 0; u < unreadable.length; u++) {
    facts.push("The record of run " + nn(unreadable[u]) + " could not be read.");
  }
  return {
    kind: "machine",
    used: {loaded: a !== null, rows: used,
           empty: a === null ? null : usedList === null ? "What this machine has used could not be read."
                : used.length ? null : "Nothing has been used yet."},
    disk: {loaded: ctx.disk !== null, rows: disk, total: room(total),
           empty: ctx.disk !== null && !disk.length ? "Routemark keeps nothing on disk for any project yet." : null},
    reviewers: {loaded: ctx.report !== null, rows: reviewerRows,
                total: isNumber(reviewers.reviews) ? plural(reviewers.reviews, "review", "reviews") : null,
                leftOut: isNumber(reviewers.left_out) && reviewers.left_out > 0
                    ? plural(reviewers.left_out, "review", "reviews") + " left out" : null,
                empty: ctx.report !== null && !reviewerRows.length ? "No review has been recorded yet." : null},
    skills: a === null ? null : a.skills && typeof a.skills.said === "string"
        ? {said: a.skills.said, command: command("skills", a.skills.command, null, null)}
        : {said: "The skills copy is this version's: there is nothing to say about it.", command: null},
    unsaid: couldNotSay(ctx),
    facts: facts,
    definitions: definitions
  };
}

function missingPage(what, key) {
  var back = {run: ["Runs", "runs"], project: ["Projects", "projects"], delegate: ["Delegates", "delegates"]};
  var to = back[what] || ["Overview", "overview"];
  return {kind: "missing",
          words: what === "view" ? "This address names no view of the console."
               : "No " + what + " " + key + " is in the records the console reads.",
          back: {label: to[0], href: to[1]}};
}

// ================================================================ the view

// The whole view model for one address: plain data, drawn by `draw`. `options.route` is the address
// (a parsed route or the hash); `options.zone` a time zone for tests (the reader's own by default).
function view(documents, lastLooked, now, options) {
  options = obj(options);
  var route = isObject(options.route) ? options.route : parseRoute(typeof options.route === "string" ? options.route : "");
  var ctx = context(documents, lastLooked, now, options);
  var page;
  switch (route.name) {
    case "waiting":
      page = waitingPage(route, ctx);
      break;
    case "runs":
      page = runsPage(ctx);
      break;
    case "run":
      page = runPage(route, ctx);
      break;
    case "projects":
      page = projectsPage(ctx);
      break;
    case "project":
      page = projectPage(route, ctx);
      break;
    case "delegates":
      page = delegatesPage(ctx);
      break;
    case "delegate":
      page = delegatePage(route, ctx);
      break;
    case "machine":
      page = machinePage(ctx);
      break;
    case "missing":
      page = missingPage("view", route.key);
      break;
    default:
      page = overviewPage(ctx, route);
  }
  var waiting = ctx.attention ? waitingEntries(ctx).length : null;
  return {route: {name: route.name, key: route.key}, nav: has(NAV_OF, route.name) ? NAV_OF[route.name] : null,
          title: VIEW_TITLES[route.name] || "Overview", waiting: waiting,
          projects: ctx.report ? ctx.projects.list.length : null, page: page};
}

// ================================================================ last looked

// The first cookie of exactly this name, or null.
function cookieValue(cookieString, wanted) {
  if (typeof cookieString !== "string") {
    return null;
  }
  var parts = cookieString.split(";");
  for (var i = 0; i < parts.length; i++) {
    var part = parts[i];
    var eq = part.indexOf("=");
    if (eq < 0) {
      continue;
    }
    var name = part.slice(0, eq).replace(/^\s+|\s+$/g, "");
    if (name === wanted) {
      return part.slice(eq + 1).replace(/^\s+|\s+$/g, "");
    }
  }
  return null;
}

function readLastLooked(cookieString) {
  var value = cookieValue(cookieString, "routemark_console_last_looked");
  if (value === null || isNaN(Date.parse(value))) {
    return null;
  }
  return value;
}

function lastLookedCookie(isoTime) {
  return "routemark_console_last_looked=" + isoTime + "; Max-Age=31536000; SameSite=Strict; Path=/";
}

// ================================================================ the theme

// The reader's choice of theme, kept the way the last-looked time is: System follows the machine.
function readTheme(cookieString) {
  var value = cookieValue(cookieString, "routemark_console_theme");
  return THEMES.indexOf(value) >= 0 ? value : "system";
}

function themeCookie(theme) {
  return "routemark_console_theme=" + (THEMES.indexOf(theme) >= 0 ? theme : "system") +
         "; Max-Age=31536000; SameSite=Strict; Path=/";
}

function nextTheme(theme) {
  var at = THEMES.indexOf(theme);
  return THEMES[(at < 0 ? 0 : at + 1) % THEMES.length];
}

// ================================================================ drawing

// The SVG namespace's name, written in parts: it names a vocabulary and is never fetched.
var SVG_NS = ["http:", "", "www.w3.org", "2000", "svg"].join("/");

function append(node, children) {
  if (children === null || children === undefined || children === false) {
    return node;
  }
  if (!Array.isArray(children)) {
    children = [children];
  }
  for (var i = 0; i < children.length; i++) {
    var child = children[i];
    if (child === null || child === undefined || child === false || child === "") {
      continue;
    }
    node.appendChild(typeof child === "string" || typeof child === "number"
        ? document.createTextNode(String(child)) : child);
  }
  return node;
}

function el(tag, className, children) {
  var node = document.createElement(tag);
  if (className) {
    node.className = className;
  }
  return append(node, children);
}

function attrs(node, values) {
  for (var name in values) {
    if (has(values, name) && values[name] !== null && values[name] !== undefined) {
      node.setAttribute(name, String(values[name]));
    }
  }
  return node;
}

function link(href, className, children) {
  if (href === null || href === undefined) {
    return el("span", className, children);
  }
  var a = el("a", className, children);
  a.setAttribute("href", "#" + href);
  a.setAttribute("data-focus", "link:" + href);
  return a;
}

function svg(tag, values, children) {
  var node = document.createElementNS(SVG_NS, tag);
  attrs(node, values);
  return append(node, children);
}

function svgTitle(words) {
  return svg("title", {}, words);
}

// The mark: the fingerpost picture, served by the console from its own page folder. The word Routemark
// beside it is the name, so the picture's own text alternative is empty.
function logoNode(size) {
  var picture = document.createElement("img");
  picture.setAttribute("src", "/logo.png");
  picture.setAttribute("alt", "");
  picture.setAttribute("width", String(size));
  picture.setAttribute("height", String(size));
  picture.className = "logo";
  return picture;
}

function checkNode(className) {
  return svg("svg", {viewBox: "0 0 14 14", width: 12, height: 12, "aria-hidden": "true", "class": className},
             [svg("path", {d: "M3 7.5 L6 10.5 L11 4", "class": "check-stroke"})]);
}

// Small line icons for the phone's tab bar and the theme switch, drawn in the current text colour.
var ICONS = {
  overview: ["M4 4h7v7H4z", "M13 4h7v7h-7z", "M4 13h7v7H4z", "M13 13h7v7h-7z"],
  runs: ["M3 12h18", "M6 12m-2.2 0a2.2 2.2 0 1 0 4.4 0a2.2 2.2 0 1 0 -4.4 0",
         "M18 12m-2.2 0a2.2 2.2 0 1 0 4.4 0a2.2 2.2 0 1 0 -4.4 0"],
  projects: ["M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"],
  delegates: ["M12 3v18", "M12 6h6l2.5 2.5L18 11h-6", "M12 13H6l-2.5 2.5L6 18h6"],
  machine: ["M4 5h16v11H4z", "M9 20h6", "M12 16v4"],
  system: ["M12 12m-8 0a8 8 0 1 0 16 0a8 8 0 1 0 -16 0", "M12 4v16"],
  light: ["M12 12m-4 0a4 4 0 1 0 8 0a4 4 0 1 0 -8 0", "M12 2v2.5", "M12 19.5V22", "M2 12h2.5", "M19.5 12H22",
          "M4.9 4.9l1.8 1.8", "M17.3 17.3l1.8 1.8", "M4.9 19.1l1.8-1.8", "M17.3 6.7l1.8-1.8"],
  dark: ["M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"]
};

function iconNode(name) {
  var node = svg("svg", {viewBox: "0 0 24 24", width: 20, height: 20, "class": "icon", "aria-hidden": "true", focusable: "false"});
  var paths = ICONS[name] || [];
  for (var i = 0; i < paths.length; i++) {
    node.appendChild(svg("path", {d: paths[i]}));
  }
  return node;
}

function pill(p) {
  return p ? el("span", "pill tone-" + p.tone, p.label) : null;
}

function exampleTag(shown) {
  return shown ? el("span", "example-tag", "Example") : null;
}

function reading() {
  return el("p", "reading", [el("span", "skeleton"), READING]);
}

function emptyLine(words) {
  return words ? el("p", "empty", words) : null;
}

function unsaidBlock(lines) {
  if (!lines || !lines.length) {
    return null;
  }
  var box = el("div", "unsaid", el("p", "unsaid-head", "Some records could not be read:"));
  for (var i = 0; i < lines.length; i++) {
    box.appendChild(el("p", null, lines[i]));
  }
  return box;
}

// A panel's head: its title, and on the right a count that says what it counts ("2 running").
function cardHead(title, count, sub, action) {
  return {title: title, count: count === null || count === undefined ? null : String(count), sub: sub || null,
          action: action || null};
}

function card(className, head, body) {
  var section = el("section", "card" + (className ? " " + className : ""), null);
  if (head) {
    var h2 = el("h2", null, head.title);
    section.appendChild(el("div", "card-head", [h2, el("span", "grow"), head.count ? el("span", "card-count num", head.count) : null]));
    if (head.sub) {
      section.appendChild(el("p", "card-sub", head.sub));
    }
  }
  append(section, body);
  if (head && head.action) {
    section.appendChild(link(head.action.href, "card-more", head.action.label + " →"));
  }
  return section;
}

function pageHead(crumbs, title, extra) {
  var trail = null;
  if (crumbs && crumbs.length) {
    trail = el("nav", "crumbs", null);
    trail.setAttribute("aria-label", "Where this is");
    for (var i = 0; i < crumbs.length; i++) {
      if (i) {
        trail.appendChild(el("span", "crumb-sep", "/"));
      }
      var c = crumbs[i];
      trail.appendChild(c.href ? link(c.href, c.mono ? "mono" : null, c.label) : el("span", c.mono ? "mono" : null, c.label));
    }
  }
  return el("div", "page-head", [trail, el("div", "page-title", [el("h1", title.className || null, title.words)].concat(extra || []))]);
}

function copiedRecently(key) {
  return has(copiedAt, key) && Date.now() - copiedAt[key] < COPIED_FOR_MS;
}

var copiedAt = Object.create(null);

function markCopied(button) {
  button.replaceChildren(checkNode("check"), "Copied");
  button.classList.add("copied");
}

function markCopy(button) {
  button.replaceChildren("Copy");
  button.classList.remove("copied");
}

// Copy is the exact one line Routemark printed. When the browser will not copy, the command's text is
// selected for the reader, and the page says so.
function copyCommand(words, key, button, code, message) {
  function failed() {
    var selection = window.getSelection ? window.getSelection() : null;
    if (selection && document.createRange) {
      var range = document.createRange();
      range.selectNodeContents(code);
      selection.removeAllRanges();
      selection.addRange(range);
    }
    message.textContent = COPY_FAILED;
    message.hidden = false;
    code.classList.add("is-selected");
  }
  var clipboard = typeof navigator !== "undefined" ? navigator.clipboard : null;
  if (!clipboard || typeof clipboard.writeText !== "function") {
    failed();
    return;
  }
  var written;
  try {
    written = clipboard.writeText(words);
  } catch (error) {
    failed();
    return;
  }
  Promise.resolve(written).then(function () {
    copiedAt[key] = Date.now();
    message.hidden = true;
    code.classList.remove("is-selected");
    markCopied(button);
    setTimeout(function () {
      if (!copiedRecently(key)) {
        markCopy(button);
      }
    }, COPIED_FOR_MS + 20);
  }, failed);
}

function commandNode(cmd, variant) {
  if (!cmd) {
    return null;
  }
  var box = el("div", "command" + (variant ? " command-" + variant : ""));
  if (cmd.label) {
    box.appendChild(el("p", "command-label" + (cmd.whose === "person" ? " is-person" : ""), cmd.label));
  }
  var code = el("code", "command-text", cmd.text);
  var button = el("button", "copy", "Copy");
  button.setAttribute("type", "button");
  button.setAttribute("data-focus", "copy:" + cmd.key);
  button.setAttribute("aria-label", "Copy the command");
  var message = el("p", "copy-failed", null);
  message.hidden = true;
  message.setAttribute("role", "status");
  button.addEventListener("click", function () {
    copyCommand(cmd.text, cmd.key, button, code, message);
  });
  if (copiedRecently(cmd.key)) {
    markCopied(button);
  }
  box.appendChild(el("div", "command-row", [el("div", "command-scroll", code), button]));
  box.appendChild(message);
  return box;
}

// ---------------------------------------------------------------- small charts, all SVG

function barTrack(share, tone, height, className) {
  var node = svg("svg", {width: "100%", height: height, "class": "bar" + (className ? " " + className : ""),
                         "aria-hidden": "true", preserveAspectRatio: "none"});
  node.appendChild(svg("rect", {x: 0, y: 0, width: "100%", height: height, rx: Math.min(4, height / 2), "class": "fill-track"}));
  if (share > 0) {
    node.appendChild(svg("rect", {x: 0, y: 0, width: (Math.min(1, share) * 100).toFixed(2) + "%", height: height,
                                  rx: Math.min(4, height / 2), "class": "fill-" + tone}));
  }
  return node;
}

// Parts of one whole, side by side in one bar, each as wide as its share.
function splitBar(parts, height, className) {
  var total = 0;
  for (var i = 0; i < parts.length; i++) {
    total += parts[i].count;
  }
  var node = svg("svg", {width: "100%", height: height, "class": "split" + (className ? " " + className : ""),
                         "aria-hidden": "true"});
  node.appendChild(svg("rect", {x: 0, y: 0, width: "100%", height: height, rx: height / 2, "class": "fill-track"}));
  var x = 0;
  for (var p = 0; p < parts.length; p++) {
    if (!total || parts[p].count <= 0) {
      continue;
    }
    var width = parts[p].count / total * 100;
    node.appendChild(svg("rect", {x: x.toFixed(2) + "%", y: 0, width: width.toFixed(2) + "%", height: height,
                                  "class": "seg fill-" + parts[p].tone}));
    x += width;
  }
  return node;
}

function ringPath(share) {
  var angle = share * 2 * Math.PI;
  return "M36 8 A28 28 0 " + (share > 0.5 ? 1 : 0) + " 1 " + (36 + 28 * Math.sin(angle)).toFixed(2) + " " +
         (36 - 28 * Math.cos(angle)).toFixed(2);
}

function ringNode(share, size, label) {
  var node = svg("svg", {viewBox: "0 0 72 72", width: size, height: size, role: "img", "aria-label": label, "class": "ring"});
  node.appendChild(svg("circle", {cx: 36, cy: 36, r: 28, "class": "ring-track"}));
  if (share >= 0.9999) {
    node.appendChild(svg("circle", {cx: 36, cy: 36, r: 28, "class": "ring-value"}));
  } else if (share > 0) {
    node.appendChild(svg("path", {d: ringPath(share), "class": "ring-value"}));
  }
  return node;
}

function arcPath(from, to) {
  function at(f) {
    return [80 - 62 * Math.cos(Math.PI * f), 80 - 62 * Math.sin(Math.PI * f)];
  }
  var a = at(from);
  var b = at(to);
  return "M" + a[0].toFixed(2) + " " + a[1].toFixed(2) + " A62 62 0 0 1 " + b[0].toFixed(2) + " " + b[1].toFixed(2);
}

// The dial, small: the share as an arc over the target's tick; over the target, the arc is failed red.
function dialSmall(tile) {
  var node = svg("svg", {viewBox: "0 0 160 88", width: 84, height: 46, "class": "dial", role: "img", "aria-label": tile.label});
  node.appendChild(svg("path", {d: arcPath(0, 1), "class": "dial-track"}));
  if (tile.share > 0) {
    node.appendChild(svg("path", {d: arcPath(0, Math.max(0.005, tile.share)), "class": "dial-value" + (tile.over ? " is-over" : "")}));
  }
  if (tile.target !== null) {
    var c = Math.cos(Math.PI * tile.target);
    var s = Math.sin(Math.PI * tile.target);
    node.appendChild(svg("path", {d: "M" + (80 - 44 * c).toFixed(2) + " " + (80 - 44 * s).toFixed(2) + " L" +
                                     (80 - 80 * c).toFixed(2) + " " + (80 - 80 * s).toFixed(2), "class": "dial-tick"}));
  }
  return node;
}

function whoKey(key) {
  return has(ATTRIBUTION, key) ? key : "other";
}

// Whose the failures were, as a ring: one arc per attribution, in the report's order, the count inside.
function donutNode(model) {
  var radius = 48;
  var around = 2 * Math.PI * radius;
  var node = svg("svg", {viewBox: "0 0 128 128", width: 128, height: 128, "class": "donut", role: "img", "aria-label": model.label});
  node.appendChild(svg("circle", {cx: 64, cy: 64, r: radius, "class": "donut-track"}));
  var total = 0;
  var shown = 0;
  for (var i = 0; i < model.rows.length; i++) {
    total += model.rows[i].n > 0 ? model.rows[i].n : 0;
    shown += model.rows[i].n > 0 ? 1 : 0;
  }
  var gap = shown > 1 ? 2 : 0;
  var offset = 0;
  for (var r = 0; r < model.rows.length; r++) {
    var row = model.rows[r];
    if (!total || row.n <= 0) {
      continue;
    }
    var length = row.n / total * around;
    var drawn = Math.max(0.8, length - gap);
    node.appendChild(svg("circle", {cx: 64, cy: 64, r: radius, "class": "donut-seg who-" + whoKey(row.key),
                                    "stroke-dasharray": drawn.toFixed(2) + " " + (around - drawn).toFixed(2),
                                    "stroke-dashoffset": (-offset).toFixed(2), transform: "rotate(-90 64 64)"},
                         [svgTitle(row.label + ": " + row.n)]));
    offset += length;
  }
  node.appendChild(svg("text", {x: 64, y: 62, "text-anchor": "middle", "class": "donut-figure"}, model.centre));
  node.appendChild(svg("text", {x: 64, y: 77, "text-anchor": "middle", "class": "donut-words"}, model.centreWords[0]));
  node.appendChild(svg("text", {x: 64, y: 89, "text-anchor": "middle", "class": "donut-words"}, model.centreWords[1]));
  return node;
}

// Tasks by day: bars in one SVG whose x runs in percent of its width and whose y runs in pixels, so it
// fills any width without stretching its words.
var DAY_CHART = {plot: 190, top: 8, labels: 20};

function dayY(value, top) {
  var height = DAY_CHART.plot - DAY_CHART.top;
  return DAY_CHART.top + height - (top ? value / top * height : 0);
}

function dayChart(model) {
  var days = model.days;
  var width = 100 / days.length;
  var barWidth = width * 0.56;
  var height = DAY_CHART.plot + DAY_CHART.labels;
  var axis = svg("svg", {width: 28, height: height, "class": "day-axis", "aria-hidden": "true"});
  var plot = svg("svg", {width: "100%", height: height, "class": "day-plot", role: "img", "aria-label": model.label});
  for (var t = 0; t < model.ticks.length; t++) {
    var y = dayY(model.ticks[t], model.top);
    axis.appendChild(svg("text", {x: 22, y: (y + 4).toFixed(1), "text-anchor": "end", "class": "axis-text"},
                         String(model.ticks[t])));
    plot.appendChild(svg("line", {x1: 0, x2: "100%", y1: y.toFixed(1), y2: y.toFixed(1),
                                  "class": t === 0 ? "grid-base" : "grid-line"}));
  }
  for (var i = 0; i < days.length; i++) {
    var day = days[i];
    var x = i * width + (width - barWidth) / 2;
    var group = svg("g", {"class": "day"}, [svgTitle(day.title)]);
    group.appendChild(svg("rect", {x: (i * width).toFixed(3) + "%", y: 0, width: width.toFixed(3) + "%",
                                   height: DAY_CHART.plot, "class": "day-hit"}));
    var base = 0;
    var parts = [["merged", day.merged, "fill-merged"], ["abandoned", day.abandoned, "fill-abandoned-bar"]];
    for (var p = 0; p < parts.length; p++) {
      if (parts[p][1] > 0) {
        var y0 = dayY(base, model.top);
        var y1 = dayY(base + parts[p][1], model.top);
        group.appendChild(svg("rect", {x: x.toFixed(3) + "%", y: (y1 + (base ? 1.5 : 0)).toFixed(1),
                                       width: barWidth.toFixed(3) + "%",
                                       height: Math.max(1, y0 - y1 - (base ? 1.5 : 0)).toFixed(1), "class": parts[p][2]}));
        base += parts[p][1];
      }
    }
    if (day.running > 0) {
      var r0 = dayY(base, model.top);
      var r1 = dayY(base + day.running, model.top);
      group.appendChild(svg("rect", {x: x.toFixed(3) + "%", y: (r1 + 1).toFixed(1), width: barWidth.toFixed(3) + "%",
                                     height: Math.max(1, r0 - r1 - 2).toFixed(1), "class": "running-bar"}));
    }
    if (day.label) {
      group.appendChild(svg("text", {x: (i * width + width / 2).toFixed(3) + "%", y: height - 4,
                                     "text-anchor": day.today && i === days.length - 1 ? "end" : "middle",
                                     "class": "axis-text" + (day.today ? " is-today" : "") + (day.thin ? " is-thin" : "")}, day.label));
    }
    plot.appendChild(group);
  }
  return el("div", "day-chart", [axis, el("div", "day-plot-wrap", plot)]);
}

function legend(items) {
  var box = el("div", "legend", null);
  for (var i = 0; i < items.length; i++) {
    box.appendChild(el("span", "legend-item", [el("span", "swatch swatch-" + items[i][0]), items[i][1]]));
  }
  return box;
}

// ---------------------------------------------------------------- tables that become lists on a phone

function table(className, columns, rows) {
  var box = el("div", "table " + className, null);
  box.setAttribute("role", "table");
  var head = el("div", "tr th-row", null);
  head.setAttribute("role", "row");
  for (var c = 0; c < columns.length; c++) {
    var th = el("span", "th" + (columns[c].cls ? " " + columns[c].cls : "") + (columns[c].lead ? " lead" : ""), columns[c].label);
    th.setAttribute("role", "columnheader");
    head.appendChild(th);
  }
  box.appendChild(head);
  for (var r = 0; r < rows.length; r++) {
    var row = rows[r].href ? link(rows[r].href, "tr" + (rows[r].selected ? " is-selected" : ""), null) : el("div", "tr", null);
    row.setAttribute("role", "row");
    if (rows[r].selected) {
      row.setAttribute("aria-current", "true");
    }
    for (var i = 0; i < columns.length; i++) {
      var cell = el("span", "td" + (columns[i].cls ? " " + columns[i].cls : "") + (columns[i].lead ? " lead" : ""), rows[r].cells[i]);
      cell.setAttribute("role", "cell");
      if (columns[i].label && !columns[i].lead) {
        cell.setAttribute("data-label", columns[i].label);
      }
      row.appendChild(cell);
    }
    if (rows[r].after) {
      row.appendChild(rows[r].after);
    }
    box.appendChild(row);
  }
  return el("div", "table-scroll", box);
}

function stack(first, second, secondClass) {
  return el("span", "stack", [el("span", null, first), second ? el("span", secondClass || "sub", second) : null]);
}

// ---------------------------------------------------------------- the pieces the views share

function figure(words, tone) {
  return el("p", "figure num" + (tone ? " tone-text-" + tone : ""), words);
}

function line(words, className) {
  return words ? el("p", className || "tile-line", words) : null;
}

// A tile: its label with a small side figure on top, the number as the hero, a small picture beside it
// where it has one, and the lines that say what the number is.
function tile(label, side, className, hero, picture, below) {
  return el("div", "tile" + (className ? " " + className : ""), [
    el("div", "tile-head", [el("p", "label", label), side ? el("p", "tile-side num", side) : null]),
    el("div", "tile-body", [el("div", "tile-hero", hero), picture ? el("div", "tile-picture", picture) : null])
  ].concat(below || []));
}

function readingTile(label, className) {
  return tile(label, null, className, [reading()], null, []);
}

// The little route of a run going now: started, where it is, and the stops still to come.
function miniRoute(stage) {
  var stops = [["Started", "done"],
               [stage === "asked" ? "Asked" : "Working", stage === "asked" ? "asked" : stage === "quiet" ? "quiet" : "current"],
               ["Judged", "later"], ["Reviewed", "later"], ["Merged", "later"]];
  var box = el("div", "mini-route", null);
  box.setAttribute("aria-hidden", "true");
  for (var i = 0; i < stops.length; i++) {
    box.appendChild(el("span", "mini-step is-" + stops[i][1], [el("span", "mini-stop", null),
                                                              el("span", "mini-label", stops[i][0])]));
  }
  return box;
}

function runningNode(row, full) {
  var head = el("div", "run-head", [
    el("span", "dot tone-bg-" + (row.stage === "asked" ? "waiting" : row.notAlive ? "abandoned" : "route"), null),
    el("span", "run-project", row.project),
    el("span", "run-id mono", row.run),
    exampleTag(row.example),
    el("span", "grow"),
    row.elapsed ? el("span", "run-elapsed num", row.elapsed) : null
  ]);
  var facts = el("div", "run-facts", [
    row.delegate ? el("span", "mono", row.delegate) : null,
    el("span", null, row.said),
    row.alive ? el("span", row.notAlive ? "tone-text-waiting" : null, row.alive) : null
  ]);
  var extra = [];
  for (var i = 0; i < row.asked.length; i++) {
    extra.push(el("p", "run-asked", row.asked[i]));
  }
  if (row.waitingOn) {
    extra.push(el("p", "run-asked", row.waitingOn));
  }
  if (full && row.after) {
    extra.push(el("p", "run-after", ["It carries on run ", link(row.after.href, "mono", row.after.run), "."]));
  }
  if (full) {
    extra.push(el("p", "run-after", "Started " + row.started + " by " + row.controller + "."));
  }
  var body = [head, facts].concat(extra);
  if (!row.direct) {
    body.push(miniRoute(row.stage));
  }
  return link(row.href, "running-row", body);
}

function waitingRowNode(item, compact) {
  return link(item.href, "waiting-row", [
    el("span", "pill tone-waiting", item.pill),
    el("span", "waiting-main", [
      el("span", "waiting-title", [item.title, exampleTag(item.example)]),
      item.detail && !compact ? el("span", "waiting-detail", item.detail) : null,
      item.whose ? el("span", "waiting-whose", item.whose) : null
    ]),
    item.age ? el("span", "waiting-age num", item.age) : null
  ]);
}

function failureNode(failure, className) {
  if (!failure) {
    return null;
  }
  if (failure.whose === "unattributed") {
    return el("p", "failure " + (className || ""), [el("span", "failure-whose", "Failed; not yet attributed.")]);
  }
  return el("p", "failure " + (className || ""), [
    el("span", "failure-whose tone-text-" + failure.tone, failure.owner + ", "),
    AS_ATTRIBUTED + (failure.text ? ": " + failure.text + "." : "."),
    failure.by ? el("span", "failure-by", " Attributed by " + failure.by + ".") : null
  ]);
}

function finishedTable(rows) {
  var built = [];
  for (var i = 0; i < rows.length; i++) {
    var r = rows[i];
    built.push({href: r.href, cells: [
      pill(r.pill),
      el("span", "strong", r.project),
      r.kind ? r.kind : el("span", "mono small", r.run),
      el("span", "mono small", r.model),
      [r.note || "", exampleTag(r.example)],
      r.at
    ], after: r.failure ? failureNode(r.failure, "row-failure clamp-2") : null});
  }
  return table("t-finished", [
    {label: "What", cls: "lead-pill", lead: true}, {label: "Project", lead: true}, {label: "Task"},
    {label: "Delegate"}, {label: "Attempts"}, {label: "When", cls: "right muted"}
  ], built);
}

// ---------------------------------------------------------------- the overview

function narrowNode(narrow) {
  if (narrow.missing) {
    return el("p", "narrow", [el("span", null, narrow.missing), link(narrow.clear, "narrow-link", "Show all")]);
  }
  return el("p", "narrow", [el("span", "narrow-dot", null), el("span", "narrow-label", narrow.label),
                            link(narrow.clear, "narrow-link", "Show all"),
                            link(narrow.page, "narrow-link", "Its own page →")]);
}

function waitingBarNode(bar) {
  var chips = el("span", "wait-chips", null);
  for (var i = 0; i < bar.chips.length; i++) {
    var chip = bar.chips[i];
    var node = link(chip.href, "wait-chip", [el("span", "wait-chip-kind", chip.pill), el("span", "wait-chip-words", chip.words),
                                             exampleTag(chip.example)]);
    node.setAttribute("title", chip.pill + ": " + chip.words);
    chips.appendChild(node);
  }
  if (bar.more > 0) {
    chips.appendChild(link("waiting", "wait-chip wait-chip-more", "and " + bar.more + " more"));
  }
  var box = el("section", "waiting-bar", [
    el("span", "waiting-count num", String(bar.count)),
    el("span", "waiting-headline", bar.headline),
    chips,
    link(bar.href, "waiting-open", "Open the queue →")
  ]);
  box.setAttribute("aria-label", bar.headline);
  return box;
}

function liveDot() {
  var dot = el("span", "live-dot", null);
  dot.setAttribute("aria-hidden", "true");
  return dot;
}

function tilesNode(t, hasBar) {
  var tiles = el("section", "tiles" + (hasBar ? " has-bar" : ""), null);
  tiles.setAttribute("aria-label", "The figures");
  var w = t.waiting;
  tiles.appendChild(!w.loaded ? readingTile("Waiting on you", "tile-waiting")
    : tile("Waiting on you", w.side, "tile-waiting", [figure(String(w.count), w.count ? "waiting" : "quiet")], null, [
        w.chips.length ? el("div", "chips", w.chips.map(function (c) { return el("span", "chip tone-waiting", c); })) : line(w.empty)
      ]));
  var r = t.running;
  tiles.appendChild(!r.loaded ? readingTile("Running now", "tile-running")
    : tile("Running now", r.side, "tile-running", [figure(String(r.count), r.count ? "route" : "quiet")],
           r.live ? liveDot() : null, [line(r.where)]));
  var m = t.merged;
  tiles.appendChild(!m.loaded ? readingTile("Merged", "tile-merged")
    : m.empty ? tile("Merged", m.side, "tile-merged", [line(m.empty)], null, [])
    : tile("Merged", m.side, "tile-merged", [figure(String(m.merged))], ringNode(m.share, 44, m.label), [line(m.line)]));
  var a = t.attempts;
  tiles.appendChild(!a.loaded ? readingTile("Attempts per task", "tile-attempts")
    : a.empty ? tile("Attempts per task", a.side, "tile-attempts", [line(a.empty)], null, [])
    : tile("Attempts per task", a.side, "tile-attempts", [figure(a.perTask)],
           a.split.length ? splitBar(a.split, 8, "tile-split") : null, [line(a.line), line(a.splitLine, "tile-small num")]));
  var v = t.moved;
  var moved = !v.loaded ? readingTile("Moved to delegates", "tile-moved")
    : v.empty ? tile("Moved to delegates", v.side, "tile-moved", [line(v.empty)], null, [])
    : tile("Moved to delegates", v.side, "tile-moved", [figure(v.figure)], null, [line(v.line), line(v.estimate, "tile-small")]);
  if (v.approximate) {
    moved.setAttribute("title", v.approximate);
  }
  tiles.appendChild(moved);
  var s = t.share;
  tiles.appendChild(!s.loaded ? readingTile("Routemark or contract", "tile-share")
    : s.empty ? tile("Routemark or contract", s.side, "tile-share", [line(s.empty)], null, [])
    : tile("Routemark or contract", s.side, "tile-share", [figure(s.percent, s.over ? "failed" : null)], dialSmall(s),
           [line(s.line, "tile-small")]));
  return tiles;
}

function waitingPanel(w) {
  var body = !w.loaded ? [reading()] : [];
  for (var i = 0; i < w.items.length; i++) {
    body.push(waitingRowNode(w.items[i], false));
  }
  if (w.loaded) {
    body.push(emptyLine(w.empty));
    body.push(unsaidBlock(w.unsaid));
  }
  return card("panel panel-waiting", cardHead("Waiting on you", w.count, w.sub,
                                              w.items.length ? {href: "waiting", label: "Open the queue"} : null), body);
}

function runningPanel(r) {
  var body = !r.loaded ? [reading()] : [];
  for (var i = 0; i < r.rows.length; i++) {
    body.push(runningNode(r.rows[i], false));
  }
  if (r.loaded) {
    body.push(emptyLine(r.empty));
    for (var u = 0; u < r.unreadable.length; u++) {
      body.push(el("p", "unreadable", r.unreadable[u]));
    }
  }
  return card("panel panel-running", cardHead("Running now", r.count, null, {href: "runs", label: "All runs"}), body);
}

function daysPanel(days) {
  var body;
  if (!days.loaded) {
    body = [reading()];
  } else if (!days.days.length) {
    body = [emptyLine(days.empty)];
  } else {
    body = [legend([["merged", "Merged"], ["abandoned", "Abandoned"]].concat(days.running ? [["running", "Running"]] : [])),
            dayChart(days), emptyLine(days.empty)];
  }
  return card("panel panel-days", cardHead("Tasks by the day they finished", days.loaded ? days.count : null,
                                           days.range ? days.range + (days.truncated ? ", the last " + days.days.length + " days" : "") +
                                                        (days.note ? ". " + days.note : "") : null,
                                           null), body);
}

function whosePanel(w) {
  var body;
  if (!w.loaded) {
    body = [reading()];
  } else if (w.empty) {
    body = [emptyLine(w.empty)];
  } else {
    var legendList = el("ul", "donut-legend", null);
    for (var i = 0; i < w.rows.length; i++) {
      var row = w.rows[i];
      legendList.appendChild(el("li", null, [el("span", "swatch who-bg-" + whoKey(row.key), null),
                                             el("span", "donut-label", row.label), el("span", "donut-n num", String(row.n))]));
    }
    body = [el("div", "donut-row", [donutNode(w), legendList]), line(w.footer, "card-foot")];
  }
  var node = card("panel panel-whose", cardHead("Whose the failures were", w.loaded && !w.empty ? w.count : null,
                                                "As your Controller attributed them", null), body);
  if (w.definition) {
    node.setAttribute("title", w.definition);
  }
  return node;
}

function finishedPanel(finished) {
  var body = !finished.loaded ? [reading()] : finished.rows.length ? [finishedTable(finished.rows)] : [emptyLine(finished.empty)];
  if (finished.more > 0) {
    body.push(el("p", "card-foot", "And " + finished.more + " more."));
  }
  return card("card-finished", cardHead("Finished since you last looked", finished.count || null, finished.sub || null,
                                         {href: "runs", label: "Everything that finished"}), body);
}

function drawOverview(page) {
  var out = [];
  if (page.narrow) {
    out.push(narrowNode(page.narrow));
  }
  if (page.bar) {
    out.push(waitingBarNode(page.bar));
  }
  out.push(tilesNode(page.tiles, page.bar !== null));
  out.push(el("div", "grid-4", [waitingPanel(page.waiting), runningPanel(page.running), daysPanel(page.days),
                                whosePanel(page.whose)]));
  out.push(el("div", "grid-5-4", [delegatesCard(page.delegates, false), projectsCard(page.projects, false)]));
  out.push(finishedPanel(page.finished));
  return out;
}

function delegatesCard(model, full) {
  var body;
  if (!model.loaded) {
    body = [reading()];
  } else if (model.empty) {
    body = [emptyLine(model.empty)];
  } else {
    var rows = [];
    for (var i = 0; i < model.rows.length; i++) {
      var d = model.rows[i];
      var cells = [
        stack(el("span", "mono strong", d.model), d.via + (d.tooFew ? SEP + "too few to compare" : "")),
        String(d.tasks),
        el("span", "bar-cell", [d.share === null ? el("span", "muted", "—") : barTrack(d.share, "merged", 8),
                                el("span", "bar-figure", d.merged)]),
        d.attempts, String(d.failed), el("span", "strong", d.moved)
      ];
      if (full) {
        cells.push(String(d.setAside));
        cells.push(d.lastUsed);
      }
      rows.push({href: d.href, cells: cells, selected: d.selected === true});
    }
    var columns = [{label: "Model", lead: true}, {label: "Tasks", cls: "right"}, {label: "Merged"},
                   {label: "Attempts per task", cls: "right"}, {label: "Failed", cls: "right"}, {label: "Moved", cls: "right"}];
    if (full) {
      columns.push({label: "Set aside", cls: "right"});
      columns.push({label: "Last used", cls: "right muted"});
    }
    body = [table(full ? "t-delegates t-delegates-full" : "t-delegates", columns, rows)];
  }
  return card("card-delegates", cardHead("Delegates", model.loaded ? model.count : null,
                                         model.narrowing ? "Track record on this machine. Pick a row to narrow the figures above to it."
                                                         : "Track record on this machine",
                                         full ? null : {href: "delegates", label: "All delegates"}), body);
}

function projectsCard(model, full) {
  var body;
  if (!model.loaded) {
    body = [reading()];
  } else if (model.empty) {
    body = [emptyLine(model.empty)];
  } else {
    var rows = [];
    for (var i = 0; i < model.rows.length; i++) {
      var p = model.rows[i];
      var parts = [{count: p.merged, tone: "merged"}, {count: p.abandoned, tone: "abandoned-bar"}, {count: p.inFlight, tone: "route"}];
      var bar = svg("svg", {width: 120, height: 8, "class": "project-bar", "aria-hidden": "true"});
      var x = 0;
      for (var s = 0; s < parts.length; s++) {
        if (p.total && parts[s].count > 0) {
          var width = parts[s].count / p.total * p.scale * 100;
          bar.appendChild(svg("rect", {x: x.toFixed(2) + "%", y: 0, width: width.toFixed(2) + "%", height: 8, "class": "seg fill-" + parts[s].tone}));
          x += width;
        }
      }
      var cells = [stack(el("span", "strong", p.name), p.path, "sub mono"),
                   el("span", "bar-cell", [bar, el("span", "bar-figure wide", p.label)]),
                   el("span", "strong", p.moved), p.disk];
      if (full) {
        cells.splice(3, 0, p.estimate);
        cells.push(p.failed === null ? "—" : String(p.failed));
      }
      rows.push({href: p.href, cells: cells});
    }
    var columns = [{label: "Project", lead: true}, {label: "Tasks"}, {label: "Moved", cls: "right"}, {label: "Disk", cls: "right muted"}];
    if (full) {
      columns.splice(3, 0, {label: "Estimate", cls: "right muted"});
      columns.push({label: "Failed attempts", cls: "right"});
    }
    body = [table(full ? "t-projects t-projects-full" : "t-projects", columns, rows)];
  }
  return card("card-projects", cardHead("Projects", model.count || null, model.sub, full ? null : {href: "projects", label: "All projects"}), body);
}

// ---------------------------------------------------------------- waiting on you

function drawWaiting(page) {
  var head = pageHead(null, {words: "Waiting on you"}, [
    page.loaded ? el("span", "page-count num tone-text-waiting", String(page.items.length)) : null,
    el("span", "page-lede", "Every action is a command. The page shows it filled in and says whose it is to run.")
  ]);
  if (!page.loaded) {
    return [head, reading()];
  }
  if (!page.items.length) {
    return [head, el("section", "card", [emptyLine(page.empty), unsaidBlock(page.unsaid)])];
  }
  var listBox = el("nav", "queue", null);
  listBox.setAttribute("aria-label", "Waiting on you");
  for (var i = 0; i < page.items.length; i++) {
    var item = page.items[i];
    var row = link(item.href, "queue-row" + (item.key === page.selected ? " is-selected" : ""), [
      el("span", "queue-top", [el("span", "pill tone-waiting", item.pill), exampleTag(item.example), el("span", "grow"),
                               item.age ? el("span", "queue-age num", item.age) : null]),
      el("span", "queue-title", item.title),
      item.whose ? el("span", "queue-whose", item.whose) : null
    ]);
    if (item.key === page.selected) {
      row.setAttribute("aria-current", "true");
    }
    listBox.appendChild(row);
  }
  var body = [el("div", "waiting-layout", [listBox, detailNode(page.detail)])];
  if (page.gone) {
    body.unshift(el("p", "notice", "The item this address named is no longer waiting. Showing the first."));
  }
  body.push(unsaidBlock(page.unsaid));
  return [head].concat(body);
}

function detailNode(detail) {
  var box = el("section", "card detail", null);
  box.setAttribute("aria-label", detail.heading);
  box.appendChild(el("div", "detail-top", [
    el("span", "pill tone-waiting", detail.pill),
    detail.chip ? el("span", detail.chip.person ? "whose-chip is-person" : "whose-chip", detail.chip.label) : null,
    exampleTag(detail.example),
    el("span", "grow"),
    detail.runHref ? link(detail.runHref, "card-action", "Open the run \u2192") : null
  ]));
  box.appendChild(el("h2", "detail-heading", detail.heading));
  for (var f = 0; f < detail.facts.length; f++) {
    box.appendChild(el("p", "detail-fact", detail.facts[f]));
  }
  if (detail.findings.length) {
    var findings = el("ol", "findings", null);
    for (var n = 0; n < detail.findings.length; n++) {
      var one = detail.findings[n];
      findings.appendChild(el("li", "finding", [el("span", "finding-number num", String(one.number)),
        el("span", "finding-body", [el("span", "mono finding-where", one.where), one.what ? el("span", "finding-what", one.what) : null])]));
    }
    box.appendChild(findings);
  }
  if (detail.quote) {
    box.appendChild(el("blockquote", "question", detail.quote.text));
    if (detail.quote.cut) {
      box.appendChild(el("p", "detail-note", "(cut)"));
    }
  }
  for (var i = 0; i < detail.notes.length; i++) {
    box.appendChild(el("p", "detail-note", detail.notes[i]));
  }
  for (var c = 0; c < detail.commands.length; c++) {
    box.appendChild(commandNode(detail.commands[c], detail.commands.length === 1 && detail.commands[0].whose === "person" ? "dark" : null));
  }
  if (detail.commands.length) {
    box.appendChild(el("p", "detail-small", "Copy gives the one line Routemark printed."));
  }
  if (detail.afterword) {
    box.appendChild(el("div", "detail-after", [el("p", "detail-after-head", "If it is a real secret"),
                                               el("p", "detail-note", detail.afterword)]));
  }
  return box;
}

// ---------------------------------------------------------------- runs

function drawRuns(page) {
  var out = [pageHead(null, {words: "Runs"}, [el("span", "page-lede", "Everything running now, and everything that finished.")])];
  var running = page.running;
  var runBody = !running.loaded ? [reading()] : [];
  for (var r = 0; r < running.rows.length; r++) {
    runBody.push(runningNode(running.rows[r], true));
  }
  if (running.loaded) {
    runBody.push(emptyLine(running.empty));
    for (var u = 0; u < running.unreadable.length; u++) {
      runBody.push(el("p", "unreadable", running.unreadable[u]));
    }
  }
  out.push(card("card-running", cardHead("Running now", running.count, null, null), runBody));
  if (page.decisions.length) {
    var decisions = [];
    for (var d = 0; d < page.decisions.length; d++) {
      decisions.push(waitingRowNode(page.decisions[d], true));
    }
    out.push(card("card-waiting", cardHead("Waiting for a decision", page.decisions.length + " waiting", null,
                                           {href: "waiting", label: "Open the queue"}), decisions));
  }
  var finished = page.finished;
  var body = !finished.loaded ? [reading()] : finished.rows.length ? [finishedTable(finished.rows)] : [emptyLine(finished.empty)];
  if (finished.more > 0) {
    body.push(el("p", "card-foot", "And " + finished.more + " more, older, that the console does not list."));
  }
  if (page.direct) {
    body.push(el("p", "card-foot", page.direct));
  }
  out.push(card("card-finished", cardHead("Finished", finished.loaded ? finished.rows.length + " finished" : null,
                                          "Newest first, as the records give them", null), body));
  return out;
}

// ---------------------------------------------------------------- one run: its attempts as stations

function stopsNode(stops) {
  var box = el("ul", "stops", null);
  for (var i = 0; i < stops.length; i++) {
    box.appendChild(el("li", "stop", [el("span", "stop-dot stop-" + stops[i].kind, null),
                                      el("span", "stop-at num", stops[i].at), el("span", "stop-text", stops[i].text)]));
  }
  return box;
}

function stationNode(leg) {
  var badge = el("span", "station-badge sq-" + leg.square + " num", String(leg.number));
  badge.setAttribute("aria-hidden", "true");
  var head = el("div", "station-head", [
    badge,
    el("span", "station-title", [leg.href && !leg.here ? link(leg.href, "station-name", leg.name) : el("span", "station-name", leg.name),
                                 leg.here ? el("span", "leg-here", "This run") : null]),
    leg.verdict ? el("span", "pill tone-" + leg.verdict.tone, leg.verdict.label) : null
  ]);
  var facts = null;
  if (leg.facts.length) {
    facts = el("dl", "station-facts", null);
    for (var f = 0; f < leg.facts.length; f++) {
      facts.appendChild(el("div", "station-fact", [el("dt", null, leg.facts[f].label), el("dd", "num", leg.facts[f].value)]));
    }
  }
  return el("li", "station" + (leg.here ? " is-here" : ""), [
    head,
    leg.when ? el("p", "station-when num", leg.when) : null,
    leg.shape ? el("p", "station-shape", leg.shape) : null,
    facts,
    leg.stops.length ? stopsNode(leg.stops) : null,
    leg.verdict && leg.verdict.by ? el("p", "station-by", leg.verdict.by) : null,
    leg.why ? failureNode(leg.why, "station-why") : null,
    el("p", "station-run mono", leg.run)
  ]);
}

function terminusNode(end) {
  var glyph = svg("svg", {viewBox: "0 0 26 26", width: 26, height: 26, "class": "terminus-glyph end-" + end.tone, "aria-hidden": "true"},
                  [svg("rect", {x: 0, y: 0, width: 26, height: 26, rx: 6, "class": "end-fill"})]);
  if (end.tone === "merged") {
    glyph.appendChild(svg("path", {d: "M7.5 13.5 L11.5 17.5 L19 9", "class": "end-check"}));
  }
  var body = [el("div", "station-head", [glyph, el("span", "terminus-title tone-text-" + end.tone, end.title)]),
              end.at ? el("p", "station-when num", end.at) : null];
  if (end.commit) {
    body.push(el("p", "terminus-line", ["Commit ", el("span", "mono strong", end.commit), " on ", el("span", "mono", end.branch)]));
  }
  for (var l = 0; l < end.lines.length; l++) {
    if (end.lines[l]) {
      body.push(el("p", "terminus-line", end.lines[l]));
    }
  }
  if (end.command) {
    body.push(commandNode(end.command, null));
  }
  return el("li", "station terminus tone-edge-" + end.tone, body);
}

function stationsNode(route) {
  var box = el("ol", "stations", null);
  box.setAttribute("aria-label", "The attempts, in order, and where the task ended");
  for (var i = 0; i < route.legs.length; i++) {
    box.appendChild(stationNode(route.legs[i]));
  }
  box.appendChild(terminusNode(route.end));
  return box;
}

function stopLegendNode(entries) {
  var box = el("dl", "stop-legend", null);
  for (var i = 0; i < entries.length; i++) {
    box.appendChild(el("div", "stop-legend-item", [el("dt", null, [el("span", "stop-dot stop-" + entries[i].kind, null), entries[i].word]),
                                                   el("dd", null, entries[i].meaning)]));
  }
  return box;
}

function squaresNode(squares) {
  var box = el("span", "squares", null);
  box.setAttribute("aria-hidden", "true");
  for (var i = 0; i < squares.length; i++) {
    box.appendChild(el("span", "square sq-" + squares[i], null));
  }
  return box;
}

function drawRun(page) {
  var extra = [page.status ? el("span", "pill pill-lg tone-" + page.status.tone, page.status.label) : null, exampleTag(page.example)];
  var head = pageHead(page.crumbs, {words: page.title, className: page.isKind ? "is-kind" : null}, extra);
  if (page.sub) {
    head.appendChild(el("p", "page-sub", page.sub));
  }
  if (page.position) {
    head.appendChild(el("p", "page-sub", page.position.href
        ? [page.position.words + " ", link(page.position.href, "mono", page.position.run), "."] : page.position.words));
  }
  var out = [head];
  var facts = el("section", "facts" + (page.facts.length ? "" : " is-empty"), null);
  facts.setAttribute("aria-label", "Facts");
  for (var f = 0; f < page.facts.length; f++) {
    var fact = page.facts[f];
    facts.appendChild(el("div", "fact", [el("p", "label", fact.label),
                                         el("p", "fact-value num" + (fact.mono ? " mono" : ""), [fact.value, fact.squares ? squaresNode(fact.squares) : null]),
                                         el("p", "fact-sub", fact.sub)]));
  }
  out.push(facts);
  if (page.waiting.length) {
    var items = [];
    for (var w = 0; w < page.waiting.length; w++) {
      items.push(waitingRowNode(page.waiting[w], false));
    }
    out.push(card("card-waiting", cardHead("Waiting on you", page.waiting.length + " waiting on you", null,
                                           {href: "waiting", label: "Open the queue"}), items));
  }
  if (page.live) {
    var liveBody = [runningNode(page.live, true)];
    if (page.stop) {
      liveBody.push(commandNode(page.stop, null));
    }
    out.push(card("card-running", cardHead("Running now", "1 running", null, null), liveBody));
  }
  if (page.onlyWaiting) {
    out.push(el("section", "card", [el("p", "detail-note", page.onlyWaiting)]));
  }
  if (page.route) {
    var routeBody = [el("div", "stations-scroll", stationsNode(page.route)), stopLegendNode(page.route.legend)];
    if (page.route.note) {
      routeBody.push(el("p", "card-foot note-line", page.route.note));
    }
    out.push(card("card-route", cardHead("The route this task took", plural(page.route.legs.length, "attempt", "attempts"),
                                         page.route.caption, null), routeBody));
  }
  if (page.questions.length) {
    var qs = [];
    for (var q = 0; q < page.questions.length; q++) {
      var one = page.questions[q];
      qs.push(el("div", "qa", [
        el("p", "qa-head", ["Attempt " + one.attempt + ", question " + one.number + ", asked " + one.at]),
        one.question ? el("blockquote", "question", one.question) : null,
        one.answer ? el("p", "qa-answer", ["Answered " + (one.answeredAt || "") + ": ", el("span", "as-written", one.answer)])
                   : el("p", "qa-answer muted", "No answer is recorded.")
      ]));
    }
    out.push(card("card-questions", cardHead("Questions it asked", plural(page.questions.length, "question", "questions"), null, null), qs));
  }
  var lower = [];
  if (page.spend) {
    var spend = [];
    for (var s = 0; s < page.spend.rows.length; s++) {
      var row = page.spend.rows[s];
      spend.push(el("div", "spend-row", [el("span", "strong", row.name), barTrack(row.share, "ink", 12), el("span", "spend-label num", row.label)]));
    }
    if (page.spend.usage) {
      spend.push(el("p", "card-note num", page.spend.usage));
    }
    spend.push(el("div", "spend-foot", [
      el("span", null, [el("span", "strong num", page.spend.total || "—"), " moved to the delegate's plan"]),
      el("span", "muted", page.spend.estimate ? ["Your Controller estimated ", el("span", "strong num", page.spend.estimate), " doing it itself"]
                                               : "No estimate was recorded")
    ]));
    lower.push(card("card-spend", cardHead("What the delegate spent", null,
                                           "Its harness's own counts. Cache reads are shown beside the figure, never in it.", null), spend));
  }
  var reads = [];
  for (var c = 0; c < page.commands.length; c++) {
    reads.push(commandNode(page.commands[c], null));
  }
  lower.push(card("card-read", cardHead("Read more", null, "Commands that only read. Nothing here changes a run.", null), reads));
  out.push(el("div", "grid-6-5", lower));
  return out;
}

// ---------------------------------------------------------------- projects

function drawProjects(page) {
  return [pageHead(null, {words: "Projects"}, [el("span", "page-lede", "A project is one that has a run.")]),
          projectsCard(page.table, true)];
}

function dotsNode(dots) {
  var box = el("span", "dots", null);
  for (var i = 0; i < dots.length; i++) {
    var dot = el("span", "dot-sm tone-dot-" + dots[i].tone, null);
    dot.setAttribute("title", dots[i].title);
    box.appendChild(dot);
  }
  return box;
}

function tasksTable(rows, withProject) {
  var built = [];
  for (var i = 0; i < rows.length; i++) {
    var r = rows[i];
    built.push({href: r.href, cells: [
      el("span", r.hasKind ? "strong" : "muted", r.kind),
      withProject ? el("span", "strong", r.project) : el("span", "mono small", r.model),
      dotsNode(r.dots), pill(r.outcome), el("span", "strong", r.moved), r.estimate, r.at
    ]});
  }
  return table("t-tasks", [
    {label: "Task", lead: true}, {label: withProject ? "Project" : "Delegate"}, {label: "Attempts"},
    {label: "Outcome"}, {label: "Moved", cls: "right"}, {label: "Estimate", cls: "right muted"},
    {label: "Finished", cls: "right muted"}
  ], built);
}

function dotsLegend() {
  return el("div", "legend legend-foot", [
    el("span", "legend-item", [el("span", "dot-sm tone-dot-failed"), "An attempt that failed"]),
    el("span", "legend-item", [el("span", "dot-sm tone-dot-carried"), "An attempt carried on"]),
    el("span", "legend-item", [el("span", "dot-sm tone-dot-merged"), "The attempt that merged"]),
    el("span", "legend-item", [el("span", "dot-sm tone-dot-abandoned"), "The last attempt, abandoned"])
  ]);
}

function smallTile(label, fig, lineWords, picture, tone) {
  return tile(label, null, "tile-sm", [figure(fig, tone || null)], picture || null, [line(lineWords)]);
}

function drawProject(page) {
  var head = pageHead([{label: "Projects", href: "projects"}, {label: page.name, href: null}],
                      {words: page.name}, [el("span", "mono page-path", page.path), el("span", "page-lede", page.span)]);
  var t = page.tiles;
  var tiles = el("section", "tiles tiles-5", [
    smallTile("Tasks", t.tasks.figure, t.tasks.line),
    smallTile("Attempts", t.attempts.figure, t.attempts.line),
    smallTile("Failed attempts", t.failed.figure, t.failed.line,
              t.failed.split.length ? splitBar(t.failed.split.map(function (r) { return {count: r.n, tone: r.tone}; }), 8, null) : null),
    smallTile("Moved to delegates", t.moved.figure, t.moved.line),
    smallTile("Disk", t.disk.figure, t.disk.line)
  ]);
  var out = [head, tiles];
  if (page.waiting.length) {
    var items = [];
    for (var w = 0; w < page.waiting.length; w++) {
      items.push(waitingRowNode(page.waiting[w], false));
    }
    out.push(card("card-waiting", cardHead("Waiting on you", page.waiting.length + " waiting on you", null, {href: "waiting", label: "Open the queue"}), items));
  }
  if (page.running.length) {
    var runs = [];
    for (var r = 0; r < page.running.length; r++) {
      runs.push(runningNode(page.running[r], false));
    }
    out.push(card("card-running", cardHead("Running now", page.running.length + " running", null, null), runs));
  }
  out.push(card("card-tasks", cardHead("Tasks", plural(page.tasks.rows.length, "task", "tasks"), "Newest first, as the report gives them", null),
                page.tasks.rows.length ? [tasksTable(page.tasks.rows, false), dotsLegend()] : [emptyLine(page.tasks.empty)]));
  var failed = [];
  for (var f = 0; f < page.failures.rows.length; f++) {
    var one = page.failures.rows[f];
    failed.push(link(one.href, "failure-row", [el("span", "pill tone-" + (one.tone === "failed" ? "failed" : "neutral"), one.whose),
                                               el("span", "failure-at num", one.at),
                                               el("span", "failure-why clamp-3", one.why)]));
  }
  if (page.failures.more > 0) {
    failed.push(el("p", "card-foot", "And " + page.failures.more + " more."));
  }
  out.push(card("card-failures", cardHead("Failed attempts, in your Controller's words",
                                          page.failures.rows.length ? plural(page.failures.rows.length + page.failures.more, "failed attempt", "failed attempts") : null,
                                          "Routemark states what happened; the Controller says why", null),
                failed.length ? failed : [emptyLine(page.failures.empty)]));
  return out;
}

// ---------------------------------------------------------------- delegates

function drawDelegates(page) {
  var out = [pageHead(null, {words: "Delegates"}, [el("span", "page-lede", "Each harness, provider and model this machine has delegated to.")]),
             delegatesCard(page.table, true)];
  if (page.basis) {
    out.push(el("details", "basis", [el("summary", null, "How the track record is counted"), el("p", null, page.basis)]));
  }
  return out;
}

function drawDelegate(page) {
  var head = pageHead([{label: "Delegates", href: "delegates"}, {label: page.provider, href: null}, {label: page.model, href: null, mono: true}],
                      {words: page.model, className: "mono"},
                      [el("span", "page-lede", "from " + page.provider + ", through " + page.harness),
                       page.lastUsed ? el("span", "page-lede muted", page.lastUsed) : null]);
  var out = [head];
  if (page.tiles) {
    var t = page.tiles;
    out.push(el("section", "tiles tiles-5", [
      smallTile("Tasks", t.tasks.figure, t.tasks.line),
      smallTile("Merged", t.merged.figure, t.merged.line, null, "merged"),
      smallTile("Attempts per task", t.attempts.figure, t.attempts.line),
      smallTile("Failed attempts", t.failed.figure, t.failed.line,
                t.failed.split.length ? splitBar(t.failed.split.map(function (r) { return {count: r.n, tone: r.tone}; }), 8, null) : null),
      smallTile("Moved to it", t.moved.figure, t.moved.line)
    ]));
  } else {
    out.push(el("section", "card", [emptyLine("The report has no track record for it: it has been used, and no task it did is counted.")]));
  }
  if (page.kinds.length) {
    var rows = [];
    for (var i = 0; i < page.kinds.length; i++) {
      var k = page.kinds[i];
      var pips = el("span", "pips", null);
      for (var p = 0; p < k.pips.length; p++) {
        pips.appendChild(el("span", "pip tone-dot-" + (k.pips[p] === "failed" ? "failed" : "carried"), null));
      }
      if (k.morePips) {
        pips.appendChild(el("span", "muted small", "+" + k.morePips));
      }
      rows.push({href: null, cells: [
        el("span", "kind-cell", [el("span", k.hasKind ? "mono strong" : "muted", k.kind), k.tooFew ? el("span", "few", "too few to compare") : null]),
        String(k.tasks), pips, String(k.failed), k.whose, el("span", "strong", k.moved), k.estimate
      ]});
    }
    out.push(card("card-kinds", cardHead("By kind of task", plural(page.kinds.length, "kind", "kinds"), "Named by your Controller when it delegated", null), [
      table("t-kinds", [{label: "Kind", lead: true}, {label: "Tasks", cls: "right"}, {label: "Attempts"}, {label: "Failed", cls: "right"},
                        {label: "Whose"}, {label: "Moved", cls: "right"}, {label: "Estimate", cls: "right muted"}], rows),
      el("div", "legend legend-foot", [el("span", "legend-item", [el("span", "pip tone-dot-failed"), "A failed attempt"]),
                                       el("span", "legend-item", [el("span", "pip tone-dot-carried"), "Another attempt"])]),
      el("p", "card-foot", page.note)
    ]));
  }
  out.push(card("card-tasks", cardHead("Its tasks", plural(page.tasks.rows.length, "task", "tasks"), "Newest first, as the report gives them", null),
                page.tasks.rows.length ? [tasksTable(page.tasks.rows, true), dotsLegend()] : [emptyLine(page.tasks.empty)]));
  return out;
}

// ---------------------------------------------------------------- this machine

function drawMachine(page) {
  var out = [pageHead(null, {words: "This machine"}, [el("span", "page-lede", "What Routemark has used and kept here.")])];
  if (page.unsaid.length) {
    out.push(unsaidBlock(page.unsaid));
  }
  var used = page.used;
  var usedRows = [];
  for (var i = 0; i < used.rows.length; i++) {
    usedRows.push({href: used.rows[i].href, cells: [el("span", "mono strong", used.rows[i].model), used.rows[i].harness, used.rows[i].lastUsed]});
  }
  var usedCard = card("card-used", cardHead("Harnesses and models used", used.loaded ? plural(used.rows.length, "model", "models") : null, null, null),
    !used.loaded ? [reading()] : usedRows.length ? [table("t-used", [{label: "Model", lead: true}, {label: "Harness"}, {label: "Last used", cls: "right muted"}], usedRows)]
                                                 : [emptyLine(used.empty)]);
  var disk = page.disk;
  var diskRows = [];
  for (var d = 0; d < disk.rows.length; d++) {
    var row = disk.rows[d];
    diskRows.push({href: row.href, cells: [stack(el("span", "strong", row.name), row.path, "sub mono"),
                                           el("span", "bar-cell", [barTrack(row.share, "ink", 8), el("span", "bar-figure wide", row.size)]), row.runs]});
  }
  var diskCard = card("card-disk", cardHead("Disk, per project", disk.loaded && disk.rows.length ? disk.total + " in all" : null,
                                          disk.loaded ? plural(disk.rows.length, "project", "projects") + " keep runs here" : null, null),
    !disk.loaded ? [reading()] : diskRows.length ? [table("t-disk", [{label: "Project", lead: true}, {label: "Kept"}, {label: "Runs", cls: "right muted"}], diskRows)]
                                                 : [emptyLine(disk.empty)]);
  out.push(el("div", "grid-1-1", [usedCard, diskCard]));
  var reviewers = page.reviewers;
  var reviewerRows = [];
  for (var r = 0; r < reviewers.rows.length; r++) {
    var rv = reviewers.rows[r];
    reviewerRows.push({href: null, cells: [el("span", "mono strong", rv.model), rv.harness, String(rv.reviews), String(rv.rejected), String(rv.adversarial)]});
  }
  out.push(card("card-reviewers", cardHead("Reviewers", reviewers.loaded ? plural(reviewers.rows.length, "reviewer", "reviewers") : null,
                                          [reviewers.total, reviewers.leftOut].filter(Boolean).join(SEP) || null, null),
    !reviewers.loaded ? [reading()] : reviewerRows.length ? [table("t-reviewers", [{label: "Model", lead: true}, {label: "Harness"}, {label: "Reviews", cls: "right"},
                                                                                  {label: "Said fail", cls: "right"}, {label: "Adversarial", cls: "right"}], reviewerRows)]
                                                           : [emptyLine(reviewers.empty)]));
  var skills = page.skills;
  var about = [];
  if (skills) {
    about.push(el("p", "about-line", skills.said));
    if (skills.command) {
      about.push(commandNode(skills.command, null));
    }
  }
  for (var f = 0; f < page.facts.length; f++) {
    about.push(el("p", "about-line", page.facts[f]));
  }
  if (!page.unsaid.length && skills) {
    about.push(el("p", "about-line muted", "Everything the console reads could be read."));
  }
  out.push(card("card-about", cardHead("Skills and records", null, null, null), about.length ? about : [reading()]));
  if (page.definitions.length) {
    var defs = [];
    for (var n = 0; n < page.definitions.length; n++) {
      defs.push(el("details", "basis", [el("summary", null, page.definitions[n].title), el("p", null, page.definitions[n].text)]));
    }
    out.push(card("card-definitions", cardHead("What the figures count", null, "In the report's own words", null), defs));
  }
  return out;
}

function drawMissing(page) {
  return [pageHead(null, {words: "Not found"}, null),
          el("section", "card", [el("p", "detail-note", page.words), link(page.back.href, "card-action", "Back to " + page.back.label + " \u2192")])];
}

function pageNodes(page) {
  switch (page.kind) {
    case "overview":
      return drawOverview(page);
    case "waiting":
      return drawWaiting(page);
    case "runs":
      return drawRuns(page);
    case "run":
      return drawRun(page);
    case "projects":
      return drawProjects(page);
    case "project":
      return drawProject(page);
    case "delegates":
      return drawDelegates(page);
    case "delegate":
      return drawDelegate(page);
    case "machine":
      return drawMachine(page);
    case "missing":
      return drawMissing(page);
    default:
      return [reading()];
  }
}

// ---------------------------------------------------------------- draw

// What the view was last drawn from: it is drawn again only when what it shows has changed, and never
// while the reader is selecting text in it, so a poll that changed nothing keeps selection and focus.
var drawnFrom = {page: null, route: null};

function readerIsSelecting(host) {
  var selection = window.getSelection ? window.getSelection() : null;
  return Boolean(selection && !selection.isCollapsed && selection.anchorNode && host.contains(selection.anchorNode));
}

function draw(model) {
  if (typeof document === "undefined" || !model || !model.page) {
    return;
  }
  var tabs = document.querySelectorAll("[data-view]");
  for (var i = 0; i < tabs.length; i++) {
    if (tabs[i].getAttribute("data-view") === model.nav) {
      tabs[i].setAttribute("aria-current", "page");
    } else {
      tabs[i].removeAttribute("aria-current");
    }
  }
  var scope = document.getElementById("scope");
  if (scope) {
    scope.textContent = model.projects === null ? "" : "This machine \u00b7 " + plural(model.projects, "project", "projects");
    scope.hidden = model.projects === null;
  }
  document.title = model.title + " \u00b7 Routemark console";
  var host = document.getElementById("view");
  if (!host) {
    return;
  }
  var routeKey = model.route.name + ":" + nn(model.route.key);
  var shows = JSON.stringify(model.page);
  if (drawnFrom.page === shows && drawnFrom.route === routeKey) {
    return;
  }
  if (drawnFrom.route === routeKey && readerIsSelecting(host)) {
    return;
  }
  var focused = document.activeElement && host.contains(document.activeElement)
      ? document.activeElement.getAttribute("data-focus") : null;
  var nodes = [];
  var drawn = pageNodes(model.page);
  for (var n = 0; n < drawn.length; n++) {
    if (drawn[n]) {
      nodes.push(drawn[n]);
    }
  }
  host.replaceChildren.apply(host, nodes);
  drawnFrom.page = shows;
  drawnFrom.route = routeKey;
  if (focused) {
    var again = host.querySelectorAll("[data-focus]");
    for (var f = 0; f < again.length; f++) {
      if (again[f].getAttribute("data-focus") === focused) {
        again[f].focus({preventScroll: true});
        break;
      }
    }
  }
}

// ================================================================ reading the documents

if (typeof document !== "undefined") {
  (function () {
    var fixture = typeof window !== "undefined" && isObject(window.ROUTEMARK_FIXTURE) ? window.ROUTEMARK_FIXTURE : null;
    var lastLooked = null;
    try {
      lastLooked = readLastLooked(document.cookie);
    } catch (error) {
      lastLooked = null;
    }
    // The server's own time of the last `/api/attention` that loaded and was drawn: "last looked" is
    // written with it and nothing else, never the browser's clock and never before one has loaded.
    var shownAt = null;
    var documents = {runs: null, attention: null, report: null, disk: null, run: Object.create(null), fixture: fixture !== null};
    var failed = {runs: false, attention: false, report: false, disk: false};
    var loadedAt = null;
    var attentionAt = null;
    var route = parseRoute(location.hash);

    var mark = document.getElementById("mark");
    if (mark) {
      mark.replaceChildren(logoNode(32));
    }
    var tabs = document.querySelectorAll(".tabbar a[data-view]");
    for (var t = 0; t < tabs.length; t++) {
      tabs[t].insertBefore(iconNode(tabs[t].getAttribute("data-view")), tabs[t].firstChild);
    }

    // The theme: System, Light or Dark, set on the root element and kept in a cookie.
    var theme = "system";
    try {
      theme = readTheme(document.cookie);
    } catch (error) {
      theme = "system";
    }
    function showTheme() {
      if (theme === "system") {
        document.documentElement.removeAttribute("data-theme");
      } else {
        document.documentElement.setAttribute("data-theme", theme);
      }
      var button = document.getElementById("theme");
      if (button) {
        button.replaceChildren(iconNode(theme), el("span", "theme-word", THEME_WORDS[theme]));
        button.setAttribute("aria-label", "Theme: " + THEME_WORDS[theme] + ". Changes to " + THEME_WORDS[nextTheme(theme)] + ".");
        button.setAttribute("title", "Theme: " + THEME_WORDS[theme]);
      }
    }
    showTheme();
    var themeButton = document.getElementById("theme");
    if (themeButton) {
      themeButton.addEventListener("click", function () {
        theme = nextTheme(theme);
        showTheme();
        try {
          document.cookie = themeCookie(theme);
        } catch (error) {
          return;
        }
      });
    }

    function sayLooked() {
      if (shownAt !== null && fixture === null) {
        try {
          document.cookie = lastLookedCookie(shownAt);
        } catch (error) {
          return;
        }
      }
    }
    document.addEventListener("visibilitychange", function () {
      if (document.hidden) {
        sayLooked();
      }
    });

    function now() {
      var attention = documents.attention;
      if (attention && typeof attention.now === "string" && !isNaN(Date.parse(attention.now))) {
        if (fixture !== null || attentionAt === null) {
          return attention.now;
        }
        return new Date(Date.parse(attention.now) + (Date.now() - attentionAt)).toISOString();
      }
      return new Date().toISOString();
    }

    function sayEnded() {
      var ended = document.getElementById("ended");
      var any = failed.runs || failed.attention || failed.report || failed.disk;
      if (ended) {
        ended.textContent = any ? ENDED_LINE : "";
        ended.hidden = !any;
      }
      sayStatus();
    }

    function sayStatus() {
      var status = document.getElementById("status-text");
      var dot = document.getElementById("status-dot");
      if (!status || !dot) {
        return;
      }
      var any = failed.runs || failed.attention || failed.report || failed.disk;
      var words;
      var tone;
      if (any) {
        words = "Not reading: the console has ended";
        tone = "failed";
      } else if (fixture !== null && documents.attention) {
        var asOf = moment(documents.attention.now);
        words = "Example records" + (asOf ? " \u00b7 as of " + asOf.date + " " + MONTHS[asOf.month - 1] + ", " + asOf.clock : "");
        tone = "merged";
      } else if (loadedAt !== null) {
        var ago = Math.max(0, Math.round((Date.now() - loadedAt) / 1000));
        words = "Reading records \u00b7 updated " + (ago < 2 ? "just now" : roughly(ago) + " ago");
        tone = "merged";
      } else {
        words = READING;
        tone = "quiet";
      }
      status.textContent = words;
      dot.setAttribute("class", "status-dot tone-bg-" + tone);
      var foot = document.getElementById("foot-status");
      var footDot = document.getElementById("foot-dot");
      if (foot && footDot) {
        foot.textContent = words;
        footDot.setAttribute("class", "status-dot tone-bg-" + tone);
      }
    }

    function redraw() {
      draw(view(documents, lastLooked, now(), {route: route}));
    }

    function loadRun(id) {
      if (has(documents.run, id)) {
        return;
      }
      if (fixture !== null) {
        documents.run[id] = runFromFixture(fixture.run_proposed, id);
        return;
      }
      documents.run[id] = undefined;
      fetch("/api/run/" + encodeURIComponent(id), {cache: "no-store", credentials: "same-origin"}).then(function (response) {
        return response.ok ? response.json() : null;
      }).then(function (doc) {
        documents.run[id] = isObject(doc) ? doc : null;
        redraw();
      }).catch(function () {
        documents.run[id] = null;
        redraw();
      });
    }

    function load(name) {
      fetch("/api/" + name, {cache: "no-store", credentials: "same-origin"}).then(function (response) {
        if (!response.ok) {
          throw new Error("the console did not answer");
        }
        return response.json();
      }).then(function (doc) {
        documents[name] = doc;
        failed[name] = false;
        loadedAt = Date.now();
        if (name === "attention") {
          attentionAt = loadedAt;
        }
        sayEnded();
        redraw();
        if (name === "attention" && doc && typeof doc.now === "string" && !isNaN(Date.parse(doc.now))) {
          shownAt = doc.now;
          sayLooked();
        }
      }).catch(function () {
        failed[name] = true;
        sayEnded();
      });
    }

    function loadWatching() {
      load("runs");
      load("attention");
    }

    function loadCounts() {
      load("report");
      load("disk");
      if (route.name === "run" && route.key && has(documents.run, route.key) && isObject(documents.run[route.key])) {
        delete documents.run[route.key];
        loadRun(route.key);
      }
    }

    window.addEventListener("hashchange", function () {
      route = parseRoute(location.hash);
      if (route.name === "run" && route.key) {
        loadRun(route.key);
      }
      redraw();
      window.scrollTo(0, 0);
      var host = document.getElementById("view");
      if (host) {
        host.focus({preventScroll: true});
      }
    });

    if (route.name === "run" && route.key) {
      loadRun(route.key);
    }
    if (fixture !== null) {
      documents.attention = isObject(fixture.attention) ? fixture.attention : null;
      documents.runs = isObject(fixture.runs) ? fixture.runs : null;
      documents.report = isObject(fixture.report) ? fixture.report : null;
      documents.disk = Array.isArray(fixture.disk) ? fixture.disk : null;
      sayEnded();
      redraw();
      return;
    }
    redraw();
    loadWatching();
    loadCounts();
    setInterval(loadWatching, WATCH_EVERY_MS);
    setInterval(loadCounts, COUNT_EVERY_MS);
    setInterval(sayStatus, 1000);
  })();
}

// A proposed run document, found under any of the runs of its chain.
function runFromFixture(proposed, id) {
  proposed = obj(proposed);
  for (var key in proposed) {
    var doc = obj(proposed[key]);
    if (doc.task_run === id) {
      return doc;
    }
    var attempts = list(doc.attempts);
    for (var i = 0; i < attempts.length; i++) {
      if (obj(attempts[i]).run === id) {
        return doc;
      }
    }
  }
  return null;
}

if (typeof module !== "undefined") {
  module.exports = {
    view: view, draw: draw, parseRoute: parseRoute, readLastLooked: readLastLooked,
    lastLookedCookie: lastLookedCookie, readTheme: readTheme, themeCookie: themeCookie, nextTheme: nextTheme,
    runFromFixture: runFromFixture, targetOf: targetOf,
    tokensShort: tokensShort, roughly: roughly, exactly: exactly, niceScale: niceScale,
    attemptsSplit: attemptsSplit, whichTree: whichTree, emptyQuestion: emptyQuestion,
    ENDED_LINE: ENDED_LINE, IN_PERSON: IN_PERSON, CONTROLLER: CONTROLLER, NOTHING_WAITING: NOTHING_WAITING,
    NOTHING_RUNNING: NOTHING_RUNNING, READING: READING, COPY_FAILED: COPY_FAILED
  };
}
