// The Routemark console's page.
//
// It reads four documents the console serves: /api/attention, /api/runs, /api/report and /api/disk.
// A run's own view also asks for /api/run/<id>, and says plainly when the console has no such document
// or does not give it. The This machine section also asks for /api/machine, what each harness and each
// Controller's command answered, only while the address is in the section, and says plainly while it is
// being asked and when it does not come. Its Skills pages ask for /api/skills, the skills in Routemark's home
// and the Controllers each is linked into, and one skill's own page for /api/skill/<where>/<name>, that
// skill's files as their lines, which the page draws as rich text by building every element itself.
// The page holds nothing of its own and runs nothing. Every action is a command
// shown filled in, with whose it is to run and a Copy button. Every figure is a fact from a document; a
// cause is the Controller's, and the page says so. A skill is never changed from the page: in place of
// that it shows the words to say to the Controller, who changes it with the user.
//
// The shape of this file: the words; pure functions from the documents to a view model (`view` and
// the helpers under it: plain data, testable in Node with no DOM); `draw`, which puts a view model on
// the page as text, with createElement, createElementNS and createTextNode only; the loop that reads
// the documents. Lists are shown in the order the documents give them: nothing here reorders a list.
// The whole file is one function, called once, so it leaves no name on the page's global object (B14).

(function () {
"use strict";

// ================================================================ words

// B15: the ended line said its command between backticks, and it could not be copied.
var ENDED_LINE = "The console has ended, or cannot be reached. Start it again in a terminal:";
var ENDED_COMMAND = "routemark console";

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
var NO_FIGURE = "No merged task has a figure for what the delegate spent.";
var RUN_DOCUMENT_ASKING = "Asking the console for this run's own document\u2026";
var RUN_DOCUMENT_NONE = "The console has no document for this run: it answered that there is no such run. " +
  "What follows is what the other documents say.";
var RUN_DOCUMENT_FAILED = "The console did not give this run's own document. What follows is what the other " +
  "documents say.";
// A question longer than the ask folder's cap is cut, as `progress.question_said` says it (B8).
var QUESTION_CAP_KIB = 16;
// What is said of a question nobody has answered on a run that is still going. The founder's words,
// agreed 2026-10-09, held here once and said in both places a question is shown.
// A delegate waits for its answer for a time and then goes on (a real run that day: twice, about 100
// seconds each), and nothing the page reads says whether it has stopped waiting.
var MAY_STILL_BE_WAITING = "The run is still going; the delegate may still be waiting for the answer.";
var AS_ATTRIBUTED = "as your Controller attributed it";
// The report build (ROU-107; FIX-6, MEAS-1 and MEAS-4 as the founder reworded them on 2026-10-15, from his 1 A to
// 4 A of 2026-10-08). An attempt whose own review said fail is sent back, not a failure: counted, and attributed,
// on a line of its own. The overrides a merge record keeps are stated, none called a defect, outside the share.
var SENT_BACK = "Sent back by review";
var OVERRIDES_NOTE = "Stated, not counted as defects, and outside the share.";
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

// As `routemark runs` says it.
var ALIVE = {
  "alive": "Its process is alive.",
  "not alive": "Its process is not alive.",
  "cannot tell": "Whether its process is still going: cannot tell (this machine would not say)."
};

var VIEW_TITLES = {overview: "Overview", waiting: "Waiting on you", runs: "Runs", run: "Run",
                   projects: "Projects", project: "Project", delegates: "Delegates",
                   delegate: "Delegate", controllers: "Controllers", skills: "Skills", skill: "Skill",
                   machine: "This machine", missing: "Not found"};
// The four views of the navigation (the founder, 2026-10-07: Overview, This machine, Projects, Runs). This
// machine is a section: its overview, Delegates, Controllers and Skills. A delegate's own page belongs to
// Delegates, and one skill's own page to Skills.
var NAV_OF = {overview: "overview", runs: "runs", run: "runs", projects: "projects",
              project: "projects", machine: "machine", delegates: "machine", delegate: "machine",
              controllers: "machine", skills: "machine", skill: "machine"};
var SUB_OF = {machine: "machine", delegates: "delegates", delegate: "delegates", controllers: "controllers",
              skills: "skills", skill: "skills"};

var WATCH_EVERY_MS = 5000;
var COUNT_EVERY_MS = 60000;
// What the harnesses answered is asked for again only when the page's answer is older than this.
var MACHINE_FRESH_MS = 60000;
// And so are the list of skills, and one skill's own files when its page is opened. (While that page stays
// open, the once-a-minute poll asks for them again, as it does an open run's document.)
var SKILLS_FRESH_MS = 60000;
var COPIED_FOR_MS = 2000;
var FINISHED_FIRST = 10;
var DAYS_AT_LEAST = 7;
var DAYS_AT_MOST = 31;
var PIPS_AT_MOST = 12;

var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
var NUMBER_WORDS = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"];
// The headline (MEAS-7 as the founder reworded it on 2026-10-01, ROU-87 headline C) and, beneath it, the
// delegate's figure, as the delegate's. The headline is named by the Controller it was read from, as the
// report names it in `headline.whose` ("Claude's", "Codex's", "your Controllers'"; the founder, 2026-10-01,
// the walks, A); where the report names none, it is "your Controller's".
var NO_CONTROLLER = "your Controller";
var NO_CONTROLLER_NAMED = NO_CONTROLLER + "'s";
var PER_MERGED_TASK = " own cost of delegating per merged task";
var CLAUDE_USAGE = sentence(NO_CONTROLLER_NAMED) + PER_MERGED_TASK;
// The figure is the delegation itself, the loop's mean (MEAS-7 as reworded on 2026-10-21), where every counted task
// has one, said as `report` says it (the words round of 2026-10-22, ROU-196): its exact line and its cache reads,
// which are over each task's whole window, on the overview's card and on the Controllers page alike.
var THE_DELEGATION_ITSELF = " fresh tokens per task: the delegation itself (input, output and cache writes)";
var OVER_THE_WINDOW = " per task, are beside the figure, never in it, over each task's whole window.";
var DELEGATES_TOKENS = "The delegate's tokens on those tasks";
// What the delegate spent, said in order (the founder, 2026-10-01: the run page's tile "not very clear"): the
// figure, and that it is the harness's own count. The Controller's own estimate (`--estimate`) is on every
// record and in every document the page reads (`controller_estimate`) and is shown nowhere (the founder,
// 2026-10-07, 6b A; 2026-10-08, 2 A): the delegate's tokens stand under the headline as a plain fact set
// against nothing.
var HARNESS_COUNT = "Tokens, as the delegate's own harness counted them.";
var MERGED_ONLY = "counted on merged tasks only";
var CLAUDE_NOT_SERVED = "The report the console served carries no reading of your Controller's own cost of " +
  "delegating.";
var CLAUDE_APPROXIMATE = "Approximate: part of it is an equal share of turns that two or several tasks' windows " +
  "held, or was read over a whole window from a Codex session.";
// `measure.CODEX_EACH`'s words: said whole where every figure was read from a Codex session, and alone where
// the headline's split by Controller has a Codex part (a mixed reading, as `report` says it).
var CODEX_EACH = "Only the Codex session each names, with the worker sessions spawned from it, is read: a Codex " +
  "session Routemark cannot tie to one of them is in none of them.";
var CLAUDE_WHOLE_WINDOW = "Read from a Codex session over whole windows: its turns are not split between tasks. " +
  CODEX_EACH;
// The headline's notes are under one line the reader opens (the founder, 2026-10-09, of 24 notes of two
// lines each on the card: "we were supposed to keep dashboard as important figures only and then drill
// down"). That line's names are the only new words: this one where there are caveats alone, and
// `notesLabel`'s where tasks with no figure say why, which ends in the second only where a caveat is under
// the line as well.
var HOW_COUNTED = "How the figure is counted";
var AND_HOW_COUNTED = ", and how the figure is counted";
var NO_BASELINE = "No direct work has been measured on this machine yet, so nothing measured stands beside it.";
// Under a window the baseline is the direct work that ended in its days (MEAS-10): none there is not none
// measured on the machine (the founder's yes to the words sheet, 2026-12-08).
var NO_BASELINE_IN_DAYS = "No direct work ended in these days, so nothing measured stands beside it.";
// How a task's window opened, as `measure.by_task` names it.
var WINDOW_OPENED = {contract: "at the turn that wrote its contract", began: "at --began",
                     started: "at its first attempt's start"};
var IN_FLIGHT_WORDS = " in flight, not counted";
var CLEAN_UP = "routemark clean-up";
// What `routemark clean-up` does, as cli.py says it: it takes back what a merged or abandoned attempt left in
// its working area, and the run records stay, so the figure beside it (records and working areas) never
// falls to nothing.
var CLEAN_UP_TAKES = CLEAN_UP + " takes back what a merged or abandoned attempt left in its working area; " +
  "the run records stay.";
var CLEAN_UP_SAID = "The figures count the run records and the working areas. " + CLEAN_UP_TAKES +
  " Nothing of a run that is neither merged nor abandoned is touched.";
var CLEAN_UP_NOTE = CLEAN_UP_TAKES;
var MID = " \u00b7 ";
// The This machine section asks the console what each harness and each Controller's command answers (CON-1
// as the founder reworded it on 2026-10-07). That takes seconds, so the section says it is being asked, and
// says so when no answer came; either way it shows what the records hold meanwhile.
var MACHINE_ASKING = "Asking each harness for its version and the models it lists, and each Controller's command " +
  "for its version. This takes a few seconds; what the records say is shown meanwhile.";
var MACHINE_FAILED = "The console did not answer when asked what this machine's harnesses list and which versions " +
  "its Controllers' commands answer. What follows is what the records say. Reload the page to ask again.";
// The one limit of a Controller's two versions, said once on a page (the founder, 2026-10-07).
var DESKTOP_LIMIT = "A desktop app carries its own copy, which Routemark cannot ask: an update of the app shows " +
  "here after its next task.";
var USED_UNREAD = "What this machine has used could not be read.";
// The Skills pages (CON-1's skills clauses, the founder's Skills sitting of 2026-10-07). A skill is "shipped
// with Routemark" or "made on this machine"; one made here that adds to a shipped skill is "an addition".
// Nothing on the page changes a skill (his words: "we recommend them to work with your controller that can
// assess the impact of your requested changes and then you both can decide final shape"): in place of that
// the page shows words to say to the Controller, each ending in a colon for the user to finish and carrying
// no blank. They are neither the user's command nor the Controller's, so they are never drawn as a command.
var SKILLS_ASKING = "Reading the skills in Routemark's home…";
var SKILLS_FAILED = "The console did not answer when asked for this machine's skills. Reload the page to ask again.";
var SKILLS_NOT_COPIED = "Routemark's skills are not in its home on this machine yet.";
// What `routemark skills install` does, said beside it wherever the page offers it.
var INSTALL_DOES = "This command brings Routemark's copy of its skills up to this version, shows what it would " +
  "link, and links nothing without your yes.";
var SKILL_ASKING = "Reading this skill's files…";
var SKILL_FAILED = "The console did not give this skill's files. The page asks again within a minute.";
var SKILL_FILE = "SKILL.md";
// The shipped skill a Controller follows to write or change a skill with the user.
var SKILL_BUILDING = "routemark-skill-building";
var SAY_LABEL = "Say this to your Controller, and finish it in your own words";
var SAY_BESIDE = "Your Controller weighs the change against the shipped skill and the guarantees, and nothing " +
  "is linked without your yes.";
var SAY_COPY_FAILED = "This browser would not copy. The words are selected: press ⌘C.";
// How a link's state is toned: a link that is there is plain, one the user's yes would make is the reader's
// to move, and anything else is quiet.
var LINK_TONE = {"linked": "neutral", "not linked": "waiting"};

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

// OBS-9: what a run's Controller was told through the wake, in the server's own sentences (`wake.told_said`):
// shown one click down, on the running row in full and on a waiting run's own page. Null is no wake.
function toldLines(told) {
  return list(told).filter(function (line) { return typeof line === "string" && line !== ""; });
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

// A name from a document the page did not write: the text it is, a number as its digits, and anything else
// (nothing, a list, an object) said as not recorded, never drawn as whatever it turns into.
function word(value) {
  return text(value) !== null ? value : isNumber(value) ? String(value) : "not recorded";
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

// The name each project is shown by: its last folder, and the folders above it only where two projects
// the page shows share that (the founder's decision 1 of 2026-10-03, evening, A: "the name stays the
// last folder, and the parent folder is printed beside it wherever two projects share a name"). Where
// the parent folders are the same too, the same rule one folder further up; where nothing short tells
// two apart, because one path is the end of the other, the full path. `report.py`'s `_project_names` says
// the same names on the report's lines.
function projectNames(paths) {
  var folders = Object.create(null);
  var i;
  for (i = 0; i < paths.length; i++) {
    folders[paths[i]] = paths[i].split("/").filter(function (part) { return part !== ""; });
  }
  function end(path, depth) {
    return folders[path].slice(Math.max(0, folders[path].length - depth)).join("/");
  }
  var names = Object.create(null);
  for (i = 0; i < paths.length; i++) {
    var path = paths[i];
    var depth = 1;
    for (;;) {
      var shared = false;
      for (var j = 0; j < paths.length && !shared; j++) {
        shared = paths[j] !== path && end(paths[j], depth) === end(path, depth);
      }
      if (!shared || depth > folders[path].length) {
        break;
      }
      depth += 1;
    }
    names[path] = depth > folders[path].length ? path : depth === 1 ? lastSegment(path) : end(path, depth);
  }
  return names;
}

// Every project the page may name: the projects it lists (`projectIndex`) and every other project an
// entry it shows carries, a task, something waiting, a run's own document.
function projectPaths(ctx) {
  var paths = [];
  var seen = Object.create(null);
  function take(rows) {
    for (var i = 0; i < rows.length; i++) {
      var path = obj(rows[i]).project;
      if (typeof path === "string" && !seen[path]) {
        seen[path] = true;
        paths.push(path);
      }
    }
  }
  take(ctx.projects.list.map(function (ref) { return {project: ref.path}; }));
  take(ctx.wholeTasks);
  var a = ctx.attention || {};
  take(list(a.asking));
  take(list(a.credential_findings));
  take(list(a.review));
  take(list(a.branch_moved));
  var r = ctx.runs || {};
  take(list(r.live_together));
  take(list(r.waiting_for_a_decision));
  for (var id in ctx.runDocuments) {
    if (has(ctx.runDocuments, id)) {
      take([ctx.runDocuments[id]]);
    }
  }
  return paths;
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

// The charter's share as the report prints it, to one decimal (`report._said_attempts`): 1 of 9 is "11.1%", so
// a share just under the target never reads as the target itself.
function shareWords(share) {
  return oneDecimalHalfEven(share * 100) + "%";
}

function countOf(value) {
  return isNumber(value) ? value : 0;
}

function oneDecimal(value) {
  return isNumber(value) ? value.toFixed(1) : null;
}

// ================================================================ durations and times

// Python's own rounding of a float to a whole number: half to even (B12).
function wholeHalfEven(x) {
  var floor = Math.floor(x);
  var diff = x - floor;
  if (diff > 0.5) {
    return floor + 1;
  }
  if (diff < 0.5) {
    return floor;
  }
  return floor % 2 === 0 ? floor : floor + 1;
}

// Python's `f"{x:.1f}"`: the exact binary value rounded, a tie to the even digit. A tie at one decimal
// is only ever an odd number of quarters (2.25, 0.75), which `toFixed` rounds up.
function oneDecimalHalfEven(x) {
  var quarters = x * 4;
  if (quarters === Math.floor(quarters) && Math.abs(quarters) % 2 === 1) {
    var tenths = Math.floor(x * 10);
    return ((tenths % 2 === 0 ? tenths : tenths + 1) / 10).toFixed(1);
  }
  return x.toFixed(1);
}

// How long, exactly as the command line says it (`progress._how_long`): "42s", "8 min", "2.2 hours".
function howLong(seconds) {
  if (!isNumber(seconds) || seconds < 0) {
    return null;
  }
  if (seconds < 90) {
    return wholeHalfEven(seconds) + "s";
  }
  if (seconds < 5400) {
    return wholeHalfEven(seconds / 60) + " min";
  }
  return oneDecimalHalfEven(seconds / 3600) + " hours";
}

// An age the command line does not print: its words, and days beyond two of them.
function roughly(seconds) {
  if (isNumber(seconds) && seconds >= 172800) {
    return wholeHalfEven(seconds / 86400) + " days";
  }
  return howLong(seconds);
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

// A time the records give, as milliseconds, or NaN. Only a full time with its offset is read: one
// without is never taken as the browser's own local time (B13).
var A_TIME = /^\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:?\d\d)$/i;

function timeOf(iso) {
  return typeof iso === "string" && A_TIME.test(iso) ? Date.parse(iso) : NaN;
}

// One time, in the reader's time zone (or the zone given): its calendar day and its clock.
function moment(iso, zone) {
  var at = timeOf(iso);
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
  var at = timeOf(iso);
  if (isNaN(at) || isNaN(ctx.nowT)) {
    return null;
  }
  return Math.max(0, (ctx.nowT - at) / 1000);
}

// ================================================================ the address bar

// A view is named by a bare token after the #: overview, waiting, runs, projects, machine and its three
// pages, delegates, controllers and skills; run-<id>, project-<key>, delegate-<provider>~<model>,
// waiting-<key>; one skill, skill-<where>~<name>, where it lives being shipped or own; and the overview
// narrowed to one delegate, overview~<provider>~<model>. A skill's name in an address is the name the console
// gives a skill's text at, by the console's own rule (`console.A_SKILL_NAME`): letters, digits, dot, dash and
// underscore, at most 80 of them, not starting with a dot. So the page gives no address the console answers
// with "no such skill" for a skill it lists.
var SKILL_KEY = /^(shipped|own)~([A-Za-z0-9_-][A-Za-z0-9._-]{0,79})$/;

function parseRoute(hash) {
  var token = typeof hash === "string" ? hash.replace(/^#/, "") : "";
  if (token === "") {
    return {name: "overview", key: null};
  }
  if (!BARE.test(token)) {
    return {name: "missing", key: null};
  }
  if (has(VIEW_TITLES, token) && token !== "run" && token !== "project" && token !== "delegate" &&
      token !== "skill" && token !== "missing") {
    return {name: token, key: null};
  }
  var narrowed = /^overview~(.+)$/.exec(token);
  if (narrowed) {
    return {name: "overview", key: narrowed[1]};
  }
  var found = /^(run|project|delegate|waiting|skill)-(.+)$/.exec(token);
  if (found && (found[1] !== "skill" || SKILL_KEY.test(found[2]))) {
    return {name: found[1], key: found[2]};
  }
  return {name: "missing", key: token};
}

// ================================================================ the window of days (MEAS-10, CON-1)

// The figures over finished tasks can be narrowed to a window of days. The page turns the reader's choice into
// two days and asks the console for the report over them (`/api/report?from=DAY&to=DAY`, either or both): it
// never places a task in time itself, and every count in that document already rests on the window. The choice
// is kept in the page's address and nowhere else, after the view's own token: `#overview&window=this-month`, or
// `#projects&from=2026-11-01&to=2026-11-30`. The view's token is read exactly as `parseRoute` reads it, so an
// address with no window means what it always meant, and is the whole record. A preset is kept by its name, so
// it still means itself when the day changes; "today" is the local day of the machine the page runs on.
var PRESETS = ["this-month", "this-quarter", "year-to-date", "last-30-days", "last-60-days", "last-90-days"];
var LAST_DAYS = {"last-30-days": 30, "last-60-days": 60, "last-90-days": 90};
var WINDOW_OPTIONS = [
  {value: "whole", label: "The whole record"}, {value: "this-month", label: "This month"},
  {value: "this-quarter", label: "This quarter"}, {value: "year-to-date", label: "The year to date"},
  {value: "last-30-days", label: "The last 30 days"}, {value: "last-60-days", label: "The last 60 days"},
  {value: "last-90-days", label: "The last 90 days"}, {value: "days", label: "Days you choose"}
];
var WINDOW_LABEL = "Figures over";
var FIRST_DAY = "First day";
var LAST_DAY = "Last day";
var WINDOW_UNREADABLE = "The days in this address could not be read, so the figures are over the whole record.";
var WINDOW_BACKWARDS = "The first day is after the last day. Choose a first day on or before the last.";
var WINDOW_FAILED = "The figures for these days could not be read.";
var WINDOW_EMPTY = "No task closed in these days.";
// Said beside a figure over the whole record where figures over the window stand beside it.
var WHOLE_RECORD = "Whole record";
var A_DAY = /^(\d{4})-(\d\d)-(\d\d)$/;

// A calendar day written YYYY-MM-DD that is a real day: no 30 February, no thirteenth month.
function isDay(value) {
  var found = typeof value === "string" ? A_DAY.exec(value) : null;
  if (!found || Number(found[1]) < 1000) {
    return false;
  }
  var at = new Date(Date.UTC(Number(found[1]), Number(found[2]) - 1, Number(found[3])));
  return at.toISOString().slice(0, 10) === value;
}

// The machine's own local day of a moment.
function localDay(now) {
  return now.getFullYear() + "-" + pad(now.getMonth() + 1) + "-" + pad(now.getDate());
}

// A choice as its two days, {from, to}, either of which may be null; null for the whole record. A preset ends
// today, today included: this month from its first day, this quarter from the first day of January, April, July
// or October, the year to date from 1 January, the last N days the N local days ending today.
function daysOf(choice, now) {
  if (!isObject(choice)) {
    return null;
  }
  if (has(choice, "preset")) {
    if (PRESETS.indexOf(choice.preset) < 0 || !(now instanceof Date) || isNaN(now.getTime())) {
      return null;
    }
    var today = localDay(now);
    var year = today.slice(0, 4);
    var month = Number(today.slice(5, 7));
    var from = choice.preset === "this-month" ? today.slice(0, 8) + "01"
             : choice.preset === "this-quarter" ? year + "-" + pad(month - (month - 1) % 3) + "-01"
             : choice.preset === "year-to-date" ? year + "-01-01"
             : dayShift(today, -(LAST_DAYS[choice.preset] - 1));
    return {from: from, to: today};
  }
  var first = isDay(choice.from) ? choice.from : null;
  var last = isDay(choice.to) ? choice.to : null;
  return first === null && last === null ? null : {from: first, to: last};
}

// What follows the view's token in an address: one window, or nothing that can be read (null).
function choiceOf(tail) {
  var pairs = tail.split("&");
  var given = Object.create(null);
  for (var i = 0; i < pairs.length; i++) {
    var eq = pairs[i].indexOf("=");
    var key = eq < 1 ? "" : pairs[i].slice(0, eq);
    if ((key !== "window" && key !== "from" && key !== "to") || key in given) {
      return null;
    }
    given[key] = pairs[i].slice(eq + 1);
  }
  if ("window" in given) {
    return !("from" in given) && !("to" in given) && PRESETS.indexOf(given.window) >= 0
        ? {preset: given.window} : null;
  }
  var from = "from" in given ? given.from : null;
  var to = "to" in given ? given.to : null;
  if ((from !== null && !isDay(from)) || (to !== null && !isDay(to)) || (from !== null && to !== null && from > to)) {
    return null;
  }
  return {from: from, to: to};
}

// The address: the view, as `parseRoute` reads it; the view's token as written; the window chosen, or null for
// the whole record; and whether a window was written that cannot be read, which is then the whole record.
function parseAddress(hash) {
  var written = typeof hash === "string" ? hash.replace(/^#/, "") : "";
  var at = written.indexOf("&");
  if (at < 0) {
    return {route: parseRoute(hash), routeToken: written, choice: null, unreadable: false};
  }
  var token = written.slice(0, at);
  var choice = choiceOf(written.slice(at + 1));
  return {route: parseRoute("#" + token), routeToken: token, choice: choice, unreadable: choice === null};
}

function windowTail(choice) {
  if (!isObject(choice)) {
    return "";
  }
  if (has(choice, "preset")) {
    return "&window=" + choice.preset;
  }
  return (choice.from ? "&from=" + choice.from : "") + (choice.to ? "&to=" + choice.to : "");
}

function addressFor(routeToken, choice) {
  return "#" + routeToken + windowTail(choice);
}

// The window, in days: the one place it is worded.
function windowWords(days) {
  if (!isObject(days)) {
    return null;
  }
  var from = isDay(days.from) ? days.from : null;
  var to = isDay(days.to) ? days.to : null;
  function one(day, withYear) {
    var w = dayWords(day);
    return w.date + " " + w.month + (withYear ? " " + w.year : "");
  }
  if (from !== null && to !== null) {
    return from === to ? one(to, true) : one(from, from.slice(0, 4) !== to.slice(0, 4)) + " to " + one(to, true);
  }
  return from !== null ? "Since " + one(from, true) : to !== null ? "Up to " + one(to, true) : null;
}

// Whether a report document was read for exactly these days: one that says no window, or another, is not.
function windowMatches(doc, days) {
  if (!isObject(doc) || !isObject(doc.window) || !isObject(days)) {
    return false;
  }
  return doc.window.from === (days.from || null) && doc.window.to === (days.to || null);
}

// The views that give a figure from the report document. The others (what is waiting, a run's own page, the
// skills) are fed by other documents and say nothing of a window's counts.
var REPORT_VIEWS = ["overview", "runs", "projects", "project", "delegates", "delegate", "machine", "controllers"];

// The control's state: what is chosen, the two days of a choice of days, and the lines said beside it: an
// address whose window could not be read, a first day after the last, a window whose figures could not be read,
// and, on a view that gives figures from the report document, the two counts the window's document gives beside
// its figures, each only when it is not zero.
function windowBar(address, windowed, days, ui) {
  address = obj(address);
  ui = obj(ui);
  var choice = isObject(address.choice) ? address.choice : null;
  var preset = choice !== null && has(choice, "preset");
  var value = preset ? choice.preset : choice !== null || ui.days === true ? "days" : "whole";
  var lines = [];
  if (address.unreadable === true) {
    lines.push(WINDOW_UNREADABLE);
  }
  if (ui.backwards === true) {
    lines.push(WINDOW_BACKWARDS);
  }
  if (choice !== null && isObject(days)) {
    if (windowed === false) {
      lines.push(WINDOW_FAILED);
    } else if (windowMatches(windowed, days) && REPORT_VIEWS.indexOf(obj(address.route).name) >= 0) {
      var over = windowed.window;
      var open = over["open"];
      var none = over.no_closing_time;
      if (isNumber(open) && open > 0) {
        lines.push(plural(open, "task still open is", "tasks still open are") + " not counted in these days.");
      }
      if (isNumber(none) && none > 0) {
        lines.push(plural(none, "closed task has", "closed tasks have") + " no closing time on record and " +
                   (none === 1 ? "is" : "are") + " not counted in these days.");
      }
    }
  }
  return {options: WINDOW_OPTIONS, value: value, showDays: value === "days",
          from: choice !== null && !preset ? choice.from : null, to: choice !== null && !preset ? choice.to : null,
          lines: lines};
}

// Beside a figure from the report document, where a window is chosen: the window, in days. With none, nothing
// is added, and the view is what it was before there was a window.
function windowOn(model, ctx) {
  if (ctx.windowSaid !== null && isObject(model)) {
    model.window = ctx.windowSaid;
  }
  return model;
}

// Beside a figure over the whole record that stands beside figures over the window.
function wholeOn(model, ctx) {
  if (ctx.windowSaid !== null && isObject(model)) {
    model.window = WHOLE_RECORD;
  }
  return model;
}

// The window at the head of a sentence that gives a figure from the report document.
function windowLead(ctx) {
  return ctx.windowSaid === null ? "" : ctx.windowSaid + ": ";
}

// A sentence that gives a figure from the report document: as it is with no window; under one, with the window
// beside it, drawn at its head.
function factIn(ctx, words) {
  return ctx.windowSaid === null ? words : {window: ctx.windowSaid, text: words};
}

// A sentence that gives a figure over the whole record, such as the machine's own, which no window narrows: as it
// is with no window; under one, with "Whole record" at its head.
function wholeIn(ctx, words) {
  return ctx.windowSaid === null ? words : {window: WHOLE_RECORD, text: words};
}

// Under a window, a figure's "nothing yet" is said of the window's days.
function emptyIn(ctx, words) {
  return ctx.windowSaid === null ? words : WINDOW_EMPTY;
}

// ================================================================ what the documents hold, indexed

function context(documents, lastLooked, now, options) {
  var d = obj(documents);
  options = obj(options);
  // The whole record is `/api/report` as the console serves it with no window: a document that says a window
  // is not it. Under a window, the report the figures come from is the window's own document, and only when it
  // was read for exactly the days asked: until then the figures are being read, never the whole record's under
  // the window's name. Which project and which delegate an address names, and one run's own view, read the
  // whole record, so an address means the same thing under any window.
  var days = isObject(options.window) ? daysOf({from: options.window.from, to: options.window.to}) : null;
  var whole = isObject(d.report) && !has(d.report, "window") ? d.report : null;
  var ctx = {
    attention: isObject(d.attention) ? d.attention : null,
    runs: isObject(d.runs) ? d.runs : null,
    report: days === null ? whole : windowMatches(d.windowed, days) ? d.windowed : null,
    whole: whole,
    window: days,
    windowSaid: days === null ? null : windowWords(days),
    disk: Array.isArray(d.disk) ? d.disk : null,
    runDocuments: isObject(d.run) ? d.run : {},
    // What the harnesses and the Controllers' commands answered (`/api/machine`): the document; `false`
    // when the console did not give it; anything else while it is being asked for.
    machine: isObject(d.machine) ? d.machine : null,
    machineFailed: d.machine === false,
    // The skills in Routemark's home (`/api/skills`), held the same way; and each skill's own files
    // (`/api/skill/<where>/<name>`), by its key, held as a run's own document is.
    skills: isObject(d.skills) ? d.skills : null,
    skillsFailed: d.skills === false,
    skillDocuments: isObject(d.skill) ? d.skill : {},
    zone: text(options.zone) || undefined,
    now: typeof now === "string" ? now : null,
    lastLooked: typeof lastLooked === "string" ? lastLooked : null
  };
  ctx.nowT = timeOf(ctx.now);
  ctx.today = moment(ctx.now, ctx.zone);
  var delegated = ctx.report ? obj(ctx.report.delegated) : {};
  ctx.tasks = list(delegated.tasks);
  ctx.wholeTasks = ctx.whole ? list(obj(ctx.whole.delegated).tasks) : [];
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
  for (i = 0; i < ctx.wholeTasks.length; i++) {
    var task = obj(ctx.wholeTasks[i]);
    if (typeof task.run === "string" && !ctx.taskByRun[task.run]) {
      ctx.taskByRun[task.run] = task;
    }
  }
  // What this machine sends the queues of the connected organisations of its runs, by run: the lines the
  // service has confirmed as they stand (`queues_show`), then the ones it has not (`queues_unconfirmed`).
  // Which list a line came from is kept beside it: one from the second is never said as shown.
  ctx.queuedByRun = Object.create(null);
  var queues = [[ctx.attention ? list(ctx.attention.queues_show) : [], true],
                [ctx.attention ? list(ctx.attention.queues_unconfirmed) : [], false]];
  for (var q = 0; q < queues.length; q++) {
    for (i = 0; i < queues[q][0].length; i++) {
      var shown = obj(queues[q][0][i]);
      if (typeof shown.run === "string") {
        if (!ctx.queuedByRun[shown.run]) {
          ctx.queuedByRun[shown.run] = [];
        }
        ctx.queuedByRun[shown.run].push({facts: shown, mayBeConfirmed: queues[q][1]});
      }
    }
  }
  ctx.projects = projectIndex(ctx);
  ctx.projectNames = projectNames(projectPaths(ctx));
  for (i = 0; i < ctx.projects.list.length; i++) {
    ctx.projects.list[i].name = ctx.projectNames[ctx.projects.list[i].path];
  }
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
  var reported = ctx.whole ? list(ctx.whole.projects) : [];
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
  return {path: nn(path), key: null, name: typeof path === "string"
          ? (ctx.projectNames[path] || lastSegment(path)) : nn(path)};
}

// The level (DELEG-4) is a fourth name, added only where one was given: a row with none is named as before.
function delegateName(row) {
  row = obj(row);
  return nn(row.harness) + "|" + nn(row.provider) + "|" + nn(row.model) + (text(row.effort) ? "|" + row.effort : "");
}

// A delegate is a harness, provider and model, and its level where one was given, keyed <provider>~<model>
// and ~<level> after it where there is one; the harness is added only when two harnesses ran the same model.
function delegateIndex(ctx) {
  var rows = [];
  var seen = Object.create(null);
  function take(row) {
    var name = delegateName(row);
    if (!seen[name]) {
      seen[name] = true;
      rows.push({harness: obj(row).harness, provider: obj(row).provider, model: obj(row).model,
                 effort: text(obj(row).effort) ? obj(row).effort : null});
    }
  }
  var i;
  var track = ctx.whole ? list(obj(ctx.whole.track_record).by_delegate) : [];
  for (i = 0; i < track.length; i++) {
    take(track[i]);
  }
  var used = ctx.attention ? list(ctx.attention.used) : [];
  for (i = 0; i < used.length; i++) {
    take(used[i]);
  }
  for (i = 0; i < ctx.wholeTasks.length; i++) {
    take(ctx.wholeTasks[i]);
  }
  var index = {list: [], byName: Object.create(null), byKey: Object.create(null)};
  for (i = 0; i < rows.length; i++) {
    var base = bareToken(nn(rows[i].provider)) + "~" + bareToken(nn(rows[i].model))
             + (rows[i].effort ? "~" + bareToken(rows[i].effort) : "");
    var key = base;
    if (index.byKey[key]) {
      key = base + "~" + bareToken(nn(rows[i].harness));
    }
    for (var n = 2; index.byKey[key]; n++) {
      key = base + "~" + n;
    }
    var ref = {harness: rows[i].harness, provider: rows[i].provider, model: rows[i].model, effort: rows[i].effort,
               key: key};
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

// Whose an entry's command is, from the entry's own `whose` alone: "person", "controller" or null.
function whoseOf(said) {
  return typeof said === "string" && has(WHOSE_SAID, said) ? WHOSE_SAID[said] : null;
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

// What this machine knows of an organisation's queue and a run (TEAM-15: a person sees on their own console
// everything the queue says about them): one line for each entry of `queues_show` or `queues_unconfirmed`
// that names the run, with the six facts as this machine sends them and nothing worked out from them. A
// fact that was sent as nothing is said as not recorded. The page says a queue SHOWS a run only of an
// entry of `queues_show` that carries when the service confirmed it, as a time the page can read; of
// every other entry it says the run is in what this machine sends that queue and that the service has not
// confirmed it, and never that the queue shows it (TEAM-1: what is eligible to send "is not an
// acknowledgement that the service has received it"). The words are held here and nowhere else.
var QUEUE_WAITS_ON = {review: "a review", answer: "an answer"};

function queueFacts(shown, ctx) {
  return "run " + word(shown.run) + ", project " + word(shown.project) + ", person " +
         word(obj(shown.person).name) + ", Controller " + word(shown.controller) + ", waiting on " +
         (has(QUEUE_WAITS_ON, shown.waits_on) ? QUEUE_WAITS_ON[shown.waits_on] : word(shown.waits_on)) +
         ", since " + (typeof shown.since === "string" ? stamp(shown.since, ctx) : "not recorded");
}

function queueLine(shown, mayBeConfirmed, ctx) {
  shown = obj(shown);
  if (mayBeConfirmed === true && typeof shown.confirmed === "string" && moment(shown.confirmed, ctx.zone)) {
    return "The queue of " + word(shown.organisation) + " shows this run. This machine sent it six facts: " +
           queueFacts(shown, ctx) + ". The service confirmed them " + stamp(shown.confirmed, ctx) + ".";
  }
  return "This run is in what this machine sends the queue of " + word(shown.organisation) + ", six facts: " +
         queueFacts(shown, ctx) + ". The service has not confirmed it yet.";
}

function queueLines(ctx, run) {
  var lines = [];
  var shown = typeof run === "string" && ctx.queuedByRun[run] ? ctx.queuedByRun[run] : [];
  for (var i = 0; i < shown.length; i++) {
    lines.push(queueLine(shown[i].facts, shown[i].mayBeConfirmed, ctx));
  }
  return lines;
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
    // A passed run that is also a credential or a moved-branch entry is said there, whose command is the
    // exact one its merge needs (a clearing in person, or the merge that catches up): not twice.
    var saidElsewhere = Object.create(null);
    var elsewhere = list(a.credential_findings).concat(list(a.branch_moved));
    for (i = 0; i < elsewhere.length; i++) {
      if (typeof obj(elsewhere[i]).run === "string") {
        saidElsewhere[obj(elsewhere[i]).run] = true;
      }
    }
    var reviews = list(a.review);
    for (i = 0; i < reviews.length; i++) {
      var r = obj(reviews[i]);
      if (reviewPassed(r) && typeof r.run === "string" && saidElsewhere[r.run] === true) {
        continue;
      }
      add("review", "review~" + bareToken(nn(r.run)), reviews[i]);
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

// A review entry whose working copy went with a later attempt of its chain (`runs.for_a_decision`):
// both its review and its waiver commands are null, its fact is `stop.copy_gone`'s sentence, and
// abandon is the one thing offered.
var COPY_GONE = "its working copy is gone";

// What a review entry waits on, by its `fact` (`runs.for_a_decision`): the words for the list, the
// detail's heading, the line under the title, whose the next step is, and the time it is counted from.
// A run never judged has no judged tree. Any other value reads as "no review yet", as it always did.
var REVIEW_SAID = {
  "not judged": {title: "ended, not judged yet", summary: "ended, not judged yet",
                 detail: "It ended having done work, and nobody has judged it yet.",
                 state: "The Controller's to judge, or to abandon", since: "recorded", judged: false,
                 purpose: "judge it"},
  // DELEG-11: held at its budget; `heldSaid` fills the numbers in from the entry's `held`.
  "held": {title: "held at its budget, not judged yet", summary: "held at its budget",
           detail: "It was held at its budget, and nobody has judged it yet.",
           state: "The Controller's to judge, to approve more, or to stop with a reason", since: "recorded",
           judged: false, purpose: "judge it"},
  "no work": {title: "ended, did no work", summary: "ended, did no work",
              detail: "It ended having done no work, so there is nothing to judge or merge.",
              state: "The Controller's to abandon: there is nothing to judge", since: "recorded", judged: false,
              purpose: null},
  "pass": {title: "its review said pass", summary: "its review said pass",
           detail: "The judged tree's review said pass; it waits on the merge.",
           state: "The Controller's to merge, or to abandon", since: "recorded", judged: true,
           purpose: "merge it", verdict: "pass"},
  "pass-with-findings": {title: "its review said pass with findings", summary: "its review said pass with findings",
                         detail: "The judged tree's review said pass with findings; it waits on the merge.",
                         state: "The Controller's to merge, or to abandon", since: "recorded", judged: true,
                         purpose: "merge it", verdict: "pass with findings"},
  // ROU-199 (the founder's yes, 2026-10-24): carry on and abandon first, the verdict command a correction.
  "fail": {title: "its review said fail", summary: "its review said fail",
           detail: "The judged tree's review said fail.",
           state: "The Controller's to carry on, to abandon, or to correct its review; yours, in person, to waive",
           since: "recorded", judged: true, purpose: "correct its review", verdict: "fail"}
};

// What the named blank of a failed review's carry-on stands for, and what `--after` gives the delegate (ROU-199).
var CARRY_ON_NOTE = "$INSTRUCTION_FILE stands for a file holding your new instruction as plain text, and goes in " +
                    "place of the variable. The delegate is given the review's findings with it.";

// What merged on a failed review's project since it was judged (ROU-199, `runs.for_a_decision`'s
// `merged_since`): one fact line whose runs are links to their own pages, as the running card links a run;
// null when nothing did, or the document does not say. A fact line made of parts: text, and {run, href}.
function mergedSinceFact(e, ctx) {
  var merged = list(e.merged_since);
  if (!merged.length) {
    return null;
  }
  var more = isNumber(e.merged_since_more) ? e.merged_since_more : 0;
  var parts = ["Since it was judged, " + (merged.length + more) + " run(s) merged on this project: "];
  for (var i = 0; i < merged.length; i++) {
    var one = obj(merged[i]);
    parts.push(i ? "; run " : "run ");
    parts.push({run: nn(one.run), href: runHref(one.run)});
    parts.push(", started by " + nn(one.controller) + ", merged " + stamp(one.merged, ctx));
  }
  parts.push((more > 0 ? "; " + more + " more" : "") + ".");
  return parts;
}

// A held entry's own numbers (DELEG-11): the delegate's tokens at the hold (input, output and reasoning,
// as "tokens moved to the delegate" counts them), the budget and the step, off the entry's `held`.
function heldTokens(held) {
  held = obj(held);
  var usage = obj(held.usage);
  var spent = null;
  if (isNumber(usage.input) || isNumber(usage.output)) {
    spent = (isNumber(usage.input) ? usage.input : 0) + (isNumber(usage.output) ? usage.output : 0) +
            (isNumber(usage.reasoning) ? usage.reasoning : 0);
  }
  return spent;
}

function heldSaid(e) {
  var held = obj(e.held);
  var spent = heldTokens(held);
  return "held at " + (spent === null ? "its budget" : nn(spent) + " tokens, the delegate's") +
         ", past the budget of " + nn(held.budget) + (isNumber(held.step) ? " at step " + nn(held.step) : "");
}

function reviewSaid(e) {
  if (e.fact === "held") {
    var told = REVIEW_SAID.held;
    return {title: heldSaid(e) + ", not judged yet", summary: heldSaid(e),
            detail: "It was " + heldSaid(e) + "; nobody has judged it yet. The overshoot is at most one " +
                    "harness step, and what the delegate said up to then is kept.",
            state: told.state, since: told.since, judged: false, purpose: told.purpose};
  }
  if (has(REVIEW_SAID, e.fact)) {
    return REVIEW_SAID[e.fact];
  }
  return {title: e.fact === "no review" ? "judged, no review yet" : nn(e.fact), summary: "no review yet",
          detail: "The judged tree waits for a verdict.",
          state: "The Controller's to review, or yours, in person, to waive", since: "judged", judged: true,
          purpose: "record its review"};
}

function reviewPassed(e) {
  return e.fact === "pass" || e.fact === "pass-with-findings";
}

// What each named blank of a merge command stands for, read off the command itself, so a note never
// names a blank the command does not carry: `--accept N:"$WHY_N"` is a finding of the review, and
// `--accept-check N:"$WHY_CHECK_N"` a check that did not pass on the judged result (MERGE-2, JUDGE-4).
var FINDING_BLANK = /--accept [0-9]+:"\$WHY_[0-9]+"/;
var CHECK_BLANK = /--accept-check [0-9]+:"\$WHY_CHECK_[0-9]+"/;
function blankNotes(text) {
  var notes = [];
  if (typeof text !== "string") {
    return notes;
  }
  if (FINDING_BLANK.test(text)) {
    notes.push("Each finding of the review that does not block is accepted on the merge: each $WHY " +
               "followed by a number stands for why that finding does not block, in your words, and " +
               "goes in place of the variable.");
  }
  if (CHECK_BLANK.test(text)) {
    notes.push("Each check that did not pass is accepted on the merge, by the number the judgement gave " +
               "it: each $WHY_CHECK stands for why that check not passing is acceptable, in your words, " +
               "and goes in place of the variable.");
  }
  return notes;
}

// A review entry whose copy is gone carries `stop.copy_gone`'s sentence as its fact, and no command but
// abandon. "no work" is the other entry with abandon alone, and is not this.
function copyGone(e) {
  return e.controller_command === null && e.waiver_command === null && !has(REVIEW_SAID, e.fact) &&
         e.fact !== "no review";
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
    return copyGone(e) ? COPY_GONE : reviewSaid(e).summary;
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
              run: typeof e.run === "string" ? e.run : null, title: "", detail: null, state: null,
              since: null, age: null, seconds: null};
  if (waiting.kind === "question") {
    item.title = project.name + " \u00b7 the delegate asked question " + nn(e.number);
    item.detail = e.empty === true ? emptyQuestion(e.number)
                : typeof e.question === "string" ? firstLine(e.question) : null;
    // B8: a question whose run has ended is said so; the command then carries the work on.
    item.state = e.run_ended === true ? "The run has ended; nobody is waiting for the answer."
               : MAY_STILL_BE_WAITING;
    item.since = e.at;
  } else if (waiting.kind === "credential") {
    item.title = project.name + " \u00b7 " + findingsWords(e);
    var first = Array.isArray(e.findings) && e.findings.length ? obj(e.findings[0]) : null;
    item.detail = first && typeof first.said === "string"
        ? first.said + (e.findings.length > 1 ? " (and " + (e.findings.length - 1) + " more)" : "")
        : null;
    var whose = whoseOf(e.whose);
    item.state = whose === "person" ? sentence(IN_PERSON) : whose === "controller" ? sentence(CONTROLLER) : null;
    item.since = e.judged;
  } else if (waiting.kind === "review" && copyGone(e)) {
    item.title = project.name + " \u00b7 " + COPY_GONE;
    item.detail = nn(e.fact);
    item.state = "The Controller's to abandon: there is no copy to judge";
    item.since = e.judged;
  } else if (waiting.kind === "review") {
    var said = reviewSaid(e);
    item.title = project.name + " \u00b7 " + said.title;
    item.detail = said.detail;
    item.state = said.state;
    item.since = said.since === "recorded" && typeof e.recorded === "string" ? e.recorded : e.judged;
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
  var queued = queueLines(ctx, item.run);
  if (queued.length) {
    item.queued = queued;  // only where a queue shows the run: an item no queue shows is as it always was
  }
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
                notes: [], commands: [], afterword: null};
  if (item.queued) {
    detail.queued = item.queued;
  }
  var key = waiting.key;
  if (waiting.kind === "question") {
    detail.heading = project.name + ": the delegate asked question " + nn(e.number);
    // Whether the run is going or has ended is the note's to say, once (the founder, 2026-10-09).
    detail.facts.push("Run " + nn(e.run) + (text(e.harness) ? ", through " + e.harness : "") + ", asked " +
                      stamp(e.at, ctx) + ".");
    if (e.empty === true) {
      detail.notes.push(emptyQuestion(e.number));
    } else if (typeof e.question === "string") {
      detail.quote = {text: asWritten(e.question),
                      cut: e.cut === true ? "(longer than " + QUESTION_CAP_KIB + " KiB, so cut)" : null};
    }
    detail.notes.push(e.run_ended === true
        ? "The run ended with this question unanswered. The command carries the work on, with the answer as its instruction."
        : MAY_STILL_BE_WAITING + " The command gives it the answer from a file.");
    detail.commands = commands([command(key + "~0", e.command, whoseOf(e.whose), null)]);
  } else if (waiting.kind === "credential") {
    var whose = whoseOf(e.whose);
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
                        "own, with your reason and your name in place of the variables in capitals.");
      detail.afterword = "If it is a real secret, your Controller abandons the run, or sends the work " +
                         "back with an instruction.";
    } else if (!Array.isArray(e.findings)) {
      detail.notes.push("The record of its credential scan could not be read.");
    }
    detail.notes = detail.notes.concat(blankNotes(e.command));
    detail.commands = commands([command(key + "~0", e.command, whose, null),
                                command(key + "~1", e.abandon_command, "controller", "let it go")]);
  } else if (waiting.kind === "review") {
    var gone = copyGone(e);
    var told = reviewSaid(e);
    detail.heading = project.name + ": " + (gone ? COPY_GONE : told.title);
    if (gone || told.judged) {
      detail.facts.push("Run " + nn(e.run) + ", judged " + stamp(e.judged, ctx) + "." +
                        (!gone && told.verdict ? " Its review said " + told.verdict + ", recorded " +
                         stamp(e.recorded, ctx) + "." : ""));
    } else {
      // Never judged: there is no judged tree to show, only when it ended.
      detail.facts.push("Run " + nn(e.run) + (typeof e.recorded === "string" ? ", ended " +
                        stamp(e.recorded, ctx) : "") + ". " + told.detail);
    }
    var mergedSince = gone ? null : mergedSinceFact(e, ctx);
    if (mergedSince !== null) {
      detail.facts.push(mergedSince);
    }
    if (gone) {
      detail.facts.push(nn(e.fact));  // `stop.copy_gone`'s sentence, as the document holds it
    }
    if (gone || told.judged) {
      detail.facts.push("The judged tree: " + nn(e.tree));
    }
    detail.facts = detail.facts.concat(toldLines(e.controller_told));
    // A passed run with an open credential finding has no command of the Controller's: the user's own
    // in-person merge clears it (`clearing_command`, ROU-104). Its credential entry is shown in this
    // entry's place where the page has one; where it has none, this entry says it.
    var clearing = !gone && typeof e.clearing_command === "string" ? e.clearing_command : null;
    if (clearing !== null) {
      detail.notes.push("A credential finding the delegate brought in holds this merge until you clear it, " +
                        "in person and with a reason.");
    }
    if (!gone) {
      // The Controller's merge of a passed run, or the user's own waiver of one nobody passed.
      detail.notes = detail.notes.concat(blankNotes(
          reviewPassed(e) ? (clearing !== null ? clearing : e.controller_command) : e.waiver_command));
    }
    var carryOn = !gone && typeof e.after_command === "string" ? e.after_command : null;
    if (carryOn !== null) {
      detail.notes.push(CARRY_ON_NOTE);
    }
    if (!gone && e.fact === "held") {
      // DELEG-11: the two ways on, the Controller's, with what each named blank stands for.
      detail.notes.push("To approve more, $NEW_BUDGET stands for the new budget in the delegate's own " +
                        "tokens, read against that attempt's own log from zero, and goes in place of the " +
                        "variable.");
      detail.notes.push("To stop it with a reason, $WHOSE stands for whose it was that the budget was " +
                        "passed, one of delegate, routemark, contract or environment, and $WHY for your " +
                        "reason; each goes in place of its variable. Then abandon it.");
    }
    // A failed review leads with carry on and abandon, then the correction, then the waiver (ROU-199).
    detail.commands = !gone && e.fact === "fail" ? commands([
      command(key + "~6", carryOn, "controller", "carry it on with the findings"),
      command(key + "~2", e.abandon_command, "controller", "let it go"),
      command(key + "~0", e.controller_command, "controller", told.purpose),
      command(key + "~1", e.waiver_command, "person", "merge without a review")
    ]) : commands([
      command(key + "~0", e.controller_command, "controller", gone ? null : told.purpose),
      command(key + "~5", clearing, "person", "clear it and merge"),
      command(key + "~3", gone ? null : e.budget_command, "controller", "approve more"),
      command(key + "~4", gone ? null : e.attribute_command, "controller", "stop it with a reason, then abandon it"),
      command(key + "~1", e.waiver_command, "person", "merge without a review"),
      command(key + "~2", e.abandon_command, "controller", "let it go")
    ]);
  } else if (waiting.kind === "moved") {
    detail.heading = project.name + ": reviewed, and its branch has moved";
    detail.facts.push("Run " + nn(e.run) + ": its branch " + nn(e.branch) + " moved from " +
                      nn(e.started_from) + " to " + nn(e.now_at) + "; its review said " +
                      nn(e.verdict) + ".");
    detail.notes.push("The merge catches up on its own.");
    detail.notes = detail.notes.concat(blankNotes(e.command));
    detail.commands = commands([command(key + "~0", e.command, whoseOf(e.whose), null)]);
  } else if (waiting.kind === "overlap") {
    detail.heading = project.name + ": live runs overlap";
    detail.facts = overlapLines(e);
  } else if (waiting.kind === "skills") {
    detail.heading = "The skills copy is not this version's";
    detail.facts.push(String(e.said));
    detail.commands = commands([command(key + "~0", e.command, whoseOf(e.whose), null)]);
  }
  return detail;
}

// ================================================================ running now

function waitingOnLine(waiting) {
  return "Routemark's launcher has been waiting " + howLong(Number(waiting.seconds) || 0) +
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
  // Contract B: the task's kind as recorded, and Routemark's own words while it finishes its checks.
  var finishing = text(run.finishing);
  var queued = queueLines(ctx, run.run);
  var row = {
    run: nn(run.run), href: runHref(run.run), project: project.name, projectKey: project.key,
    task: text(run.kind), direct: direct, elapsed: roughly(secondsSince(run.started, ctx)),
    started: stamp(run.started, ctx), controller: nn(run.controller),
    delegate: direct ? null : nn(run.harness) + " \u00b7 " + providerModel(run),
    said: direct ? "Work the Controller is doing itself: no harness, no private copy, no process to watch."
        : !isNumber(run.since_last_said) ? "It has said nothing yet."
        : "It last said something " + howLong(run.since_last_said) + " ago.",
    alive: direct ? null : alive, notAlive: run.alive === "not alive", finishing: finishing,
    asked: asked, waitingOn: isObject(run.waiting_on) ? waitingOnLine(run.waiting_on) : null,
    after: typeof run.after === "string" ? {run: run.after, href: runHref(run.after)} : null,
    told: toldLines(run.controller_told),
    stage: waiting.length ? "asked" : finishing ? "finishing" : run.alive === "not alive" ? "quiet" : "working"
  };
  if (queued.length) {
    row.queued = queued;
  }
  return row;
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

// `sentBack`: the attempt was sent back by its review, not a failure (FIX-6); said so where the attribution is
// not yet given ("Sent back; not yet attributed."), and nowhere else, since whose it was reads the same for both.
function failureOf(whose, why, by, sentBack) {
  var out;
  if (!whose || whose === "unattributed") {
    out = {whose: "unattributed", owner: "Not yet attributed", text: null, by: null, tone: "unattributed"};
  } else {
    var known = has(ATTRIBUTION, whose) ? ATTRIBUTION[whose]
              : {owner: sentence(nn(whose)) + "'s", tone: "ink"};
    out = {whose: whose, owner: known.owner, text: why ? withoutItsStop(why) : null,
           by: typeof by === "string" ? by : null, tone: known.tone};
  }
  if (sentBack === true) {
    out.sentBack = true;
  }
  return out;
}

// Whose a finished attempt was, when it failed or its review sent it back (`failed`, `sent_back`: the report's
// one reading, as `/api/attention` gives it); null for any other.
function finishedAttribution(entry) {
  return entry.failed === true || entry.sent_back === true
      ? failureOf(entry.whose, entry.why, entry.attributed_by, entry.sent_back === true) : null;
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
    case "held":
      return {tone: "neutral", label: "Held"};
    case "ended":
      if (entry.failed === true) {
        return {tone: "failed", label: "Failed"};
      }
      if (entry.sent_back === true) {
        return {tone: "waiting", label: "Sent back"};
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
  // What comes next for it (`next`) is on the run's own view, where there is room for the command.
  var queued = queueLines(ctx, entry.run);
  var row = {
    run: nn(entry.run), href: runHref(entry.run), pill: finishedPill(entry), project: project.name,
    projectKey: project.key, kind: task && typeof task.kind === "string" ? task.kind : null,
    model: providerModel(entry), note: note, at: stamp(entry.at, ctx),
    by: entry.by !== null && entry.by !== undefined ? "By " + entry.by : null,
    failure: finishedAttribution(entry),
    hasNext: typeof entry.next === "string"
  };
  if (queued.length) {
    row.queued = queued;
  }
  return row;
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
  var looked = timeOf(ctx.lastLooked);
  if (isNaN(looked)) {
    mode = "never";
    entries = finished.slice(0, FINISHED_FIRST);
    more = finished.length - entries.length + beyond;
  } else {
    var newer = [];
    for (var i = 0; i < finished.length; i++) {
      var at = timeOf(obj(finished[i]).at);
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

// The bar fits one line at 1440 wide; the overview's panel lists the first few. The queue lists all.
var WAITING_CHIPS_SHOWN = 3;
var WAITING_ON_OVERVIEW = 4;

function waitingBar(items) {
  if (!items.length) {
    return null;
  }
  var chips = [];
  for (var i = 0; i < items.length && i < WAITING_CHIPS_SHOWN; i++) {
    chips.push({href: items[i].href, pill: items[i].pill,
                words: (items[i].kind === "skills" ? "" : items[i].project + SEP) + items[i].summary});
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

// Two counts by attribution added together, key by key, in the first one's order and then any the second adds:
// whose the failures and the work sent back were, as the report's "Attributed" line says them together.
function together(first, second) {
  first = obj(first);
  second = obj(second);
  var out = {};
  var key;
  for (key in first) {
    if (has(first, key) && isNumber(first[key])) {
      out[key] = first[key] + countOf(second[key]);
    }
  }
  for (key in second) {
    if (has(second, key) && isNumber(second[key]) && !has(out, key)) {
      out[key] = second[key];
    }
  }
  return out;
}

// The charter's share (its principle 1 as the founder edited it on 2026-10-15; MEAS-4; his 3 A of 2026-10-08):
// of ALL delegated attempts, how many were put down to Routemark or the contract, whether they failed or were
// sent back, with how many that failed or were sent back nobody has attributed yet. The report's own figure
// (`routemark_or_contract`); narrowed to one delegate, the same reading of its own track record, which keeps
// both counts by attribution and its attempts. `its` says which: "of its attempts" or "of all attempts".
function shareOf(ctx, scope) {
  if (scope.narrowed) {
    var track = scope.track || {};
    var failedBy = obj(track.failed_by);
    var sentBy = obj(track.sent_back_by);
    var attempts = countOf(track.attempts);
    var counted = countOf(failedBy.routemark) + countOf(failedBy.contract) + countOf(sentBy.routemark) +
                  countOf(sentBy.contract);
    return {counted: counted, attempts: attempts, share: attempts ? counted / attempts : null,
            notYet: countOf(failedBy.unattributed) + countOf(sentBy.unattributed), its: true};
  }
  var given = obj(ctx.report.routemark_or_contract);
  return {counted: countOf(given.counted), attempts: isNumber(given.attempts) ? given.attempts : null,
          share: isNumber(given.share) ? given.share : null, notYet: countOf(given.not_yet_attributed), its: false};
}

function attemptsOf(share) {
  return (share.its ? "its " : "all ") + plural(share.attempts, "delegated attempt", "delegated attempts");
}

// "in 2 tasks; 1 of those tasks went on to merge": what came of the tasks that hold an attempt sent back.
function sentBackTasks(sent) {
  return "in " + plural(countOf(sent.tasks), "task", "tasks") + "; " + countOf(sent.tasks_merged) +
         " of those tasks went on to merge";
}

// B6-B7, C3: "Nothing is waiting on you" is said only once both documents that hold what waits have
// answered, and nothing in them went unread.
function waitingSettled(ctx) {
  return ctx.attention !== null && ctx.runs !== null;
}

function waitingTile(items, ctx, scope) {
  if (!waitingSettled(ctx)) {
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
  // Tasks first (the founder's 2 A of 2026-10-08): how many merged at the first attempt and how many after more
  // than one, as the report counts them. Its track record keeps no such split per delegate, so narrowed there
  // is none, and a document that does not give the two is not read as two zeros.
  var firsts = null;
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
    if (isNumber(delegated.merged_at_the_first_attempt) && isNumber(delegated.merged_after_more_than_one)) {
      firsts = delegated.merged_at_the_first_attempt + " at the first attempt" + SEP +
               delegated.merged_after_more_than_one + " after more than one";
    }
  }
  if (!total) {
    return {loaded: true, total: 0, side: null,
            empty: scope.narrowed ? "No counted task" + (setAside ? SEP + setAsideWords(setAside) : "") + "."
                                  : emptyIn(ctx, "No task has been delegated yet.")};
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
          side: percent(merged / total) + " merged", line: parts.join(SEP), firsts: firsts,
          label: merged + " of " + total + " tasks merged"};
}

// The tasks in flight and their attempts, from the report's task rows, for one delegate (by its name)
// or, with `name` null, for all. The report's track record counts every attempt but not an in-flight
// task ("in flight, not counted"), so attempts per task leaves out both: numerator and denominator
// agree (the fixes run of 2026-10-01).
function inFlightOf(ctx, name) {
  var tasks = 0;
  var attempts = 0;
  for (var i = 0; i < ctx.tasks.length; i++) {
    var task = obj(ctx.tasks[i]);
    if (task.outcome === "in-flight" && (name === null || delegateName(task) === name)) {
      tasks += 1;
      attempts += isNumber(task.attempts) ? task.attempts : 0;
    }
  }
  return {tasks: tasks, attempts: attempts};
}

function inFlightWords(count) {
  return isNumber(count) && count > 0 ? count + IN_FLIGHT_WORDS : null;
}

// How many tasks took one attempt, two, and three or more, from each task's own count. A task in flight
// is not counted, as attempts per task does not count it.
function attemptsSplit(tasks) {
  var one = 0;
  var two = 0;
  var three = 0;
  var most = 0;
  for (var i = 0; i < tasks.length; i++) {
    var attempts = obj(tasks[i]).attempts;
    if (!isNumber(attempts) || attempts < 1 || obj(tasks[i]).outcome === "in-flight") {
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

// The whole machine's tile is attempts per merged task (TEAM-3; the founder's answers 4 and 9 of 2026-10-16):
// the report's own figure, `delegated.attempts_per_merged_task`, printed as the report published it and never
// worked out here. Narrowed to one delegate it is the track record's count, per finished task (DECIDE-3).
var ATTEMPTS_PER_MERGED_TASK = "Attempts per merged task";
var ATTEMPTS_PER_FINISHED_TASK = "Attempts per finished task";

function attemptsTile(ctx, scope) {
  var label = scope.narrowed ? ATTEMPTS_PER_FINISHED_TASK : ATTEMPTS_PER_MERGED_TASK;
  if (!ctx.report) {
    return {loaded: false, label: label};
  }
  var tasks;
  var attempts;
  var inFlight;
  var setAside = 0;
  if (scope.narrowed) {
    var track = scope.track || {};
    var flying = inFlightOf(ctx, delegateName(scope.ref));
    tasks = isNumber(track.tasks) ? track.tasks : 0;
    attempts = isNumber(track.attempts) ? track.attempts - flying.attempts : null;
    inFlight = isNumber(track.in_flight) ? track.in_flight : flying.tasks;
    setAside = isNumber(track.set_aside) ? track.set_aside : 0;
  } else {
    var delegated = obj(ctx.report.delegated);
    var going = inFlightOf(ctx, null);
    inFlight = isNumber(delegated.in_flight) ? delegated.in_flight : going.tasks;
    tasks = isNumber(delegated.chains_total) ? delegated.chains_total - inFlight : 0;
    attempts = isNumber(delegated.attempts_total) ? delegated.attempts_total - going.attempts : null;
  }
  if (tasks <= 0 || attempts === null || attempts < 0) {
    return {loaded: true, label: label, side: null, empty: inFlight
        ? "No task has finished yet" + SEP + inFlightWords(inFlight) + "." : emptyIn(ctx, "No attempt has been recorded yet.")};
  }
  // The split by one, two and three attempts is counted from task rows, which a delegate's track
  // record does not break down; narrowed, it is not shown, so the tile agrees with the record.
  var split = scope.narrowed ? {parts: [], counted: 0} : attemptsSplit(scope.tasks);
  var words = [];
  for (var i = 0; i < split.parts.length; i++) {
    words.push(split.parts[i].words);
  }
  var shown = {loaded: true, label: label, side: plural(attempts, "attempt", "attempts"),
               split: split.counted ? split.parts : [], splitLine: split.counted ? words.join(SEP) : null};
  if (scope.narrowed) {
    shown.perTask = oneDecimal(attempts / tasks);
    shown.line = "per task, over " + plural(tasks, "task", "tasks") + (setAside ? SEP + setAsideWords(setAside) : "") +
                 (inFlight ? SEP + inFlightWords(inFlight) : "");
    return shown;
  }
  var published = obj(ctx.report.delegated).attempts_per_merged_task;
  var merged = obj(ctx.report.delegated).merged;
  // The count beside the figure is the figure's own numerator as the report published it (the founder's 14 A
  // of 2026-10-16): an attempt a finished task shares with one in flight is in it, where the page's own
  // arithmetic above would take it away. A document without the key keeps that arithmetic.
  var numerator = obj(ctx.report.delegated).attempts_of_finished_tasks;
  var counted = isNumber(numerator) ? numerator : attempts;
  shown.side = plural(counted, "attempt", "attempts");
  if (typeof published === "string") {
    shown.perTask = published;
    shown.line = plural(counted, "attempt", "attempts") + " over " +
                 plural(isNumber(merged) ? merged : 0, "merged task", "merged tasks") +
                 ", abandoned tasks' attempts included." + (inFlight ? SEP + inFlightWords(inFlight) : "");
    return shown;
  }
  // No figure: never 0 and never a division. The sentence beneath is said only where the report says
  // nothing merged.
  shown.perTask = "No figure";
  shown.line = merged === 0 ? "No task has merged yet: " + plural(counted, "attempt", "attempts") + ", 0 merged." : null;
  return shown;
}

// Under a project's or a delegate's "spent" tile: how many merged tasks the figure is over, and whose count
// it is. Nothing stands beside it (the founder, 2026-10-07, 6b A).
function movedOverLine(moved, tasks, counted) {
  if (!isNumber(moved)) {
    return NO_FIGURE;
  }
  return (isNumber(tasks) ? "Over " + plural(tasks, "merged task", "merged tasks") + ", as " : "As ") + counted;
}

// What each model used, as the document gives it, in the order it gives them; null with one model or none.
// The headline's totals carry `fresh` and `cache_read`; a task's carry its four counters.
function byModelWords(byModel) {
  if (!isObject(byModel)) {
    return null;
  }
  var parts = [];
  for (var model in byModel) {
    if (!has(byModel, model)) {
      continue;
    }
    var counts = obj(byModel[model]);
    var said = [];
    if (isNumber(counts.fresh)) {
      said.push(grouped(counts.fresh) + " fresh");
    }
    if (isNumber(counts.input)) {
      said.push("input " + grouped(counts.input));
    }
    if (isNumber(counts.output)) {
      said.push("output " + grouped(counts.output));
    }
    if (isNumber(counts.cache_write)) {
      said.push("cache writes " + grouped(counts.cache_write));
    }
    if (isNumber(counts.cache_read)) {
      said.push(grouped(counts.cache_read) + " cache reads");
    }
    parts.push(model + (said.length ? " " + said.join(", ") : ""));
  }
  return parts.length > 1 ? parts.join("; ") : null;
}

// The baseline beneath the headline: the same figure over the Controller's own direct work on this
// machine, measured and dated (the founder's answer 2, 2026-10-01). Absent, it says so; it is never typed.
// `notes` is what the reading says of how a measured baseline was read (a direct run read from a Codex
// session), in its own words: caveats, so they are under the headline's fold after the headline's own, a
// line each, and never on the card. A baseline with no figure has none: its first note is why, on the card.
function baselineWords(baseline, ctx) {
  var absent = isNumber(baseline.absent) ? baseline.absent : 0;
  var said = list(baseline.notes);
  if (!isNumber(baseline.fresh_per_task)) {
    return {line: obj(ctx).windowSaid ? NO_BASELINE_IN_DAYS : NO_BASELINE, cache: null, subagents: null, notes: [],
            absent: absent ? text(said[0]) || plural(absent, "ended direct run has", "ended direct runs have") +
                             " no figure." : null};
  }
  var tasks = isNumber(baseline.tasks) ? baseline.tasks : 0;
  var latest = text(baseline.latest);
  var subagents = obj(baseline.subagents);
  var notes = [];
  for (var i = 0; i < said.length; i++) {
    if (text(said[i])) {
      notes.push(text(said[i]));
    }
  }
  // The same figure as the card's (`report`'s lines 8 and 9): the loop's mean where every counted run has one,
  // with the remainder in brackets where there is one; else the usage inside the window, said as such.
  var work = isNumber(baseline.loop_per_task)
      ? "the Controller's own direct work, placed by the same rule, cost " + grouped(baseline.loop_per_task) +
        " fresh tokens per task, over " + plural(tasks, "task", "tasks") +
        (isNumber(baseline.remainder_per_task)
            ? " (" + grouped(baseline.remainder_per_task) + " more per task on turns the rule does not place)" : "")
      : "the Controller's own direct work cost " + grouped(baseline.fresh_per_task) +
        " fresh tokens per task inside the window, over " + plural(tasks, "task", "tasks") +
        (isNumber(baseline.without_loop) ? ", " + baseline.without_loop + " of them with no reading by the rule" : "");
  return {line: "Measured on this machine: " + work +
                (latest ? ", the latest ended " + stamp(latest, ctx) : ", the latest with no date recorded") + ".",
          cache: isNumber(baseline.cache_read_per_task)
              ? "Its cache reads, " + grouped(baseline.cache_read_per_task) + " per task, are beside it." : null,
          subagents: isNumber(subagents.fresh) && subagents.fresh > 0
              ? "Its subagents' turns are in it: " + grouped(subagents.fresh) + " fresh tokens." : null,
          notes: notes,
          absent: absent ? plural(absent, "ended direct run has", "ended direct runs have") + " no figure and " +
                           (absent === 1 ? "is" : "are") + " not in it." : null};
}

// Whose own usage the headline is, as the report names it: "Claude's", "Codex's" or "your Controllers'";
// "your Controller's" where it names none. The page decides nothing about it.
function whoseUsage(headline) {
  return text(obj(headline).whose) || NO_CONTROLLER_NAMED;
}

// "By Controller: Claude 50 fresh tokens per task, over 1 task; Codex ...", from `headline.by_controller`, which
// the report gives only when the figure was read from more than one Controller. Null otherwise. Each part says
// the loop's mean where every task of it has one, else its usage inside the window, named as such, with how many
// of its tasks have no reading of the delegation itself (`report`'s line 7).
function byControllerWords(headline) {
  var split = obj(headline.by_controller);
  var parts = [];
  var named = 0;
  for (var name in split) {
    if (!has(split, name)) {
      continue;
    }
    var part = obj(split[name]);
    var tasks = isNumber(part.tasks) ? part.tasks : 0;
    named += tasks;
    var who = text(part.who) || "a Controller recorded as “" + name + "”";
    var left = isNumber(part.without_loop) ? part.without_loop : 0;
    parts.push(isNumber(part.loop_per_task)
        ? who + " " + grouped(part.loop_per_task) + " fresh tokens per task, over " +
          (left ? (tasks - left) + " of " + plural(tasks, "task", "tasks") + ", " + left +
                  " with no reading of the delegation itself"
                : plural(tasks, "task", "tasks"))
        : who + " " + (isNumber(part.fresh_per_task) ? grouped(part.fresh_per_task) : "no") +
          " fresh tokens per task inside the window, over " + plural(tasks, "task", "tasks") +
          (isNumber(part.without_loop) ? ", " + part.without_loop + " of them with no reading of the delegation itself"
                                       : ""));
  }
  if (parts.length && isNumber(headline.tasks) && headline.tasks > named) {
    parts.push(plural(headline.tasks - named, "task whose record names", "tasks whose records name") + " no Controller");
  }
  return parts.length ? "By Controller: " + parts.join("; ") + "." : null;
}

// The headline (ROU-87, headline C): the Controller's own cost of delegating per merged task, named by the
// Controller it was read from, from `report.claude_usage` (MEAS-7 as reworded on 2026-10-21), with the baseline
// beneath it. It follows `report`'s decisions with `report`'s words (the words round of 2026-10-22, ROU-196):
// the figure is the loop's mean over the counted tasks that have one, "over K of N merged tasks" with the count
// left out on the line beneath the exact one (his A of 2026-10-29), the remainder beneath that on the card and
// the cache write on the first turn back under the fold, never on the card (his 3 C of 2026-10-21); where no
// counted task has one, "No figure" with that count, and the usage inside the window named as such beneath.
// Two figures side by side at most: nothing is netted, no difference or ratio is formed, and no word weighs
// one against the other. Absent is said from the reading's own first note, never as a zero. Narrowed to one
// delegate, it is the whole machine's: no document keeps it per delegate, and the page works out no mean of
// its own.
function claudeTile(ctx, scope) {
  if (!ctx.report) {
    return {loaded: false};
  }
  var usage = ctx.report.claude_usage;
  var headline = obj(obj(usage).headline);
  var whose = whoseUsage(headline);
  var model = {loaded: true, label: sentence(whose) + PER_MERGED_TASK, side: scope.narrowed ? "all delegates" : null,
               scope: scope.narrowed
                   ? "For all delegates: " + whose + " own cost of delegating is not kept per delegate." : null,
               baseline: null};
  if (!isObject(usage)) {
    model.empty = CLAUDE_NOT_SERVED;
    return model;
  }
  model.baseline = baselineWords(obj(usage.baseline), ctx);
  var ofTheBaseline = model.baseline.notes.length > 0;
  if (!isNumber(headline.fresh_per_task)) {
    var note = text(list(usage.notes)[0]);
    model.empty = note || "No merged task has a figure for " + whose + " own cost of delegating yet.";
    // The reading's own notes are the machine's, which no window narrows.
    if (note !== null && ctx.windowSaid !== null) {
      model.emptyOver = WHOLE_RECORD;
    }
    // No figure of the headline's, so no task's note and no caveat of its own: the baseline's notes alone.
    model.absentWhy = [];
    model.notesLabel = notesLabel(0, model.absentWhy, ofTheBaseline);
    return model;
  }
  model.byController = byControllerWords(headline);
  var tasks = isNumber(headline.tasks) ? headline.tasks : 0;
  var absent = isNumber(headline.absent) ? headline.absent : 0;
  var models = byModelWords(headline.by_model);
  var kept = isNumber(headline.kept_before_the_rule) ? headline.kept_before_the_rule : 0;
  // Narrowed to one delegate it keeps how many tasks it is over, beside "all delegates".
  var without = isNumber(headline.without_loop) ? headline.without_loop : null;
  var inIt = without === null ? tasks : tasks - without;
  model.side = "over " + (isNumber(headline.loop_per_task) && without ? inIt + " of " : "") +
      plural(tasks, "merged task", "merged tasks") + (scope.narrowed ? " · all delegates" : "");
  model.remainder = null;
  model.rebuilt = null;
  model.leftOut = null;
  model.inWindow = null;
  model.cache = null;
  if (isNumber(headline.loop_per_task)) {
    model.figure = tokensShort(headline.loop_per_task);
    model.exact = grouped(headline.loop_per_task) + THE_DELEGATION_ITSELF;
    model.leftOut = without
        ? without + " of the " + plural(tasks, "merged task", "merged tasks") + " with a figure " +
          (without === 1 ? "has" : "have") + " no reading of the delegation itself and " +
          (without === 1 ? "is" : "are") + " not in it." : null;
    model.cache = isNumber(headline.cache_read_per_task)
        ? "Its cache reads, " + grouped(headline.cache_read_per_task) + OVER_THE_WINDOW : null;
    model.remainder = isNumber(headline.remainder_per_task)
        ? "Beside it, " + grouped(headline.remainder_per_task) + " fresh tokens per task the Controller spent in " +
          "those tasks' windows on turns that were not the delegation." : null;
    model.rebuilt = headline.rebuilt_tasks && isNumber(headline.rebuilt_per_task)
        ? "Of the figure, " + grouped(headline.rebuilt_per_task) + " per task is the cache write on the Controller's " +
          "first turn back after each attempt ended, on " + headline.rebuilt_tasks + " of " +
          plural(inIt, "task", "tasks") + "; a wait that outlives the session's cache shows here as the session's " +
          "size." : null;
  } else {
    // One figure, not two (the founder, 2026-10-19): what was kept is said as the usage inside the window, never
    // as the cost of delegating.
    model.figure = "No figure";
    model.exact = without === null ? null
        : without + " of the " + plural(tasks, "merged task", "merged tasks") + " with a figure " +
          (without === 1 ? "has" : "have") + " no reading of the delegation itself.";
    model.inWindow = "Their figure is the Controller's usage inside the task's window: " +
        grouped(headline.fresh_per_task) + " fresh tokens per task" +
        (isNumber(headline.cache_read_per_task)
            ? " (" + grouped(headline.cache_read_per_task) + " cache reads beside it)" : "") +
        ", over " + plural(tasks, "merged task", "merged tasks") + ".";
  }
  model.kept = kept ? plural(kept, "task had its figure kept before the rule that counts the delegation itself and " +
                                   "has no session to read again.",
                             "tasks had their figure kept before the rule that counts the delegation itself and " +
                             "have no session to read again.") : null;
  model.byModel = models ? "By model, over those tasks: " + models + "." : null;
  model.absent = absent ? plural(absent, "merged task has", "merged tasks have") + " no figure and " +
                          (absent === 1 ? "is" : "are") + " not in it: absent is not zero." : null;
  model.absentWhy = absent ? absentReasons(list(usage.tasks)) : [];
  model.approximate = headline.approximate === true ? CLAUDE_APPROXIMATE : null;
  model.reading = usage.reading === "whole window" ? CLAUDE_WHOLE_WINDOW
      : has(obj(headline.by_controller), "codex") ? CODEX_EACH : null;
  // How the machine's sessions were read is the machine's, which no window narrows.
  if (usage.reading === "whole window" && ctx.windowSaid !== null) {
    model.readingOver = WHOLE_RECORD;
  }
  model.notesLabel = notesLabel(absent, model.absentWhy,
                                model.rebuilt !== null || model.kept !== null || model.approximate !== null ||
                                model.reading !== null || ofTheBaseline);
  return model;
}

// The one line the headline's notes are under, closed until the reader opens it: what the tasks with no
// figure say of why, then the caveats (`rebuilt`, `kept`, `approximate`, `reading`, then the baseline's own
// notes). Its name says what is under it and nothing that is not. Where such tasks say why it is named by
// the count the line above it gives, never a count of its own, and it says "how the figure is counted" as
// well only where a caveat is under it too; with caveats alone, by how the figure is counted. Null where
// there is nothing to open, and then no line is drawn.
function notesLabel(absent, why, caveats) {
  if (why.length) {
    return "Why " + absent + (absent === 1 ? " has" : " have") + " no figure" + (caveats ? AND_HOW_COUNTED : "");
  }
  return caveats ? HOW_COUNTED : null;
}

// Why the merged tasks without a figure have none: their own notes, as the reading wrote them, each said
// once, in the order the reading lists the tasks.
function absentReasons(rows) {
  var out = [];
  for (var i = 0; i < rows.length; i++) {
    var row = obj(rows[i]);
    if (isNumber(row.fresh)) {
      continue;
    }
    var notes = list(row.notes);
    for (var j = 0; j < notes.length; j++) {
      var said = text(notes[j]);
      if (said && out.indexOf(said) < 0) {
        out.push(said);
      }
    }
  }
  return out;
}

// What the Controller used on one task, named by the Controller it was read from, for its run page, from
// `report.claude_usage.tasks`: the task whose first run, or one of whose runs, is in this run's chain. Null
// when it has no figure: absent says nothing here.
function claudeOnTask(ctx, chain) {
  var rows = ctx.whole ? list(obj(ctx.whole.claude_usage).tasks) : [];
  var found = null;
  for (var i = 0; i < rows.length && !found; i++) {
    var row = obj(rows[i]);
    var runs = [row.run].concat(list(row.runs));
    for (var j = 0; j < runs.length; j++) {
      if (typeof runs[j] === "string" && chain.indexOf(runs[j]) >= 0) {
        found = row;
      }
    }
  }
  if (!found || !isNumber(found.fresh)) {
    return null;
  }
  var opening = obj(found.window);
  var opened = has(WINDOW_OPENED, opening.opened) ? WINDOW_OPENED[opening.opened] : null;
  var models = byModelWords(found.by_model);
  var notes = [];
  var given = list(found.notes);
  for (i = 0; i < given.length; i++) {
    if (text(given[i])) {
      notes.push(given[i]);
    }
  }
  // Named by the Controller this task's figure was read from, as the report names it (`who`).
  var who = text(found.who);
  return {title: (who ? who + "'s" : sentence(NO_CONTROLLER_NAMED)) + " own usage inside this task's window",
          line: (who || sentence(NO_CONTROLLER)) + " used " + grouped(found.fresh) +
                " fresh tokens on this task" +
                (isNumber(found.cache_read) ? " (" + grouped(found.cache_read) + " cache reads beside)" : "") +
                (text(opening.from) ? "; its window opened " + stamp(opening.from, ctx) + (opened ? ", " + opened : "") : "") +
                ".",
          why: text(opening.why), models: models ? "By model: " + models + "." : null, notes: notes};
}

// The delegate's figure, kept beneath the headline as the delegate's ("Tokens moved to the delegate's
// plan" until ROU-87), a plain fact set against nothing: the Controller's estimate is not beside it.
function movedTile(ctx, scope) {
  if (!ctx.report) {
    return {loaded: false};
  }
  var approximate = text(ctx.report.approximate);
  var from = scope.narrowed ? obj(scope.track) : obj(obj(ctx.report.delegated).merged_totals);
  var moved = from.tokens_moved_to_delegate;
  var movedTasks = isNumber(from.tokens_moved_to_delegate_tasks) ? from.tokens_moved_to_delegate_tasks : 0;
  var cache = obj(obj(from.delegate_usage).cache).read;
  if (!isNumber(moved)) {
    return {loaded: true, label: DELEGATES_TOKENS, empty: NO_FIGURE, approximate: approximate, side: null};
  }
  return {loaded: true, label: DELEGATES_TOKENS, figure: tokensShort(moved),
          exact: grouped(moved) + " tokens, as the delegate's own harness counted them.",
          side: "on " + plural(movedTasks, "merged task", "merged tasks"),
          cache: isNumber(cache) ? "Its cache reads, " + grouped(cache) + ", are beside the figure, never in it." : null,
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
  var targetWords = text(obj(ctx.report.routemark_or_contract).target);
  var target = targetOf(targetWords);
  var side = targetWords ? "target " + targetWords : null;
  var given = shareOf(ctx, scope);
  var share = given.share;
  if (!isNumber(share)) {
    // A share of nothing is not worked out (the report's own rule); a report that gives none is said to.
    return {loaded: true, side: side,
            empty: given.attempts !== 0 ? "The report gives no share."
                 : emptyIn(ctx, scope.narrowed ? "No attempt of this delegate's is on record." : "No attempt has been delegated yet.")};
  }
  var over = "of " + attemptsOf(given);
  return {loaded: true, share: Math.max(0, Math.min(1, share)), percent: shareWords(share),
          target: target, over: target !== null && share > target, side: side,
          line: over + ": " + given.counted + " put down to Routemark or the contract",
          notYet: !given.notYet ? null
                : given.notYet === 1 ? "1 that failed or was sent back is not yet attributed."
                : given.notYet + " that failed or were sent back are not yet attributed.",
          label: shareWords(share) + " " + over + (given.attempts === 1 ? " was" : " were") +
                 " put down to Routemark or the contract" + (targetWords ? "; the target is " + targetWords : "")};
}

// Tasks by the calendar day their last attempt finished, over the days from the first to today.
function byDay(ctx, scope) {
  if (!ctx.report) {
    return {loaded: false};
  }
  var counts = Object.create(null);
  var first = null;
  var last = ctx.today ? ctx.today.day : null;
  // Under a window that ends before today, the days drawn end on the window's last day: its tasks are in them.
  if (ctx.window !== null && ctx.window.to !== null && last !== null && ctx.window.to < last) {
    last = ctx.window.to;
  }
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
  var running = ctx.runs && !(ctx.today && last !== ctx.today.day) ? scope.live.length : 0;
  if (last === null || (first === null && running === 0)) {
    return {loaded: true, empty: emptyIn(ctx, "No task has finished yet."), days: []};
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

// Failed or sent back, and whose each was (FIX-6 as the founder reworded it on 2026-10-15; his 1 A of
// 2026-10-08). The failures, attempts that did not run or that broke, and the work sent back, attempts whose own
// review said fail, each on a line of its own; whose they were together, as the report's "Attributed" line says
// it; the charter's share beneath; and, whenever there is an attempt, the overrides merge records keep (his 4 A),
// their note one click down. Narrowed to one delegate: its track record's two counts, which keep no split of
// how an attempt failed, no tasks, and no override.
function whoseCard(ctx, scope) {
  if (!ctx.report) {
    return {loaded: false};
  }
  var failures = obj(ctx.report.failures);
  var sent = obj(ctx.report.sent_back);
  var failedBy;
  var sentBy;
  var failed;
  var sentBack;
  var failedWords = null;
  var sentWords = null;
  if (scope.narrowed) {
    var track = scope.track || {};
    failedBy = track.failed_by;
    sentBy = track.sent_back_by;
    failed = countOf(track.failed);
    sentBack = countOf(track.sent_back);
  } else {
    failedBy = failures.by_attribution;
    sentBy = sent.by_attribution;
    failed = countOf(failures.counted);
    sentBack = countOf(sent.counted);
    failedWords = ": " + countOf(failures.failed_to_run) + " that did not run, " + countOf(failures.failed_after_work) +
                  " that did work and then broke";
    sentWords = ", " + sentBackTasks(sent);
  }
  var by = together(failedBy, sentBy);
  var counted = failed + sentBack;
  var share = shareOf(ctx, scope);
  var targetWords = text(obj(ctx.report.routemark_or_contract).target);
  var delegated = obj(ctx.report.delegated);
  var overrides = obj(ctx.report.overrides);
  // Whenever there is an attempt, merged or not (D4, the founder, 2026-10-15), as the report says the line.
  var stated = !scope.narrowed && isObject(ctx.report.overrides) && countOf(delegated.attempts_total) > 0;
  var definitions = [];
  if (text(failures.definition)) {
    definitions.push("Failed: " + failures.definition);
  }
  if (text(sent.definition)) {
    definitions.push("Sent back: " + sent.definition);
  }
  return {loaded: true, rows: counted ? attributionRows(by) : [], counted: counted,
          centre: String(counted), centreWords: ["failed or", "sent back"],
          count: (counted - countOf(by.unattributed)) + " attributed",
          label: plural(counted, "attempt", "attempts") + (counted === 1 ? " failed or was sent back, " : " failed or were sent back, ") +
                 AS_ATTRIBUTED.replace(" it", " them"),
          failures: "Failures: " + (failed ? plural(failed, "attempt", "attempts") + (failedWords || "") : "none") + ".",
          sentBack: SENT_BACK + ": " + (sentBack ? plural(sentBack, "attempt", "attempts") + (sentWords || "") : "none") + ".",
          footer: !isNumber(share.share) ? null
              : "Routemark and the contract together: " + share.counted + " of " + attemptsOf(share) + ", " +
                shareWords(share.share) + "." + (targetWords ? " The target is " + targetWords + "." : ""),
          overrides: !stated ? null
              : "Overrides at a merge: " +
                plural(countOf(overrides.credential_findings_cleared), "credential finding cleared", "credential findings cleared") + ", " +
                plural(countOf(overrides.reviews_waived), "review waived", "reviews waived") + ", " +
                plural(countOf(overrides.failed_checks_accepted), "failed check accepted", "failed checks accepted"),
          overridesNote: stated ? OVERRIDES_NOTE : null,
          definition: definitions.length ? definitions.join(" ") : null,
          empty: counted ? null : "No attempt has failed or been sent back."};
}

// ================================================================ delegates and projects

function delegateRow(row, ctx, href) {
  row = obj(row);
  var tasks = isNumber(row.tasks) ? row.tasks : 0;
  var merged = isNumber(row.merged) ? row.merged : 0;
  // Attempts per task over the tasks the track record counts: an in-flight task's attempts are taken out,
  // as its task is not counted (`inFlightOf`).
  var flying = inFlightOf(ctx, delegateName(row));
  var counted = isNumber(row.attempts) ? row.attempts - flying.attempts : null;
  return {href: href || delegateHref(ctx, row), model: providerModel(row), via: nn(row.harness),
          effort: text(row.effort) ? row.effort : "", tasks: tasks,
          share: tasks ? merged / tasks : null, merged: tasks ? percent(merged / tasks) : "\u2014",
          mergedOf: merged + " of " + tasks,
          attempts: tasks && counted !== null && counted >= 0 ? oneDecimal(counted / tasks) : "\u2014",
          counted: counted !== null && counted >= 0 ? counted : null,
          inFlight: inFlightWords(isNumber(row.in_flight) ? row.in_flight : flying.tasks),
          failed: isNumber(row.failed) ? row.failed : 0,
          // Apart from the failures, as the track record keeps it (the founder's 1 A of 2026-10-08).
          sentBack: countOf(row.sent_back),
          moved: tokensShort(row.tokens_moved_to_delegate) || "\u2014",
          setAside: isNumber(row.set_aside) ? row.set_aside : 0,
          tooFew: row.too_few_to_compare === true};
}

function delegateRows(ctx, scope, narrowing) {
  if (!ctx.report) {
    return windowOn({loaded: false, rows: []}, ctx);
  }
  var track = list(obj(ctx.report.track_record).by_delegate);
  var rows = [];
  for (var i = 0; i < track.length; i++) {
    var ref = ctx.delegates.byName[delegateName(track[i])];
    var row = delegateRow(track[i], ctx, narrowing && ref ? "overview~" + ref.key : null);
    row.selected = Boolean(narrowing && ref && scope && scope.ref && scope.ref.key === ref.key);
    rows.push(row);
  }
  return windowOn({loaded: true, rows: rows, count: plural(rows.length, "delegate", "delegates"),
                   narrowing: Boolean(narrowing), empty: rows.length ? null : emptyIn(ctx, "No delegate has been used yet.")},
                  ctx);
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
          label: total ? merged + " of " + total + " merged" : emptyIn(ctx, "No task yet"),
          moved: tokensShort(rep.tokens_moved_to_delegate) || "\u2014",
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
  var model = windowOn({loaded: loaded, rows: rows, count: loaded ? plural(rows.length, "project", "projects") : null,
                        empty: loaded && !rows.length ? "No project has a run yet." : null, sub: null}, ctx);
  // The failed attempts beside each project are the records' own count, over the whole record.
  if (ctx.windowSaid !== null) {
    model.failedLabel = "Failed attempts, " + WHOLE_RECORD.toLowerCase();
  }
  return model;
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
    tiles: {claude: windowOn(claudeTile(ctx, scope), ctx), waiting: waitingTile(items, ctx, scope),
            running: runningTile(ctx, scope), merged: windowOn(mergedTile(ctx, scope), ctx),
            attempts: windowOn(attemptsTile(ctx, scope), ctx), moved: windowOn(movedTile(ctx, scope), ctx),
            share: windowOn(shareTile(ctx, scope), ctx)},
    days: windowOn(byDay(ctx, scope), ctx),
    whose: windowOn(whoseCard(ctx, scope), ctx),
    running: runningCard(ctx, scope),
    waiting: {loaded: ctx.attention !== null, settled: waitingSettled(ctx), items: items.slice(0, WAITING_ON_OVERVIEW),
              more: Math.max(0, items.length - WAITING_ON_OVERVIEW), unsaid: unsaid,
              count: waitingSettled(ctx) ? items.length + " waiting on you" : null,
              sub: scope.narrowed ? "For all delegates." : null,
              empty: waitingSettled(ctx) && !items.length && !unsaid.length ? NOTHING_WAITING : null},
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
  return {kind: "waiting", loaded: ctx.attention !== null, settled: waitingSettled(ctx), items: items,
          selected: chosen ? chosen.key : null, gone: route.key !== null && chosen !== null && chosen.key !== route.key,
          detail: chosen ? waitingDetail(chosen, ctx) : null, unsaid: unsaid,
          empty: waitingSettled(ctx) && !items.length && !unsaid.length ? NOTHING_WAITING : null};
}

// ================================================================ runs

// How the finished runs ended, counted from each entry's own word, said in one fixed order (and any other
// word after those, in the order met): never by size.
var ENDED_AS = ["merged", "abandoned", "stopped", "interrupted", "held", "ended"];

function endedAs(finished) {
  var counts = Object.create(null);
  var order = ENDED_AS.slice();
  for (var i = 0; i < finished.length; i++) {
    var what = nn(obj(finished[i]).what);
    if (order.indexOf(what) < 0) {
      order.push(what);
    }
    counts[what] = (counts[what] || 0) + 1;
  }
  var parts = [];
  for (var j = 0; j < order.length; j++) {
    if (counts[order[j]]) {
      parts.push(counts[order[j]] + " " + order[j]);
    }
  }
  return parts.join(MID);
}

// The first row of Runs, from what the page already receives: what is running, what waits for a decision,
// what finished and how, the failed attempts with whose they were, and the work sent back by review with whose
// it was. Each but the last leads to its list: the queue has an address of its own; the others are cards on
// this page.
function runsTiles(ctx, more) {
  var running = runningTile(ctx, scopeOf(ctx, null));
  var tiles = {};
  tiles.running = !running.loaded ? {loaded: false, label: "Running now"}
      : {loaded: true, label: "Running now", figure: String(running.count), tone: running.count ? "route" : "quiet",
         side: running.side, line: running.where, notes: [], jump: {card: "running", label: "The runs going now"}};
  if (!ctx.runs) {
    tiles.decisions = {loaded: false, label: "Waiting for a decision"};
  } else {
    var waiting = ctx.runs.waiting_for_a_decision;
    var toQueue = {href: "waiting", label: "The queue"};
    tiles.decisions = waiting === null
        ? {loaded: true, label: "Waiting for a decision", side: null, notes: [], jump: toQueue,
           empty: "Which runs wait for a decision could not be worked out."}
        : {loaded: true, label: "Waiting for a decision", figure: String(list(waiting).length),
           tone: list(waiting).length ? "waiting" : "quiet", side: null, notes: [], jump: toQueue,
           line: list(waiting).length ? "Over, and neither merged nor abandoned."
                                      : "No run that is over waits for a decision."};
  }
  var toFinished = {card: "finished", label: "Everything that finished"};
  tiles.finished = !ctx.attention ? {loaded: false, label: "Finished"}
      : {loaded: true, label: "Finished", figure: String(ctx.finished.length), side: null,
         line: ctx.finished.length ? endedAs(ctx.finished) : "Nothing has finished yet.",
         notes: more > 0 ? ["And " + more + " more, older, that the console does not list."] : [], jump: toFinished};
  tiles.failed = failedTile(ctx, toFinished);
  tiles.sentBack = sentBackTile(ctx, null);
  return tiles;
}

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
  return {kind: "runs", tiles: runsTiles(ctx, more), running: card, decisions: decisions,
          finished: {loaded: ctx.attention !== null, rows: rows, more: more,
                     empty: ctx.attention !== null && !rows.length ? "Nothing has finished yet." : null},
          direct: direct && isNumber(direct.total) && direct.total > 0
              ? factIn(ctx, plural(direct.total, "piece of work", "pieces of work") +
                           " your Controller did itself, not delegated.") : null};
}

// ================================================================ one run

// A run's own document (`/api/run/<id>`, contract A): the document; null when the console answered that
// there is no such run; false when it did not give it; undefined while it is being asked for.
function runDocumentFor(ctx, id) {
  if (!has(ctx.runDocuments, id) || ctx.runDocuments[id] === undefined) {
    return undefined;
  }
  var got = ctx.runDocuments[id];
  return isObject(got) ? got : got === null ? null : false;
}

function verdictWords(verdict) {
  return verdict === "pass-with-findings" ? "pass with findings" : nn(verdict);
}

function passedOf(checks) {
  var passed = 0;
  for (var i = 0; i < checks.length; i++) {
    passed += obj(checks[i]).exit_code === 0 ? 1 : 0;
  }
  return passed;
}

function judgedLine(attempt) {
  var checks = list(attempt.checks);
  var passed = passedOf(checks);
  var scan = !isNumber(attempt.credential_findings) ? null
           : attempt.credential_findings === 0 ? "the credential scan was clean"
           : "the credential scan had " + plural(attempt.credential_findings, "finding", "findings");
  var parts = [checks.length ? passed + " of " + plural(checks.length, "check", "checks") + " passed" : "no checks ran"];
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
    return a && b && a.day !== b.day ? from + " – " + stamp(ended, ctx) : from + " – " + to;
  }
  return from ? "started " + from : "ended " + stamp(ended, ctx);
}

// The questions a delegate asked through its ask folder, as stops: when each was asked and answered.
function questionStops(questions, ctx) {
  var stops = [];
  for (var q = 0; q < questions.length; q++) {
    var one = obj(questions[q]);
    stops.push({kind: "asked", at: clockOf(one.at, ctx), text: "Asked question " + nn(one.number)});
    if (typeof one.answered_at === "string") {
      stops.push({kind: "asked", at: clockOf(one.answered_at, ctx), text: "Question " + nn(one.number) + " answered"});
    }
  }
  return stops;
}

function workFact(didWork) {
  return didWork === true || didWork === false ? {label: "work", value: didWork ? "did work" : "did none"} : null;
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
  stops = stops.concat(questionStops(list(attempt.questions), ctx));
  if (attempt.ended) {
    stops.push({kind: "ended", at: clockOf(attempt.ended, ctx),
                text: "Ended" + (isNumber(attempt.exit_code) ? ", exit code " + attempt.exit_code : "")});
  }
  if (attempt.judged) {
    stops.push({kind: "judged", at: clockOf(attempt.judged, ctx), text: judgedLine(attempt)});
  }
  if (review && typeof review.recorded === "string") {
    stops.push({kind: "reviewed", at: clockOf(review.recorded, ctx),
                text: "Reviewed by " + nn(review.model) + (text(review.harness) ? " through " + review.harness : "")});
  }
  var checks = attempt.judged ? list(attempt.checks) : [];
  var shownChecks = [];
  for (var c = 0; c < checks.length; c++) {
    var check = obj(checks[c]);
    shownChecks.push({name: text(check.name) || "a check", said: "exit code " + nn(check.exit_code),
                      passed: check.exit_code === 0});
  }
  var usage = obj(attempt.delegate_usage);
  var facts = [];
  if (isNumber(attempt.seconds)) {
    facts.push({label: "working", value: exactly(attempt.seconds)});
  }
  if (isNumber(attempt.steps)) {
    facts.push({label: attempt.steps === 1 ? "step" : "steps", value: grouped(attempt.steps)});
  }
  var work = workFact(attempt.did_work);
  if (work) {
    facts.push(work);
  }
  if (isNumber(usage.moved)) {
    facts.push({label: "moved", value: tokensShort(usage.moved)});
  }
  if (checks.length) {
    facts.push({label: "checks", value: passedOf(checks) + " of " + checks.length});
  }
  var verdict = null;
  var square = "other";
  if (review) {
    var failed = review.verdict === "fail";
    square = failed ? "failed" : "other";
    var by = nn(review.model) + (text(review.harness) ? " through " + review.harness : "");
    if (isNumber(review.findings)) {
      by += SEP + plural(review.findings, "finding", "findings");
    }
    verdict = {tone: failed ? "failed" : "merged", label: "Review: " + verdictWords(review.verdict), by: by};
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
          facts: facts, checks: shownChecks, stops: stops, verdict: verdict,
          why: attributed ? failureOf(attributed.whose, attributed.why, attributed.by) : null};
}

function askedOf(ctx, run) {
  var asked = ctx.whole ? list(ctx.whole.asked) : [];
  for (var i = 0; i < asked.length; i++) {
    if (obj(asked[i]).run === run) {
      return list(obj(asked[i]).asked);
    }
  }
  return [];
}

function questionsOf(ctx, run) {
  var questions = ctx.whole ? list(ctx.whole.questions) : [];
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
  stops = stops.concat(questionStops(questionsOf(ctx, run), ctx));
  var leg = {run: run, href: runHref(run), number: index + 1, name: "Attempt " + (index + 1), square: "other",
             when: null, shape: null, facts: [], checks: [], stops: stops, verdict: null, why: null};
  if (entry) {
    var pill = finishedPill(entry);
    stops.push({kind: entry.what === "merged" ? "merged" : "ended", at: clockOf(entry.at, ctx),
                text: sentence(nn(entry.what)) + (entry.by !== null && entry.by !== undefined ? ", by " + entry.by : "")});
    leg.when = sentence(nn(entry.what)) + " " + stamp(entry.at, ctx);
    var work = workFact(entry.did_work);
    if (work) {
      leg.facts.push(work);
    }
    if (isNumber(entry.exit_code)) {
      leg.facts.push({label: "exit code", value: String(entry.exit_code)});
    }
    leg.verdict = {tone: pill.tone, label: pill.label, by: null};
    leg.square = entry.failed === true ? "failed" : entry.what === "merged" ? "merged" : "other";
    leg.why = finishedAttribution(entry);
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

// Where a task ended, from its last attempt, with what comes next for it when Routemark printed that.
function terminus(doc, last, lastLive, lastId, waiting, ctx) {
  var next = last && typeof last.next === "string" && !lastLive
      ? command("next~" + bareToken(lastId), last.next, null, "what comes next") : null;
  if (doc && isObject(doc.merge)) {
    var accepted = isNumber(doc.merge.accepted) && doc.merge.accepted > 0
        ? plural(doc.merge.accepted, "finding of the review", "findings of the review") + " accepted at merge" : null;
    return {tone: "merged", title: "Merged", at: stamp(doc.merge.at, ctx),
            commit: shortSha(doc.merge.commit), branch: branchName(doc.merge.branch), lines: [accepted], command: null};
  }
  if (lastLive) {
    return {tone: "route", title: "Running", at: null, lines: ["Still going"], command: null};
  }
  if (last && last.what === "merged") {
    return {tone: "merged", title: "Merged", at: stamp(last.at, ctx), lines: [], command: null};
  }
  if (last && (last.what === "abandoned" || last.what === "stopped" || last.what === "interrupted" ||
               last.what === "held")) {
    return {tone: "neutral", title: sentence(last.what), at: stamp(last.at, ctx),
            lines: [last.by ? "By " + last.by : null], command: next};
  }
  if (waiting.length) {
    return {tone: "waiting", title: "Waiting on you", at: null, lines: [], command: next};
  }
  if (last) {
    return {tone: "quiet", title: finishedPill(last).label, at: stamp(last.at, ctx), lines: [], command: next};
  }
  return {tone: "quiet", title: "Not finished", at: null, lines: [], command: null};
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
    // A document that does not hold the asked run is not this run's: it is not used.
    if (chain.indexOf(id) < 0 && doc.task_run !== id) {
      doc = null;
      docState = false;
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
  var loaded = ctx.attention !== null && ctx.runs !== null && ctx.whole !== null;
  // A run no document knows, and no record names as the one it carried on or was carried on by.
  if (!doc && !entry && !live && !task && !waiting.length && chain.length < 2) {
    return loaded ? missingPage("run", id) : {kind: "reading"};
  }
  var lastId = chain[chain.length - 1];
  var last = ctx.finishedByRun[lastId] || null;
  var lastLive = ctx.liveByRun[lastId] || null;
  // Another attempt of the same task that a document holds, for what the asked one's own entry would say.
  var kin = null;
  for (i = 0; i < chain.length && !kin; i++) {
    kin = ctx.finishedByRun[chain[i]] || ctx.liveByRun[chain[i]] || null;
  }
  var projectPath = (doc && text(doc.project)) || (entry && entry.project) || (live && live.project) ||
                    (task && task.project) || (kin && kin.project) || null;
  if (!projectPath && waiting.length) {
    var firstWaiting = waitingEntries(ctx);
    for (i = 0; i < firstWaiting.length; i++) {
      if (chain.indexOf(firstWaiting[i].entry.run) >= 0 && typeof firstWaiting[i].entry.project === "string") {
        projectPath = firstWaiting[i].entry.project;
      }
    }
  }
  var project = projectRef(ctx, projectPath);
  var named = obj(doc || task || entry || live || kin);
  var kind = (doc && text(doc.kind)) || (task && text(task.kind)) || (live && text(live.kind)) || null;
  var page = {kind: "run", id: id,
              crumbs: [{label: "Runs", href: "runs"},
                       {label: project.name, href: project.key ? "project-" + project.key : null},
                       {label: id, href: null, mono: true}],
              title: kind || "Run " + id, isKind: kind !== null, status: null, sub: null, position: null,
              onlyWaiting: null, facts: [], route: null, live: live ? runningRow(live, ctx) : null, waiting: waiting,
              questions: [], spend: null, claude: null, commands: [], stop: null,
              // The sentence in the read command's place once the box the session lived in is gone.
              readGone: doc ? text(doc.read_command_gone) : null,
              unsaid: doc ? list(doc.could_not_say).map(String) : []};

  // Where the task stands, from its last attempt.
  if (doc && isObject(doc.merge)) {
    page.status = {tone: "merged", label: "Merged · " + stamp(doc.merge.at, ctx)};
  } else if (lastLive) {
    page.status = {tone: "route", label: "Running"};
  } else if (waiting.length) {
    page.status = {tone: "waiting", label: "Waiting on you"};
  } else if (last) {
    var pill = finishedPill(last);
    page.status = {tone: pill.tone, label: pill.label + " · " + stamp(last.at, ctx)};
  }
  var subParts = [project.name];
  if (doc && isObject(doc.merge)) {
    subParts.push("onto " + branchName(doc.merge.branch) + " at " + shortSha(doc.merge.commit));
  }
  var controller = (doc && doc.controller) || (entry && entry.controller) || (live && live.controller) ||
                   (kin && kin.controller) || null;
  if (controller) {
    subParts.push("Controller " + controller);
  }
  page.sub = subParts.join(" · ");
  var at = chain.indexOf(id);
  if (chain.length > 1 && at >= 0) {
    page.position = at === chain.length - 1
        ? {words: "The last of " + chain.length + " attempts at this task.", href: null, run: null}
        : {words: "Attempt " + (at + 1) + " of " + chain.length + ". The task's latest attempt is",
           href: runHref(lastId), run: lastId};
  }

  // A run the documents know only as waiting on the reader: nothing more is said until it finishes.
  if (!doc && !entry && !live && !task && !kin) {
    page.onlyWaiting = "The documents the console reads say only that this run is waiting on you. " +
                       "Its record says more: the first command below prints it.";
    page.commands = commands([
      command("progress~" + bareToken(id), "routemark progress --run " + id, null,
              "everything Routemark recorded about this run")
    ]);
    return page;
  }

  // The facts strip.
  var delegateFact = {label: "Delegate", value: nn(named.model),
                      sub: nn(named.provider) + ", through " + nn(named.harness), mono: true};
  var movedLabel = "The delegate spent on this task";
  if (doc) {
    var docAttempts = list(doc.attempts);
    var seconds = 0;
    var steps = 0;
    var resumed = 0;
    var reviewers = [];
    // Only a judged attempt's checks are a result: one not judged yet carries an empty list.
    var judgedAttempts = 0;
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
      if (!attempt.judged) {
        continue;
      }
      var checks = list(attempt.checks);
      var passed = passedOf(checks);
      // An attempt that ran no checks passed none: it is never "passed on every attempt".
      if (!checks.length || passed !== checks.length) {
        checksPassedEvery = false;
      }
      judgedAttempts += 1;
      lastChecks = {passed: passed, of: checks.length, number: i + 1};
    }
    var checksSub = "no judged result yet";
    if (lastChecks) {
      var where = lastChecks.number === docAttempts.length ? null
                : "on attempt " + lastChecks.number + ", the latest judged";
      var every = !checksPassedEvery ? null
                : judgedAttempts === docAttempts.length ? "passed on every attempt"
                : judgedAttempts > 1 ? "passed on every judged attempt" : null;
      checksSub = where && every ? where + "; " + every : where || every || "on the last attempt";
      if (!lastChecks.of) {
        checksSub = where ? where + "; no checks ran" : "no checks ran";
      }
    }
    page.facts = [
      delegateFact,
      {label: "Controller", value: nn(doc.controller),
       sub: reviewers.length ? "reviews by " + reviewers.join(", ") : "no review recorded", mono: false},
      {label: "Attempts", value: String(docAttempts.length),
       sub: resumed ? "resumed its session " + (resumed === 1 ? "once" : resumed === 2 ? "twice" : resumed + " times")
          : "each in its own session", mono: false},
      {label: "Working time", value: exactly(seconds) || "—", sub: plural(steps, "step", "steps") + " in all", mono: false},
      {label: movedLabel, value: tokensShort(doc.tokens_moved_to_delegate) || "—",
       sub: isNumber(doc.tokens_moved_to_delegate) ? HARNESS_COUNT : MERGED_ONLY,
       mono: false},
      {label: "Checks", value: !lastChecks ? "—" : lastChecks.of ? lastChecks.passed + " of " + lastChecks.of : "None",
       sub: checksSub, mono: false}
    ];
  } else {
    var usage = task ? obj(task.delegate_usage) : {};
    page.facts = [
      delegateFact,
      {label: "Controller", value: controller ? nn(controller) : "—", sub: "started the task", mono: false},
      {label: "Attempts", value: task && isNumber(task.attempts) ? String(task.attempts) : String(chain.length),
       sub: task && isNumber(task.attempts) && task.attempts !== chain.length
          ? chain.length + " of them in the documents the console reads" : "in this task", mono: false},
      {label: "Steps", value: isNumber(usage.steps) ? grouped(usage.steps) : "—", sub: "over all attempts", mono: false},
      {label: movedLabel, value: task ? tokensShort(task.tokens_moved_to_delegate) || "—" : "—",
       sub: task && isNumber(task.tokens_moved_to_delegate) ? HARNESS_COUNT : MERGED_ONLY, mono: false}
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
  page.route = {caption: caption, legs: legs, end: terminus(doc, last, lastLive, lastId, waiting, ctx), legend: legend,
                note: doc ? null : docState === undefined ? RUN_DOCUMENT_ASKING
                    : docState === null ? RUN_DOCUMENT_NONE : RUN_DOCUMENT_FAILED};
  if (last && !lastLive) {
    // OBS-9: what the finished attempt's Controller was told through the wake, where the route ends.
    page.route.end.lines = list(page.route.end.lines).concat(toldLines(last.controller_told));
  }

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
                 label: (tokensShort(used.moved) || "—") +
                        (isNumber(used.cache_read) ? " · cache reads " + tokensShort(used.cache_read) : ""),
                 usage: usageWords({input: used.input, output: used.output, reasoning: used.reasoning}) || null});
    }
    page.spend = {rows: rows, total: tokensShort(doc.tokens_moved_to_delegate), usage: null, note: null};
  } else if (task) {
    var usageNow = obj(task.delegate_usage);
    var words = usageWords({input: usageNow.input, output: usageNow.output, reasoning: usageNow.reasoning,
                            cache_read: obj(usageNow.cache).read});
    page.spend = {rows: [], total: tokensShort(task.tokens_moved_to_delegate),
                  usage: words ? "Over all its attempts: " + words + "." : null, note: text(task.note)};
  }

  // What the Controller itself used on this task (ROU-87), when the reading holds a figure for it.
  page.claude = claudeOnTask(ctx, chain.indexOf(id) < 0 ? chain.concat([id]) : chain);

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

// A delegate's own counts, as its harness gave them: input, output, reasoning, and cache reads beside.
function usageWords(usage) {
  usage = obj(usage);
  var parts = [];
  if (isNumber(usage.input)) {
    parts.push("input " + grouped(usage.input));
  }
  if (isNumber(usage.output)) {
    parts.push("output " + grouped(usage.output));
  }
  if (isNumber(usage.reasoning) && usage.reasoning > 0) {
    parts.push("reasoning " + grouped(usage.reasoning));
  }
  if (isNumber(usage.cache_read)) {
    parts.push("cache reads " + tokensShort(usage.cache_read));
  }
  return parts.join(" · ");
}

// ================================================================ projects

// How a count of tasks came out, in a tile's one line: "All four merged", "3 merged · 1 abandoned".
function outcomesSaid(total, merged, abandoned, inFlight) {
  if (!total) {
    return "No task yet";
  }
  if (merged === total) {
    return total === 1 ? "It merged" : "All " + countWord(total).toLowerCase() + " merged";
  }
  return [merged + " merged", abandoned + " abandoned", inFlight ? inFlight + " in flight" : null]
      .filter(Boolean).join(MID);
}

// The first row of Projects, from what the page already receives. Every tile leads to the list below it.
function projectsTiles(ctx, rows) {
  var toList = {card: "projects", label: "The projects"};
  var merged = mergedTile(ctx, scopeOf(ctx, null));
  var tiles = {};
  // How many projects have a run is a count over the whole record, under any window.
  tiles.projects = wholeOn(!rows.loaded ? {loaded: false, label: "Projects"}
      : {loaded: true, label: "Projects", figure: String(rows.rows.length), side: null,
         line: rows.rows.length ? "Each is one that has a run." : "No project has a run yet.", notes: [], jump: toList},
      ctx);
  tiles.merged = windowOn(!merged.loaded ? {loaded: false, label: "Tasks merged"}
      : merged.empty ? {loaded: true, label: "Tasks merged", side: null, notes: [], empty: merged.empty, jump: toList}
      : {loaded: true, label: "Tasks merged", figure: String(merged.merged), tone: "merged", side: null,
         line: merged.line, notes: [], jump: toList}, ctx);
  tiles.failed = failedTile(ctx, toList);
  if (ctx.disk === null) {
    tiles.disk = {loaded: false, label: "Disk kept"};
  } else {
    var bytes = 0;
    var runs = 0;
    var keeping = 0;
    for (var i = 0; i < ctx.disk.length; i++) {
      var held = obj(ctx.disk[i]);
      bytes += isNumber(held.bytes) ? held.bytes : 0;
      runs += isNumber(held.runs) ? held.runs : 0;
      keeping += 1;
    }
    tiles.disk = !keeping
        ? {loaded: true, label: "Disk kept", side: null, notes: [], jump: toList,
           empty: "Routemark keeps nothing on disk for any project yet."}
        : {loaded: true, label: "Disk kept", figure: room(bytes), side: null, notes: [], jump: toList,
           line: "For " + plural(runs, "run", "runs") + ", in " + plural(keeping, "project", "projects")};
  }
  return tiles;
}

function projectsPage(ctx) {
  var rows = projectRows(ctx);
  return {kind: "projects", tiles: projectsTiles(ctx, rows), table: rows};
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
          moved: tokensShort(task.tokens_moved_to_delegate) || "\u2014", at: stamp(task.when, ctx)};
}

function projectPage(route, ctx) {
  var ref = ctx.projects.byKey[route.key];
  if (!ref) {
    return ctx.whole !== null && ctx.attention !== null ? missingPage("project", route.key) : {kind: "reading"};
  }
  // Under a window, nothing is counted until the window's own document is held.
  if (ctx.window !== null && ctx.report === null) {
    return {kind: "reading"};
  }
  var row = projectRow(ref, ctx);
  var rep = findByProject(ctx.report ? list(ctx.report.projects) : [], ref.path) || {};
  var failures = findByProject(ctx.attention ? list(ctx.attention.failures_by_project) : [], ref.path);
  var tasks = [];
  var attempts = 0;
  var oneAttempt = 0;
  var inFlight = 0;
  var first = null;
  var last = null;
  var i;
  for (i = 0; i < ctx.tasks.length; i++) {
    var task = obj(ctx.tasks[i]);
    if (task.project !== ref.path) {
      continue;
    }
    tasks.push(taskRow(task, ctx, false));
    if (task.outcome === "in-flight") {
      inFlight += 1;  // in flight, not counted: neither its task nor its attempts are in attempts per task
    } else if (isNumber(task.attempts)) {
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
  var outcomeWords = total ? outcomesSaid(total, row.merged, row.abandoned, row.inFlight)
                           : emptyIn(ctx, outcomesSaid(0, 0, 0, 0));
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
  var page = {
    kind: "project", key: ref.key, name: ref.name, path: ref.path,
    span: [span, running.length ? plural(running.length, "run", "runs") + " going now" : "nothing running"]
          .filter(Boolean).join(" \u00b7 "),
    tiles: {
      tasks: windowOn({figure: String(total), line: outcomeWords}, ctx),
      attempts: windowOn({figure: String(attempts),
                          line: [tasks.length > inFlight ? oneDecimal(attempts / (tasks.length - inFlight)) + " per task \u00b7 " +
                                 (oneAttempt ? oneAttempt + " in one attempt" : "none in one attempt")
                                 : tasks.length ? "No task has finished yet" : emptyIn(ctx, "No task yet"),
                                 inFlightWords(inFlight)].filter(Boolean).join(" \u00b7 ")}, ctx),
      // The failed attempts are the records' own count (`/api/attention`), over the whole record.
      failed: wholeOn({figure: failures && isNumber(failures.counted) ? String(failures.counted) : "\u2014",
                       split: split, line: attributionWords(split) || "None"}, ctx),
      moved: windowOn({figure: row.moved,
                       line: movedOverLine(rep.tokens_moved_to_delegate, rep.tokens_moved_to_delegate_tasks,
                                           "their harnesses counted them")}, ctx),
      disk: {figure: row.disk, line: row.diskRuns !== null ? "Kept for " + plural(row.diskRuns, "run", "runs") : "Nothing kept",
             note: row.diskRuns ? CLEAN_UP_NOTE : null}
    },
    running: running,
    waiting: waitingForProject(ctx, ref.path),
    tasks: windowOn({rows: tasks, empty: tasks.length ? null : emptyIn(ctx, "No task on this project has finished yet.")}, ctx),
    failures: wholeOn({rows: failed, more: failures && isNumber(failures.recent_more) ? failures.recent_more : 0,
                       empty: failed.length ? null : "No attempt on this project has failed."}, ctx)
  };
  // Its first line counts the window's tasks: under a window, it says the window.
  if (span !== null && ctx.windowSaid !== null) {
    page.spanWindow = ctx.windowSaid;
  }
  return page;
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

// ================================================================ this machine: what the harnesses answered

// The words, which are the founder's rules (2026-09-20 and 2026-10-07). A harness LISTS a model: Routemark
// concludes nothing from a list, so the one thing said of a listed name is whether it was "used" here or
// "never used here". A login and a provider are never joined: the harness names a login one way and a
// provider another, and nothing it prints links them. Nothing is ordered by a figure: providers and models
// keep the harness's own order, in two groups, used here and then listed and never used here. The sentence
// the server gives about a used model ("said") is shown as given, and nothing is lifted out of it. A
// harness's own "problem" sentence is not shown: it was written for a terminal (it says "above" and "in your
// own terminal"), so the page says its own short line from the facts beside it. No cause is named.

function machineAsked(ctx) {
  if (ctx.machine) {
    return {state: "held", said: null,
            at: isNaN(timeOf(ctx.machine.now)) ? null
                : "The harnesses and the Controllers' commands were asked " + stamp(ctx.machine.now, ctx) + "."};
  }
  return ctx.machineFailed ? {state: "failed", said: MACHINE_FAILED, at: null}
                           : {state: "asking", said: MACHINE_ASKING, at: null};
}

// What the console's answer says could not be read, and any part of it that is not there.
function machineUnsaid(ctx) {
  var out = [];
  if (!ctx.machine) {
    return out;
  }
  var lines = list(ctx.machine.could_not_say);
  for (var i = 0; i < lines.length; i++) {
    if (text(lines[i])) {
      out.push(lines[i]);
    }
  }
  if (!Array.isArray(obj(ctx.machine.discover).harnesses)) {
    out.push("The console's answer does not say which harnesses are on this machine, so nothing is shown of " +
             "their versions or of what they list.");
  }
  if (!Array.isArray(ctx.machine.controllers)) {
    out.push("The console's answer does not say which Controllers are on this machine, so nothing is shown of " +
             "what their commands answer.");
  }
  return out;
}

// A name a harness lists, "provider/model": the provider is the text before the FIRST slash, which is what
// --provider takes, and the model is everything after it ("openrouter/moonshotai/kimi-k3" is the provider
// openrouter and the model moonshotai/kimi-k3).
function listedName(name) {
  var words = String(name);
  var at = words.indexOf("/");
  return at < 0 ? {provider: "", model: words} : {provider: words.slice(0, at), model: words.slice(at + 1)};
}

// What was used here, each harness, provider and model once, in the order the document gives them: from the
// console's answer where the page holds one (it says beside each whether the harness is found now and whether
// its list names the model), from the records otherwise. Null when neither could be read.
function usedHere(ctx) {
  var discover = ctx.machine ? obj(ctx.machine.discover) : {};
  var given = Array.isArray(discover.used) ? discover.used
            : ctx.attention && Array.isArray(ctx.attention.used) ? ctx.attention.used : null;
  if (given === null) {
    return null;
  }
  var out = [];
  var seen = Object.create(null);
  for (var i = 0; i < given.length; i++) {
    if (!isObject(given[i])) {
      continue;
    }
    var one = {harness: word(given[i].harness), provider: word(given[i].provider), model: word(given[i].model),
               effort: text(given[i].effort) ? given[i].effort : null,
               last_used: given[i].last_used, harness_found: given[i].harness_found, listed: given[i].listed,
               said: given[i].said};
    var name = delegateName(one);
    if (!seen[name]) {
      seen[name] = true;
      out.push(one);
    }
  }
  return out;
}

function trackRowOf(ctx, entry) {
  var track = ctx.report ? list(obj(ctx.report.track_record).by_delegate) : [];
  var name = delegateName(entry);
  for (var i = 0; i < track.length; i++) {
    if (delegateName(track[i]) === name) {
      return obj(track[i]);
    }
  }
  return null;
}

// One model used here: when it was last used, what the report's track record counts for it, the page of its
// own where the page has one, and the server's sentence about it, exactly as given: the page makes no
// command box out of words inside a sentence.
function usedModel(ctx, entry) {
  var row = trackRowOf(ctx, entry);
  var record = null;
  if (row) {
    var d = delegateRow(row, ctx);
    record = windowLead(ctx) +
             [plural(d.tasks, "task", "tasks"), d.attempts === "—" ? null : d.attempts + " attempts per task",
              plural(d.failed, "failed attempt", "failed attempts"), d.sentBack + " sent back by review",
              d.inFlight].filter(Boolean).join(MID);
  } else if (ctx.report) {
    record = emptyIn(ctx, "No task of its is in the track record.");
  }
  return {model: nn(entry.model) + (text(entry.effort) ? ", effort level " + entry.effort : ""),
          lastUsed: text(entry.last_used) ? stamp(entry.last_used, ctx) : null,
          record: record, href: delegateHref(ctx, entry), said: text(entry.said)};
}

function hasModel(used, model) {
  for (var i = 0; i < used.length; i++) {
    if (nn(used[i].model) === model) {
      return true;
    }
  }
  return false;
}

// One provider's line: its name as it stands before the slash, whether it was used here, its counts, the
// models used here, and the names it lists that were never used here.
function providerLine(ctx, harness, provider, listSaid) {
  var models = [];
  var never = [];
  var i;
  for (i = 0; i < provider.listed.length; i++) {
    for (var j = 0; j < provider.used.length; j++) {
      if (nn(provider.used[j].model) === provider.listed[i]) {
        models.push(usedModel(ctx, provider.used[j]));
      }
    }
    if (!hasModel(provider.used, provider.listed[i])) {
      never.push(provider.listed[i]);
    }
  }
  for (i = 0; i < provider.used.length; i++) {
    if (provider.listed.indexOf(nn(provider.used[i].model)) < 0) {
      models.push(usedModel(ctx, provider.used[i]));
    }
  }
  var counts = !provider.used.length ? provider.listed.length + " listed"
      : provider.used.length + " used" + (provider.inList ? MID + provider.listed.length + " listed"
                                          : listSaid ? MID + listSaid : "");
  return {key: harness + "|" + provider.name, name: provider.name === "" ? "no provider named" : provider.name,
          used: provider.used.length > 0, state: provider.used.length ? "used" : "never used here",
          counts: counts, models: models,
          more: never.length ? {label: models.length ? never.length + " more it lists, never used here"
                                      : plural(never.length, "model", "models") + " it lists, never used here",
                                names: never} : null};
}

// One harness's providers, in two groups: those used here, then those it lists and never used here. Each
// group keeps the harness's own order; a provider used here that its list does not name follows those it
// does, in the order the records give them.
function providersOf(ctx, harness, names, used, listSaid) {
  var order = [];
  var byName = Object.create(null);
  function provider(name) {
    if (!byName[name]) {
      byName[name] = {name: name, listed: [], used: [], inList: false};
      order.push(byName[name]);
    }
    return byName[name];
  }
  var i;
  for (i = 0; i < names.length; i++) {
    var one = listedName(names[i]);
    var listedBy = provider(one.provider);
    listedBy.inList = true;
    if (listedBy.listed.indexOf(one.model) < 0) {
      listedBy.listed.push(one.model);
    }
  }
  for (i = 0; i < used.length; i++) {
    provider(nn(used[i].provider)).used.push(used[i]);
  }
  var lines = [];
  var usedCount = 0;
  var stray = 0;
  for (var group = 0; group < 2; group++) {
    for (i = 0; i < order.length; i++) {
      if ((order[i].used.length > 0) === (group === 0)) {
        lines.push(providerLine(ctx, harness, order[i], listSaid));
        if (group === 0) {
          usedCount += 1;
          stray += order[i].inList ? 0 : 1;
        }
      }
    }
  }
  var listed = 0;
  for (i = 0; i < order.length; i++) {
    listed += order[i].inList ? 1 : 0;
  }
  return {lines: lines, listed: listed, used: usedCount, stray: stray};
}

// One harness: what it answered (its version, where it is, the logins it reports, the models it lists) and
// what was used here through it. `given` is its entry in the console's answer, or null where the page holds
// none, and then nothing is said of a version or a list.
//
// When a question to the harness went unanswered its entry carries a "problem". That sentence was written for
// a terminal, so the page reads only that it is there and says its own line from the facts beside it, each
// one short sentence that names no cause: no version; no list; the list read and no login.
function harnessLine(ctx, name, given, used) {
  var unanswered = given !== null && text(given.problem) !== null;
  var names = [];
  var listedNames = given && Array.isArray(given.models) ? given.models : [];
  var i;
  var met = Object.create(null);
  for (i = 0; i < listedNames.length; i++) {
    if (text(listedNames[i]) !== null && !met[listedNames[i]]) {
      met[listedNames[i]] = true;
      names.push(listedNames[i]);
    }
  }
  // A list is unread when a question to the harness went unanswered and no name came back: said so, and
  // never shown as an empty list or a zero.
  var unread = unanswered && !names.length;
  var read = given !== null && !unread;
  var providers = providersOf(ctx, name, names, used,
                              given === null ? null : unread ? "its list was not read" : "not in its list today");
  // Logins that could not be read are never said to be none. With a question unanswered and no login
  // reported, they are said to be unread only where the version and the list were both read, so that the
  // question left is the one about logins; otherwise nothing is said of them either way.
  var logins = null;
  var loginsUnread = false;
  if (given && Array.isArray(given.logins)) {
    var reported = [];
    for (i = 0; i < given.logins.length; i++) {
      if (text(given.logins[i]) !== null) {
        reported.push(given.logins[i]);
      }
    }
    if (reported.length || !unanswered) {
      logins = {names: reported, none: reported.length ? null : "It reports no login."};
    } else {
      loginsUnread = names.length > 0 && text(given.version) !== null;
    }
  }
  var tasks = null;
  var failed = null;
  var sentBack = null;
  var track = ctx.report ? list(obj(ctx.report.track_record).by_delegate) : [];
  for (i = 0; i < track.length; i++) {
    var row = obj(track[i]);
    if (nn(row.harness) === name) {
      tasks = (tasks || 0) + (isNumber(row.tasks) ? row.tasks : 0);
      failed = (failed || 0) + (isNumber(row.failed) ? row.failed : 0);
      sentBack = (sentBack || 0) + countOf(row.sent_back);
    }
  }
  var parts = [];
  if (given) {
    parts.push(unread ? "its list was not read"
             : names.length ? plural(providers.listed, "provider listed", "providers listed") : "it lists no model");
  }
  var usedAt = parts.length;
  parts.push(used.length ? plural(used.length, "model used here", "models used here") : "none used here");
  if (tasks !== null) {
    parts.push(plural(tasks, "task", "tasks"));
    parts.push(plural(failed, "failed attempt", "failed attempts"));
    parts.push(sentBack + " sent back by review");
  }
  // A used model that no list read today names: by the server's own word where it gives one (`listed`), by
  // the list itself where it gives none.
  var strayModels = 0;
  for (i = 0; i < used.length; i++) {
    var named = used[i].listed === true ||
                (used[i].listed === undefined && read && names.indexOf(providerModel(used[i])) >= 0);
    strayModels += named ? 0 : 1;
  }
  // DISC-4, CON-1 (2026-12-09): the version the last merged task on this machine ran with, as the server read it
  // (`versions_ran`), shown beside the installed one and never compared with it. None where the server gives none.
  var lastMerged = null;
  var ran = ctx.machine ? list(ctx.machine.versions_ran) : [];
  for (i = 0; i < ran.length; i++) {
    if (word(obj(ran[i]).harness) === name) {
      lastMerged = text(obj(ran[i]).last_merged);
    }
  }
  var card = {key: name, name: name, version: given ? text(given.version) : null, lastMerged: lastMerged,
                 executable: given ? text(given.executable) : null, logins: logins,
                 // The document's own null: the harness was asked and gave no version.
                 noVersion: given !== null && given.version === null ? "It did not answer --version." : null,
                 unread: unread ? "Its list of models was not read, so nothing is said here about what it lists." : null,
                 loginsUnread: loginsUnread ? "Its logins could not be read just now." : null,
                 summary: parts.join(MID), providers: providers.lines,
                 // Only a list that was read can be said to name no model.
                 empty: providers.lines.length || !given || unread ? null
                      : "It lists no model, and none was used here."};
  // Its tasks, failed attempts and work sent back are the report's track record: under a window, the window's.
  // The models used here are `/api/attention`'s, over the whole record, and say so.
  if (tasks !== null) {
    windowOn(card, ctx);
    if (ctx.windowSaid !== null) {
      card.summaryParts = parts.map(function (part, at) {
        return at === usedAt ? {window: WHOLE_RECORD, text: part} : part;
      });
    }
  }
  return {card: card,
          read: read, listedProviders: read ? providers.listed : 0, listedModels: read ? names.length : 0,
          usedProviders: providers.used, strayProviders: read ? providers.stray : providers.used,
          strayModels: strayModels};
}

// A harness the records name and the console's answer does not: used here, and not among those found now.
function goneLine(ctx, name, used) {
  var said = [];
  var notFound = false;
  for (var i = 0; i < used.length; i++) {
    notFound = notFound || used[i].harness_found === false;
    var words = text(used[i].said);
    if (words && said.indexOf(words) < 0) {
      said.push(words);
    }
  }
  if (!said.length) {
    said.push(notFound ? name + " is not found on this machine now."
                       : "The console's answer does not name " + name + " among this machine's harnesses.");
  }
  // Its sentence is said once, on its card, and not again beside each of its models.
  var plain = [];
  for (var j = 0; j < used.length; j++) {
    plain.push({harness: used[j].harness, provider: used[j].provider, model: used[j].model,
                last_used: used[j].last_used});
  }
  return {key: name, name: name, said: said,
          summary: (notFound ? "not found on this machine now" : "not among the harnesses asked") + MID +
                   plural(used.length, "model used here", "models used here"),
          providers: providersOf(ctx, name, [], plain, null).lines, notFound: notFound};
}

// Every harness: those the console's answer names, in its order, then those only the records name. With no
// answer held, the harnesses the records name, and nothing said of a version or a list.
function machineHarnesses(ctx) {
  var discover = ctx.machine ? obj(ctx.machine.discover) : {};
  var answered = Array.isArray(discover.harnesses) ? discover.harnesses : null;
  var used = usedHere(ctx);
  var byHarness = Object.create(null);
  var order = [];
  var i;
  for (i = 0; used !== null && i < used.length; i++) {
    var through = nn(used[i].harness);
    if (!byHarness[through]) {
      byHarness[through] = [];
      order.push(through);
    }
    byHarness[through].push(used[i]);
  }
  var found = {answered: answered !== null, usedKnown: used !== null, harnesses: [], gone: [], unread: [],
               notFound: [], lists: 0, listedProviders: 0, listedModels: 0, usedProviders: 0, strayProviders: 0,
               usedModels: used === null ? 0 : used.length, strayModels: 0};
  function count(line) {
    found.listedProviders += line.listedProviders;
    found.listedModels += line.listedModels;
    found.usedProviders += line.usedProviders;
    found.strayProviders += line.strayProviders;
    found.strayModels += line.strayModels;
  }
  var seen = Object.create(null);
  for (i = 0; answered !== null && i < answered.length; i++) {
    if (!isObject(answered[i])) {
      continue;
    }
    var given = answered[i];
    var name = word(given.name);
    if (seen[name]) {
      continue;
    }
    seen[name] = true;
    var line = harnessLine(ctx, name, given, byHarness[name] || []);
    found.harnesses.push(line.card);
    found.lists += line.read ? 1 : 0;
    if (line.card.unread) {
      found.unread.push(name);
    }
    count(line);
  }
  for (i = 0; i < order.length; i++) {
    if (seen[order[i]]) {
      continue;
    }
    var mine = byHarness[order[i]];
    var unasked = harnessLine(ctx, order[i], null, mine);
    if (answered !== null) {
      var gone = goneLine(ctx, order[i], mine);
      if (gone.notFound) {
        found.notFound.push(order[i]);
      }
      delete gone.notFound;
      found.gone.push(gone);
    } else {
      found.harnesses.push(unasked.card);
    }
    count(unasked);
  }
  return found;
}

// The section's first row: how many harnesses, and how many providers and models were used here. How many
// the harnesses list today is a fact of its own, said in a sentence beneath the figure and never laid out as
// "K of N": the two are not a ratio, since what was used here need not be in any list read today, and how
// many of those used are in none is said in the sentence after it.
function harnessTiles(ctx, found, jump) {
  var asked = machineAsked(ctx);
  var harnesses = {loaded: true, label: "Harnesses", side: null, notes: [], jump: jump};
  if (!found.answered) {
    harnesses.empty = asked.state === "asking" ? "Asking the harnesses…"
                    : asked.state === "failed" ? "The console did not answer."
                    : "The console's answer does not say which harnesses are here.";
  } else {
    var names = [];
    var i;
    for (i = 0; i < found.harnesses.length; i++) {
      names.push(found.harnesses[i].name);
    }
    harnesses.figure = String(names.length);
    harnesses.line = names.length ? joinedWords(names) : "Routemark found no harness on this machine.";
    for (i = 0; i < found.unread.length; i++) {
      harnesses.notes.push(found.unread[i] + "'s list of models was not read.");
    }
    for (i = 0; i < found.notFound.length; i++) {
      harnesses.notes.push(found.notFound[i] + " was used here and is not found on this machine now.");
    }
  }
  function usedTile(label, usedCount, listed, stray, none, one, many) {
    if (!found.usedKnown) {
      return ctx.attention === null ? {loaded: false, label: label}
           : {loaded: true, label: label, side: null, notes: [], empty: USED_UNREAD, jump: jump};
    }
    var notes = [];
    if (found.answered && found.lists) {
      notes.push("The harnesses list " + plural(listed, one, many) + " today.");
    }
    if (found.answered && stray) {
      notes.push(plural(stray, "used here is", "used here are") + " in no list read today.");
    }
    return {loaded: true, label: label, figure: String(usedCount), side: null,
            line: usedCount ? null : none, notes: notes, jump: jump};
  }
  return {harnesses: harnesses,
          providers: usedTile("Providers used", found.usedProviders, found.listedProviders, found.strayProviders,
                              "No provider has been used here yet.", "provider", "providers"),
          models: usedTile("Models used", found.usedModels, found.listedModels, found.strayModels,
                           "No model has been used here yet.", "model", "models")};
}

function tasksTile(ctx, jump) {
  if (!ctx.report) {
    return windowOn({loaded: false, label: "Tasks"}, ctx);
  }
  var delegated = obj(ctx.report.delegated);
  var total = isNumber(delegated.chains_total) ? delegated.chains_total : 0;
  return windowOn({loaded: true, label: "Tasks", figure: String(total), side: null, notes: [], jump: jump,
                   line: total ? outcomesSaid(total, isNumber(delegated.merged) ? delegated.merged : 0,
                                              isNumber(delegated.abandoned) ? delegated.abandoned : 0,
                                              isNumber(delegated.in_flight) ? delegated.in_flight : 0)
                               : emptyIn(ctx, outcomesSaid(0, 0, 0, 0))}, ctx);
}

// Failed attempts and whose they were, as the project's and the delegate's own pages draw them: the count,
// the split by attribution in the report's order, and the same in words.
function failedTile(ctx, jump) {
  if (!ctx.report) {
    return windowOn({loaded: false, label: "Failed attempts"}, ctx);
  }
  var failures = obj(ctx.report.failures);
  var counted = isNumber(failures.counted) ? failures.counted : 0;
  var split = counted ? attributionRows(failures.by_attribution) : [];
  return windowOn({loaded: true, label: "Failed attempts", figure: String(counted), side: null, split: split,
                   line: attributionWords(split) || "None", notes: [], jump: jump}, ctx);
}

// The work sent back by review, on a tile of its own beside the failed attempts (the founder's 1 A of
// 2026-10-08): the count, whose each was, and what came of their tasks. On Runs it leads nowhere: the list of
// what finished says an attempt sent back among everything else that finished, and is not a list of them.
function sentBackTile(ctx, jump) {
  if (!ctx.report) {
    return windowOn({loaded: false, label: SENT_BACK}, ctx);
  }
  var sent = obj(ctx.report.sent_back);
  var counted = countOf(sent.counted);
  var split = counted ? attributionRows(sent.by_attribution) : [];
  return windowOn({loaded: true, label: SENT_BACK, figure: String(counted), side: null, split: split,
                   line: attributionWords(split) || "None", notes: counted ? [sentence(sentBackTasks(sent)) + "."] : [],
                   jump: jump}, ctx);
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
  var found = machineHarnesses(ctx);
  var asked = machineAsked(ctx);
  var tiles = harnessTiles(ctx, found, {card: "harnesses", label: "The harnesses"});
  tiles.tasks = tasksTile(ctx, {card: "track", label: "The track record"});
  tiles.failed = failedTile(ctx, {card: "track", label: "The track record"});
  tiles.sentBack = sentBackTile(ctx, {card: "track", label: "The track record"});
  var empty = null;
  if (!found.harnesses.length && !found.gone.length) {
    empty = found.answered ? "Routemark found no harness on this machine, and the records name none."
          : !found.usedKnown ? (ctx.attention === null ? null : USED_UNREAD)
          : "The records name no harness: nothing has been delegated from this machine yet.";
  }
  return {kind: "delegates", asked: asked, unsaid: machineUnsaid(ctx), tiles: tiles,
          harnesses: found.harnesses, gone: found.gone, empty: empty,
          table: table, basis: text(record.basis),
          tooFewUnder: isNumber(record.too_few_under) ? record.too_few_under : null};
}

// A pip per attempt, from the counts the track record keeps for a kind of task: the failed ones, then those sent
// back by review, then the others. Counts, not an order of events.
function pipsFor(attempts, failed, sentBack) {
  var pips = [];
  var shown = Math.min(attempts, PIPS_AT_MOST);
  for (var i = 0; i < shown; i++) {
    pips.push(i < failed ? "failed" : i < failed + sentBack ? "sent" : "other");
  }
  return {pips: pips, more: attempts > shown ? attempts - shown : 0};
}

function delegatePage(route, ctx) {
  var ref = ctx.delegates.byKey[route.key];
  if (!ref) {
    return ctx.whole !== null && ctx.attention !== null ? missingPage("delegate", route.key) : {kind: "reading"};
  }
  // Under a window, nothing is counted until the window's own document is held.
  if (ctx.window !== null && ctx.report === null) {
    return {kind: "reading"};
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
              tasks: {rows: tasks, empty: tasks.length ? null : emptyIn(ctx, "No task it did is in the report.")},
              note: "Counted under the model Routemark was asked to start. A harness that routed the work to " +
                    "another model would still be counted here: Routemark records no other name."};
  // Its tiles, its kinds and its tasks are the report's: under a window, the window's.
  windowOn(page, ctx);
  if (ctx.windowSaid !== null) {
    page.noRecord = WINDOW_EMPTY;
  }
  if (row) {
    var d = delegateRow(row, ctx);
    var split = attributionRows(row.failed_by);
    var sentSplit = attributionRows(row.sent_back_by);
    page.tiles = {
      tasks: {figure: String(d.tasks), line: d.setAside ? d.setAside + " more set aside, not counted" : "None set aside"},
      merged: {figure: String(isNumber(row.merged) ? row.merged : 0),
               line: !d.tasks ? "No counted task"
                   : row.merged === d.tasks ? "Every counted task"
                   : [isNumber(row.abandoned) ? row.abandoned + " abandoned" : null,
                      isNumber(row.in_flight) && row.in_flight ? row.in_flight + " in flight" : null].filter(Boolean).join(" \u00b7 ")},
      attempts: {figure: d.attempts, line: plural(d.counted !== null ? d.counted : 0, "attempt", "attempts") +
                                           (d.inFlight ? " · " + d.inFlight : "")},
      failed: {figure: String(d.failed), split: split, line: attributionWords(split) || "None"},
      sentBack: {figure: String(d.sentBack), split: sentSplit, line: attributionWords(sentSplit) || "None"},
      moved: {figure: d.moved,
              line: movedOverLine(row.tokens_moved_to_delegate, row.tokens_moved_to_delegate_tasks,
                                  "its harness counted them")}
    };
    var kinds = list(row.by_kind);
    for (i = 0; i < kinds.length; i++) {
      var kind = obj(kinds[i]);
      // Whose they were, the failed and the sent back together, as the report's "Attributed" line says them.
      var kindSplit = attributionRows(together(kind.failed_by, kind.sent_back_by));
      var attempts = isNumber(kind.attempts) ? kind.attempts : 0;
      var failed = isNumber(kind.failed) ? kind.failed : 0;
      var sentBack = countOf(kind.sent_back);
      var pips = pipsFor(attempts, failed, sentBack);
      page.kinds.push({kind: text(kind.kind) || "No kind given", hasKind: text(kind.kind) !== null,
                       tooFew: kind.too_few_to_compare === true,
                       tasks: isNumber(kind.tasks) ? kind.tasks : 0, attempts: attempts,
                       pips: pips.pips, morePips: pips.more, failed: failed, sentBack: sentBack,
                       whose: attributionWords(kindSplit).toLowerCase() || "\u2014",
                       moved: tokensShort(kind.tokens_moved_to_delegate) || "\u2014"});
    }
  }
  return page;
}

// ================================================================ this machine

function machinePage(ctx) {
  var a = ctx.attention;
  var found = machineHarnesses(ctx);
  var controllers = machineControllers(ctx);
  var tiles = harnessTiles(ctx, found, {href: "delegates", label: "Delegates"});
  tiles.controllers = controllersTile(ctx, controllers, "Controllers", {href: "controllers", label: "Controllers"});
  tiles.skills = skillsTile(ctx);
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
  if (text(obj(report.sent_back).definition)) {
    definitions.push({title: "What counts as sent back by review", text: obj(report.sent_back).definition});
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
    facts.push(factIn(ctx, plural(direct.total, "piece of work", "pieces of work") +
                           " your Controller did itself, not delegated" +
                           (isNumber(direct.ended) ? "; " + direct.ended + " ended" : "") + "."));
  }
  if (isNumber(delegated.abandoned_set_aside) && delegated.abandoned_set_aside > 0) {
    facts.push(factIn(ctx, plural(delegated.abandoned_set_aside, "abandoned task is", "abandoned tasks are") +
                           " set aside from the track record: stopped by a person, asked and not continued, or never did work."));
  }
  var leftOut = obj(report.left_out);
  if (isNumber(leftOut.unreadable_records) && leftOut.unreadable_records > 0) {
    // The machine's own count: no window narrows it.
    facts.push(wholeIn(ctx, plural(leftOut.unreadable_records, "record", "records") +
                            " could not be read and are left out of the report."));
  }
  var unreadable = ctx.runs ? list(ctx.runs.unreadable) : [];
  for (var u = 0; u < unreadable.length; u++) {
    facts.push("The record of run " + nn(unreadable[u]) + " could not be read.");
  }
  return {
    kind: "machine",
    asked: machineAsked(ctx),
    unsaid: couldNotSay(ctx).concat(machineUnsaid(ctx)),
    tiles: tiles,
    // One line per harness, each opening to its providers and they to their models: what the "Harnesses and
    // models used" card held, and what each harness answered.
    delegates: {lines: found.harnesses, gone: found.gone,
                count: found.answered ? plural(found.harnesses.length, "harness", "harnesses") : null,
                empty: found.harnesses.length || found.gone.length ? null
                     : found.answered ? "Routemark found no harness on this machine, and the records name none."
                     : !found.usedKnown ? (a === null ? null : USED_UNREAD) : "Nothing has been used yet."},
    controllers: {lines: controllers.lines, others: controllers.others, limit: DESKTOP_LIMIT,
                  count: controllers.answered ? plural(controllers.lines.length, "Controller", "Controllers") : null,
                  empty: controllersEmpty(ctx, controllers)},
    disk: {loaded: ctx.disk !== null, rows: disk, total: room(total),
           empty: ctx.disk !== null && !disk.length ? "Routemark keeps nothing on disk for any project yet." : null,
           // `routemark clean-up` takes no project: the bare command (cli.py).
           cleanUp: disk.length ? {said: CLEAN_UP_SAID,
                                   command: command("clean-up", CLEAN_UP, null,
                                                    "takes back what merged or abandoned attempts left in their working areas")}
                                : null},
    reviewers: windowOn({loaded: ctx.report !== null, rows: reviewerRows,
                         total: isNumber(reviewers.reviews) ? plural(reviewers.reviews, "review", "reviews") : null,
                         leftOut: isNumber(reviewers.left_out) && reviewers.left_out > 0
                             ? plural(reviewers.left_out, "review", "reviews") + " left out" : null,
                         empty: ctx.report !== null && !reviewerRows.length
                             ? emptyIn(ctx, "No review has been recorded yet.") : null}, ctx),
    skills: a === null ? null : a.skills && typeof a.skills.said === "string"
        ? {said: a.skills.said, command: command("skills", a.skills.command, whoseOf(a.skills.whose), null)}
        : {said: "The skills copy is this version's: there is nothing to say about it.", command: null},
    facts: facts,
    definitions: definitions
  };
}

// ================================================================ this machine: its Controllers

// A Controller's two versions (the founder, 2026-10-07, both, labelled): the one it did its last task as,
// with its date, which the report reads from the Controller's own session (`controller_versions` on each of
// its rows, whose LAST entry is the version the task ended as: the one fact the page reads from the list,
// which is not a history); and the one its command on the PATH answers, which moves the moment the user
// updates. The second is labelled in his words, "Installed for the terminal", with the version exactly as
// the console's answer gives it; `terminalSaid` is the one place it is worded.

// "today, 01:52" and "yesterday, 18:20" as they are; any other day with "on" before it.
function onDay(iso, ctx) {
  var said = stamp(iso, ctx);
  return /^(today|yesterday),/.test(said) ? said : "on " + said;
}

function terminalSaid(given) {
  var name = word(given.command);
  if (text(given.executable) === null) {
    return "No " + name + " command on this machine's PATH.";
  }
  if (text(given.version) === null) {
    return "Its " + name + " command did not answer --version.";
  }
  return "Installed for the terminal: " + given.version;
}

// Every Controller name the records carry, once each, in the order met: the report's rows of the
// Controller's own usage (its merged tasks, then its direct work), the runs going now, what finished. A run
// whose Controller was not recorded carries the server's plain words for that, which are no name, and a row
// of the report carries none at all: neither gets a card, so the work that names no Controller is said once,
// with how many merged tasks and pieces of direct work the report holds of it. Without that line the first
// row's count of merged tasks and the cards' counts do not add up, and nothing says why.
var NO_NAME_RECORDED = "not recorded";

// Which Controllers the records name is read over the whole record, so a Controller keeps its line under any
// window.
function recordedControllers(ctx) {
  var usage = ctx.whole ? obj(ctx.whole.claude_usage) : {};
  var groups = [list(usage.tasks), list(usage.direct), ctx.live, ctx.finished];
  var names = [];
  var unnamed = [0, 0, 0, 0];
  for (var g = 0; g < groups.length; g++) {
    for (var i = 0; i < groups[g].length; i++) {
      var name = text(obj(groups[g][i]).controller);
      if (name === null || name === NO_NAME_RECORDED) {
        // A row of the report with nothing there names none. A run going now or just finished carries a
        // name or the server's words for none, so one with nothing there is passed over.
        if (g < 2 || name !== null) {
          unnamed[g] += 1;
        }
      } else if (names.indexOf(name) < 0) {
        names.push(name);
      }
    }
  }
  var said = null;
  var counted = unnamed[0] + unnamed[1];
  if (counted) {
    said = joinedWords([unnamed[0] ? plural(unnamed[0], "merged task", "merged tasks") : null,
                        unnamed[1] ? plural(unnamed[1], "piece of work done directly", "pieces of work done directly")
                                   : null]) +
           (counted === 1 ? " names no Controller, so it is" : " name no Controller, so they are") +
           " counted for none of them.";
  } else if (unnamed[2] + unnamed[3]) {
    said = "Some work on the records names no Controller.";
  }
  return {names: names, unnamed: said};
}

// Its own usage per merged task, where the report gives it for this Controller: its part of the headline's
// split by Controller, or the headline itself when its caption names this one Controller. Worded as the
// overview's tile words it.
function controllerUsage(ctx, recordedAs, merged) {
  var served = ctx.report ? ctx.report.claude_usage : null;
  if (!ctx.report) {
    return {usage: null, none: null};
  }
  if (!isObject(served)) {
    return {usage: null, none: CLAUDE_NOT_SERVED};
  }
  var headline = obj(served.headline);
  var who = null;
  for (var i = 0; i < merged.length && who === null; i++) {
    who = text(merged[i].who);
  }
  var part = null;
  if (isObject(headline.by_controller)) {
    if (has(headline.by_controller, recordedAs)) {
      part = obj(headline.by_controller[recordedAs]);
      who = text(part.who) || who;
    }
  } else if (who !== null && text(headline.whose) === who + "'s") {
    part = headline;
  }
  if (part === null || !isNumber(part.fresh_per_task)) {
    return {usage: null, none: "The report has no figure of its own cost of delegating per merged task."};
  }
  var tasks = isNumber(part.tasks) ? part.tasks : 0;
  // The loop's mean over this Controller's tasks that have one, the rest said as left out (his A of 2026-10-29);
  // where none has one, "No figure" with the count and its usage inside the window, named as such.
  var loop = isNumber(part.loop_per_task);
  var without = isNumber(part.without_loop) ? part.without_loop : null;
  return {usage: {label: (who ? who + "'s" : "Its") + PER_MERGED_TASK,
                  figure: loop ? tokensShort(part.loop_per_task) : "No figure",
                  exact: loop ? grouped(part.loop_per_task) + THE_DELEGATION_ITSELF +
                                (without ? "; " + without + " of its " + plural(tasks, "merged task", "merged tasks") +
                                           " with a figure " + (without === 1 ? "has" : "have") +
                                           " no reading of the delegation itself and " +
                                           (without === 1 ? "is" : "are") + " not in it." : "")
                      : without === null ? null
                      : without + " of its " + plural(tasks, "merged task", "merged tasks") + " with a figure " +
                        (without === 1 ? "has" : "have") + " no reading of the delegation itself; their usage inside " +
                        "the window is " + grouped(part.fresh_per_task) + " fresh tokens per task.",
                  side: "over " + (loop && without ? (tasks - without) + " of " : "") +
                        plural(tasks, "merged task", "merged tasks"),
                  cache: isNumber(part.cache_read_per_task)
                      ? "Its cache reads, " + grouped(part.cache_read_per_task) + OVER_THE_WINDOW : null,
                  approximate: headline.approximate === true ? CLAUDE_APPROXIMATE : null},
          none: null};
}

// One Controller: `recordedAs` is the name the records carry for it; `given` is its entry in the console's
// answer, or null where the page holds none, and then nothing is said of a command.
//
// What it says of the Controller's tasks comes from the report, and how many of its runs are going now from
// the runs. A document the page does not hold yet is never a zero: `last` and `merged` are null until the
// report has come, `started` holds only the counts whose document is held, and `startedReading` says one is
// still being read, which the drawing says in the page's usual words.
function controllerLine(ctx, recordedAs, given) {
  var usage = ctx.report ? obj(ctx.report.claude_usage) : {};
  function mine(row) {
    return obj(row).controller === recordedAs;
  }
  var merged = list(usage.tasks).filter(mine);
  var direct = list(usage.direct).filter(mine);
  var running = ctx.live.filter(mine).length;
  // The newest of its rows that names a version: an empty list and no list are both passed over. Rows
  // arrive newest first, tasks and then direct work, so a later row is taken only when its time is later.
  // `latest` is the time of its newest row of all, named or not: "Did its last task as" is said only when
  // the version is that row's, never an older task's (Codex, 2026-10-07).
  var newest = null;
  var latest = NaN;
  function consider(row, at) {
    var versions = list(obj(row).controller_versions).filter(function (version) { return text(version) !== null; });
    var when = timeOf(at);
    if (!isNaN(when) && (isNaN(latest) || when > latest)) {
      latest = when;
    }
    if (versions.length && (newest === null || (!isNaN(when) && (isNaN(newest.when) || when > newest.when)))) {
      newest = {versions: versions, at: at, when: when};
    }
  }
  var i;
  // The version it did its last task as is read over the whole record, under any window.
  var everything = ctx.whole ? obj(ctx.whole.claude_usage) : {};
  var everyMerged = list(everything.tasks).filter(mine);
  var everyDirect = list(everything.direct).filter(mine);
  for (i = 0; i < everyMerged.length; i++) {
    consider(everyMerged[i], everyMerged[i].merged_at);
  }
  for (i = 0; i < everyDirect.length; i++) {
    consider(everyDirect[i], everyDirect[i].ended_at);
  }
  var last = null;
  if (ctx.whole) {
    var ended = newest === null ? null : newest.versions[newest.versions.length - 1];
    last = newest === null ? "No task of its in the report names a version yet."
         : isNaN(newest.when) ? "Did its last task as " + ended + "; the report gives it no date."
         : latest > newest.when ? "The last task of its that names a version was done as " + ended + ", " +
                                  onDay(newest.at, ctx) + ". Its newer work names none."
         : "Did its last task as " + ended + ", " + onDay(newest.at, ctx) + ".";
  }
  var started = [];
  if (ctx.report) {
    started.push(plural(merged.length, "task merged", "tasks merged"));
  }
  if (ctx.runs) {
    started.push(running + " running now");
  }
  if (ctx.report) {
    started.push(plural(direct.length, "piece of work done directly", "pieces of work done directly"));
  }
  var models = [];
  var rows = merged.concat(direct);
  for (i = 0; i < rows.length; i++) {
    var byModel = obj(rows[i].by_model);
    for (var model in byModel) {
      if (has(byModel, model) && models.indexOf(model) < 0) {
        models.push(model);
      }
    }
  }
  var own = controllerUsage(ctx, recordedAs, merged);
  // What it merged, did directly and ran on, and its own usage, are the report's: under a window, the window's.
  return windowOn({key: recordedAs, name: given ? text(given.name) || recordedAs : recordedAs, recordedAs: recordedAs,
                   last: last,
                   terminal: given ? terminalSaid(given) : null, where: given ? text(given.executable) : null,
                   merged: ctx.report ? plural(merged.length, "task merged", "tasks merged") : null,
                   started: started.length ? started.join(MID) : null,
                   startedReading: !ctx.report || !ctx.runs,
                   usage: own.usage, usageNone: own.none, models: models,
                   modelsSaid: models.length ? "It ran on " + joinedWords(models) + "."
                             : ctx.report ? emptyIn(ctx, "No task of its in the report names a model.") : null}, ctx);
}

// Every Controller: those the console's answer names, each joined to the records by the name they carry
// for it, and a line for any other name on a record. With no answer held, a card per name on the records.
function machineControllers(ctx) {
  var answered = ctx.machine && Array.isArray(ctx.machine.controllers) ? ctx.machine.controllers : null;
  var recorded = recordedControllers(ctx);
  var names = recorded.names;
  var lines = [];
  var others = recorded.unnamed ? [{name: null, said: recorded.unnamed}] : [];
  var i;
  if (answered === null) {
    for (i = 0; i < names.length; i++) {
      lines.push(controllerLine(ctx, names[i], null));
    }
    return {answered: false, lines: lines, others: others};
  }
  var seen = Object.create(null);
  for (i = 0; i < answered.length; i++) {
    if (!isObject(answered[i])) {
      continue;
    }
    var given = answered[i];
    var recordedAs = text(given.recorded_as) || text(given.name) || "not recorded";
    if (!seen[recordedAs]) {
      seen[recordedAs] = true;
      lines.push(controllerLine(ctx, recordedAs, given));
    }
  }
  for (i = 0; i < names.length; i++) {
    if (!seen[names[i]]) {
      others.push({name: names[i], said: "Work is recorded under the name “" + names[i] +
                                         "”, which is not a Controller Routemark finds on this machine."});
    }
  }
  return {answered: true, lines: lines, others: others};
}

function controllersTile(ctx, found, label, jump) {
  var asked = machineAsked(ctx);
  var model = {loaded: true, label: label, side: null, notes: [], jump: jump};
  if (!found.answered) {
    model.empty = asked.state === "asking" ? "Asking their commands…"
                : asked.state === "failed" ? "The console did not answer."
                : "The console's answer does not say which Controllers are here.";
    return model;
  }
  var names = [];
  for (var i = 0; i < found.lines.length; i++) {
    names.push(found.lines[i].name);
  }
  model.figure = String(names.length);
  model.line = names.length ? joinedWords(names) : "Routemark found no Controller on this machine.";
  return model;
}

function controllersEmpty(ctx, found) {
  if (found.lines.length) {
    return null;
  }
  if (found.answered) {
    return "Routemark found no Controller on this machine.";
  }
  return ctx.whole !== null && ctx.attention !== null && ctx.runs !== null ? "The records name no Controller yet." : null;
}

function controllersPage(ctx) {
  var found = machineControllers(ctx);
  var merged = mergedTile(ctx, scopeOf(ctx, null));
  var direct = ctx.report ? obj(ctx.report.direct) : {};
  var total = isNumber(direct.total) ? direct.total : 0;
  var toRuns = {href: "runs", label: "Runs"};
  return {
    kind: "controllers", asked: machineAsked(ctx), unsaid: machineUnsaid(ctx),
    tiles: {
      controllers: controllersTile(ctx, found, "Controllers on this machine", {card: "controllers", label: "The Controllers"}),
      merged: windowOn(!merged.loaded ? {loaded: false, label: "Tasks merged"}
            : merged.empty ? {loaded: true, label: "Tasks merged", side: null, notes: [], empty: merged.empty, jump: toRuns}
            : {loaded: true, label: "Tasks merged", figure: String(merged.merged), side: null, line: merged.line,
               notes: [], jump: toRuns}, ctx),
      direct: windowOn(!ctx.report ? {loaded: false, label: "Pieces of work done directly"}
            : {loaded: true, label: "Pieces of work done directly", figure: String(total), side: null,
               line: !total ? emptyIn(ctx, "None is recorded.") : isNumber(direct.ended) ? direct.ended + " ended" : null,
               notes: [], jump: toRuns}, ctx)
    },
    limit: DESKTOP_LIMIT, controllers: found.lines, others: found.others, empty: controllersEmpty(ctx, found)
  };
}

// ================================================================ this machine: its skills

// The words, which are the founder's (the Skills sitting, 2026-10-07). A skill is "shipped with Routemark"
// (read-only, replaced whole by an update) or "made on this machine" (an update never touches it); one made
// here that adds to a shipped skill is "an addition". A sentence the server gives (why a name was left
// alone, why a skill is not linked, that the copy is another version's, why a check stopped on a line) is
// shown as given. "Changed" is the date on a skill's files and is said to be only that: nothing records who
// changed a skill, or why. Nothing is a nought that no document said: while the list is being read the
// tiles say so, and where the shipped copy is not in the home at all the page says that, with the command.

function skillsAsked(ctx) {
  if (ctx.skills) {
    return {state: "held", said: null,
            at: isNaN(timeOf(ctx.skills.now)) ? null
                : "The skills in Routemark's home were read " + stamp(ctx.skills.now, ctx) + "."};
  }
  return ctx.skillsFailed ? {state: "failed", said: SKILLS_FAILED, at: null}
                          : {state: "asking", said: SKILLS_ASKING, at: null};
}

// What the console's answer says could not be read, and any part of it that is not there. A copy that is
// not in the home is no unread part: the page says that once, in its own place.
function skillsUnsaid(ctx) {
  var out = [];
  var s = ctx.skills;
  if (!s) {
    return out;
  }
  var lines = list(s.could_not_say);
  for (var i = 0; i < lines.length; i++) {
    if (text(lines[i])) {
      out.push(lines[i]);
    }
  }
  if (obj(s.shipped).copied !== false && !Array.isArray(obj(s.shipped).skills)) {
    out.push("The console's answer does not say which skills ship with Routemark, so none of them is shown.");
  }
  if (!Array.isArray(obj(s.own).skills)) {
    out.push("The console's answer does not say which skills were made on this machine, so none of them is shown.");
  }
  if (!Array.isArray(s.controllers)) {
    out.push("The console's answer does not say which Controllers the skills are linked into.");
  }
  return out;
}

// One skill's own page, where its name is one the console gives a skill's text at (`SKILL_KEY`). Any other
// skill keeps its line and has no page of its own.
function skillHref(where, name) {
  return typeof name === "string" && SKILL_KEY.test(where + "~" + name) ? "skill-" + where + "~" + name : null;
}

// The words to say to the Controller: to write a new skill, to change one made here, to add to a shipped
// one. Each ends in a colon for the user to finish.
function sayRequest(kind, name) {
  var words = kind === "new" ? "Write a new Routemark skill for this machine, using " + SKILL_BUILDING +
                               ". What it is for:"
            : kind === "own" ? "Change the Routemark skill " + name + ", using " + SKILL_BUILDING +
                               ". What I want changed:"
            : "Add to the Routemark skill " + name + " for this machine, using " + SKILL_BUILDING +
              ". What I want added:";
  return {key: "say:" + kind + (kind === "new" ? "" : ":" + name), words: words, label: SAY_LABEL, beside: SAY_BESIDE};
}

// What `routemark skills check` found in a skill made here: each thing wrong as the file, the line, the
// line's text and the server's reason; or that every command it names is one this version has. The document
// has one entry for each thing wrong, and two can be on one line, so they are counted as things wrong.
function checkSaid(given) {
  var check = given.check;
  if (!isObject(check)) {
    return {said: "The console's answer holds no check of this skill.", failures: []};
  }
  if (!Array.isArray(check.failures)) {
    return {said: "What the check found is not in the console's answer.", failures: []};
  }
  var failures = [];
  for (var i = 0; i < check.failures.length; i++) {
    var failure = check.failures[i];
    if (isObject(failure)) {
      failures.push({where: [text(failure.file) || "a file the answer does not name",
                             isNumber(failure.line) ? "line " + failure.line : null].filter(Boolean).join(", "),
                     words: text(failure.text), why: text(failure.why)});
    }
  }
  var read = isNumber(check.checked) ? plural(check.checked, "command line", "command lines") + " read" : null;
  if (failures.length) {
    // Two facts, each its own sentence: a thing wrong can be in the frontmatter, which is no command line.
    return {said: "The check found " + plural(failures.length, "thing wrong", "things wrong") + "." +
                  (read ? " It read " + plural(check.checked, "command line", "command lines") + "." : ""),
            failures: failures};
  }
  return {said: check.checked === 0 ? "The check read no routemark command in it."
              : "Every command it names is one this version has" + (read ? ": " + read + "." : "."),
          failures: failures};
}

// One skill's line: what stands on the line itself, and what it opens to. `where` is "shipped" or "own".
function skillRow(ctx, where, given, key) {
  var name = text(given.name);
  var href = skillHref(where, name);
  var links = null;
  var linkedInto = [];
  var exceptions = [];
  if (Array.isArray(given.links)) {
    links = [];
    for (var i = 0; i < given.links.length; i++) {
      if (!isObject(given.links[i])) {
        continue;
      }
      var who = word(given.links[i].controller);
      var state = text(given.links[i].state) || "not recorded";
      var tone = has(LINK_TONE, state) ? LINK_TONE[state] : "quiet";
      links.push({controller: who, state: state, tone: tone, why: text(given.links[i].why)});
      if (state === "linked") {
        linkedInto.push(who);
      } else {
        exceptions.push({said: state === "not linked" ? "not linked into " + who : state + " in " + who, tone: tone});
      }
    }
  }
  var files = null;
  if (Array.isArray(given.files)) {
    files = [];
    for (var f = 0; f < given.files.length; f++) {
      if (isObject(given.files[f])) {
        files.push({name: word(given.files[f].name),
                    size: isNumber(given.files[f].bytes) ? room(given.files[f].bytes) : null});
      }
    }
  }
  var additions = [];
  var named = where === "shipped" ? list(given.additions) : [];
  for (var a = 0; a < named.length; a++) {
    if (text(named[a]) !== null) {
      additions.push({name: named[a], href: skillHref("own", named[a])});
    }
  }
  // What a skill made here adds to: the shipped skill the document names, or the document's own null for a
  // skill of its own. A document that leaves it out says nothing of it.
  var addsTo = where === "own" && text(given.adds_to) !== null
      ? {name: given.adds_to, href: skillHref("shipped", given.adds_to)} : null;
  return {
    key: key, where: where, name: word(given.name), description: text(given.description),
    href: href,
    noPage: name !== null && href === null
        ? "Its name cannot be written in this page's address, so it has no page of its own here." : null,
    marks: additions.length ? ["has an addition here"] : [],
    kindSaid: where !== "own" ? null : addsTo ? "adds to " + addsTo.name
            : given.adds_to === null ? "a skill of its own" : null,
    changed: isNaN(timeOf(given.changed)) ? null : stamp(given.changed, ctx),
    linkedSaid: where !== "own" || links === null ? null
              : linkedInto.length ? "linked into " + joinedWords(linkedInto) : "not linked",
    exceptions: exceptions,
    additions: additions, addsTo: addsTo, files: files, links: links,
    notLinkedBecause: text(given.not_linked_because),
    check: where === "own" ? checkSaid(given) : null,
    say: name === null ? null : sayRequest(where, name)
  };
}

function skillRows(ctx, where, given) {
  var rows = [];
  var seen = Object.create(null);
  for (var i = 0; i < given.length; i++) {
    if (!isObject(given[i])) {
      continue;
    }
    // Each line has a key of its own, which is what keeps an opened one open: a name met twice gets a number.
    var base = where + "/" + word(given[i].name);
    var key = base;
    for (var n = 2; seen[key]; n++) {
      key = base + "~" + n;
    }
    seen[key] = true;
    rows.push(skillRow(ctx, where, given[i], key));
  }
  return rows;
}

// What the list of skills holds, read once for the Skills page and for the overview's tile: null where a
// part is not there.
function skillsFound(ctx) {
  var s = ctx.skills;
  var shipped = obj(s.shipped);
  var own = obj(s.own);
  var copied = shipped.copied !== false;
  var found = {copied: copied,
               shipped: copied && Array.isArray(shipped.skills) ? skillRows(ctx, "shipped", shipped.skills) : null,
               own: Array.isArray(own.skills) ? skillRows(ctx, "own", own.skills) : null,
               additions: 0, ofTheirOwn: 0};
  var made = found.own === null ? [] : own.skills;
  for (var i = 0; i < made.length; i++) {
    if (isObject(made[i])) {
      found.additions += text(made[i].adds_to) !== null ? 1 : 0;
      found.ofTheirOwn += made[i].adds_to === null ? 1 : 0;
    }
  }
  return found;
}

// A tile whose document the page does not hold: it says the list is being read, or that the console did
// not answer, and never a figure.
function skillsTileWithout(ctx, label, jump) {
  return {loaded: true, label: label, side: null, notes: [],
          empty: ctx.skillsFailed ? "The console did not answer." : "Reading the skills…", jump: jump};
}

// The overview's tile: how many skills are in Routemark's home, shipped and made here, leading to Skills.
function skillsTile(ctx) {
  var jump = {href: "skills", label: "Skills"};
  if (!ctx.skills) {
    return skillsTileWithout(ctx, "Skills", jump);
  }
  var found = skillsFound(ctx);
  var tile = {loaded: true, label: "Skills", side: null, notes: [], jump: jump};
  if (!found.copied) {
    tile.empty = "Routemark's skills are not in its home yet.";
    if (found.own !== null && found.own.length) {
      tile.notes.push(plural(found.own.length, "skill was", "skills were") + " made on this machine.");
    }
  } else if (found.shipped === null || found.own === null) {
    tile.empty = "The console's answer does not say which skills are here.";
  } else if (!found.shipped.length && !found.own.length) {
    tile.empty = "No skill is in Routemark's home.";
  } else {
    tile.figure = String(found.shipped.length + found.own.length);
    tile.line = found.shipped.length + " shipped with Routemark" + MID + found.own.length + " made on this machine";
  }
  return tile;
}

// One Controller's tile: how many skills are linked into it, and how many are not linked or were left alone.
function linkedTile(given) {
  var tile = {loaded: true, label: "Linked into " + word(given.name), side: null, notes: [], jump: null};
  if (!isNumber(given.linked)) {
    tile.empty = "The console's answer does not say how many.";
  } else if (given.linked === 0) {
    tile.empty = "No skill is linked into it.";
  } else {
    tile.figure = String(given.linked);
  }
  var apart = [];
  if (isNumber(given.not_linked)) {
    apart.push(given.not_linked ? given.not_linked + " not linked" : "none not linked");
  }
  if (isNumber(given.left_alone)) {
    apart.push(given.left_alone ? given.left_alone + " left alone" : "none left alone");
  }
  // With nothing linked and nothing apart, the one sentence above has said it.
  tile.line = given.not_linked === 0 && given.left_alone === 0
      ? (given.linked === 0 ? null : "None not linked or left alone")
      : apart.length ? apart.join(MID) : null;
  if (text(given.dir) !== null) {
    tile.notes.push("Its skills folder: " + given.dir);
  }
  return tile;
}

// What the page says about the one command that puts the skills in place, `routemark skills install`: that
// the copy is not in the home at all; the server's own sentence when the copy is another version's; and
// how many skills are not linked. What the command does is said as it does it (`skills.install`): it
// replaces Routemark's copy of its shipped skills whole, shows the links it would make, and makes none
// until the user has said yes. The command is offered once.
function skillsInstall(ctx, found) {
  var s = ctx.skills;
  var install = obj(s.install);
  var given = command("skills-install", install.command, whoseOf(install.whose), null);
  var said = [];
  var offered = [];
  // What the command does is said only where the document gives the command.
  if (!found.copied) {
    said.push(SKILLS_NOT_COPIED + (given ? " " + INSTALL_DOES : ""));
    offered.push(given);
  } else {
    var stale = obj(obj(s.shipped).stale);
    if (text(stale.said) !== null) {
      said.push(stale.said);
      offered.push(command("skills-stale", stale.command, whoseOf(stale.whose), null) || given);
    }
    var apart = [];
    var controllers = list(s.controllers);
    for (var i = 0; i < controllers.length; i++) {
      var c = obj(controllers[i]);
      if (isNumber(c.not_linked) && c.not_linked > 0) {
        apart.push(plural(c.not_linked, "skill is", "skills are") + " not linked into " + word(c.name));
      }
    }
    if (apart.length) {
      said.push(apart.join("; ") + "." + (given ? " " + INSTALL_DOES : ""));
      offered.push(given);
    }
  }
  if (!said.length) {
    return null;
  }
  // The same command is one box, whatever the number of reasons for it.
  var commandsShown = [];
  for (var o = 0; o < offered.length; o++) {
    var met = false;
    for (var k = 0; offered[o] && k < commandsShown.length; k++) {
      met = met || commandsShown[k].text === offered[o].text;
    }
    if (offered[o] && !met) {
      commandsShown.push(offered[o]);
    }
  }
  return {said: said, commands: commandsShown};
}

function skillsPage(ctx) {
  var page = {kind: "skills", asked: skillsAsked(ctx), unsaid: skillsUnsaid(ctx), say: sayRequest("new", null),
              tiles: null, install: null,
              shipped: {loaded: false, count: null, sub: "Read-only: an update of Routemark replaces them.",
                        rows: [], empty: null},
              own: {loaded: false, count: null, sub: "An update of Routemark never touches them.",
                    note: "“Changed” is the date on a skill's files. Nothing records who changed a " +
                          "skill, or why.",
                    rows: [], empty: null}};
  if (!ctx.skills) {
    page.tiles = {shipped: skillsTileWithout(ctx, "Shipped with Routemark", null),
                  own: skillsTileWithout(ctx, "Made on this machine", null), controllers: []};
    // A list that did not come is not being read: each card says so.
    if (ctx.skillsFailed) {
      page.shipped.empty = "The console did not answer, so none is shown.";
      page.own.empty = page.shipped.empty;
    }
    return page;
  }
  var found = skillsFound(ctx);
  var taken = obj(ctx.skills.shipped).taken_from;
  var toShipped = {card: "shipped", label: "The shipped skills"};
  var toOwn = {card: "own", label: "The skills made here"};
  var shipped = {loaded: true, label: "Shipped with Routemark", side: null, notes: [], jump: toShipped};
  if (!found.copied) {
    shipped.empty = "Not in Routemark's home yet.";
  } else if (found.shipped === null) {
    shipped.empty = "The console's answer does not say.";
  } else if (!found.shipped.length) {
    shipped.empty = "The copy holds none.";
  } else {
    shipped = {loaded: true, label: shipped.label, figure: String(found.shipped.length), side: null,
               line: text(taken) !== null ? "taken from " + taken : "the version it was taken from is not recorded",
               notes: [], jump: toShipped};
  }
  var own = {loaded: true, label: "Made on this machine", side: null, notes: [], jump: toOwn};
  if (found.own === null) {
    own.empty = "The console's answer does not say.";
  } else if (!found.own.length) {
    own.empty = "No skill has been made on this machine yet.";
  } else {
    own = {loaded: true, label: own.label, figure: String(found.own.length), side: null,
           line: [found.additions ? plural(found.additions, "addition", "additions") : null,
                  found.ofTheirOwn ? plural(found.ofTheirOwn, "skill of its own", "skills of their own") : null]
                 .filter(Boolean).join(MID) || null,
           notes: [], jump: toOwn};
  }
  var linked = [];
  var controllers = list(ctx.skills.controllers);
  for (var i = 0; i < controllers.length; i++) {
    if (isObject(controllers[i])) {
      linked.push(linkedTile(controllers[i]));
    }
  }
  page.tiles = {shipped: shipped, own: own, controllers: linked};
  page.install = skillsInstall(ctx, found);
  page.shipped.loaded = true;
  page.shipped.rows = found.shipped || [];
  page.shipped.count = found.shipped && found.shipped.length ? plural(found.shipped.length, "skill", "skills") : null;
  page.shipped.empty = !found.copied ? SKILLS_NOT_COPIED
                     : found.shipped === null ? "Which skills ship with Routemark is not in the console's answer."
                     : found.shipped.length ? null : "Routemark's copy of its skills holds none.";
  page.own.loaded = true;
  page.own.rows = found.own || [];
  page.own.count = found.own && found.own.length ? plural(found.own.length, "skill", "skills") : null;
  page.own.empty = found.own === null ? "Which skills were made on this machine is not in the console's answer."
                 : found.own.length ? null : "No skill has been made on this machine yet.";
  return page;
}

// ================================================================ one skill: its files, as rich text

// A skill's own document (`/api/skill/<where>/<name>`), held as a run's own document is: the document; null
// when the console answered that there is no such skill; false when it did not give it; undefined while it
// is being asked for.
function skillDocumentFor(ctx, key) {
  if (!has(ctx.skillDocuments, key) || ctx.skillDocuments[key] === undefined) {
    return undefined;
  }
  var got = ctx.skillDocuments[key];
  return isObject(got) ? got : got === null ? null : false;
}

// One line of a file, as the text it is. The document sends each file as its lines, with no line break in
// any of them.
function lineText(value) {
  return typeof value === "string" ? value : isNumber(value) ? String(value) : "";
}

// The reader. A skill's text is drawn as rich text, and nothing in it is ever HTML: `readerBlocks` turns a
// file's lines into plain data, a list of blocks, and `blockNodes` builds each block's elements itself and
// puts every word in as text. What it reads as structure: the frontmatter at the top of a SKILL.md (between
// two lines of ---), headings (# to ######), paragraphs (consecutive plain lines, joined), bullet lists
// (- or *) and numbered lists (1.), a nested item kept as an item with how deep it sits, fenced code blocks
// (a line of three backticks or tildes, with or without a word after them, to the next line of those marks
// alone; one never closed runs to the end of the file), and inside a line, inline code between backticks and
// bold between two asterisks each side. Everything else stays as its own plain line, kept exactly and never dropped: a
// table's rows, an image, a quotation, a rule, raw markup, a line set in by four spaces. A web address is
// text like any other and is never made a link.

var FENCE_LINE = /^\s*(`{3,}|~{3,})(.*)$/;
var HEADING_LINE = /^ {0,3}(#{1,6})[ \t]+(\S.*)$/;
var BULLET_LINE = /^([ \t]*)[-*][ \t]+(\S.*)$/;
var NUMBERED_LINE = /^([ \t]*)(\d{1,9}\.)[ \t]+(\S.*)$/;
var PLAIN_LINE = /^\s*(?:\||!\[|>|(?:-[ \t]*){3,}$|(?:\*[ \t]*){3,}$|(?:_[ \t]*){3,}$)/;
// A line that begins with markup, or is set in by four spaces, is kept as written only where it begins a
// block. Inside a paragraph or an item it is that paragraph's next line: Routemark's own skills wrap their
// lines, and a wrapped line often begins with a <placeholder>.
var MARKUP_LINE = /^\s*</;
var INDENTED_LINE = /^(?: {4}|\t)/;
var FRONT_FIELD = /^([A-Za-z0-9_-]+):(?:[ \t]+(.*))?$/;

// The length of the run of one character that starts at `from`.
function runOf(words, mark, from) {
  var at = from;
  while (at < words.length && words.charAt(at) === mark) {
    at += 1;
  }
  return at - from;
}

// Where a run of exactly `count` backticks next stands at or after `from`, or -1.
function closingTicks(words, count, from) {
  var at = words.indexOf("`", from);
  while (at >= 0) {
    var run = runOf(words, "`", at);
    if (run === count) {
      return at;
    }
    at = words.indexOf("`", at + run);
  }
  return -1;
}

// One line's words as spans: plain text, inline code and bold. A backtick or a pair of asterisks that never
// closes is the characters it is. Each search that finds no close is remembered, so a long line of marks
// that never close is read once and not once per mark.
function inlineSpans(words) {
  words = String(words);
  var spans = [];
  var plain = "";
  var bold = false;
  var noTicks = Object.create(null);
  var noBoldClose = false;
  function push(said, code) {
    if (said === "") {
      return;
    }
    var span = {text: said};
    if (code) {
      span.code = true;
    }
    if (bold) {
      span.bold = true;
    }
    spans.push(span);
  }
  function flush() {
    push(plain, false);
    plain = "";
  }
  var at = 0;
  while (at < words.length) {
    var mark = words.charAt(at);
    if (mark === "`") {
      var run = runOf(words, "`", at);
      var close = noTicks[run] ? -1 : closingTicks(words, run, at + run);
      if (close < 0) {
        noTicks[run] = true;
        plain += words.slice(at, at + run);
        at += run;
        continue;
      }
      var code = words.slice(at + run, close);
      // A span written with two or more backticks may hold one, set off by a space each side.
      if (run > 1 && code.length > 2 && code.charAt(0) === " " && code.charAt(code.length - 1) === " ") {
        code = code.slice(1, -1);
      }
      flush();
      push(code, true);
      at = close + run;
      continue;
    }
    if (mark === "*" && words.charAt(at + 1) === "*") {
      if (bold) {
        flush();
        bold = false;
        at += 2;
        continue;
      }
      var opens = at + 2 < words.length && !/\s/.test(words.charAt(at + 2)) && !noBoldClose;
      if (opens && boldCloses(words, at + 2) < 0) {
        noBoldClose = true;
        opens = false;
      }
      if (opens) {
        flush();
        bold = true;
        at += 2;
        continue;
      }
      var stars = runOf(words, "*", at);
      plain += words.slice(at, at + stars);
      at += stars;
      continue;
    }
    plain += mark;
    at += 1;
  }
  flush();
  return spans;
}

// Where the bold that opened just before `from` closes: the next pair of asterisks that follows something
// other than a space and is not inside inline code; or -1.
function boldCloses(words, from) {
  var at = from;
  while (at < words.length) {
    var mark = words.charAt(at);
    if (mark === "`") {
      var run = runOf(words, "`", at);
      var close = closingTicks(words, run, at + run);
      at = close < 0 ? at + run : close + run;
      continue;
    }
    if (mark === "*" && words.charAt(at + 1) === "*" && at > from && !/\s/.test(words.charAt(at - 1))) {
      return at;
    }
    at += 1;
  }
  return -1;
}

// How far in a line is set: its leading spaces, a tab as four.
function indentOf(lead) {
  var width = 0;
  for (var i = 0; i < lead.length; i++) {
    width += lead.charAt(i) === "\t" ? 4 : 1;
  }
  return width;
}

// The frontmatter's lines as a small header: its name and its description, any other key with its value, a
// line set in under a key as more of that key's value (YAML folds it in), and any other line as it is.
function frontBlock(lines) {
  var block = {kind: "front", name: null, description: null, fields: [], loose: []};
  var last = null;
  for (var i = 0; i < lines.length; i++) {
    var line = lines[i];
    var found = FRONT_FIELD.exec(line);
    if (found) {
      var value = (found[2] || "").replace(/\s+$/, "");
      // The mark that says the value is on the lines beneath is not part of it.
      if (/^[>|][+-]?$/.test(value)) {
        value = "";
      }
      if (found[1] === "name" && block.name === null) {
        block.name = value;
        last = "name";
      } else if (found[1] === "description" && block.description === null) {
        block.description = value;
        last = "description";
      } else {
        last = {key: found[1], value: value};
        block.fields.push(last);
      }
    } else if (line.replace(/\s+/g, "") !== "") {
      var more = line.replace(/^\s+|\s+$/g, "");
      if (/^\s/.test(line) && last === "description") {
        block.description = block.description ? block.description + " " + more : more;
      } else if (/^\s/.test(line) && last === "name") {
        block.name = block.name ? block.name + " " + more : more;
      } else if (/^\s/.test(line) && last !== null) {
        last.value = last.value ? last.value + " " + more : more;
      } else {
        block.loose.push(line);
      }
    }
  }
  return block;
}

function readerBlocks(given, withFront) {
  var lines = [];
  var i;
  if (Array.isArray(given)) {
    for (i = 0; i < given.length; i++) {
      lines.push(lineText(given[i]));
    }
  }
  var blocks = [];
  var para = null;
  var items = null;
  var depths = [];
  var plain = null;
  function close() {
    if (para !== null) {
      blocks.push({kind: "para", spans: inlineSpans(para.join(" "))});
    }
    if (items !== null) {
      var built = [];
      for (var n = 0; n < items.length; n++) {
        built.push({depth: items[n].depth, marker: items[n].marker, spans: inlineSpans(items[n].words.join(" "))});
      }
      blocks.push({kind: "list", items: built});
    }
    if (plain !== null) {
      blocks.push({kind: "plain", lines: plain});
    }
    para = null;
    items = null;
    plain = null;
    depths = [];
  }
  function item(lead, marker, words) {
    var width = indentOf(lead);
    if (items === null) {
      close();
      items = [];
    }
    while (depths.length && depths[depths.length - 1] > width) {
      depths.pop();
    }
    if (!depths.length || depths[depths.length - 1] < width) {
      depths.push(width);
    }
    items.push({depth: depths.length - 1, marker: marker, words: [words]});
  }
  i = 0;
  if (withFront && lines.length && lines[0].replace(/\s+/g, "") === "---") {
    for (var end = 1; end < lines.length; end++) {
      if (lines[end].replace(/\s+/g, "") === "---") {
        blocks.push(frontBlock(lines.slice(1, end)));
        i = end + 1;
        break;
      }
    }
  }
  for (; i < lines.length; i++) {
    var line = lines[i];
    var trimmed = line.replace(/^\s+|\s+$/g, "");
    var fence = FENCE_LINE.exec(line);
    // Backticks with another backtick after them on the line are inline code, not a fence.
    if (fence && !(fence[1].charAt(0) === "`" && fence[2].indexOf("`") >= 0)) {
      close();
      var code = {kind: "code", info: fence[2].replace(/^\s+|\s+$/g, ""), lines: []};
      for (i = i + 1; i < lines.length; i++) {
        // The fence closes at a line of the same marks and nothing else, as it does in every reader of
        // Markdown; a line of marks with a word after them is one more line of the code, kept like the rest.
        var closing = FENCE_LINE.exec(lines[i]);
        if (closing && closing[1].charAt(0) === fence[1].charAt(0) && closing[1].length >= fence[1].length &&
            closing[2].replace(/\s+/g, "") === "") {
          break;
        }
        code.lines.push(lines[i]);
      }
      blocks.push(code);
      continue;
    }
    if (trimmed === "") {
      close();
      continue;
    }
    var heading = HEADING_LINE.exec(line);
    if (heading) {
      close();
      blocks.push({kind: "heading", level: heading[1].length,
                   spans: inlineSpans(heading[2].replace(/\s+$/, ""))});
      continue;
    }
    if (PLAIN_LINE.test(line) ||
        ((MARKUP_LINE.test(line) || INDENTED_LINE.test(line)) && para === null && items === null)) {
      if (plain === null) {
        close();
        plain = [];
      }
      plain.push(line);
      continue;
    }
    var bullet = BULLET_LINE.exec(line);
    if (bullet) {
      item(bullet[1], null, bullet[2].replace(/\s+$/, ""));
      continue;
    }
    var numbered = NUMBERED_LINE.exec(line);
    if (numbered) {
      item(numbered[1], numbered[2], numbered[3].replace(/\s+$/, ""));
      continue;
    }
    if (items !== null) {
      items[items.length - 1].words.push(trimmed);
    } else {
      if (para === null) {
        close();
        para = [];
      }
      para.push(trimmed);
    }
  }
  close();
  return blocks;
}

// One file of a skill: its name and size, its text as blocks where its name ends in .md and as its lines
// otherwise, and what the page says when it was cut, is empty, or has no text in the answer.
function skillFile(given) {
  var name = word(given.name);
  var lines = null;
  if (Array.isArray(given.lines)) {
    lines = [];
    for (var i = 0; i < given.lines.length; i++) {
      lines.push(lineText(given.lines[i]));
    }
  }
  var rich = /\.md$/i.test(name);
  return {name: name, size: isNumber(given.bytes) ? room(given.bytes) : null,
          cut: given.cut === true ? "This file was too long to send whole, so not all of it is shown." : null,
          rich: rich,
          blocks: rich && lines !== null ? readerBlocks(lines, lastSegment(name) === SKILL_FILE) : null,
          lines: rich ? null : lines,
          empty: lines === null ? "Its text is not in the console's answer."
               : lines.length ? null : "This file is empty."};
}

function skillPage(route, ctx) {
  var found = SKILL_KEY.exec(nn(route.key));
  if (!found) {
    return missingPage("view", route.key);
  }
  var where = found[1];
  var name = found[2];
  var doc = skillDocumentFor(ctx, route.key);
  if (doc === null) {
    return missingPage("skill", name, where);
  }
  // A document that names another skill is not this skill's: it is not used.
  if (doc && ((text(doc.where) !== null && doc.where !== where) || (text(doc.name) !== null && doc.name !== name))) {
    doc = false;
  }
  var page = {kind: "skill", key: route.key, where: where, name: name,
              crumbs: [{label: "This machine", href: "machine"}, {label: "Skills", href: "skills"},
                       {label: name, href: null, mono: true}],
              lives: where === "shipped" ? "Shipped with Routemark" : "Made on this machine",
              livesNote: where === "shipped" ? "Read-only: an update of Routemark replaces it."
                                             : "An update of Routemark never touches it.",
              state: doc ? "held" : doc === false ? "failed" : "asking",
              said: doc ? null : doc === false ? SKILL_FAILED : SKILL_ASKING,
              unsaid: [], say: sayRequest(where, name), files: [], empty: null};
  if (!doc) {
    return page;
  }
  var unsaid = list(doc.could_not_say);
  var i;
  for (i = 0; i < unsaid.length; i++) {
    if (text(unsaid[i]) !== null) {
      page.unsaid.push(unsaid[i]);
    }
  }
  // SKILL.md first, then the others in the document's order. Each file is a line that opens in place, with a
  // key of its own (a name met twice gets a number): SKILL.md is open when the page is first shown and the
  // others are closed, so a skill with a long file beside it is not a page many screens tall.
  var given = list(doc.files);
  var seen = Object.create(null);
  for (var pass = 0; pass < 2; pass++) {
    for (i = 0; i < given.length; i++) {
      if (isObject(given[i]) && (given[i].name === SKILL_FILE) === (pass === 0)) {
        var file = skillFile(given[i]);
        var base = route.key + "/" + file.name;
        file.key = base;
        for (var n = 2; seen[file.key]; n++) {
          file.key = base + "~" + n;
        }
        seen[file.key] = true;
        file.opens = pass === 0;
        page.files.push(file);
      }
    }
  }
  page.empty = page.files.length ? null : "The console's answer holds no file of this skill.";
  return page;
}

function missingPage(what, key, where) {
  var back = {run: ["Runs", "runs"], project: ["Projects", "projects"], delegate: ["Delegates", "delegates"],
              skill: ["Skills", "skills"]};
  var to = back[what] || ["Overview", "overview"];
  return {kind: "missing",
          words: what === "view" ? "This address names no view of the console."
               : what === "skill" ? "The console has no skill named " + key + " among those " +
                                    (where === "shipped" ? "shipped with Routemark." : "made on this machine.")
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
    case "controllers":
      page = controllersPage(ctx);
      break;
    case "skills":
      page = skillsPage(ctx);
      break;
    case "skill":
      page = skillPage(route, ctx);
      break;
    case "missing":
      page = missingPage("view", route.key);
      break;
    default:
      page = overviewPage(ctx, route);
  }
  var waiting = ctx.attention ? waitingEntries(ctx).length : null;
  return {route: {name: route.name, key: route.key}, nav: has(NAV_OF, route.name) ? NAV_OF[route.name] : null,
          sub: has(SUB_OF, route.name) ? SUB_OF[route.name] : null,
          title: VIEW_TITLES[route.name] || "Overview", waiting: waiting,
          projects: ctx.whole ? ctx.projects.list.length : null, page: page};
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
  if (value === null || isNaN(timeOf(value))) {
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

// The window the reader chose, as it follows a view's token in the address: every link to another view carries
// it, so the window stays as the reader moves between views. Empty for the whole record.
var addressTail = "";

function link(href, className, children) {
  if (href === null || href === undefined) {
    return el("span", className, children);
  }
  var a = el("a", className, children);
  a.setAttribute("href", "#" + href + addressTail);
  a.setAttribute("data-focus", "link:" + href);
  return a;
}

// The window, beside a figure's heading.
function windowNode(words) {
  return words ? el("span", "window-said", words) : null;
}

// A summary's parts, joined as `summary` joins them, each labelled part with its label at its head; the summary
// itself where it has no parts.
function partsNode(parts, summary) {
  if (!Array.isArray(parts)) {
    return summary;
  }
  var out = [];
  for (var i = 0; i < parts.length; i++) {
    if (i) {
      out.push(MID);
    }
    out.push.apply(out, isObject(parts[i]) ? [windowNode(parts[i].window), " ", parts[i].text] : [parts[i]]);
  }
  return out;
}

// A sentence that gives a figure (`factIn`): the window at its head, where there is one.
function factNode(fact, className) {
  return isObject(fact) ? el("p", className, [windowNode(fact.window), " ", fact.text]) : el("p", className, fact);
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
  var box = el("div", "unsaid", [el("p", "unsaid-head", "Some records could not be read:")]);
  for (var i = 0; i < lines.length; i++) {
    box.appendChild(el("p", null, lines[i]));
  }
  return box;
}

// A panel's head: its title, and on the right a count that says what it counts ("2 running").
// Under a window, a panel whose figures come from the report says the window beside its title.
function cardHead(title, count, sub, action, window) {
  return {title: title, count: count === null || count === undefined ? null : String(count), sub: sub || null,
          action: action || null, window: window || null};
}

function card(className, head, body) {
  var section = el("section", "card" + (className ? " " + className : ""), null);
  if (head) {
    var h2 = el("h2", null, head.title);
    section.appendChild(el("div", "card-head", [h2, windowNode(head.window), el("span", "grow"),
                                                head.count ? el("span", "card-count num", head.count) : null]));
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
// selected for the reader, and the page says so (in `refused`'s words where what is copied is no command).
function copyCommand(words, key, button, code, message, refused) {
  function failed() {
    var selection = window.getSelection ? window.getSelection() : null;
    if (selection && document.createRange) {
      var range = document.createRange();
      range.selectNodeContents(code);
      selection.removeAllRanges();
      selection.addRange(range);
    }
    message.textContent = refused || COPY_FAILED;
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

// A command drawn as its words, each in a span kept whole, with the spaces between them as text: the
// drawn text is the command exactly, and a line breaks only between two words (R1).
function wordsOf(words) {
  var parts = String(words).split(" ");
  var out = [];
  for (var i = 0; i < parts.length; i++) {
    if (i) {
      out.push(" ");
    }
    if (parts[i] !== "") {
      out.push(el("span", "command-word", parts[i]));
    }
  }
  return out;
}

function commandNode(cmd, variant) {
  if (!cmd) {
    return null;
  }
  var box = el("div", "command" + (variant ? " command-" + variant : ""));
  if (cmd.label) {
    box.appendChild(el("p", "command-label" + (cmd.whose === "person" ? " is-person" : ""), cmd.label));
  }
  var code = el("code", "command-text", wordsOf(cmd.text));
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

// Words to say to the Controller, with a Copy that gives exactly those words. It is not a command, the
// user's or the Controller's, and is not drawn as one: no command box, and no label of whose it is to run.
function sayNode(say) {
  if (!say) {
    return null;
  }
  var words = el("blockquote", "say-words", say.words);
  var button = el("button", "copy", "Copy");
  button.setAttribute("type", "button");
  button.setAttribute("data-focus", "copy:" + say.key);
  button.setAttribute("aria-label", "Copy these words");
  var message = el("p", "copy-failed", null);
  message.hidden = true;
  message.setAttribute("role", "status");
  button.addEventListener("click", function () {
    copyCommand(say.words, say.key, button, words, message, SAY_COPY_FAILED);
  });
  if (copiedRecently(say.key)) {
    markCopied(button);
  }
  return el("div", "say", [el("p", "say-label", say.label), el("div", "say-row", [words, button]), message,
                           el("p", "say-beside", say.beside)]);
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

// Whose the failures and the work sent back were, as a ring: one arc per attribution, in the report's order, the
// count inside.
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
    var after = list(rows[r].after);  // the lines under a row, each a node; nothing where there is none
    for (var a = 0; a < after.length; a++) {
      if (after[a]) {
        row.appendChild(after[a]);
      }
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

// A line with a label at its head, where it has one: "Whole record" on a tile whose figure is the window's.
function lineOver(words, over, className) {
  return words && over ? el("p", className || "tile-line", [windowNode(over), " ", words]) : line(words, className);
}

// A tile: its label with a small side figure on top, the number as the hero, a small picture beside it
// where it has one, and the lines that say what the number is.
// Under a window, a tile whose figure comes from the report says the window beside its label.
function tile(label, side, className, hero, picture, below, window) {
  return el("div", "tile" + (className ? " " + className : ""), [
    el("div", "tile-head", [el("p", "label", label), windowNode(window), side ? el("p", "tile-side num", side) : null]),
    el("div", "tile-body", [el("div", "tile-hero", hero), picture ? el("div", "tile-picture", picture) : null])
  ].concat(below || []));
}

function readingTile(label, className, window) {
  return tile(label, null, className, [reading()], null, [], window);
}

// A line that opens in place to its detail. Each has a key of its own, so the ones the reader opened are
// open again after the view is drawn anew (`draw` reads them before and sets them after). One that is
// `openAtFirst` is open until the reader closes it, and then stays closed the same way.
function foldNode(key, className, summary, body, openAtFirst) {
  var head = el("summary", "fold-summary", summary);
  head.setAttribute("data-focus", "fold:" + key);
  var node = el("details", "fold" + (className ? " " + className : ""), [head].concat(body || []));
  node.setAttribute("data-open", key);
  if (openAtFirst === true) {
    node.setAttribute("data-open-at-first", "yes");
    node.open = true;
  }
  return node;
}

// Where a tile leads: to another view by its address, or to a card further down this page. The part of the
// address after # is the page's router, so a card on the same page is scrolled to and the address stays.
function scrollToCard(name) {
  var host = document.getElementById("view");
  var cards = host ? host.querySelectorAll("[data-card]") : [];
  for (var i = 0; i < cards.length; i++) {
    if (cards[i].getAttribute("data-card") === name) {
      cards[i].scrollIntoView();
      cards[i].focus({preventScroll: true});
      return;
    }
  }
}

function jumpNode(jump) {
  if (!jump) {
    return null;
  }
  if (jump.href) {
    return link(jump.href, "tile-jump", jump.label + " \u2192");
  }
  var button = el("button", "tile-jump", jump.label + " \u2193");
  button.setAttribute("type", "button");
  button.setAttribute("data-focus", "jump:" + jump.card + ":" + jump.label);
  button.addEventListener("click", function () {
    scrollToCard(jump.card);
  });
  return button;
}

// A card a tile leads to: named, and able to take the focus when it is scrolled to.
function jumpTarget(node, name) {
  node.setAttribute("data-card", name);
  node.setAttribute("tabindex", "-1");
  return node;
}

// A summary tile: the count as the hero, a line of what it counts, small notes, and where it leads.
function summaryTile(t, className) {
  var classes = "tile-sm" + (className ? " " + className : "");
  if (!t.loaded) {
    return readingTile(t.label, classes, t.window);
  }
  var below = [line(t.line)];
  var notes = t.notes || [];
  for (var i = 0; i < notes.length; i++) {
    below.push(line(notes[i], "tile-small"));
  }
  below.push(jumpNode(t.jump));
  var picture = t.split && t.split.length
      ? splitBar(t.split.map(function (r) { return {count: r.n, tone: r.tone}; }), 8, null) : null;
  return tile(t.label, t.side || null, classes, t.empty ? [line(t.empty)] : [figure(t.figure, t.tone || null)],
              picture, below, t.window);
}

function summaryTiles(tiles, names, className) {
  var row = el("section", "tiles " + className, null);
  row.setAttribute("aria-label", "The figures");
  for (var i = 0; i < names.length; i++) {
    row.appendChild(summaryTile(tiles[names[i]], "tile-" + names[i]));
  }
  return row;
}

// The little route of a run going now: started, where it is, and the stops still to come.
function miniRoute(stage) {
  var stops = [["Started", "done"],
               [stage === "asked" ? "Asked" : stage === "finishing" ? "Finishing" : "Working",
                stage === "asked" ? "asked" : stage === "quiet" ? "quiet" : "current"],
               ["Judged", "later"], ["Reviewed", "later"], ["Merged", "later"]];
  var box = el("div", "mini-route", null);
  box.setAttribute("aria-hidden", "true");
  for (var i = 0; i < stops.length; i++) {
    box.appendChild(el("span", "mini-step is-" + stops[i][1], [el("span", "mini-stop", null),
                                                              el("span", "mini-label", stops[i][0])]));
  }
  return box;
}

// What an organisation's queue shows of a run, a line each, as the view worked them out (`queueLines`).
function queueNodes(lines, tag, className) {
  var nodes = [];
  lines = list(lines);
  for (var i = 0; i < lines.length; i++) {
    nodes.push(el(tag, "queue-shows" + (className ? " " + className : ""), lines[i]));
  }
  return nodes;
}

function runningNode(row, full) {
  var head = el("div", "run-head", [
    el("span", "dot tone-bg-" + (row.stage === "asked" ? "waiting" : row.notAlive ? "abandoned" : "route"), null),
    el("span", "run-project", row.project),
    row.task ? el("span", "run-task", row.task) : null,
    el("span", "run-id mono", row.run),
    el("span", "grow"),
    row.elapsed ? el("span", "run-elapsed num", row.elapsed) : null
  ]);
  var facts = el("div", "run-facts", [
    row.delegate ? el("span", "mono", row.delegate) : null,
    el("span", null, row.said),
    row.alive ? el("span", row.notAlive ? "tone-text-waiting" : null, row.alive) : null
  ]);
  var extra = [];
  if (row.finishing) {
    extra.push(el("p", "run-finishing", row.finishing));
  }
  for (var i = 0; i < row.asked.length; i++) {
    extra.push(el("p", "run-asked", row.asked[i]));
  }
  if (row.waitingOn) {
    extra.push(el("p", "run-asked", row.waitingOn));
  }
  extra = extra.concat(queueNodes(row.queued, "p", null));
  if (full && row.after) {
    extra.push(el("p", "run-after", ["It carries on run ", link(row.after.href, "mono", row.after.run), "."]));
  }
  if (full) {
    extra.push(el("p", "run-after", "Started " + row.started + " by " + row.controller + "."));
    for (var t = 0; t < list(row.told).length; t++) {
      extra.push(el("p", "run-after", row.told[t]));
    }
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
      el("span", "waiting-title", item.title),
      item.detail && !compact ? el("span", "waiting-detail", item.detail) : null,
      item.state ? el("span", "waiting-whose", item.state) : null
    ].concat(queueNodes(item.queued, "span", null))),
    item.age ? el("span", "waiting-age num", item.age) : null
  ]);
}

function failureNode(failure, className) {
  if (!failure) {
    return null;
  }
  if (failure.whose === "unattributed") {
    return el("p", "failure " + (className || ""),
              [el("span", "failure-whose", (failure.sentBack ? "Sent back" : "Failed") + "; not yet attributed.")]);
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
      r.note || "",
      r.at
    ], after: [r.failure ? failureNode(r.failure, "row-failure clamp-2") : null]
              .concat(queueNodes(r.queued, "p", "row-queue"))});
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
    var node = link(chip.href, "wait-chip", [el("span", "wait-chip-kind", chip.pill), el("span", "wait-chip-words", chip.words)]);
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

// The headline across the top of the tiles: the figure with what it is, and the baseline beneath it in a
// part of its own, so the two figures stand side by side and nothing is drawn between them. The figures'
// lines are on the card; its notes are under one line beneath the headline's own lines (the last of which is
// the count of tasks with no figure, where there is one), closed until the reader opens it: each such
// task's note as the reading wrote it, on a line of its own, then the headline's caveats in the order they
// always had, then the baseline's own notes, a line each.
function claudeTileNode(c) {
  if (!c.loaded) {
    return readingTile(CLAUDE_USAGE, "tile-claude", c.window);
  }
  var below = [line(c.scope, "tile-small")];
  if (!c.empty) {
    below.push(line(c.exact), line(c.leftOut, "tile-small"), line(c.remainder, "tile-small"),
               line(c.inWindow, "tile-small"),
               line(c.byController, "tile-small num"), line(c.cache, "tile-small"),
               line(c.byModel, "tile-small num"), line(c.absent, "tile-small"));
  }
  var b = c.baseline;
  if (c.notesLabel) {
    var under = [];
    for (var i = 0; i < c.absentWhy.length; i++) {
      under.push(line(c.absentWhy[i], "tile-small"));
    }
    under.push(line(c.rebuilt, "tile-small"), line(c.kept, "tile-small"), line(c.approximate, "tile-small"),
               lineOver(c.reading, c.readingOver, "tile-small"));
    for (var j = 0; b && j < b.notes.length; j++) {
      under.push(line(b.notes[j], "tile-small"));
    }
    below.push(foldNode("overview/usage-notes", "fold-more", c.notesLabel, [el("div", "tile-notes-body", under)]));
  }
  if (b) {
    below.push(el("div", "tile-baseline", [line(b.line, "tile-line"), line(b.cache, "tile-small"),
                                            line(b.subagents, "tile-small"), line(b.absent, "tile-small")]));
  }
  return tile(c.label, c.side, "tile-claude", c.empty ? [lineOver(c.empty, c.emptyOver)] : [figure(c.figure)], null, below,
              c.window);
}

function tilesNode(t, hasBar) {
  var tiles = el("section", "tiles" + (hasBar ? " has-bar" : ""), null);
  tiles.setAttribute("aria-label", "The figures");
  tiles.appendChild(claudeTileNode(t.claude));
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
  tiles.appendChild(!m.loaded ? readingTile("Merged", "tile-merged", m.window)
    : m.empty ? tile("Merged", m.side, "tile-merged", [line(m.empty)], null, [], m.window)
    : tile("Merged", m.side, "tile-merged", [figure(String(m.merged))], ringNode(m.share, 44, m.label),
           [line(m.line), line(m.firsts, "tile-small num")], m.window));
  var a = t.attempts;
  tiles.appendChild(!a.loaded ? readingTile(a.label, "tile-attempts", a.window)
    : a.empty ? tile(a.label, a.side, "tile-attempts", [line(a.empty)], null, [], a.window)
    : tile(a.label, a.side, "tile-attempts", [figure(a.perTask)],
           a.split.length ? splitBar(a.split, 8, "tile-split") : null, [line(a.line), line(a.splitLine, "tile-small num")],
           a.window));
  var v = t.moved;
  var moved = !v.loaded ? readingTile(DELEGATES_TOKENS, "tile-moved", v.window)
    : v.empty ? tile(v.label, v.side, "tile-moved", [line(v.empty)], null, [], v.window)
    : tile(v.label, v.side, "tile-moved", [figure(v.figure)], null,
           [line(v.exact), line(v.cache, "tile-small")], v.window);
  if (v.approximate) {
    moved.setAttribute("title", v.approximate);
  }
  tiles.appendChild(moved);
  var s = t.share;
  tiles.appendChild(!s.loaded ? readingTile("Routemark or contract", "tile-share", s.window)
    : s.empty ? tile("Routemark or contract", s.side, "tile-share", [line(s.empty)], null, [], s.window)
    : tile("Routemark or contract", s.side, "tile-share", [figure(s.percent, s.over ? "failed" : null)], dialSmall(s),
           [line(s.line, "tile-small"), line(s.notYet, "tile-small")], s.window));
  return tiles;
}

function waitingPanel(w) {
  var body = !w.loaded ? [reading()] : [];
  for (var i = 0; i < w.items.length; i++) {
    body.push(waitingRowNode(w.items[i], false));
  }
  if (w.more > 0) {
    body.push(el("p", "card-foot", "And " + w.more + " more in the queue."));
  }
  if (w.loaded) {
    body.push(emptyLine(w.empty));
    body.push(unsaidBlock(w.unsaid));
    if (!w.settled && !w.items.length && !w.unsaid.length) {
      body.push(reading());
    }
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
                                           null, days.window), body);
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
    body = [el("div", "donut-row", [donutNode(w), legendList]), line(w.failures, "whose-line"),
            line(w.sentBack, "whose-line"), line(w.footer, "card-foot")];
  }
  if (w.loaded && w.overrides) {
    // The overrides at a merge: the figures on the card, what they are one click down.
    body.push(foldNode("overview/overrides", "fold-more", w.overrides,
                       [el("div", "tile-notes-body", [line(w.overridesNote, "tile-small")])]));
  }
  var node = card("panel panel-whose", cardHead("Failed or sent back", w.loaded && !w.empty ? w.count : null,
                                                "As your Controller attributed them", null, w.window), body);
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
        el("span", "mono", d.effort),
        String(d.tasks),
        el("span", "bar-cell", [d.share === null ? el("span", "muted", "—") : barTrack(d.share, "merged", 8),
                                el("span", "bar-figure", d.merged)]),
        d.inFlight ? stack(d.attempts, d.inFlight) : d.attempts, String(d.failed), String(d.sentBack),
        el("span", "strong", d.moved)
      ];
      if (full) {
        cells.push(String(d.setAside));
        cells.push(d.lastUsed);
      }
      rows.push({href: d.href, cells: cells, selected: d.selected === true});
    }
    var columns = [{label: "Model", lead: true}, {label: "Effort"}, {label: "Tasks", cls: "right"}, {label: "Merged"},
                   {label: ATTEMPTS_PER_FINISHED_TASK, cls: "right"}, {label: "Failed", cls: "right"},
                   {label: "Sent back", cls: "right"}, {label: "Delegate spent", cls: "right"}];
    if (full) {
      columns.push({label: "Set aside", cls: "right"});
      columns.push({label: "Last used", cls: "right muted"});
    }
    body = [table(full ? "t-delegates t-delegates-full" : "t-delegates", columns, rows)];
  }
  return card("card-delegates", cardHead(full ? "Every model used, side by side" : "Delegates",
                                         model.loaded ? model.count : null,
                                         model.narrowing ? "Track record on this machine. Pick a row to narrow the figures above to it."
                                                         : "Track record on this machine",
                                         full ? null : {href: "delegates", label: "All delegates"}, model.window), body);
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
        cells.push(p.failed === null ? "—" : String(p.failed));
      }
      rows.push({href: p.href, cells: cells});
    }
    var columns = [{label: "Project", lead: true}, {label: "Tasks"}, {label: "Delegate spent", cls: "right"}, {label: "Disk", cls: "right muted"}];
    if (full) {
      columns.push({label: model.failedLabel || "Failed attempts", cls: "right"});
    }
    body = [table(full ? "t-projects t-projects-full" : "t-projects", columns, rows)];
  }
  return card("card-projects", cardHead("Projects", model.count || null, model.sub,
                                        full ? null : {href: "projects", label: "All projects"}, model.window), body);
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
    return [head, el("section", "card", [emptyLine(page.empty), unsaidBlock(page.unsaid),
                                         page.settled || page.unsaid.length ? null : reading()])];
  }
  var listBox = el("nav", "queue", null);
  listBox.setAttribute("aria-label", "Waiting on you");
  for (var i = 0; i < page.items.length; i++) {
    var item = page.items[i];
    var row = link(item.href, "queue-row" + (item.key === page.selected ? " is-selected" : ""), [
      el("span", "queue-top", [el("span", "pill tone-waiting", item.pill), el("span", "grow"),
                               item.age ? el("span", "queue-age num", item.age) : null]),
      el("span", "queue-title", item.title),
      item.state ? el("span", "queue-whose", item.state) : null
    ].concat(queueNodes(item.queued, "span", null)));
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

// A fact line as drawn: its text, or its parts with each run a link to its own page (`mergedSinceFact`).
function factParts(fact) {
  if (!Array.isArray(fact)) {
    return fact;
  }
  return fact.map(function (part) {
    return typeof part === "string" ? part : link(part.href, "mono", part.run);
  });
}

function detailNode(detail) {
  var box = el("section", "card detail", null);
  box.setAttribute("aria-label", detail.heading);
  box.appendChild(el("div", "detail-top", [
    el("span", "pill tone-waiting", detail.pill),
    detail.chip ? el("span", detail.chip.person ? "whose-chip is-person" : "whose-chip", detail.chip.label) : null,
    el("span", "grow"),
    detail.runHref ? link(detail.runHref, "card-action", "Open the run \u2192") : null
  ]));
  box.appendChild(el("h2", "detail-heading", detail.heading));
  for (var f = 0; f < detail.facts.length; f++) {
    box.appendChild(el("p", "detail-fact", factParts(detail.facts[f])));
  }
  var queued = queueNodes(detail.queued, "p", "detail-fact");
  for (var q = 0; q < queued.length; q++) {
    box.appendChild(queued[q]);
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
      box.appendChild(el("p", "detail-note", detail.quote.cut));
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
  var out = [pageHead(null, {words: "Runs"}, [el("span", "page-lede", "Everything running now, and everything that finished.")]),
             summaryTiles(page.tiles, ["running", "decisions", "finished", "failed", "sentBack"], "tiles-5")];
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
  out.push(jumpTarget(card("card-running", cardHead("Running now", running.count, null, null), runBody), "running"));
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
    body.push(factNode(page.direct, "card-foot"));
  }
  out.push(jumpTarget(card("card-finished", cardHead("Finished", finished.loaded ? finished.rows.length + " finished" : null,
                                                     "Newest first, as the records give them", null), body), "finished"));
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
  var checks = null;
  if (leg.checks.length) {
    checks = el("ul", "station-checks", null);
    for (var c = 0; c < leg.checks.length; c++) {
      checks.appendChild(el("li", leg.checks[c].passed ? "check-passed" : "check-failed",
                            [el("span", "mono", leg.checks[c].name), " ", el("span", "muted num", leg.checks[c].said)]));
    }
  }
  return el("li", "station" + (leg.here ? " is-here" : ""), [
    head,
    leg.when ? el("p", "station-when num", leg.when) : null,
    leg.shape ? el("p", "station-shape", leg.shape) : null,
    facts,
    leg.stops.length ? stopsNode(leg.stops) : null,
    checks,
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
  var extra = [page.status ? el("span", "pill pill-lg tone-" + page.status.tone, page.status.label) : null];
  var head = pageHead(page.crumbs, {words: page.title, className: page.isKind ? "is-kind" : null}, extra);
  if (page.sub) {
    head.appendChild(el("p", "page-sub", page.sub));
  }
  if (page.position) {
    head.appendChild(el("p", "page-sub", page.position.href
        ? [page.position.words + " ", link(page.position.href, "mono", page.position.run), "."] : page.position.words));
  }
  var out = [head];
  if (page.unsaid.length) {
    out.push(unsaidBlock(page.unsaid));
  }
  var facts = el("section", "facts" + (page.facts.length ? "" : " is-empty"), null);
  facts.setAttribute("aria-label", "Facts");
  for (var f = 0; f < page.facts.length; f++) {
    var fact = page.facts[f];
    facts.appendChild(el("div", "fact", [el("p", "label", fact.label),
                                         el("p", "fact-value num" + (fact.mono ? " mono" : ""), [fact.value, fact.squares ? squaresNode(fact.squares) : null]),
                                         el("p", "fact-sub", fact.sub)]));
  }
  out.push(facts);
  if (page.claude) {
    var used = [el("p", "claude-line num", page.claude.line), line(page.claude.why, "card-note"),
                line(page.claude.models, "card-note num")];
    for (var cn = 0; cn < page.claude.notes.length; cn++) {
      used.push(el("p", "card-note", page.claude.notes[cn]));
    }
    out.push(card("card-claude", cardHead(page.claude.title, null,
                                          "Read from the Controller's session. Cache reads are beside the figure, never in it.",
                                          null), used));
  }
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
      if (row.usage) {
        spend.push(el("p", "spend-usage num", row.usage));
      }
    }
    if (page.spend.usage) {
      spend.push(el("p", "card-note num", page.spend.usage));
    }
    if (page.spend.note) {
      spend.push(el("p", "card-note", page.spend.note));
    }
    spend.push(el("div", "spend-foot", [
      el("span", null, page.spend.total ? ["The delegate spent ", el("span", "strong num", page.spend.total),
                                           " tokens on this task, as its harness counted them."]
                                        : "There is no figure for what the delegate spent on this task.")
    ]));
    lower.push(card("card-spend", cardHead("What the delegate spent", null,
                                           "Its harness's own counts. Cache reads are shown beside the figure, never in it.", null), spend));
  }
  var reads = [];
  for (var c = 0; c < page.commands.length; c++) {
    reads.push(commandNode(page.commands[c], null));
  }
  if (page.readGone) {
    reads.push(el("p", "card-note", page.readGone));
  }
  lower.push(card("card-read", cardHead("Read more", null, "Commands that only read. Nothing here changes a run.", null), reads));
  out.push(el("div", "grid-6-5", lower));
  return out;
}

// ---------------------------------------------------------------- projects

function drawProjects(page) {
  return [pageHead(null, {words: "Projects"}, [el("span", "page-lede", "A project is one that has a run.")]),
          summaryTiles(page.tiles, ["projects", "merged", "failed", "disk"], "tiles-4"),
          jumpTarget(projectsCard(page.table, true), "projects")];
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
      dotsNode(r.dots), pill(r.outcome), el("span", "strong", r.moved), r.at
    ]});
  }
  return table("t-tasks", [
    {label: "Task", lead: true}, {label: withProject ? "Project" : "Delegate"}, {label: "Attempts"},
    {label: "Outcome"}, {label: "Delegate spent", cls: "right"}, {label: "Finished", cls: "right muted"}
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

function smallTile(label, fig, lineWords, picture, tone, window) {
  return tile(label, null, "tile-sm", [figure(fig, tone || null)], picture || null, [line(lineWords)], window);
}

function drawProject(page) {
  var head = pageHead([{label: "Projects", href: "projects"}, {label: page.name, href: null}],
                      {words: page.name}, [el("span", "mono page-path", page.path),
                                           el("span", "page-lede", page.spanWindow
                                                  ? [windowNode(page.spanWindow), " ", page.span] : page.span)]);
  var t = page.tiles;
  var tiles = el("section", "tiles tiles-5", [
    smallTile("Tasks", t.tasks.figure, t.tasks.line, null, null, t.tasks.window),
    smallTile("Attempts", t.attempts.figure, t.attempts.line, null, null, t.attempts.window),
    smallTile("Failed attempts", t.failed.figure, t.failed.line,
              t.failed.split.length ? splitBar(t.failed.split.map(function (r) { return {count: r.n, tone: r.tone}; }), 8, null) : null,
              null, t.failed.window),
    smallTile("The delegates spent", t.moved.figure, t.moved.line, null, null, t.moved.window),
    tile("Disk", null, "tile-sm", [figure(t.disk.figure)], null, [line(t.disk.line), line(t.disk.note, "tile-small")])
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
  out.push(card("card-tasks", cardHead("Tasks", plural(page.tasks.rows.length, "task", "tasks"), "Newest first, as the report gives them", null,
                                       page.tasks.window),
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
                                          "Routemark states what happened; the Controller says why", null,
                                          page.failures.window),
                failed.length ? failed : [emptyLine(page.failures.empty)]));
  return out;
}

// ---------------------------------------------------------------- delegates

// While the harnesses are being asked, and when no answer came: said once, at the top of the section's page.
function askedNode(asked) {
  if (asked.state === "asking") {
    return el("p", "reading asking", [el("span", "skeleton"), asked.said]);
  }
  return asked.state === "failed" ? el("p", "notice", asked.said) : null;
}

function namesNode(names) {
  var box = el("ul", "model-names", null);
  for (var i = 0; i < names.length; i++) {
    box.appendChild(el("li", "mono", names[i]));
  }
  return box;
}

function modelNode(m) {
  return el("div", "model-row", [
    el("div", "model-head", [link(m.href, "model-name mono strong", m.model),
                             m.lastUsed ? el("span", "model-last num", "last used " + m.lastUsed) : null]),
    m.record ? el("p", "model-record num", m.record) : null,
    m.said ? el("p", "model-said", m.said) : null
  ]);
}

// One provider: a line that opens to the models used here and, inside it, one more line for the names it
// lists that were never used here. A provider never used here opens straight to its names.
function providerNode(page, provider) {
  var body = [];
  for (var i = 0; i < provider.models.length; i++) {
    body.push(modelNode(provider.models[i]));
  }
  if (provider.more && provider.models.length) {
    body.push(foldNode(page + "/more/" + provider.key, "fold-more", [el("span", "fold-title", provider.more.label)],
                       [namesNode(provider.more.names)]));
  } else if (provider.more) {
    body.push(el("p", "fold-note", provider.more.label + ":"));
    body.push(namesNode(provider.more.names));
  }
  return foldNode(page + "/provider/" + provider.key, "fold-line", [
    el("span", "fold-title mono strong", provider.name),
    el("span", "pill tone-" + (provider.used ? "neutral" : "quiet"), provider.state),
    el("span", "grow"),
    el("span", "fold-counts num", provider.counts)
  ], [el("div", "fold-body", body)]);
}

function providerNodes(page, providers) {
  var out = [];
  for (var i = 0; i < providers.length; i++) {
    out.push(providerNode(page, providers[i]));
  }
  return out;
}

function loginsNode(logins) {
  if (logins.none) {
    return el("p", "harness-logins", logins.none);
  }
  var box = el("p", "harness-logins", [el("span", "harness-logins-label", "Logins it reports:")]);
  for (var i = 0; i < logins.names.length; i++) {
    box.appendChild(el("span", "login", logins.names[i]));
  }
  return box;
}

// The installed version and, beside it, the version the last merged task on this machine ran with: two facts as
// they were read, side by side, never compared (DISC-4). Null where there is neither.
function lastMergedSaid(number) {
  return "the last merged task on this machine ran " + number;
}

function versionsSaid(harness) {
  var said = [];
  if (harness.version) {
    said.push("version " + harness.version);
  }
  if (harness.lastMerged) {
    said.push(lastMergedSaid(harness.lastMerged));
  }
  return said.length ? said.join(MID) : null;
}

// What one harness answered, beneath its name: where it is, the logins it reports as it words them, the
// page's own line for each question that went unanswered, and its providers.
function harnessBody(page, harness) {
  var body = [];
  if (harness.executable) {
    body.push(el("p", "harness-where mono", harness.executable));
  }
  if (harness.logins) {
    body.push(loginsNode(harness.logins));
  }
  var unanswered = [harness.noVersion, harness.loginsUnread, harness.unread];
  for (var u = 0; u < unanswered.length; u++) {
    if (unanswered[u]) {
      body.push(el("p", "card-note", unanswered[u]));
    }
  }
  var said = harness.said || [];
  for (var i = 0; i < said.length; i++) {
    body.push(el("p", "harness-problem", said[i]));
  }
  body = body.concat(providerNodes(page, harness.providers));
  body.push(emptyLine(harness.empty));
  return body;
}

function drawDelegates(page) {
  var out = [pageHead([{label: "This machine", href: "machine"}, {label: "Delegates", href: null}], {words: "Delegates"},
                      [el("span", "page-lede", "Each harness on this machine, the providers and models it lists, " +
                                               "and which of them were used here.")]),
             askedNode(page.asked), unsaidBlock(page.unsaid),
             summaryTiles(page.tiles, ["harnesses", "providers", "models", "tasks", "failed", "sentBack"], "tiles-6")];
  var cards = jumpTarget(el("div", "harness-cards", null), "harnesses");
  var i;
  for (i = 0; i < page.harnesses.length; i++) {
    var harness = page.harnesses[i];
    cards.appendChild(card("card-harness", cardHead(harness.name, versionsSaid(harness),
                                                    partsNode(harness.summaryParts, harness.summary), null, harness.window),
                           harnessBody("delegates", harness)));
  }
  for (i = 0; i < page.gone.length; i++) {
    cards.appendChild(card("card-harness card-gone", cardHead(page.gone[i].name, null, page.gone[i].summary, null),
                           harnessBody("delegates", page.gone[i])));
  }
  if (page.empty) {
    cards.appendChild(el("section", "card", [emptyLine(page.empty)]));
  }
  out.push(cards);
  out.push(jumpTarget(delegatesCard(page.table, true), "track"));
  if (page.basis) {
    out.push(foldNode("delegates/basis", "basis", "How the track record is counted", [el("p", null, page.basis)]));
  }
  if (page.asked.at) {
    out.push(el("p", "asked-at", page.asked.at));
  }
  return out;
}

function drawDelegate(page) {
  var head = pageHead([{label: "Delegates", href: "delegates"}, {label: page.provider, href: null}, {label: page.model, href: null, mono: true}],
                      {words: page.model, className: "mono"},
                      [el("span", "page-lede", "from " + page.provider + ", through " + page.harness),
                       page.lastUsed ? el("span", "page-lede muted", page.lastUsed) : null]);
  var out = [head];
  var w = page.window;
  if (page.tiles) {
    var t = page.tiles;
    out.push(el("section", "tiles tiles-6", [
      smallTile("Tasks", t.tasks.figure, t.tasks.line, null, null, w),
      smallTile("Merged", t.merged.figure, t.merged.line, null, "merged", w),
      smallTile(ATTEMPTS_PER_FINISHED_TASK, t.attempts.figure, t.attempts.line, null, null, w),
      smallTile("Failed attempts", t.failed.figure, t.failed.line,
                t.failed.split.length ? splitBar(t.failed.split.map(function (r) { return {count: r.n, tone: r.tone}; }), 8, null) : null,
                null, w),
      smallTile(SENT_BACK, t.sentBack.figure, t.sentBack.line,
                t.sentBack.split.length ? splitBar(t.sentBack.split.map(function (r) { return {count: r.n, tone: r.tone}; }), 8, null) : null,
                null, w),
      smallTile("This delegate spent", t.moved.figure, t.moved.line, null, null, w)
    ]));
  } else {
    out.push(el("section", "card", [windowNode(w),
                                    emptyLine(page.noRecord ||
                                              "The report has no track record for it: it has been used, and no task it did is counted.")]));
  }
  if (page.kinds.length) {
    var rows = [];
    for (var i = 0; i < page.kinds.length; i++) {
      var k = page.kinds[i];
      var pips = el("span", "pips", null);
      for (var p = 0; p < k.pips.length; p++) {
        pips.appendChild(el("span", "pip tone-dot-" + (k.pips[p] === "failed" ? "failed" : k.pips[p] === "sent" ? "sent" : "carried"),
                            null));
      }
      if (k.morePips) {
        pips.appendChild(el("span", "muted small", "+" + k.morePips));
      }
      rows.push({href: null, cells: [
        el("span", "kind-cell", [el("span", k.hasKind ? "mono strong" : "muted", k.kind), k.tooFew ? el("span", "few", "too few to compare") : null]),
        String(k.tasks), pips, String(k.failed), String(k.sentBack), k.whose, el("span", "strong", k.moved)
      ]});
    }
    out.push(card("card-kinds", cardHead("By kind of task", plural(page.kinds.length, "kind", "kinds"), "Named by your Controller when it delegated", null, w), [
      table("t-kinds", [{label: "Kind", lead: true}, {label: "Tasks", cls: "right"}, {label: "Attempts"}, {label: "Failed", cls: "right"},
                        {label: "Sent back", cls: "right"}, {label: "Whose"}, {label: "Delegate spent", cls: "right"}], rows),
      el("div", "legend legend-foot", [el("span", "legend-item", [el("span", "pip tone-dot-failed"), "A failed attempt"]),
                                       el("span", "legend-item", [el("span", "pip tone-dot-sent"), "An attempt sent back by review"]),
                                       el("span", "legend-item", [el("span", "pip tone-dot-carried"), "Another attempt"])]),
      el("p", "card-foot", page.note)
    ]));
  }
  out.push(card("card-tasks", cardHead("Its tasks", plural(page.tasks.rows.length, "task", "tasks"), "Newest first, as the report gives them", null, w),
                page.tasks.rows.length ? [tasksTable(page.tasks.rows, true), dotsLegend()] : [emptyLine(page.tasks.empty)]));
  return out;
}

// ---------------------------------------------------------------- this machine

// One Controller's facts, as lines: the version it did its last task as, the one its command answers, what
// it started, its own usage, its models. Where the document a fact comes from has not come yet, the line
// says the records are being read.
// One fact of a card: a small label saying what it is, and beside it what the documents say. A fact with
// nothing to say is left out.
function factRow(label, said) {
  var kept = [];
  for (var i = 0; i < said.length; i++) {
    if (said[i]) {
      kept.push(said[i]);
    }
  }
  return kept.length ? el("div", "fact-row", [el("p", "label fact-key", label), el("div", "fact-said", kept)]) : null;
}

function controllerBody(c, whole) {
  return [
    // On the overview the two versions are on the line itself; opened, it adds what is under each.
    factRow("Last task", [!whole ? null : c.last ? el("p", "controller-line", c.last) : reading()]),
    factRow("In the terminal", [whole && c.terminal ? el("p", "controller-line", c.terminal) : null,
                                c.where ? el("p", "harness-where mono", c.where) : null]),
    factRow("What it started", [c.started ? el("p", "controller-line num", c.started) : null,
                                c.startedReading ? reading() : null]),
    factRow("Its cost of delegating", [
      c.usage ? tile(c.usage.label, c.usage.side, "tile-sm tile-inner", [figure(c.usage.figure)], null,
                     [line(c.usage.exact), line(c.usage.cache, "tile-small"), line(c.usage.approximate, "tile-small")])
              : c.usageNone ? el("p", "card-note", c.usageNone) : null]),
    factRow("Models", [c.modelsSaid ? el("p", "controller-line", c.modelsSaid) : null])
  ];
}

function othersNodes(others) {
  var out = [];
  for (var i = 0; i < others.length; i++) {
    out.push(el("p", "controller-line", others[i].said));
  }
  return out;
}

function drawControllers(page) {
  var out = [pageHead([{label: "This machine", href: "machine"}, {label: "Controllers", href: null}], {words: "Controllers"},
                      [el("span", "page-lede", "Each Controller on this machine: the version it did its last task as, " +
                                               "the one in the terminal, and what it started.")]),
             askedNode(page.asked), unsaidBlock(page.unsaid),
             summaryTiles(page.tiles, ["controllers", "merged", "direct"], "tiles-3")];
  var cards = jumpTarget(el("div", "harness-cards", null), "controllers");
  for (var i = 0; i < page.controllers.length; i++) {
    var c = page.controllers[i];
    cards.appendChild(card("card-controller", cardHead(c.name, c.merged, "On the records as " + c.recordedAs, null, c.window),
                           controllerBody(c, true)));
  }
  if (page.empty) {
    cards.appendChild(el("section", "card", [emptyLine(page.empty)]));
  }
  out.push(cards);
  if (page.others.length) {
    var named = 0;
    for (var o = 0; o < page.others.length; o++) {
      named += page.others[o].name === null ? 0 : 1;
    }
    out.push(card("card-others", cardHead("Other names on the records", named ? plural(named, "name", "names") : null,
                                          null, null), othersNodes(page.others)));
  }
  out.push(el("p", "page-note", page.limit));
  if (page.asked.at) {
    out.push(el("p", "asked-at", page.asked.at));
  }
  return out;
}

function drawMachine(page) {
  var out = [pageHead(null, {words: "This machine"}, [el("span", "page-lede", "Its harnesses and its Controllers, and what Routemark has used and kept here.")]),
             askedNode(page.asked), unsaidBlock(page.unsaid),
             summaryTiles(page.tiles, ["harnesses", "providers", "models", "controllers", "skills"], "tiles-5")];
  var i;
  var through = page.delegates;
  var harnessLines = [];
  for (i = 0; i < through.lines.length + through.gone.length; i++) {
    var h = i < through.lines.length ? through.lines[i] : through.gone[i - through.lines.length];
    harnessLines.push(foldNode("machine/harness/" + h.key, "fold-line fold-top", [
      el("span", "fold-title strong", h.name),
      h.version ? el("span", "fold-version num", "version " + h.version) : null,
      h.lastMerged ? el("span", "fold-version num", lastMergedSaid(h.lastMerged)) : null,
      windowNode(h.window),
      el("span", "grow"),
      el("span", "fold-counts num", partsNode(h.summaryParts, h.summary))
    ], [el("div", "fold-body", harnessBody("machine", h))]));
  }
  if (!harnessLines.length) {
    harnessLines.push(through.empty ? emptyLine(through.empty) : reading());
  }
  var delegatesBox = card("card-harnesses", cardHead("Delegates", through.count,
                                                     "Each harness, the providers it lists and the models used here. Open a line for its detail.",
                                                     {href: "delegates", label: "Delegates, in full"}), harnessLines);
  var cs = page.controllers;
  var controllerLines = [];
  for (i = 0; i < cs.lines.length; i++) {
    var c = cs.lines[i];
    controllerLines.push(foldNode("machine/controller/" + c.key, "fold-line fold-top", [
      el("span", "fold-title strong", c.name),
      windowNode(c.window),
      el("span", "grow"),
      c.merged ? el("span", "fold-counts num", c.merged) : null,
      el("span", "fold-sub", c.last || READING),
      c.terminal ? el("span", "fold-sub", c.terminal) : null
    ], [el("div", "fold-body", controllerBody(c, false))]));
  }
  if (!controllerLines.length) {
    controllerLines.push(cs.empty ? emptyLine(cs.empty) : reading());
  }
  controllerLines = controllerLines.concat(othersNodes(cs.others));
  controllerLines.push(el("p", "card-foot note-line", cs.limit));
  var controllersBox = card("card-controllers", cardHead("Controllers", cs.count,
                                                         "The version each did its last task as, and the one in the terminal. Open a line for more.",
                                                         {href: "controllers", label: "Controllers, in full"}), controllerLines);
  out.push(el("div", "grid-1-1", [delegatesBox, controllersBox]));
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
  if (disk.cleanUp) {
    diskCard.appendChild(el("p", "card-foot", disk.cleanUp.said));
    diskCard.appendChild(commandNode(disk.cleanUp.command, null));
  }
  var reviewers = page.reviewers;
  var reviewerRows = [];
  for (var r = 0; r < reviewers.rows.length; r++) {
    var rv = reviewers.rows[r];
    reviewerRows.push({href: null, cells: [el("span", "mono strong", rv.model), rv.harness, String(rv.reviews), String(rv.rejected), String(rv.adversarial)]});
  }
  var reviewersCard = card("card-reviewers", cardHead("Reviewers", reviewers.loaded ? plural(reviewers.rows.length, "reviewer", "reviewers") : null,
                                                      [reviewers.total, reviewers.leftOut].filter(Boolean).join(SEP) || null, null,
                                                      reviewers.window),
    !reviewers.loaded ? [reading()] : reviewerRows.length ? [table("t-reviewers", [{label: "Model", lead: true}, {label: "Harness"}, {label: "Reviews", cls: "right"},
                                                                                  {label: "Said fail", cls: "right"}, {label: "Adversarial", cls: "right"}], reviewerRows)]
                                                           : [emptyLine(reviewers.empty)]);
  out.push(el("div", "grid-1-1", [diskCard, reviewersCard]));
  var skills = page.skills;
  var about = [];
  if (skills) {
    about.push(el("p", "about-line", skills.said));
    if (skills.command) {
      about.push(commandNode(skills.command, null));
    }
  }
  for (var f = 0; f < page.facts.length; f++) {
    about.push(factNode(page.facts[f], "about-line"));
  }
  if (!page.unsaid.length && skills) {
    about.push(el("p", "about-line muted", "Everything the console reads could be read."));
  }
  out.push(card("card-about", cardHead("Skills and records", null, null, null), about.length ? about : [reading()]));
  if (page.definitions.length) {
    var defs = [];
    for (var n = 0; n < page.definitions.length; n++) {
      defs.push(foldNode("machine/definition/" + n, "basis", page.definitions[n].title, [el("p", null, page.definitions[n].text)]));
    }
    out.push(card("card-definitions", cardHead("What the figures count", null, "In the report's own words", null), defs));
  }
  if (page.asked.at) {
    out.push(el("p", "asked-at", page.asked.at));
  }
  return out;
}

// ---------------------------------------------------------------- this machine: its skills

// One skill's line, and what it opens to: its description in full, what it adds to or what adds to it, its
// files with their sizes, each Controller's state with the server's reason beside it, what the check found
// in a skill made here, the way to its own page, and the words to say to the Controller.
function skillNode(row) {
  var summary = [el("span", "fold-title mono strong", row.name)];
  var i;
  for (i = 0; i < row.marks.length; i++) {
    summary.push(el("span", "pill tone-neutral", row.marks[i]));
  }
  if (row.kindSaid) {
    summary.push(el("span", "fold-version", row.kindSaid));
  }
  for (i = 0; i < row.exceptions.length; i++) {
    summary.push(el("span", "pill tone-" + row.exceptions[i].tone, row.exceptions[i].said));
  }
  summary.push(el("span", "grow"));
  if (row.where === "own") {
    summary.push(row.changed ? el("span", "fold-counts num", "changed " + row.changed) : null);
    summary.push(row.linkedSaid ? el("span", "fold-counts", row.linkedSaid) : null);
  } else {
    summary.push(row.description ? el("span", "fold-sub clamp-2", row.description) : null);
  }
  var beside = [];
  for (i = 0; i < row.additions.length; i++) {
    beside.push(link(row.additions[i].href, "skill-kin mono", row.additions[i].name));
  }
  var files = null;
  if (row.files) {
    // (A list drawn without its marks is still said to be a list.)
    files = attrs(el("ul", "skill-files", null), {role: "list"});
    for (i = 0; i < row.files.length; i++) {
      files.appendChild(el("li", null, [el("span", "mono", row.files[i].name),
                                        row.files[i].size ? el("span", "skill-size num", row.files[i].size) : null]));
    }
  }
  var links = [];
  for (i = 0; row.links && i < row.links.length; i++) {
    var one = row.links[i];
    links.push(el("div", "skill-link", [el("span", "strong", one.controller),
                                        el("span", "pill tone-" + one.tone, one.state),
                                        one.why ? el("span", "skill-why", one.why) : null]));
  }
  var check = [];
  if (row.check) {
    check.push(el("p", "controller-line", row.check.said));
    for (i = 0; i < row.check.failures.length; i++) {
      var failure = row.check.failures[i];
      check.push(el("div", "check-line", [el("p", "check-where mono", failure.where),
                                          failure.words ? el("p", "check-words mono", failure.words) : null,
                                          failure.why ? el("p", "check-why", failure.why) : null]));
    }
  }
  var body = [
    factRow("What it is for", [el("p", "controller-line", row.description || "It has no description.")]),
    factRow("Additions here", beside),
    factRow("Adds to", [row.addsTo ? link(row.addsTo.href, "skill-kin mono", row.addsTo.name) : null]),
    factRow("Files", [files && row.files.length ? files : null,
                      files && !row.files.length ? el("p", "card-note", "It holds no file.") : null,
                      files ? null : el("p", "card-note", "Its files are not in the console's answer."),
                      row.changed ? el("p", "card-note num", "Changed " + row.changed + ", by the date on its files.") : null]),
    factRow("Controllers", links.concat([
      row.links && !row.links.length && !row.notLinkedBecause ? el("p", "card-note", "It is linked into no Controller.") : null,
      row.links ? null : el("p", "card-note", "Which Controllers it is linked into is not in the console's answer."),
      row.notLinkedBecause ? el("p", "skill-why", row.notLinkedBecause) : null])),
    factRow("The check", check),
    row.href ? link(row.href, "card-action", "Read it →") : null,
    row.noPage ? el("p", "card-note", row.noPage) : null,
    sayNode(row.say)
  ];
  return foldNode("skills/" + row.key, "fold-line fold-top", summary, [el("div", "fold-body", body)]);
}

function skillsCard(className, title, model, extra) {
  var body = [];
  if (!model.loaded) {
    body.push(model.empty ? emptyLine(model.empty) : reading());
  } else {
    if (model.note && model.rows.length) {
      body.push(el("p", "card-note", model.note));
    }
    for (var i = 0; i < model.rows.length; i++) {
      body.push(skillNode(model.rows[i]));
    }
    body.push(emptyLine(model.empty));
  }
  return card(className, cardHead(title, model.count, model.sub, null), body.concat(extra || []));
}

function drawSkills(page) {
  var head = pageHead([{label: "This machine", href: "machine"}, {label: "Skills", href: null}], {words: "Skills"},
                      [el("span", "page-lede", "What your Controllers read to work with Routemark: the skills " +
                                               "shipped with it, and those made on this machine.")]);
  head.appendChild(sayNode(page.say));
  var out = [head, askedNode(page.asked), unsaidBlock(page.unsaid)];
  var tiles = [page.tiles.shipped, page.tiles.own].concat(page.tiles.controllers);
  var row = el("section", "tiles " + (tiles.length > 5 ? "" : "tiles-" + Math.max(3, tiles.length)), null);
  row.setAttribute("aria-label", "The figures");
  for (var i = 0; i < tiles.length; i++) {
    row.appendChild(summaryTile(tiles[i], i === 0 ? "tile-shipped" : i === 1 ? "tile-own" : "tile-linked"));
  }
  out.push(row);
  if (page.install) {
    var install = el("section", "card card-install", null);
    for (var s = 0; s < page.install.said.length; s++) {
      install.appendChild(el("p", "about-line", page.install.said[s]));
    }
    for (var c = 0; c < page.install.commands.length; c++) {
      install.appendChild(commandNode(page.install.commands[c], null));
    }
    out.push(install);
  }
  out.push(jumpTarget(skillsCard("card-skills card-shipped", "Shipped with Routemark", page.shipped), "shipped"));
  out.push(jumpTarget(skillsCard("card-skills card-own", "Made on this machine", page.own), "own"));
  if (page.asked.at) {
    out.push(el("p", "asked-at", page.asked.at));
  }
  return out;
}

// A line's spans as nodes: plain words as text, inline code, and bold around whatever it holds.
function spanNodes(spans) {
  var out = [];
  var strong = null;
  for (var i = 0; i < spans.length; i++) {
    var node = spans[i].code ? el("code", "md-code", spans[i].text) : spans[i].text;
    if (spans[i].bold) {
      if (strong === null) {
        strong = el("strong", null, null);
        out.push(strong);
      }
      append(strong, [node]);
    } else {
      strong = null;
      out.push(node);
    }
  }
  return out;
}

// The reader's blocks as nodes. Every element is made here and every word goes in as text: a block's text is
// never read as markup, whatever it is shaped like.
function blockNodes(blocks) {
  var out = [];
  for (var i = 0; i < blocks.length; i++) {
    var block = blocks[i];
    var n;
    if (block.kind === "front") {
      var front = el("div", "md-front", [
        block.name ? el("p", "md-front-name mono strong", block.name) : null,
        block.description ? el("p", "md-front-description", block.description) : null]);
      for (n = 0; n < block.fields.length; n++) {
        front.appendChild(el("p", "md-front-field", [el("span", "mono", block.fields[n].key + ": "), block.fields[n].value]));
      }
      for (n = 0; n < block.loose.length; n++) {
        front.appendChild(el("p", "md-front-field mono", block.loose[n]));
      }
      out.push(front);
    } else if (block.kind === "heading") {
      // The page's own headings are the skill's name and each file's: a file's headings sit under them.
      out.push(el("h" + Math.min(6, block.level + 2), "md-h md-h" + block.level, spanNodes(block.spans)));
    } else if (block.kind === "para") {
      out.push(el("p", "md-p", spanNodes(block.spans)));
    } else if (block.kind === "list") {
      var listNode = attrs(el("ul", "md-list", null), {role: "list"});
      for (n = 0; n < block.items.length; n++) {
        var entry = block.items[n];
        listNode.appendChild(el("li", "md-item " + "md-depth-" + Math.min(5, entry.depth), [
          el("span", "md-marker num", entry.marker || "•"), el("span", "md-item-words", spanNodes(entry.spans))]));
      }
      out.push(listNode);
    } else if (block.kind === "code") {
      out.push(el("div", "md-block", [block.info ? el("p", "md-info mono", block.info) : null,
                                      el("pre", "md-pre", block.lines.join("\n"))]));
    } else {
      out.push(el("pre", "md-pre md-plain", block.lines.join("\n")));
    }
  }
  return out;
}

function drawSkill(page) {
  var head = pageHead(page.crumbs, {words: page.name, className: "mono"},
                      [el("span", "page-lede", page.lives), el("span", "page-lede muted", page.livesNote)]);
  head.appendChild(sayNode(page.say));
  var out = [head];
  if (page.said) {
    out.push(page.state === "asking" ? el("p", "reading asking", [el("span", "skeleton"), page.said])
                                     : el("p", "notice", page.said));
  }
  out.push(unsaidBlock(page.unsaid));
  for (var i = 0; i < page.files.length; i++) {
    var file = page.files[i];
    // A file's section is one line that opens in place: its name and its size on the line, and under it
    // what the page says of the file and its text, drawn as before.
    out.push(el("section", "card card-file", [foldNode(
      "skill/" + file.key, "fold-file",
      [el("h2", null, file.name), el("span", "grow"), file.size ? el("span", "card-count num", file.size) : null],
      [el("div", "fold-file-body", [
        file.cut ? el("p", "card-sub", file.cut) : null,
        emptyLine(file.empty),
        file.blocks && file.blocks.length ? el("div", "md", blockNodes(file.blocks)) : null,
        file.lines && file.lines.length ? el("pre", "file-text", file.lines.join("\n")) : null])],
      file.opens)]));
  }
  if (page.empty) {
    out.push(el("section", "card", [emptyLine(page.empty)]));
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
    case "controllers":
      return drawControllers(page);
    case "skills":
      return drawSkills(page);
    case "skill":
      return drawSkill(page);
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

// The lines the reader has opened, by each line's own key: read from the view before it is drawn again and
// set on the new one after, so a poll that changed the view closes nothing. A line that is open at first
// is remembered the other way about: `false` once the reader has closed it, so it is not opened again.
// Kept in memory only.
var opened = Object.create(null);

function rememberOpened(host) {
  var lines = host.querySelectorAll("[data-open]");
  for (var i = 0; i < lines.length; i++) {
    var key = lines[i].getAttribute("data-open");
    if (lines[i].open === true) {
      opened[key] = true;
    } else if (lines[i].getAttribute("data-open-at-first") !== null) {
      opened[key] = false;
    } else {
      delete opened[key];
    }
  }
}

function openRemembered(host) {
  var lines = host.querySelectorAll("[data-open]");
  for (var i = 0; i < lines.length; i++) {
    var was = opened[lines[i].getAttribute("data-open")];
    if (was === true || was === false) {
      lines[i].open = was;
    }
  }
}

function readerIsSelecting(host) {
  var selection = window.getSelection ? window.getSelection() : null;
  return Boolean(selection && !selection.isCollapsed && selection.anchorNode && host.contains(selection.anchorNode));
}

// The navigation's item for where the reader is: marked as the current page, and no other.
function markCurrent(attribute, value) {
  var items = document.querySelectorAll("[" + attribute + "]");
  for (var i = 0; i < items.length; i++) {
    if (value !== null && items[i].getAttribute(attribute) === value) {
      items[i].setAttribute("aria-current", "page");
    } else {
      items[i].removeAttribute("aria-current");
    }
  }
}

function draw(model) {
  if (typeof document === "undefined" || !model || !model.page) {
    return;
  }
  markCurrent("data-view", model.nav);
  // This machine's own strip, under the header while the address is in the section, and its item for
  // this page, there and in the header's menu.
  markCurrent("data-sub", model.sub);
  var strip = document.getElementById("subtabs");
  if (strip) {
    strip.hidden = model.nav !== "machine";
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
  var routeKey = model.route.name + ":" + nn(model.route.key) + addressTail;
  var shows = JSON.stringify(model.page);
  if (drawnFrom.page === shows && drawnFrom.route === routeKey) {
    return;
  }
  if (drawnFrom.route === routeKey && readerIsSelecting(host)) {
    return;
  }
  var focused = document.activeElement && host.contains(document.activeElement)
      ? document.activeElement.getAttribute("data-focus") : null;
  rememberOpened(host);
  var nodes = [];
  var drawn = pageNodes(model.page);
  for (var n = 0; n < drawn.length; n++) {
    if (drawn[n]) {
      nodes.push(drawn[n]);
    }
  }
  host.replaceChildren.apply(host, nodes);
  openRemembered(host);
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
    var lastLooked = null;
    try {
      lastLooked = readLastLooked(document.cookie);
    } catch (error) {
      lastLooked = null;
    }
    // The server's own time of the last `/api/attention` that loaded and was drawn: "last looked" is
    // written with it and nothing else, never the browser's clock and never before one has loaded.
    var shownAt = null;
    var documents = {runs: null, attention: null, report: null, disk: null, run: Object.create(null),
                     skill: Object.create(null)};
    var failed = {runs: false, attention: false, report: false, disk: false};
    var loadedAt = null;
    var attentionAt = null;
    var address = parseAddress(location.hash);
    var route = address.route;
    // The window's own document (`/api/report?from=DAY&to=DAY`), asked only while a window is chosen: the
    // document, `false` when the console did not give it for these days, null while it is being asked for.
    // `heldFor` is the window it was read for. It never touches `failed`: the whole record's poll decides that.
    documents.windowed = null;
    var heldFor = null;
    // What the control holds that the address does not: the days inputs opened, a first day after the last.
    var windowUi = {days: false, backwards: false};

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
      if (shownAt !== null) {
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
      if (attention && !isNaN(timeOf(attention.now))) {
        if (attentionAt === null) {
          return attention.now;
        }
        return new Date(timeOf(attention.now) + (Date.now() - attentionAt)).toISOString();
      }
      return new Date().toISOString();
    }

    // Only the four documents' polls decide this: a run's own document that is not there, or does not
    // come, is said on the run's view and never here.
    var endedShown = false;
    function sayEnded() {
      var ended = document.getElementById("ended");
      var any = failed.runs || failed.attention || failed.report || failed.disk;
      if (ended) {
        if (any !== endedShown) {
          ended.replaceChildren.apply(ended, any
              ? [el("p", null, ENDED_LINE), commandNode(command("ended", ENDED_COMMAND, null, null), null)] : []);
          endedShown = any;
        }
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

    function chosenDays() {
      return daysOf(address.choice, new Date());
    }

    // The links to the views carry the window, in the header and the strip as in the page.
    function carryWindow() {
      var tail = windowTail(address.choice);
      var named = [["data-view", document.querySelectorAll("[data-view]")],
                   ["data-sub", document.querySelectorAll("[data-sub]")]];
      for (var k = 0; k < named.length; k++) {
        for (var j = 0; j < named[k][1].length; j++) {
          named[k][1][j].setAttribute("href", "#" + named[k][1][j].getAttribute(named[k][0]) + tail);
        }
      }
      var brands = document.querySelectorAll("a.brand");
      for (var b = 0; b < brands.length; b++) {
        brands[b].setAttribute("href", "#overview" + tail);
      }
    }

    function redraw() {
      var days = chosenDays();
      addressTail = windowTail(address.choice);
      carryWindow();
      drawWindowBar(days);
      draw(view(documents, lastLooked, now(), {route: route, window: days}));
    }

    // The control: what the figures are over. Built once, from the page's own elements; what it says is
    // drawn from `windowBar` at every redraw.
    var bar = document.getElementById("window");
    var picker = null;
    var firstInput = null;
    var lastInput = null;
    var daysBox = null;
    var barLines = null;
    function dayInput(id, words) {
      var input = document.createElement("input");
      input.setAttribute("type", "date");
      input.setAttribute("id", id);
      var label = el("label", "window-day", [el("span", "label", words)]);
      label.setAttribute("for", id);
      label.appendChild(input);
      return {label: label, input: input};
    }
    function chosen() {
      var from = firstInput.value ? String(firstInput.value) : null;
      var to = lastInput.value ? String(lastInput.value) : null;
      if ((from !== null && !isDay(from)) || (to !== null && !isDay(to)) || (from === null && to === null)) {
        return;
      }
      if (from !== null && to !== null && from > to) {
        windowUi.backwards = true;
        drawWindowBar(chosenDays());
        return;
      }
      windowUi.backwards = false;
      var hash = addressFor(address.routeToken, {from: from, to: to});
      if (hash === "#" + String(location.hash).replace(/^#/, "")) {
        drawWindowBar(chosenDays());
        return;
      }
      location.hash = hash;
    }
    if (bar) {
      picker = document.createElement("select");
      picker.setAttribute("id", "window-choice");
      for (var o = 0; o < WINDOW_OPTIONS.length; o++) {
        var option = el("option", null, WINDOW_OPTIONS[o].label);
        option.setAttribute("value", WINDOW_OPTIONS[o].value);
        picker.appendChild(option);
      }
      var pickerLabel = el("label", "window-pick", [el("span", "label", WINDOW_LABEL)]);
      pickerLabel.setAttribute("for", "window-choice");
      pickerLabel.appendChild(picker);
      var first = dayInput("window-from", FIRST_DAY);
      var last = dayInput("window-to", LAST_DAY);
      firstInput = first.input;
      lastInput = last.input;
      daysBox = el("span", "window-days", [first.label, last.label]);
      barLines = el("div", "window-lines", null);
      bar.replaceChildren(el("div", "window-controls", [pickerLabel, daysBox]), barLines);
      picker.addEventListener("change", function () {
        var value = String(picker.value);
        windowUi.backwards = false;
        if (value === "days") {
          windowUi.days = true;
          drawWindowBar(chosenDays());
          firstInput.focus();
          return;
        }
        windowUi.days = false;
        location.hash = addressFor(address.routeToken, PRESETS.indexOf(value) >= 0 ? {preset: value} : null);
      });
      firstInput.addEventListener("change", chosen);
      lastInput.addEventListener("change", chosen);
    }
    function drawWindowBar(days) {
      if (!bar || !picker) {
        return;
      }
      var said = windowBar(address, documents.windowed, days, windowUi);
      picker.value = said.value;
      daysBox.hidden = !said.showDays;
      if (said.from !== null || said.to !== null) {
        firstInput.value = said.from || "";
        lastInput.value = said.to || "";
      }
      var lines = [];
      for (var n = 0; n < said.lines.length; n++) {
        lines.push(el("p", "window-line", said.lines[n]));
      }
      barLines.replaceChildren.apply(barLines, lines);
      barLines.hidden = !lines.length;
    }

    // A run's own document: kept as it came, null for the console's plain 404 (no such run), false for
    // anything else that did not give it. Neither touches `failed`: only the four documents' polls do.
    // Asked for again, the one held stays until an answer replaces it: a new document, or null on a
    // 404. A failed second ask leaves what the page holds as it was.
    var askingRun = {};
    function loadRun(id, again) {
      if (askingRun[id] || (!again && has(documents.run, id))) {
        return;
      }
      askingRun[id] = true;
      if (!has(documents.run, id)) {
        documents.run[id] = undefined;
      }
      function answered(doc) {
        askingRun[id] = false;
        if (doc === null || isObject(doc)) {
          documents.run[id] = doc;
        } else if (documents.run[id] === undefined) {
          documents.run[id] = false;
        }
        redraw();
      }
      fetch("/api/run/" + encodeURIComponent(id), {cache: "no-store", credentials: "same-origin"}).then(function (response) {
        if (response.status === 404) {
          return null;
        }
        return response.ok ? response.json() : false;
      }).then(answered).catch(function () {
        answered(false);
      });
    }

    // What the harnesses and the Controllers' commands answered. Asking takes seconds, so it is asked only
    // while the address is one of the section's three pages that show it, and then only when the page holds
    // no answer or its answer is older than a minute; never from the two polls; never two asks at once. Like
    // a run's own document it never touches `failed`: a failed ask leaves what the page holds, and where it
    // holds none the pages say the console did not answer.
    var askingMachine = false;
    var machineAt = null;
    function loadMachine() {
      if (askingMachine || (route.name !== "machine" && route.name !== "delegates" && route.name !== "controllers")) {
        return;
      }
      if (isObject(documents.machine) && machineAt !== null && Date.now() - machineAt < MACHINE_FRESH_MS) {
        return;
      }
      askingMachine = true;
      if (!isObject(documents.machine)) {
        documents.machine = undefined;
      }
      function answered(doc) {
        askingMachine = false;
        if (isObject(doc)) {
          documents.machine = doc;
          machineAt = Date.now();
        } else if (!isObject(documents.machine)) {
          documents.machine = false;
        }
        redraw();
      }
      fetch("/api/machine", {cache: "no-store", credentials: "same-origin"}).then(function (response) {
        return response.ok ? response.json() : false;
      }).then(answered).catch(function () {
        answered(false);
      });
    }

    // The skills in Routemark's home, and the Controllers each is linked into. Asked as the harnesses'
    // answers are: only while the address is a page that shows it, the section's overview (for its Skills
    // tile) or its Skills page, and then only when the page holds no answer or its answer is older than a
    // minute; never from the two polls; never two asks at once. One skill's own page needs nothing from it.
    // It never touches `failed`: a failed ask leaves what the page holds.
    var askingSkills = false;
    var skillsAt = null;
    function loadSkills() {
      if (askingSkills || (route.name !== "machine" && route.name !== "skills")) {
        return;
      }
      if (isObject(documents.skills) && skillsAt !== null && Date.now() - skillsAt < SKILLS_FRESH_MS) {
        return;
      }
      askingSkills = true;
      if (!isObject(documents.skills)) {
        documents.skills = undefined;
      }
      function answered(doc) {
        askingSkills = false;
        if (isObject(doc)) {
          documents.skills = doc;
          skillsAt = Date.now();
        } else if (!isObject(documents.skills)) {
          documents.skills = false;
        }
        redraw();
      }
      fetch("/api/skills", {cache: "no-store", credentials: "same-origin"}).then(function (response) {
        return response.ok ? response.json() : false;
      }).then(answered).catch(function () {
        answered(false);
      });
    }

    // One skill's own files, asked for when its page is opened, as a run's own document is: kept as it came,
    // null for the console's plain 404 (no such skill), false for anything else that did not give it. An
    // answer, a document or a 404, is asked for again when the page is opened more than a minute after it
    // came, and, while the page stays open, by the once-a-minute poll, as an open run's document is: the
    // user changes a skill with their Controller and comes back to this page to read it. Asked for again,
    // the one held stays until another answer replaces it, and a failed ask leaves what the page holds as it
    // was. Never from the five-second poll; never two asks for one skill at once. It never touches `failed`.
    var askingSkill = Object.create(null);
    var skillAt = Object.create(null);
    function loadSkill(again) {
      var found = route.name === "skill" ? SKILL_KEY.exec(nn(route.key)) : null;
      if (!found) {
        return;
      }
      var key = route.key;
      var held = has(documents.skill, key) ? documents.skill[key] : undefined;
      if (askingSkill[key] || (!again && (held === null || isObject(held)) && has(skillAt, key) &&
                               Date.now() - skillAt[key] < SKILLS_FRESH_MS)) {
        return;
      }
      askingSkill[key] = true;
      if (!again && held !== null && !isObject(held)) {
        documents.skill[key] = undefined;
      }
      function answered(doc) {
        askingSkill[key] = false;
        if (doc === null || isObject(doc)) {
          documents.skill[key] = doc;
          skillAt[key] = Date.now();
        } else if (documents.skill[key] === undefined) {
          documents.skill[key] = false;
        }
        redraw();
      }
      fetch("/api/skill/" + found[1] + "/" + encodeURIComponent(found[2]),
            {cache: "no-store", credentials: "same-origin"}).then(function (response) {
        if (response.status === 404) {
          return null;
        }
        return response.ok ? response.json() : false;
      }).then(answered).catch(function () {
        answered(false);
      });
    }

    // One ask at a time for each of the four documents: a poll's tick while the last ask of a name is still
    // out adds none, and asks again at its next tick once that ask has answered, ok or not, or failed, so slow
    // answers do not pile up behind each other in the console's one process. An ask that has neither answered
    // nor failed a minute on (COUNT_EVERY_MS, the page's own constant) is let go at the next tick, which asks
    // again: a fetch that never settles cannot pin a document for the life of the page. What the let-go ask
    // answers afterwards, if anything, is not taken: the current ask's answer is the document.
    var asking = {runs: null, attention: null, report: null, disk: null};
    function load(name) {
      if (asking[name] && Date.now() - asking[name].at <= COUNT_EVERY_MS) {
        return;
      }
      var ask = {at: Date.now()};
      asking[name] = ask;
      fetch("/api/" + name, {cache: "no-store", credentials: "same-origin"}).then(function (response) {
        if (!response.ok) {
          throw new Error("the console did not answer");
        }
        return response.json();
      }).then(function (doc) {
        if (asking[name] !== ask) {
          return;
        }
        asking[name] = null;
        documents[name] = doc;
        failed[name] = false;
        loadedAt = Date.now();
        if (name === "attention") {
          attentionAt = loadedAt;
        }
        sayEnded();
        redraw();
        if (name === "attention" && doc && !isNaN(timeOf(doc.now))) {
          shownAt = doc.now;
          sayLooked();
        }
      }).catch(function () {
        if (asking[name] !== ask) {
          return;
        }
        asking[name] = null;
        failed[name] = true;
        sayEnded();
      });
    }

    // The window's own document, asked as the four are: one ask at a time, let go a minute on. Only the answer
    // to the current ask is taken, and only when it was read for exactly the days asked: an answer for an older
    // window, or one that says another window or none, is never shown under this one's name. A failed ask leaves
    // a document already held for these days; with none held, the control says the figures could not be read.
    var askingWindowed = null;
    function loadWindowed() {
      var days = chosenDays();
      if (days === null) {
        return;
      }
      var key = windowTail({from: days.from, to: days.to});
      if (askingWindowed && askingWindowed.key === key && Date.now() - askingWindowed.at <= COUNT_EVERY_MS) {
        return;
      }
      var ask = {at: Date.now(), key: key};
      askingWindowed = ask;
      var query = [days.from ? "from=" + days.from : null, days.to ? "to=" + days.to : null].filter(Boolean).join("&");
      function answered(doc) {
        if (askingWindowed !== ask) {
          return;
        }
        askingWindowed = null;
        if (windowMatches(doc, days)) {
          documents.windowed = doc;
          heldFor = key;
        } else if (heldFor !== key) {
          documents.windowed = false;
        }
        redraw();
      }
      fetch("/api/report?" + query, {cache: "no-store", credentials: "same-origin"}).then(function (response) {
        return response.ok ? response.json() : false;
      }).then(answered).catch(function () {
        answered(false);
      });
    }

    function loadWatching() {
      load("runs");
      load("attention");
    }

    function loadCounts() {
      load("report");
      load("disk");
      loadWindowed();
      if (route.name === "run" && route.key && has(documents.run, route.key) && documents.run[route.key] !== undefined) {
        loadRun(route.key, true);
      }
      // An open skill's own files, the same way: once the page holds an answer for it, of any kind.
      if (route.name === "skill" && route.key && has(documents.skill, route.key) &&
          documents.skill[route.key] !== undefined) {
        loadSkill(true);
      }
    }

    window.addEventListener("hashchange", function () {
      var was = address;
      address = parseAddress(location.hash);
      route = address.route;
      if (windowTail(address.choice) !== windowTail(was.choice)) {
        // Another window: nothing held is its figures until its own document comes.
        documents.windowed = null;
        heldFor = null;
        windowUi.backwards = false;
        windowUi.days = isObject(address.choice) && !has(address.choice, "preset");
        loadWindowed();
        if (address.routeToken === was.routeToken) {
          // The window alone changed: the same view, redrawn where the reader is, and nothing else asked.
          redraw();
          return;
        }
      }
      if (route.name === "run" && route.key) {
        loadRun(route.key);
      }
      loadMachine();
      loadSkills();
      loadSkill();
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
    windowUi.days = isObject(address.choice) && !has(address.choice, "preset");
    redraw();
    loadWatching();
    loadCounts();
    loadMachine();
    loadSkills();
    loadSkill();
    setInterval(loadWatching, WATCH_EVERY_MS);
    setInterval(loadCounts, COUNT_EVERY_MS);
    setInterval(sayStatus, 1000);
  })();
}

if (typeof module !== "undefined") {
  module.exports = {
    daysOf: daysOf, parseAddress: parseAddress, addressFor: addressFor, windowBar: windowBar, windowWords: windowWords,
    view: view, draw: draw, parseRoute: parseRoute, readLastLooked: readLastLooked,
    lastLookedCookie: lastLookedCookie, readTheme: readTheme, themeCookie: themeCookie, nextTheme: nextTheme,
    howLong: howLong, ENDED_LINE: ENDED_LINE, ENDED_COMMAND: ENDED_COMMAND, NOTHING_WAITING: NOTHING_WAITING,
    READING: READING, COPY_FAILED: COPY_FAILED, readerBlocks: readerBlocks
  };
}
})();
