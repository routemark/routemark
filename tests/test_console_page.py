"""CON-1: the console's page (index.html, console.css, console.js, logo.png, favicon.png under src/routemark/page/).

The page is read-only: it shows facts and the exact command, and runs nothing. These tests
check the files as text (nothing forbidden, the required skeleton), exercise the pure `view`
of console.js through Node over the fixtures in tests/fixtures/console/, and exercise its
drawing and its loop against a fake DOM that refuses anything but text. Node scripts go on
standard input, never into a file.

The redesign of 2026-09-30 (ROU-84) widened exactly two rules: index.html carries the icon
`<link>` beside the stylesheet, and the page shows one `<img>`, its own logo from '/logo.png'.
A third was changed at the founder's word on 2026-10-07 (his decision A of the This-machine fix
pass): the forbidden status word "stalled" is looked for as a WHOLE WORD, where every other entry
of FORBIDDEN is still looked for anywhere in the text. The reason is one word: "installed" contains
it, and his label for a Controller's command is "Installed for the terminal". The status word
itself is as forbidden as it was (`_forbidden_in`, and the test beside it).

The This-machine round of 2026-10-07 (CON-1 as the founder reworded it that day) changed the
navigation (Overview, This machine, Projects, Runs: Delegates and a new Controllers page are the
section's two pages) and added a fifth document the page asks for, `/api/machine`, whose agreed
shape is tests/fixtures/console/machine.json: what each harness and each Controller's command
answered. Its rules, each tested below: it is asked only while the address is in the section, never
by a poll and never twice at once; a harness LISTS a model and the one indicator is "used" or "never
used here"; a login and a provider are never joined; providers and models keep the harness's own
order; the sentence the server gives about a used model is shown as given, and no command is lifted
out of it; a harness's question that went unanswered is said in the page's own plain line, from the
facts in the document and never from the adapter's sentence, which was written for a terminal; a
document the page does not hold yet is said to be being read and is never a zero; any part of the
document can be missing; and a line the reader opened is still open after the view is drawn again.

The Skills round of the same day (CON-1's skills clauses) added a fourth item to the section, Skills, a
Skills tile on the section's overview, and two more documents: `/api/skills` (the list: skills shipped with
Routemark, skills made on this machine, the links per Controller) and `/api/skill/WHERE/NAME` (one skill's
files, each as its lines), whose agreed shapes are tests/fixtures/console/skills.json and skill.json. Their
tests are in tests/test_console_page_skills.py, which uses this file's prelude, its fake DOM and its wired
loop; this file changed only where the navigation, the overview's tiles and the lists of every address did.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path

import pytest

from routemark import asks, console, progress
from test_discover import machine  # noqa: F401  (fixture)

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "src" / "routemark" / "page"
FIXTURES = ROOT / "tests" / "fixtures" / "console"
PROTOTYPE = ROOT / "docs" / "reviews" / "console-redesign-2026-09-30" / "prototype" / "page"
CONSOLE_JS = PAGE / "console.js"

NODE = shutil.which("node")

FORBIDDEN = [
    "innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "Function(",
    'setAttribute("on', "XMLHttpRequest", "WebSocket", "EventSource", "sendBeacon",
    "localStorage", "sessionStorage", "indexedDB", "window.open", "DOMParser",
    "createContextualFragment", "srcdoc", ".style", ".src =", ".href =", ".sort(",
    ".reverse(", "toSorted", "toReversed", "http://", "https://",
    "stalled", "stuck", "healthy", "best", "worst", "rank",
]
# The one entry looked for as a whole word (the founder, 2026-10-07): "installed" contains it.
WHOLE_WORD_ONLY = "stalled"


def _forbidden_in(text: str) -> list[str]:
    """Every entry of FORBIDDEN this text holds: anywhere in it, except the one that is a whole word."""
    return [word for word in FORBIDDEN
            if (re.search(r"\b%s\b" % re.escape(word), text) if word == WHOLE_WORD_ONLY else word in text)]

IN_PERSON = "yours, in person, in a terminal of your own"
CONTROLLER = "the Controller's"


def _read(name: str) -> str:
    return (PAGE / name).read_text(encoding="utf-8")


def _fixture(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def run_node(script: str):
    if NODE is None:
        pytest.skip("node is not installed")
    proc = subprocess.run(
        [NODE, "-"], input=script, capture_output=True, text=True, cwd=ROOT, timeout=60
    )
    assert proc.returncode == 0, f"node failed:\n{proc.stderr}\nscript:\n{script[-3000:]}"
    return json.loads(proc.stdout)


JS_PRELUDE = r"""
const fs = require("fs");
const MOD_PATH = %s;
const mod = require(MOD_PATH);
function fixture(name) {
  return JSON.parse(fs.readFileSync("tests/fixtures/console/" + name, "utf8"));
}
const runs = fixture("runs.json");
const attention = fixture("attention.json");
const report = fixture("report.json");
const reportF = fixture("report_with_failures.json");
const disk = fixture("disk.json");
const runDoc = fixture("run.json");
const machineDoc = fixture("machine.json");
const skillsDoc = fixture("skills.json");
const skillDoc = fixture("skill.json");
const NOW = "2026-09-24T21:00:00+00:00";
const ALL = {runs, attention, report, disk};
// The four documents and /api/machine's answer: what the page holds once the harnesses have been asked.
const HELD = {runs, attention, report, disk, machine: machineDoc};
// And once the Skills pages have been opened: the list of skills, and one skill's own files.
const SKILL_KEY = "own~routemark-opencode-custom";
const SKILLED = Object.assign({}, HELD, {skills: skillsDoc, skill: {[SKILL_KEY]: skillDoc}});
function copy(value) { return JSON.parse(JSON.stringify(value)); }
function at(route, docs, lastLooked, now) {
  return mod.view(docs === undefined ? ALL : docs, lastLooked === undefined ? null : lastLooked,
                  now === undefined ? NOW : now, {route: route, zone: "UTC"});
}
function emit(value) { process.stdout.write(JSON.stringify(value)); }
""" % json.dumps(str(CONSOLE_JS))


def node_view(script_body: str):
    return run_node(JS_PRELUDE + script_body)


# A DOM that refuses anything but text: no markup, no script, no style, no outside address.
FAKE_DOM = r"""
const SVG_NS = ["http:", "", "www.w3.org", "2000", "svg"].join("/");
const made = [];
const scrolled = [];
const BANNED_HTML = ["script", "iframe", "style", "link", "object", "embed", "svg", "form", "base",
                     "meta", "frame", "frameset", "template", "math", "image", "video", "audio", "source"];
const BANNED_SVG = ["script", "foreignObject", "a", "image", "use", "iframe", "style", "animate", "set",
                    "feImage"];
function textNode(s) {
  return {nodeType: 3, parent: null, children: [], _text: String(s),
          get textContent() { return this._text; }, set textContent(v) { this._text = String(v); }};
}
function makeElement(tag, ns) {
  if (ns === undefined && BANNED_HTML.includes(String(tag).toLowerCase())) {
    throw new Error("createElement(" + tag + ") is forbidden");
  }
  if (ns !== undefined && (ns !== SVG_NS || BANNED_SVG.includes(tag))) {
    throw new Error("createElementNS(" + ns + ", " + tag + ") is forbidden");
  }
  const el = {
    nodeType: 1, ns: ns || null, tagName: ns ? tag : String(tag).toUpperCase(), parent: null,
    children: [], listeners: {}, attributes: {}, classes: [], hidden: false, focused: false,
    appendChild(c) { if (typeof c !== "object" || c === null) { throw new Error("appendChild of " + c); }
                     c.parent = this; this.children.push(c); return c; },
    insertBefore(c, before) { c.parent = this; const i = this.children.indexOf(before);
                              if (i < 0) this.children.push(c); else this.children.splice(i, 0, c); return c; },
    replaceChildren(...cs) {
      this.children = cs.map(c => (typeof c === "string" ? textNode(c) : c));
      for (const c of this.children) c.parent = this;
    },
    addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); },
    setAttribute(k, v) {
      k = String(k); v = String(v);
      if (/^on/i.test(k) || ["style", "srcdoc", "formaction", "xlink:href", "srcset"].includes(k.toLowerCase())) {
        throw new Error("setAttribute " + k);
      }
      if (k === "href" && (this.ns || this.tagName !== "A" || !v.startsWith("#"))) {
        throw new Error("an address that leaves the page: " + this.tagName + " " + v);
      }
      if (k === "src" && (this.tagName !== "IMG" || v !== "/logo.png")) {
        throw new Error("a picture from anywhere but the page's own logo: " + v);
      }
      if (k === "class") { this.classes = v.split(/\s+/).filter(Boolean); }
      this.attributes[k] = v;
    },
    getAttribute(k) { return k === "class" ? this.classes.join(" ") :
                      (Object.prototype.hasOwnProperty.call(this.attributes, k) ? this.attributes[k] : null); },
    removeAttribute(k) { delete this.attributes[k]; },
    contains(node) { for (let n = node; n; n = n.parent) { if (n === this) return true; } return false; },
    querySelectorAll(selector) { return select(this, selector); },
    focus() { document.activeElement = this; },
    scrollIntoView() { scrolled.push(this); },
    click() { for (const fn of this.listeners.click || []) fn(); }
  };
  Object.defineProperty(el, "className", {get() { return el.classes.join(" "); },
                                          set(v) { el.classes = String(v).split(/\s+/).filter(Boolean); }});
  Object.defineProperty(el, "classList", {value: {
    add(c) { if (!el.classes.includes(c)) el.classes.push(c); },
    remove(c) { el.classes = el.classes.filter(x => x !== c); },
    contains(c) { return el.classes.includes(c); }
  }});
  Object.defineProperty(el, "textContent", {
    get() { return el.children.map(c => c.textContent).join(""); },
    set(v) { el.children = [textNode(v)]; el.children[0].parent = el; }
  });
  for (const trap of ["innerHTML", "outerHTML", "style"]) {
    Object.defineProperty(el, trap, {
      get() { throw new Error(trap + " read"); },
      set() { throw new Error(trap + " written"); }
    });
  }
  el.insertAdjacentHTML = function () { throw new Error("insertAdjacentHTML"); };
  made.push(el);
  return el;
}
function walk(el, visit) {
  visit(el);
  for (const c of el.children || []) walk(c, visit);
}
function select(root, selector) {
  const found = [];
  const attr = /^\[([a-z-]+)\]$/.exec(selector);
  const tabbar = selector === ".tabbar a";
  walk(root, el => {
    if (el === root || el.nodeType !== 1) return;
    if (attr && el.getAttribute(attr[1]) !== null) found.push(el);
    if (tabbar && el.tagName === "A" && el.getAttribute("data-view") !== null &&
        el.parent && el.parent.classes.includes("tabbar")) found.push(el);
  });
  return found;
}
const root = makeElement("html");
const body = makeElement("body");
root.appendChild(body);
const hosts = {};
function host(id, tag) {
  if (!hosts[id]) { hosts[id] = makeElement(tag || "div"); hosts[id].attributes.id = id; body.appendChild(hosts[id]); }
  return hosts[id];
}
for (const [bar, cls] of [["tabs", "tabs"], ["tabbar", "tabbar"]]) {
  const nav = makeElement("nav"); nav.className = cls; body.appendChild(nav);
  for (const name of ["overview", "machine", "projects", "runs"]) {
    const a = makeElement("a"); a.setAttribute("href", "#" + name); a.setAttribute("data-view", name);
    nav.appendChild(a);
    if (cls === "tabs" && name === "machine") {
      const menu = makeElement("span"); menu.className = "menu"; nav.appendChild(menu);
      for (const sub of ["delegates", "controllers", "skills"]) {
        const item = makeElement("a"); item.setAttribute("href", "#" + sub); item.setAttribute("data-sub", sub);
        menu.appendChild(item);
      }
    }
  }
}
// The strip under the header, as index.html has it: hidden until an address in the section is drawn.
const strip = makeElement("nav"); strip.className = "subtabs"; strip.attributes.id = "subtabs"; strip.hidden = true;
body.appendChild(strip); hosts["subtabs"] = strip;
for (const sub of ["machine", "delegates", "controllers", "skills"]) {
  const item = makeElement("a"); item.setAttribute("href", "#" + sub); item.setAttribute("data-sub", sub);
  strip.appendChild(item);
}
const selected = [];
globalThis.document = {
  documentElement: root,
  activeElement: null,
  title: "",
  hidden: false,
  getElementById(id) { return host(id, id === "ended" ? "div" : undefined); },
  createElement(tag) { return makeElement(tag); },
  createElementNS(ns, tag) { return makeElement(tag, ns); },
  createTextNode(s) { return textNode(s); },
  querySelectorAll(selector) { return select(root, selector); },
  createRange() { return {selectNodeContents(n) { this.node = n; }}; },
  addEventListener() {}
};
globalThis.window = {
  listeners: {},
  addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); },
  getSelection() { return {isCollapsed: true, anchorNode: null, removeAllRanges() {},
                           addRange(r) { selected.push(r.node); }}; },
  scrollTo() {}
};
const copied = [];
let clipboardRefuses = false;
Object.defineProperty(globalThis, "navigator", {value: {clipboard: {writeText(t) {
  if (clipboardRefuses) return Promise.reject(new Error("refused"));
  copied.push(t); return Promise.resolve();
}}}, configurable: true});
function flush() {
  let ticks = 0;
  return (function spin() {
    return new Promise(r => setImmediate(r)).then(() => { ticks += 1; if (ticks < 8) return spin(); });
  })();
}
function codes(el) {
  const out = [];
  walk(el, n => { if (n.tagName === "CODE") out.push(n.textContent); });
  return out;
}
function headings(el, tag) {
  const out = [];
  walk(el, n => { if (n.tagName === tag) out.push(n.textContent); });
  return out;
}
function textsOf(el) {
  const out = [];
  walk(el, n => { if (n.nodeType === 3) out.push(n.textContent); });
  return out;
}
function withClass(el, cls) {
  const out = [];
  walk(el, n => { if (n.classes && n.classes.includes(cls)) out.push(n); });
  return out;
}
// The labels of a view's first row of tiles, in the order drawn: what the reader meets first.
function firstRow(el) {
  const row = withClass(el, "tiles")[0];
  return row ? row.children.map(t => t.children[0].children[0].textContent) : [];
}
"""


# The page's own loop, wired to a fake `fetch` and fake timers, loaded fresh with the fake DOM.
WIRED = r"""
const pending = [];
const timers = [];
globalThis.setInterval = function (fn, ms) { timers.push({fn, ms}); return 0; };
globalThis.fetch = function (path, opts) {
  return new Promise((resolve, reject) => pending.push({path, opts, resolve, reject}));
};
const written = [];
let cookieJar = "";
Object.defineProperty(document, "cookie", {
  get() { return cookieJar; },
  set(value) { written.push(value); },
  configurable: true
});
globalThis.location = {hash: ""};
function load() {
  delete require.cache[require.resolve(MOD_PATH)];
  return require(MOD_PATH);
}
function ok(doc) { return {ok: true, status: 200, json: () => Promise.resolve(doc)}; }
function status(code) { return {ok: false, status: code, json: () => Promise.resolve({})}; }
function answer(path, doc) {
  const asked = pending.filter(r => r.path === path && !r.done).shift();
  if (!asked) throw new Error("nothing asked for " + path + ": " + pending.map(r => r.path).join(","));
  asked.done = true;
  if (doc === null) asked.reject(new Error("down"));
  else if (typeof doc === "number") asked.resolve(status(doc));
  else asked.resolve(ok(doc));
}
"""


# ---------------------------------------------------------------- the files as text


def test_no_forbidden_words_anywhere_in_the_three_files():
    for name in ("index.html", "console.css", "console.js"):
        text = _read(name)
        assert _forbidden_in(text) == [], f"found in {name}"
        assert not re.search(r'set(?:Timeout|Interval)\(\s*["\']', text), name
        assert not re.search(r'["\']//', text), f"a string starting with // in {name}"


def test_the_status_word_is_still_forbidden_and_the_word_that_contains_it_can_be_written():
    """The founder's decision A, 2026-10-07. A page file that says a run is "stalled" fails as it always
    did, wherever the word stands; one that says "Installed for the terminal" passes. Every other entry is
    still found anywhere, inside a longer word too."""
    for text in ('var said = "This run has stalled.";', "stalled", "a run that is stalled, or not",
                 ".is-stalled { color: red; }", '<p class="stalled">', 'said = "not stalled";\n'):
        assert _forbidden_in(text) == ["stalled"], text
    for text in ('return "Installed for the terminal: " + given.version;', "installed", "Installed", "reinstalled"):
        assert _forbidden_in(text) == [], text
    assert _forbidden_in("the ranking, unstuck, at its best") == ["stuck", "best", "rank"]
    assert _forbidden_in("node.innerHTML = x") == ["innerHTML"]
    assert FORBIDDEN.count(WHOLE_WORD_ONLY) == 1


def test_index_html_skeleton_and_its_two_links():
    """The first widening: exactly two <link>s, the stylesheet and the page's own icon."""
    html = _read("index.html")
    assert html.lower().startswith("<!doctype html>")
    assert 'lang="en"' in html
    assert '<meta charset="utf-8">' in html
    assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in html
    assert "<title>" in html and "</title>" in html
    assert re.findall(r"<link[^>]*>", html) == ['<link rel="stylesheet" href="/console.css">',
                                                '<link rel="icon" type="image/png" href="/favicon.png">']
    assert html.count("<script") == 1
    assert '<script src="/console.js" defer></script>' in html
    for tag in ("<img", "<iframe", "<svg", "<form", "<base", "<style", "<object", "<embed"):
        assert tag not in html, tag
    assert "style=" not in html
    assert not re.search(r"\son[a-zA-Z]+\s*=", html)
    assert all(href.startswith(("#", "/console.css", "/favicon.png", "/team"))
               for href in re.findall(r'href="([^"]*)"', html)), "an address that leaves the page"


def test_index_html_holds_the_new_sections():
    """The header, the four views in both navigations in the founder's order of 2026-10-07 (Overview, This
    machine, Projects, Runs: Delegates left the top level), the view, the footer."""
    html = _read("index.html")
    views = ["overview", "machine", "projects", "runs"]
    assert re.findall(r'<nav class="tabs"[^>]*>(.*?)</nav>', html, re.S), "the header's navigation"
    for nav in ("tabs", "tabbar"):
        block = re.search(r'<nav class="%s"[^>]*>(.*?)</nav>' % nav, html, re.S).group(1)
        assert re.findall(r'data-view="([a-z]+)"', block) == views, nav
    tabs = re.search(r'<nav class="tabs"[^>]*>(.*?)</nav>', html, re.S).group(1)
    assert re.findall(r'>([^<>]+)</a>', tabs) == ["Overview", "This machine", "Delegates", "Controllers", "Skills",
                                                 "Projects", "Runs", "Organisations"]
    bar = re.search(r'<nav class="tabbar"[^>]*>(.*?)</nav>', html, re.S).group(1)
    assert re.findall(r'href="#([a-z]+)"', bar) == views, "four in-page destinations, plus the separate local Organisations page"
    assert re.findall(r'<span>([^<>]+)</span>', bar) == ["Overview", "This machine", "Projects", "Runs", "Organisations"]
    for element_id in ("mark", "status-text", "status-dot", "scope", "theme", "ended", "view",
                       "foot-status", "foot-dot", "subtabs"):
        assert f'id="{element_id}"' in html, element_id
    assert '<div id="ended" role="alert" hidden></div>' in html
    assert '<button class="theme" id="theme" type="button">' in html
    assert "<footer" in html and "Organisation connections can be added or removed here." in html


def test_console_css_rules_and_both_themes():
    css = _read("console.css")
    assert "@import" not in css
    assert "url(" not in css
    assert "@font-face" not in css
    assert "overpass" not in css.lower(), "the system's own face, nothing shipped (decision 4)"
    sans = re.search(r"--sans:\s*([^;]+);", css).group(1)
    assert "system-ui" in sans and "-apple-system" in sans
    # Light and dark both first-class: the machine's choice, and the reader's either way.
    assert '@media (prefers-color-scheme: dark)' in css
    assert ':root:not([data-theme="light"])' in css
    assert ':root[data-theme="dark"]' in css
    light = re.search(r":root\s*\{([^}]*)\}", css).group(1)
    dark = re.search(r':root\[data-theme="dark"\]\s*\{([^}]*)\}', css).group(1)
    # The site's palette keeps --blaze and --on-blaze the same in both themes (its own dark block does not name
    # them); every other token has its dark twin. The palette itself is pinned in tests/test_console_theme.py.
    tokens = set(re.findall(r"(--[a-z0-9-]+):", light)) - {"--sans", "--mono", "--blaze", "--on-blaze"}
    assert tokens and tokens == set(re.findall(r"(--[a-z0-9-]+):", dark)), "a colour without its dark twin"
    assert "overflow-wrap" in css


def _css_rules(css: str):
    """Each innermost rule of the stylesheet as (its selectors, its body), comments taken out."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return [([s.strip() for s in sel.split(",")], body)
            for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)]


def test_a_finished_rows_queue_line_spans_the_row_with_the_failure_lines_indent():
    """Parked 2026-10-13 ("cosmetic defect"): the queue line under a finished row was drawn inside the row's
    112px first cell and wrapped one letter to a line. It spans the row like the failure line, on a class of
    its own (it is not a failure), and shares the failure line's indent at every width."""
    rules = _css_rules(_read("console.css"))
    spans = [body for sels, body in rules if ".tr > .row-queue" in sels]
    assert spans and any(re.search(r"grid-column:\s*1\s*/\s*-1\s*;", body) for body in spans), (
        "no rule makes a finished row's queue line span the row")
    indents = [sels for sels, body in rules if ".row-failure" in sels]
    assert len(indents) == 2, "the failure line's indent: once wide, once under 700px"
    for sels in indents:
        assert ".row-queue" in sels, f"the queue line does not share the failure line's indent: {sels}"


def test_an_empty_panel_is_never_hidden_by_the_stylesheet():
    """B11: `section:has(div:empty) { display: none }` hid a section, heading and all."""
    css = _read("console.css")
    assert ":empty" not in css, "a rule that hides what is empty"


def test_a_long_command_wraps_between_its_words_never_inside_a_flag():
    """R1: `-\\n-clear-credential` at phone width. Each word of a command is kept whole."""
    css = _read("console.css")
    rule = re.search(r"\.command-word\s*\{([^}]*)\}", css)
    assert rule and "white-space: nowrap" in rule.group(1), css
    text = re.search(r"\.command-text\s*\{([^}]*)\}", css).group(1)
    assert "anywhere" not in text and "break-all" not in text


def test_console_js_is_a_classic_strict_script_that_leaves_no_global_names():
    """B14: top-level names were window globals. The page's script is one function, called once."""
    js = _read("console.js")
    assert '"use strict"' in js
    assert not re.search(r"^\s*(import|export)\s", js, re.M)
    assert "module.exports" in js
    out = run_node(r"""
const vm = require("vm");
const code = require("fs").readFileSync(%s, "utf8");
const sandbox = {};
vm.createContext(sandbox);
vm.runInContext(code, sandbox);
process.stdout.write(JSON.stringify(Object.keys(sandbox)));
""" % json.dumps(str(CONSOLE_JS)))
    assert out == [], f"names left on the page's global object: {out}"


def test_the_logo_and_the_favicon_are_the_founders_pencil_sketch_pictures():
    """Decision 2: the pencil-sketch fingerpost PICTURE is the logo, never a drawn SVG in its place."""
    for name in ("logo.png", "favicon.png"):
        ours = (PAGE / name).read_bytes()
        assert ours.startswith(b"\x89PNG\r\n\x1a\n"), name
        assert ours == (PROTOTYPE / name).read_bytes(), f"{name} is not the prototype's picture"


def test_the_page_makes_exactly_one_img_its_own_logo():
    """The second widening: one <img>, made by console.js with setAttribute("src", "/logo.png")."""
    js = _read("console.js")
    assert js.count('createElement("img")') == 1
    assert js.count('setAttribute("src"') == 1
    assert 'setAttribute("src", "/logo.png")' in js
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + r"""
load();
const pictures = made.filter(el => el.tagName === "IMG");
emit({count: pictures.length, src: pictures.map(p => p.attributes.src), alt: pictures.map(p => p.attributes.alt),
      inMark: hosts["mark"].children.length === 1 && hosts["mark"].children[0].tagName === "IMG"});
""")
    assert out == {"count": 1, "src": ["/logo.png"], "alt": [""], "inMark": True}


def test_this_machine_has_a_menu_in_the_header_and_a_strip_under_it():
    """The founder, 2026-10-07: "This Machine - (submenu -> Delegates/Controllers -> if user just clicks This
    machine - then they get an overview". In the header the item is a plain link to the section's overview with
    a small menu of its pages beside it; under the header a strip names them, hidden until the address is
    in the section. Old links keep working: #delegates stays an address. Skills is the fourth item under This
    machine (his answer of the same day, the Skills sitting): Overview, Delegates, Controllers, Skills."""
    html = _read("index.html")
    tabs = re.search(r'<nav class="tabs"[^>]*>(.*?)</nav>', html, re.S).group(1)
    menu = re.search(r'<span class="tab-menu">(.*?)</span>\s*</span>', tabs, re.S)
    assert menu, "the item and its menu are one group, so hovering or focusing either keeps the menu open"
    held = menu.group(1)
    assert held.strip().startswith('<a href="#machine" data-view="machine">This machine</a>'), held
    assert re.findall(r'<a href="#([a-z]+)" data-sub="([a-z]+)">([^<]+)</a>', held) == [
        ("delegates", "delegates", "Delegates"), ("controllers", "controllers", "Controllers"),
        ("skills", "skills", "Skills")]
    # Organisations is a separate local page. Its links must return to the console before the hash.
    org_menu = re.search(r'<span class="tab-menu">(.*?)</span>\s*</span>', _read("team.html"), re.S)
    assert org_menu and re.findall(r'<a href="/#([a-z]+)">([^<]+)</a>', org_menu.group(1)) == [
        ("machine", "This machine"), ("delegates", "Delegates"), ("controllers", "Controllers"),
        ("skills", "Skills")]
    strip = re.search(r'<nav class="subtabs" id="subtabs" aria-label="This machine" hidden>(.*?)</nav>', html, re.S)
    assert strip, "the strip is in the page, hidden until the script shows it"
    assert re.findall(r'<a href="#([a-z]+)" data-sub="([a-z]+)">([^<]+)</a>', strip.group(1)) == [
        ("machine", "machine", "Overview"), ("delegates", "delegates", "Delegates"),
        ("controllers", "controllers", "Controllers"), ("skills", "skills", "Skills")]
    assert html.index("</header>") < html.index('<nav class="subtabs"') < html.index('<main id="view"')


def test_the_menu_opens_on_hover_and_keyboard_focus_and_can_be_dismissed():
    """The :hover and :focus-within rules on the group show the menu, on a wide screen. On a phone
    the header's navigation is not shown at all, and the strip under the header is the submenu."""
    css = _read("console.css")
    js = _read("console.js")
    focused = re.search(r"\.tab-menu:focus-within \.menu\s*\{([^}]*)\}", css)
    assert focused and "display: flex" in focused.group(1), "the menu shows while the keyboard's focus is in it"
    # Only where there is a pointer that hovers: on a touch screen a hover rule that shows something makes
    # the first tap open the menu and not follow the link, and "This machine" would need two taps.
    hovered = re.search(r"@media \(hover: hover\)\s*\{\s*\.tab-menu:hover \.menu\s*\{([^}]*)\}\s*\}", css)
    assert hovered and "display: flex" in hovered.group(1), "the menu shows on hover, where a pointer hovers"
    assert len(re.findall(r"\.tab-menu:hover \.menu", css)) == 1, "and nowhere outside that"
    hidden = re.search(r"\.tab-menu \.menu\s*\{([^}]*)\}", css)
    assert hidden and "display: none" in hidden.group(1), "and is not shown otherwise"
    assert ".tab-menu.dismissed .menu" in css
    for code in (js, _read("team.js")):
        assert 'event.key === "Escape"' in code and 'menu.classList.add("dismissed")' in code
    assert re.search(r"\.subtabs\[hidden\]\s*\{[^}]*display: none", css), "a hidden strip takes no room"
    phone = css[css.index("@media (max-width: 700px)"):]
    assert re.search(r"\.tabbar\s*\{[^}]*grid-template-columns: repeat\(5,", phone), "five destinations in the phone bar"


# ---------------------------------------------------------------- cookies and small words


def test_read_last_looked():
    out = node_view(r"""
emit([
  mod.readLastLooked("a=b; routemark_console_last_looked=2026-09-24T21:00:00.000Z; c=d"),
  mod.readLastLooked("routemark_console_last_looked=2026-09-24T21:00:00+00:00"),
  mod.readLastLooked("a=b"),
  mod.readLastLooked(""),
  mod.readLastLooked("routemark_console_last_looked=not-a-time"),
  mod.readLastLooked("routemark_console_last_looked=2026-09-24T21:00:00.000Z; routemark_console_last_looked=2026-09-23T10:00:00.000Z"),
  mod.readLastLooked("other_routemark_console_last_looked=2026-09-24T21:00:00.000Z"),
  mod.readLastLooked(null),
  mod.readLastLooked("routemark_console_last_looked=2026-09-24T21:00:00")
]);
""")
    assert out == [
        "2026-09-24T21:00:00.000Z",
        "2026-09-24T21:00:00+00:00",
        None,
        None,
        None,
        "2026-09-24T21:00:00.000Z",
        None,
        None,
        None,  # B13: a time without its offset is not read as the browser's own local time
    ]


def test_last_looked_cookie_the_theme_cookie_and_the_ended_words():
    """B15: the ended line showed backticks and its command could not be copied."""
    out = node_view(r"""
emit({looked: mod.lastLookedCookie("2026-09-24T21:00:00.000Z"), ended: mod.ENDED_LINE,
      command: mod.ENDED_COMMAND,
      themes: ["", "routemark_console_theme=dark", "a=b; routemark_console_theme=light", "routemark_console_theme=pink",
               null].map(mod.readTheme),
      cookie: ["light", "dark", "system", "pink"].map(mod.themeCookie),
      next: ["system", "light", "dark", "pink"].map(mod.nextTheme)});
""")
    assert out["looked"] == ("routemark_console_last_looked=2026-09-24T21:00:00.000Z; "
                             "Max-Age=31536000; SameSite=Strict; Path=/")
    assert "`" not in out["ended"]
    assert out["ended"].startswith("The console has ended, or cannot be reached.")
    assert out["command"] == "routemark console"
    assert out["themes"] == ["system", "dark", "light", "system", "system"]
    assert out["cookie"] == [f"routemark_console_theme={t}; Max-Age=31536000; SameSite=Strict; Path=/"
                             for t in ("light", "dark", "system", "system")]
    assert out["next"] == ["light", "dark", "system", "system"]


def test_how_long_is_said_exactly_as_the_command_line_says_it():
    """B12: hours were rounded differently from `routemark runs` (2.3 against 2.2)."""
    seconds = [0, 0.4, 42.5, 43.5, 89.4, 90, 450, 3570, 5399, 5400, 8100, 9000, 9900, 12345.6, 27000]
    out = node_view(r"""
emit(%s.map(s => mod.howLong(s)));
""" % json.dumps(seconds))
    assert out == [progress._how_long(s) for s in seconds]


def test_routes_are_bare_tokens_after_the_hash():
    out = node_view(r"""
emit(["", "#", "#overview", "#runs", "#run-20260924T013743-c1d64d", "#project-proj~2", "#delegate-ollama-cloud~kimi-k3",
      "#waiting-question~x~1", "#overview~ollama-cloud~kimi-k3", "#machine", "#nonsense", "#run-<x>", "#run",
      "#delegates", "#controllers", "#controller", "#controllers-x",
      "#skills", "#skill-own~routemark-opencode-custom", "#skill-shipped~routemark", "#skill-own~a~b",
      "#skill", "#skills-x", "#skill-other~x", "#skill-own~", "#skill-own", "#skill-own~<x>", "#skill-shipped~a b",
      "#skill-own~..", "#skill-shipped~.", "#skill-own~.hidden", "#skill-own~a.b_c-d",
      "#skill-own~" + "n".repeat(80), "#skill-own~" + "n".repeat(81)]
     .map(mod.parseRoute));
""")
    assert out == [
        {"name": "overview", "key": None}, {"name": "overview", "key": None}, {"name": "overview", "key": None},
        {"name": "runs", "key": None}, {"name": "run", "key": "20260924T013743-c1d64d"},
        {"name": "project", "key": "proj~2"}, {"name": "delegate", "key": "ollama-cloud~kimi-k3"},
        {"name": "waiting", "key": "question~x~1"}, {"name": "overview", "key": "ollama-cloud~kimi-k3"},
        {"name": "machine", "key": None}, {"name": "missing", "key": "nonsense"},
        {"name": "missing", "key": None}, {"name": "missing", "key": "run"},
        # The section's two pages: #delegates is the old address, kept; #controllers is new.
        {"name": "delegates", "key": None}, {"name": "controllers", "key": None},
        {"name": "missing", "key": "controller"}, {"name": "missing", "key": "controllers-x"},
        # The section's fourth page, and one skill's own: where it lives (shipped or own), a tilde, its name.
        # Anything else after skill- names no skill. A skill's name in an address is one the console gives a
        # skill's text at (`console.A_SKILL_NAME`): letters, digits, dot, dash and underscore, at most 80 of
        # them, not starting with a dot. So a name that holds a tilde is no skill's address.
        {"name": "skills", "key": None}, {"name": "skill", "key": "own~routemark-opencode-custom"},
        {"name": "skill", "key": "shipped~routemark"}, {"name": "missing", "key": "skill-own~a~b"},
        {"name": "missing", "key": "skill"}, {"name": "missing", "key": "skills-x"},
        {"name": "missing", "key": "skill-other~x"}, {"name": "missing", "key": "skill-own~"},
        {"name": "missing", "key": "skill-own"}, {"name": "missing", "key": None}, {"name": "missing", "key": None},
        # Nor is one that starts with a dot: only dots would be read by the browser as a step in the address.
        {"name": "missing", "key": "skill-own~.."}, {"name": "missing", "key": "skill-shipped~."},
        {"name": "missing", "key": "skill-own~.hidden"}, {"name": "skill", "key": "own~a.b_c-d"},
        {"name": "skill", "key": "own~" + "n" * 80}, {"name": "missing", "key": "skill-own~" + "n" * 81},
    ]


SECTION = ["#machine", "#delegates", "#controllers", "#controller-claude-code", "#delegate-kimi-code-plan-global~k3", "#skills",
           "#skill-own~routemark-opencode-custom", "#skill-shipped~routemark"]


def test_every_address_in_the_section_marks_this_machine_and_its_place_in_the_strip():
    """While the address is in the section the top item "This machine" is marked, in the header and in the
    phone's bar, the strip under the header is shown, and the strip's and the menu's item for the page is
    marked. A delegate's own page belongs to Delegates, and one skill's own page to Skills. Outside the
    section the strip is hidden and nothing in it is marked."""
    out = node_view(FAKE_DOM + r"""
const seen = {};
const titles = {};
for (const route of %s.concat(["#overview", "#runs", "#projects", "#project-proj", "#waiting",
                              "#run-20260924T013743-c1d64d", "#nonsense"])) {
  const v = at(route, HELD);
  mod.draw(v);
  const current = attr => document.querySelectorAll("[" + attr + "]")
      .filter(a => a.getAttribute("aria-current") === "page")
      .map(a => a.parent.classes.join(" ") + ":" + a.getAttribute(attr));
  seen[route] = {top: current("data-view"), sub: current("data-sub"), stripHidden: hosts["subtabs"].hidden};
  titles[route] = document.title;
}
emit({seen, titles});
""" % json.dumps(SECTION))
    seen = out["seen"]
    top = ["tabs:machine", "tabbar:machine"]
    assert seen["#machine"] == {"top": top, "sub": ["subtabs:machine"], "stripHidden": False}
    assert seen["#delegates"] == {"top": top, "sub": ["menu:delegates", "subtabs:delegates"], "stripHidden": False}
    assert seen["#controllers"] == {"top": top, "sub": ["menu:controllers", "subtabs:controllers"],
                                    "stripHidden": False}
    assert seen["#delegate-kimi-code-plan-global~k3"] == seen["#delegates"]
    assert seen["#controller-claude-code"] == seen["#controllers"]
    assert seen["#skills"] == {"top": top, "sub": ["menu:skills", "subtabs:skills"], "stripHidden": False}
    assert seen["#skill-own~routemark-opencode-custom"] == seen["#skills"]
    assert seen["#skill-shipped~routemark"] == seen["#skills"]
    assert seen["#overview"] == {"top": ["tabs:overview", "tabbar:overview"], "sub": [], "stripHidden": True}
    assert seen["#runs"] == {"top": ["tabs:runs", "tabbar:runs"], "sub": [], "stripHidden": True}
    assert seen["#run-20260924T013743-c1d64d"] == seen["#runs"]
    assert seen["#projects"] == {"top": ["tabs:projects", "tabbar:projects"], "sub": [], "stripHidden": True}
    assert seen["#project-proj"] == seen["#projects"]
    assert seen["#waiting"] == {"top": [], "sub": [], "stripHidden": True}
    assert seen["#nonsense"] == {"top": [], "sub": [], "stripHidden": True}
    assert out["titles"]["#controllers"] == "Controllers \u00b7 Routemark console"
    assert out["titles"]["#delegates"] == "Delegates \u00b7 Routemark console"
    assert out["titles"]["#machine"] == "This machine \u00b7 Routemark console"
    assert out["titles"]["#skills"] == "Skills \u00b7 Routemark console"
    assert out["titles"]["#skill-shipped~routemark"] == "Skill \u00b7 Routemark console"


# ---------------------------------------------------------------- the view, every route


ROUTES = ["", "#overview", "#waiting", "#runs", "#run-20260924T013743-c1d64d", "#run-20260924T151000-77cc99",
          "#projects", "#project-proj", "#delegates", "#delegate-kimi-code-plan-global~k3", "#machine", "#controllers",
          "#skills", "#skill-own~routemark-opencode-custom", "#skill-shipped~routemark", "#skill-other~x",
          "#nonsense", "#overview~kimi-code-plan-global~k3", "#overview~nobody~none",
          "#waiting-credential~20260924T190000-00aa11", "#run-20260924T999999-000000"]


def test_the_view_is_plain_json_data_on_every_route_and_null_documents_never_throw():
    out = node_view(r"""
const routes = %s;
const said = [];
for (const docs of [ALL, {runs: null, attention: null, report: null, disk: null}, {}, {runs, attention: null},
                    {report: reportF, disk: []}, HELD, SKILLED, {skills: skillsDoc}, {skills: false, skill: {}},
                    {skills: null, skill: {[SKILL_KEY]: null, "shipped~routemark": false}}]) {
  for (const route of routes) {
    const v = at(route, docs);
    const text = JSON.stringify(v);
    said.push(text === JSON.stringify(JSON.parse(text)) && !/undefined|\[object Object\]|NaN/.test(text));
  }
}
emit(said);
""" % json.dumps(ROUTES))
    assert all(out), [ROUTES[i % len(ROUTES)] for i, fine in enumerate(out) if not fine]


def test_overview_starts_with_live_work_results_and_recent_finishes():
    out = node_view(FAKE_DOM + r"""
mod.draw(at("#overview", ALL, "2026-09-24T15:45:00+00:00"));
const view = hosts.view;
const visible = [];
function read(n) {
  if (n.nodeType === 3) { visible.push(n.textContent); return; }
  for (const child of (n.tagName === "DETAILS" ? n.children.slice(0, 1) : n.children)) read(child);
}
read(view);
const rows = withClass(view, "brief-row");
emit({visible, labels: headings(view, "H3"), numbers: withClass(view, "brief-num").map(n => n.textContent),
      titles: withClass(view, "brief-title").map(n => n.textContent),
      detail: textsOf(withClass(view, "brief-detail")[0]), closed: view.querySelectorAll("[data-open]").every(d => !d.open),
      finished: rows.map(r => withClass(r, "brief-go")[0].getAttribute("href")),
      expected: at("#overview", ALL, "2026-09-24T15:45:00+00:00").page.finished.rows.map(r => "#" + r.href)});
""")
    visible = out["visible"]
    first = [visible.index(label) for label in ("Open queue →", "Delegation results", "Finished since you last looked",
                                                "Attempts, trends and failures", "Delegates and projects")]
    assert first == sorted(first)
    assert out["labels"] == ["Tasks merged", "Claude's delegation cost", "Delegate usage"]
    assert out["numbers"] == ["4of 4 tasks", "24,750fresh tokens per merge", "246,572tokens in total"]
    assert "1 merged task has no figure." in visible
    assert any("Approximate" in line and "3 merged tasks" in line for line in visible)
    assert out["closed"] and "Token breakdown" in out["titles"] and "View live details" in out["titles"]
    assert CACHE_LINE in out["detail"] and CACHE_LINE not in visible
    assert out["finished"] == out["expected"] and out["finished"]


def test_overview_first_use_requires_a_readable_empty_record_and_no_pending_work():
    out = node_view(FAKE_DOM + r"""
const empty = {attention: {finished: [], could_not_say: []}, runs: {runs: [], unreadable: []},
               report: {delegated: {chains_total: 0, attempts_total: 0, tasks: []}, direct: {total: 0},
                        left_out: {unreadable_records: 0}}, disk: []};
function start(change) {
  const d = copy(empty); change(d);
  const m = at("#overview", d);
  mod.draw(m);
  return [withClass(hosts.view, "brief-start").length, hosts.window.hidden];
}
const first = start(() => {});
const link = withClass(hosts.view, "brief-go")[0].getAttribute("href");
emit({first, link, others: [
  start(d => d.report = null), start(d => d.attention = null), start(d => d.runs = null),
  start(d => d.report.direct.total = 1), start(d => d.attention.asking = attention.asking),
  start(d => d.runs = runs), start(d => d.runs.unreadable = ["unknown"]),
  start(d => d.report.left_out.unreadable_records = 1), start(d => d.attention.finished = attention.finished),
  start(d => d.attention.could_not_say = ["unreadable"]), start(d => d.report = report)
]});
""")
    assert out["first"] == [1, True] and out["link"] == "#machine"
    assert all(state == [0, False] for state in out["others"])


def test_overview_keeps_unknown_cost_out_of_the_summary_and_labels_all_delegates():
    out = node_view(FAKE_DOM + r"""
const d = copy(ALL);
d.report.claude_usage.headline.loop_per_task = null;
d.report.delegated.merged_totals.tokens_moved_to_delegate = null;
mod.draw(at("#overview", d));
const missing = withClass(hosts.view, "brief-num").map(n => n.textContent);
mod.draw(at("#overview~kimi-code-plan-global~k3"));
emit({missing, controller: withClass(hosts.view,"controller")[0].textContent,
      queue: withClass(hosts.view,"brief-queue")[0].textContent});
""")
    assert out["missing"][1:] == ["No figure", "No figure"]
    assert "all delegates" in out["controller"] and "all delegates" in out["queue"]


# ---------------------------------------------------------------- the headline: the Controller's own usage per merged task


COMPARISON = re.compile(r"\b(saved|saving|less|more|better|worse|cheaper|than|ratio)\b", re.I)


def _claude_tiles(script: str):
    """The headline tile and the delegate's tile, over the fixture report changed by `script`."""
    return node_view(r"""
function tiles(r, route) { const v = at(route || "#overview", {runs, attention, report: r, disk}); return v.page.tiles; }
const got = {};
%s
emit(got);
""" % script)


def test_the_headline_is_claudes_own_usage_per_merged_task_with_the_measured_baseline_beneath():
    """ROU-87, headline C: MEAS-7 as reworded on 2026-10-01. The figure, its cache reads beside it, by
    model, approximate, and beneath it the baseline measured on this machine, dated."""
    out = _claude_tiles(r"""got.claude = tiles(report).claude;""")
    claude = out["claude"]
    assert claude["loaded"] is True
    assert claude["label"] == "Claude's own cost of delegating per merged task"
    assert claude["figure"] == FIGURE
    assert claude["exact"] == EXACT_LINE
    assert claude["side"] == "over 3 merged tasks"
    assert claude["cache"] == CACHE_LINE
    assert claude["remainder"] == REMAINDER_LINE
    assert claude["rebuilt"] == REBUILT_LINE
    assert claude["kept"] is None and claude["inWindow"] is None
    assert claude["byModel"] == ("By model, over those tasks: claude-opus-5-5 113,750 fresh, 3,398,200 cache reads; "
                                 "claude-sonnet-5 10,000 fresh, 201,800 cache reads.")
    assert claude["absent"] == "1 merged task has no figure and is not in it: absent is not zero."
    assert claude["approximate"].startswith("Approximate: ")
    assert claude["reading"] is None
    assert claude["baseline"] == {
        "line": BASELINE_LINES[0],
        "cache": "Its cache reads, 2,310,000 per task, are beside it.",
        "subagents": "Its subagents' turns are in it: 30,000 fresh tokens.", "notes": [],
        "absent": None}
    assert "empty" not in claude


def test_without_a_baseline_the_headline_says_nothing_measured_stands_beside_it():
    out = _claude_tiles(r"""
const r = copy(report);
r.claude_usage.baseline = {fresh_per_task: null, cache_read_per_task: null, tasks: 0, absent: 0, by_model: null,
                           latest: null, subagents: null,
                           notes: ["No direct run on this machine has ended, so there is no baseline."]};
r.claude_usage.direct = [];
got.claude = tiles(r).claude;
const one = copy(r);
one.claude_usage.headline.by_model = {"claude-opus-5-5": {fresh: 123750, cache_read: 3600000}};
one.claude_usage.headline.approximate = false;
one.claude_usage.headline.absent = 0;
got.one = tiles(one).claude;
const none = copy(r);
none.claude_usage.baseline.absent = 2;
none.claude_usage.baseline.notes = ["No ended direct run has a figure, so there is no baseline."];
got.unread = tiles(none).claude;
""")
    claude = out["claude"]
    assert claude["figure"] == FIGURE
    assert claude["baseline"] == {
        "line": "No direct work has been measured on this machine yet, so nothing measured stands beside it.",
        "cache": None, "subagents": None, "notes": [], "absent": None}
    words = json.dumps(claude)
    assert not COMPARISON.search(words), COMPARISON.search(words)
    assert out["one"]["byModel"] is None, "one model needs no line by model"
    assert out["one"]["approximate"] is None and out["one"]["absent"] is None
    assert out["unread"]["baseline"]["absent"] == "No ended direct run has a figure, so there is no baseline."


def test_an_absent_headline_says_why_from_the_first_note_and_is_never_a_zero():
    out = _claude_tiles(r"""
const r = copy(report);
r.claude_usage.headline = {fresh_per_task: null, cache_read_per_task: null, tasks: 0, absent: 4, by_model: null,
                           approximate: false};
r.claude_usage.notes = ["4 task(s) have no figure: the session file its record names is not on this machine. Absent is not zero.",
                        "a second note"];
got.gone = tiles(r).claude;
const merged = copy(r);
merged.claude_usage.notes = [];
got.noNote = tiles(merged).claude;
const old = copy(report);
delete old.claude_usage;
got.old = tiles(old).claude;
""")
    gone = out["gone"]
    assert gone["empty"] == ("4 task(s) have no figure: the session file its record names is not on this machine. "
                             "Absent is not zero.")
    assert "figure" not in gone, "an absent figure drawn as a number"
    assert gone["baseline"]["line"].startswith("Measured on this machine: ")
    # The sweep, item 7: the headline here carries no `whose`, so no Controller is named.
    assert out["noNote"]["empty"] == "No merged task has a figure for your Controller's own cost of delegating yet."
    assert out["old"]["empty"] == "The report the console served carries no reading of your Controller's own cost of delegating."
    assert out["old"]["label"] == "Your Controller's own cost of delegating per merged task"
    assert "figure" not in out["old"] and out["old"]["baseline"] is None


def test_while_a_figure_exists_the_reasons_for_the_tasks_without_one_are_beneath_the_absent_count():
    """Finding 6 of track C's review: the absent tasks' own notes, once each, under "N merged task(s) have no
    figure", and not only in the empty state. Since 2026-10-09 they are under the one line beneath that count,
    which the reader opens (the tests after this one)."""
    out = node_view(FAKE_DOM + r"""
const r = copy(report);
const absentRow = r.claude_usage.tasks.find(t => t.fresh === null);
const second = copy(absentRow);
second.run = "20260924T012700-bb0002";
second.runs = [second.run];
second.notes = [absentRow.notes[1], "No figure: its records carry no Controller session. Absent is not zero."];
r.claude_usage.tasks.push(second);
r.claude_usage.headline.absent = 2;
const model = at("#overview", {runs, attention, report: r, disk}).page.tiles.claude;
const none = copy(report);
none.claude_usage.tasks = none.claude_usage.tasks.filter(t => t.fresh !== null);
none.claude_usage.headline.absent = 0;
mod.draw(at("#overview", {runs, attention, report: r, disk}));
let tileNode = null;
walk(hosts["view"], n => { if (n.classes && n.classes.includes("tile-claude")) tileNode = n; });
const texts = [];
walk(tileNode, n => { if (n.nodeType === 3) texts.push(n.textContent); });
emit({absent: model.absent, why: model.absentWhy, texts,
      none: at("#overview", {runs, attention, report: none, disk}).page.tiles.claude.absentWhy});
""")
    notes = _fixture("report.json")["claude_usage"]["tasks"][3]["notes"]
    assert out["absent"] == "2 merged tasks have no figure and are not in it: absent is not zero."
    assert out["why"] == [notes[0], notes[1], "No figure: its records carry no Controller session. Absent is not zero."]
    at = out["texts"].index(out["absent"])
    assert out["texts"][at + 1] == "Why 2 have no figure, and how the figure is counted"
    assert out["texts"][at + 2:at + 5] == out["why"], "the reasons sit beneath the absent count, once each"
    assert out["none"] == []


# ---------------------------------------------------------------- the headline: the figures, and its notes on a click


# The headline card as the reader meets it (the founder, 2026-10-09: "we were supposed to keep dashboard as
# important figures only and then drill down"): `visible` is what it shows before anything is opened, in the
# order drawn, and `folds` the lines that open, each with what is under it. A fold shows its own line and
# nothing under it until the reader opens it, so what is under one is never in `visible`.
USAGE_CARD = r"""
function usageTile(r, route) {
  mod.draw(at(route || "#overview", {runs, attention, report: r, disk}));
  let tileNode = null;
  walk(hosts["view"], n => { if (n.classes && n.classes.includes("tile-claude")) tileNode = n; });
  return tileNode;
}
function foldsOf(node) {
  const folds = [];
  walk(node, n => { if (n.tagName === "DETAILS") folds.push(n); });
  return folds;
}
function usageCard(r, route) {
  const tileNode = usageTile(r, route);
  const visible = [];
  (function see(n) {
    if (n.nodeType === 3) { visible.push(n.textContent); return; }
    for (const c of (n.tagName === "DETAILS" ? n.children.slice(0, 1) : n.children)) see(c);
  })(tileNode);
  return {visible, folds: foldsOf(tileNode).map(f => {
    const lines = [];
    for (const c of f.children.slice(1)) walk(c, n => { if (n.tagName === "P") lines.push(n.textContent); });
    return {key: f.getAttribute("data-open"), open: f.open === true, atFirst: f.getAttribute("data-open-at-first"),
            summary: f.children[0].tagName, focus: f.children[0].getAttribute("data-focus"),
            label: f.children[0].textContent, lines, under: textsOf(f).slice(textsOf(f.children[0]).length)};
  })};
}
// The split by Controller of a report read from two, whose one Codex task has no reading of the delegation
// itself (a Codex Desktop task), and what the headline's loop's means are then: over the two tasks that have
// one, with the count without (his A of 2026-10-29); Codex's own part, with no task read, has none.
function MIXED_SPLIT() {
  return {"claude-code": {who: "Claude", tasks: 2, fresh_per_task: 45375, cache_read_per_task: 1300000,
                          loop_per_task: 45375, without_loop: 0},
          "codex": {who: "Codex", tasks: 1, fresh_per_task: 33000, cache_read_per_task: 1000000,
                    loop_per_task: null, without_loop: 1}};
}
const NO_LOOP = {loop_per_task: 45375, remainder_per_task: 16500, rebuilt_per_task: 1200, without_loop: 1};
// A report read from two Controllers, in which `notes.length` merged tasks have no figure, a note each.
function withNoFigure(notes) {
  const r = copy(report);
  const absentRow = r.claude_usage.tasks.find(t => t.fresh === null);
  r.claude_usage.headline.whose = "your Controllers'";
  r.claude_usage.headline.by_controller = MIXED_SPLIT();
  Object.assign(r.claude_usage.headline, NO_LOOP);
  r.claude_usage.tasks = r.claude_usage.tasks.filter(t => t.fresh !== null);
  notes.forEach((note, i) => {
    const row = copy(absentRow);
    row.run = row.task_run = "20261008T0318" + (10 + i) + "-0000" + (10 + i);
    row.runs = [row.run];
    row.controller = "codex";
    row.who = "Codex";
    row.notes = [note];
    r.claude_usage.tasks.push(row);
  });
  r.claude_usage.headline.absent = notes.length;
  return r;
}
"""

WHY_LABEL = "Why %d have no figure, and how the figure is counted"
HOW_LABEL = "How the figure is counted"
BASELINE_LINES = [
    "Measured on this machine: the Controller's own direct work, placed by the same rule, cost 60,000 fresh tokens "
    "per task, over 1 task (36,400 more per task on turns the rule does not place), the latest ended yesterday, "
    "18:20.",
    "Its cache reads, 2,310,000 per task, are beside it.",
    "Its subagents' turns are in it: 30,000 fresh tokens."]
BY_MODEL_LINE = ("By model, over those tasks: claude-opus-5-5 113,750 fresh, 3,398,200 cache reads; claude-sonnet-5 "
                 "10,000 fresh, 201,800 cache reads.")
CACHE_LINE = ("Its cache reads, 1,200,000 per task, are beside the figure, never in it, over each task's whole "
              "window.")
# The figure is the delegation itself, the loop's mean (the words round of 2026-10-22, rows 5 to 8), where every
# counted task has one; the fixture's headline does.
FIGURE = "25k"
EXACT_LINE = "24,750 fresh tokens per task: the delegation itself (input, output and cache writes)"
REMAINDER_LINE = ("Beside it, 16,500 fresh tokens per task the Controller spent in those tasks' windows on turns "
                  "that were not the delegation.")
REBUILT_LINE = ("Of the figure, 1,200 per task is the cache write on the Controller's first turn back after each "
                "attempt ended, on 1 of 3 tasks; a wait that outlives the session's cache shows here as the "
                "session's size.")
# Where some counted task has no reading of the delegation itself (his A of 2026-10-29): the figure over the
# tasks that have one, "over K of N merged tasks", and the count left out on the line beneath the exact one;
# `withNoFigure`'s Codex task is the one left out.
LEFT_OUT_LINE = "1 of the 3 merged tasks with a figure has no reading of the delegation itself and is not in it."
MIXED_EXACT_LINE = "45,375 fresh tokens per task: the delegation itself (input, output and cache writes)"
MIXED_REBUILT_LINE = ("Of the figure, 1,200 per task is the cache write on the Controller's first turn back after "
                      "each attempt ended, on 1 of 2 tasks; a wait that outlives the session's cache shows here as "
                      "the session's size.")
# Where NO counted task has a reading (a document without the loop's keys): "No figure", and the window usage
# named as such beneath.
IN_WINDOW_LINE = ("Their figure is the Controller's usage inside the task's window: 41,250 fresh tokens per task "
                  "(1,200,000 cache reads beside it), over 3 merged tasks.")
BY_CONTROLLER_LINE = ("By Controller: Claude 45,375 fresh tokens per task, over 2 tasks; Codex 33,000 fresh tokens "
                      "per task inside the window, over 1 task, 1 of them with no reading of the delegation itself.")


def _no_figure_note(when: str) -> str:
    """A note of the kind the card printed 24 of, with a folder that is nobody's."""
    return ("No figure: 7 session records (codex) were being written at %s, the moment this task's window opened, "
            "and none is recorded for /private/var/folders/xx/someone/T/repo or a folder containing it, so the "
            "match is by time alone; nothing by type and keys tells which of them drove this task, so what it "
            "spent is not read. Absent is not zero." % when)


def test_a_session_read_again_after_a_pause_is_said_under_the_fold_for_the_figure_and_for_direct_work():
    """MEAS-7, his "Yes, as worded" of 2026-12-16: the two lines as shown to him, one click down; neither where
    nothing was left out."""
    out = node_view(FAKE_DOM + USAGE_CARD + r"""
const r = copy(report);
Object.assign(r.claude_usage.headline, {paused_per_task: 41200, paused_tasks: 2});
Object.assign(r.claude_usage.baseline, {paused_per_task: 18000, paused_tasks: 1});
emit({card: usageCard(r), plain: usageCard(report)});
""")
    figure = ("Left out of the figure: 41,200 fresh tokens per task of session re-read after a pause, on 2 of 3 tasks. "
              "No delegate was working when the Controller's cache ran out.")
    direct = ("Left out of the direct figure: 18,000 fresh tokens per run of session re-read after a pause, on 1 of 1 "
              "direct run.")
    [fold] = out["card"]["folds"]
    assert figure in fold["lines"] and direct in fold["lines"], fold
    assert figure not in out["card"]["visible"] and direct not in out["card"]["visible"]
    assert "Left out" not in json.dumps(out["plain"])


def test_the_headline_shows_its_figures_and_every_note_is_under_one_line_the_reader_opens():
    """The founder, 2026-10-09, of the Overview on his machine: "That first piece is very ugly - lots of lines -
    we were supposed to keep dashboard as important figures only and then drill down." 24 merged tasks had no
    figure, and the card printed a note of two lines for each and then its caveats, above everything else on the
    page. The figures stay as they were, in their order, with the baseline's lines beneath; every note and both
    caveats are under one line directly beneath the count, closed until the reader opens it, in the order they
    were printed in."""
    notes = [_no_figure_note("2026-10-08T03:18:%02d+00:00" % second) for second in range(18, 23)]
    out = node_view(FAKE_DOM + USAGE_CARD + r"""
const r = withNoFigure(%s);
const model = at("#overview", {runs, attention, report: r, disk}).page.tiles.claude;
emit({card: usageCard(r), approximate: model.approximate, reading: model.reading,
      narrowed: usageCard(r, "#overview~kimi-code-plan-global~k3")});
""" % json.dumps(notes))
    counted = "5 merged tasks have no figure and are not in it: absent is not zero."
    card = out["card"]
    assert card["visible"] == [
        "Your Controllers' own cost of delegating per merged task", "over 2 of 3 merged tasks", "45k",
        MIXED_EXACT_LINE, LEFT_OUT_LINE, REMAINDER_LINE, BY_CONTROLLER_LINE, CACHE_LINE, BY_MODEL_LINE, counted,
        WHY_LABEL % 5] + BASELINE_LINES
    assert len(card["folds"]) == 1, "one fold, and one only"
    fold = card["folds"][0]
    assert out["approximate"].startswith("Approximate: ")
    assert out["reading"].startswith("Only the Codex session each names")
    assert fold["lines"] == notes + [MIXED_REBUILT_LINE, out["approximate"], out["reading"]], \
        "every note, then the caveats, in order"
    assert fold["under"] == fold["lines"], "each on a line of its own, and nothing else under the fold"
    assert (fold["open"], fold["atFirst"]) == (False, None), "closed until the reader opens it"
    assert (fold["summary"], fold["label"]) == ("SUMMARY", WHY_LABEL % 5)
    assert fold["focus"] == "fold:" + fold["key"], "the keyboard's place on it is kept when the view is drawn again"
    # Narrowed to one delegate it is the same card, said to be for all delegates: the same rule.
    narrowed = out["narrowed"]
    assert narrowed["visible"] == [
        "Your Controllers' own cost of delegating per merged task", "over 2 of 3 merged tasks · all delegates", "45k",
        "For all delegates: your Controllers' own cost of delegating is not kept per delegate.", MIXED_EXACT_LINE,
        LEFT_OUT_LINE, REMAINDER_LINE, BY_CONTROLLER_LINE, CACHE_LINE, BY_MODEL_LINE, counted,
        WHY_LABEL % 5] + BASELINE_LINES
    assert narrowed["folds"] == card["folds"]


def test_a_note_under_the_headlines_fold_is_the_text_the_document_gave_and_nothing_made_of_it():
    """Nothing is dropped, shortened or reworded: whatever a note holds, spaces and signs and all, is one text
    node on a line of its own. A note the reading wrote without "No figure:" is in the same list as it was."""
    notes = ['No figure:  its  record says <b>"nothing"</b> & names /Users/someone/work/repo — twice. '
             "Absent is not zero.",
             _no_figure_note("2026-10-08T03:18:18+00:00")]
    out = node_view(FAKE_DOM + USAGE_CARD + r"""
const r = withNoFigure(%s);
r.claude_usage.tasks[r.claude_usage.tasks.length - 1].notes.unshift("The Controller's session could not be read.");
const card = usageCard(r);
emit({card, made: made.filter(el => el.tagName === "B").length});
""" % json.dumps(notes))
    assert len(out["card"]["folds"]) == 1, "the notes are not under a line the reader opens"
    fold = out["card"]["folds"][0]
    assert fold["lines"][:3] == [notes[0], "The Controller's session could not be read.", notes[1]]
    assert fold["under"] == fold["lines"]
    assert not [words for words in out["card"]["visible"] if words in fold["lines"]], "a note left on the card"
    assert not [words for words in out["card"]["visible"] if words.startswith("No figure:")]
    assert out["made"] == 0, "a note is text, never markup"


def test_the_folds_label_counts_the_tasks_as_the_line_above_it_does():
    """The label's count is the count of the line above it, the tasks with no figure: the page counts nothing
    new. Two tasks that give the same note have it said once, as before."""
    same = "No figure: its records carry no Controller session. Absent is not zero."
    other = "No figure: the session file its record names is not on this machine. Absent is not zero."
    out = node_view(FAKE_DOM + USAGE_CARD + r"""
emit({one: usageCard(withNoFigure([%s])), many: usageCard(withNoFigure([%s, %s, %s]))});
""" % (json.dumps(same), json.dumps(same), json.dumps(same), json.dumps(other)))
    for name, count, label in (("one", "1", "Why 1 has no figure, and how the figure is counted"),
                               ("many", "3", WHY_LABEL % 3)):
        visible = out[name]["visible"]
        assert len(out[name]["folds"]) == 1, "the notes are not under a line the reader opens"
        fold = out[name]["folds"][0]
        at = visible.index(fold["label"])
        line = re.match(r"(\d+) merged tasks? ha(?:s|ve) no figure and (?:is|are) not in it: absent is not zero\.$",
                        visible[at - 1])
        assert line, f"the fold is not directly under the line that counts them: {visible[at - 1]!r}"
        assert line.group(1) == count and re.match(r"Why (\d+) ", fold["label"]).group(1) == count
        assert fold["label"] == label
    assert out["many"]["folds"][0]["lines"][:2] == [same, other]
    assert len(out["many"]["folds"][0]["lines"]) == 5, "two notes, each said once, and the three caveats"


def test_with_caveats_and_no_notes_the_fold_says_how_the_figure_is_counted():
    out = node_view(FAKE_DOM + USAGE_CARD + r"""
const r = copy(report);
r.claude_usage.tasks = r.claude_usage.tasks.filter(t => t.fresh !== null);
r.claude_usage.headline.absent = 0;
const whole = copy(r);
whole.claude_usage.reading = "whole window";
whole.claude_usage.headline.whose = "Codex's";
// Tasks with no figure whose rows carry no note: counted on the line above, and nothing of theirs to open.
const silent = copy(report);
silent.claude_usage.tasks.forEach(t => { if (t.fresh === null) { t.notes = []; } });
emit({approximate: usageCard(r), whole: usageCard(whole), silent: usageCard(silent)});
""")
    approximate = out["approximate"]
    assert approximate["visible"] == ["Claude's own cost of delegating per merged task", "over 3 merged tasks", FIGURE,
                                      EXACT_LINE, REMAINDER_LINE, CACHE_LINE, BY_MODEL_LINE, HOW_LABEL] + BASELINE_LINES
    assert [fold["label"] for fold in approximate["folds"]] == [HOW_LABEL]
    lines = approximate["folds"][0]["lines"]
    assert len(lines) == 2 and lines[0] == REBUILT_LINE and lines[1].startswith("Approximate: ")
    assert approximate["folds"][0]["open"] is False
    whole = out["whole"]["folds"]
    assert [fold["label"] for fold in whole] == [HOW_LABEL]
    assert len(whole[0]["lines"]) == 3 and whole[0]["lines"][:2] == lines
    assert whole[0]["lines"][2].startswith("Read from a Codex session over whole windows: ")
    assert whole[0]["lines"][2].endswith("is in none of them.")
    silent = out["silent"]
    at = silent["visible"].index(HOW_LABEL)
    assert silent["visible"][at - 1] == "1 merged task has no figure and is not in it: absent is not zero."
    assert silent["folds"][0]["lines"] == lines


# A second merged task with no figure beside the fixture's one, with a note of its own.
A_SECOND_WITH_NO_FIGURE = r"""
function withASecond(r) {
  const more = copy(r);
  const row = copy(more.claude_usage.tasks.find(t => t.fresh === null));
  row.run = row.task_run = "20260924T012700-bb0002";
  row.runs = [row.run];
  row.notes = ["No figure: its records carry no Controller session. Absent is not zero."];
  more.claude_usage.tasks.push(row);
  more.claude_usage.headline.absent = 2;
  return more;
}
"""


def test_the_folds_label_says_what_is_under_it_and_nothing_that_is_not():
    """The line has three names, and each says what is under it. Where tasks with no figure say why and the
    reading has no caveat (one Controller, Claude Code, no turn shared, and a merged task whose session file
    is gone), nothing under it is about how the figure is counted, so its name does not promise that: the
    review of the round found "Why 1 has no figure, and how the figure is counted" over two lines of why."""
    out = node_view(FAKE_DOM + USAGE_CARD + A_SECOND_WITH_NO_FIGURE + r"""
const report1 = copy(report);                               // no session written again: its line is a caveat too
report1.claude_usage.headline.rebuilt_tasks = 0;
report1.claude_usage.headline.rebuilt_per_task = 0;
const why = copy(report1);                                  // the fixture's one task with no figure, and no caveat
why.claude_usage.headline.approximate = false;
const how = copy(report1);                                  // a caveat, and no task with no figure
how.claude_usage.tasks = how.claude_usage.tasks.filter(t => t.fresh !== null);
how.claude_usage.headline.absent = 0;
const model = at("#overview", {runs, attention, report: report1, disk}).page.tiles.claude;
const plain = at("#overview", {runs, attention, report: why, disk}).page.tiles.claude;
emit({both: usageCard(report1), bothTwo: usageCard(withASecond(report1)), why: usageCard(why),
      whyTwo: usageCard(withASecond(why)), how: usageCard(how), approximate: model.approximate,
      noCaveat: [plain.approximate, plain.reading, plain.rebuilt, plain.kept]});
""")
    notes = _fixture("report.json")["claude_usage"]["tasks"][3]["notes"]
    second = "No figure: its records carry no Controller session. Absent is not zero."
    caveat = out["approximate"]
    assert caveat.startswith("Approximate: ") and out["noCaveat"] == [None, None, None, None]
    for name, label, lines in (
            ("both", "Why 1 has no figure, and how the figure is counted", notes + [caveat]),
            ("bothTwo", "Why 2 have no figure, and how the figure is counted", notes + [second, caveat]),
            ("why", "Why 1 has no figure", notes),
            ("whyTwo", "Why 2 have no figure", notes + [second]),
            ("how", "How the figure is counted", [caveat])):
        assert [fold["label"] for fold in out[name]["folds"]] == [label], name
        fold = out[name]["folds"][0]
        assert fold["lines"] == lines and fold["under"] == lines, name
        assert label in out[name]["visible"], name
        # What a name promises is under it: "how the figure is counted" exactly where a caveat is.
        assert ("how the figure is counted" in label.lower()) == (caveat in lines), name
        assert ("no figure" in label) == bool([line for line in lines if line in notes + [second]]), name


# What the reading says of a measured baseline that holds a direct run read from a Codex session
# (`measure.by_task`), with a second note beside it that no reading writes today.
BASELINE_NOTES = [
    "1 of the direct run(s) in it were read from a Codex session, with the worker sessions spawned from it: a "
    "Codex session Routemark cannot tie to it is in none of them, and no other subagents are counted in for them.",
    "A second note of the baseline's,  with <b>signs</b> & two spaces, as the reading wrote it."]


def test_the_baselines_notes_are_under_the_headlines_fold_after_its_caveats_and_its_figures_stay_on_the_card():
    """The review of the round: the baseline's own caveat still sat on the card, joined onto "Its subagents'
    turns are in it: N fresh tokens." as one long line, where the headline's caveats had gone under the fold.
    The figure sentence stays on the card, alone; the baseline's notes are under the same fold, after the
    headline's caveats, each on a line of its own and unchanged in words; and the fold's name counts them as
    caveats. With the baseline's notes alone, with the headline's caveats alone, and with both."""
    out = node_view(FAKE_DOM + USAGE_CARD + r"""
const notes = %s;
const alone = copy(report);                       // no caveat of the headline's, and no task with no figure
alone.claude_usage.headline.approximate = false;
alone.claude_usage.tasks = alone.claude_usage.tasks.filter(t => t.fresh !== null);
alone.claude_usage.headline.absent = 0;
alone.claude_usage.baseline.notes = notes;
const aloneWithWhy = copy(report);                // no caveat of the headline's, and the fixture's one such task
aloneWithWhy.claude_usage.headline.approximate = false;
aloneWithWhy.claude_usage.baseline.notes = notes;
const headline = withNoFigure(["No figure: one. Absent is not zero."]);   // the headline's two caveats alone
const both = copy(headline);
both.claude_usage.baseline.notes = notes;
const noSubagents = copy(alone);                  // a baseline with no subagents' turns in it
noSubagents.claude_usage.baseline.subagents = null;
const model = at("#overview", {runs, attention, report: both, disk}).page.tiles.claude;
emit({alone: usageCard(alone), aloneWithWhy: usageCard(aloneWithWhy), headline: usageCard(headline),
      both: usageCard(both), noSubagents: usageCard(noSubagents), made: made.filter(el => el.tagName === "B").length,
      caveats: [model.approximate, model.reading]});
""" % json.dumps(BASELINE_NOTES))
    task_notes = _fixture("report.json")["claude_usage"]["tasks"][3]["notes"]
    caveats = out["caveats"]
    assert caveats[0].startswith("Approximate: ") and caveats[1].startswith("Only the Codex session each names")
    claudes = ["Claude's own cost of delegating per merged task", "over 3 merged tasks", FIGURE, EXACT_LINE,
               REMAINDER_LINE, CACHE_LINE, BY_MODEL_LINE]
    two = ["Your Controllers' own cost of delegating per merged task", "over 2 of 3 merged tasks", "45k",
           MIXED_EXACT_LINE, LEFT_OUT_LINE, REMAINDER_LINE, BY_CONTROLLER_LINE, CACHE_LINE, BY_MODEL_LINE]
    one_absent = "1 merged task has no figure and is not in it: absent is not zero."
    why_and_how = "Why 1 has no figure, and how the figure is counted"
    for name, visible, label, lines in (
            ("alone", claudes + [HOW_LABEL] + BASELINE_LINES, HOW_LABEL, [REBUILT_LINE] + BASELINE_NOTES),
            ("aloneWithWhy", claudes + [one_absent, why_and_how] + BASELINE_LINES, why_and_how,
             task_notes + [REBUILT_LINE] + BASELINE_NOTES),
            ("headline", two + [one_absent, why_and_how] + BASELINE_LINES, why_and_how,
             ["No figure: one. Absent is not zero.", MIXED_REBUILT_LINE] + caveats),
            ("both", two + [one_absent, why_and_how] + BASELINE_LINES, why_and_how,
             ["No figure: one. Absent is not zero.", MIXED_REBUILT_LINE] + caveats + BASELINE_NOTES),
            ("noSubagents", claudes + [HOW_LABEL] + BASELINE_LINES[:2], HOW_LABEL, [REBUILT_LINE] + BASELINE_NOTES)):
        card = out[name]
        assert card["visible"] == visible, name
        assert [fold["label"] for fold in card["folds"]] == [label], name
        fold = card["folds"][0]
        assert fold["lines"] == lines, f"{name}: the notes, then the headline's caveats, then the baseline's notes"
        assert fold["under"] == lines, f"{name}: each on a line of its own, and nothing else under the fold"
        assert fold["open"] is False, name
        assert not [words for words in card["visible"] for note in BASELINE_NOTES if note in words], (
            f"{name}: a note of the baseline's is still on the card")
    assert out["made"] == 0, "a note is text, never markup"


def test_with_no_figure_for_the_headline_a_measured_baselines_notes_are_under_the_line_and_none_is_dropped():
    """The headline has no figure and the baseline has one, with notes: there is no count to sit beneath and no
    caveat of the headline's, so the line is named by how the figure is counted and holds the baseline's notes.
    A baseline with no figure of its own has no caveat: its first note is why, on the card as it was."""
    out = node_view(FAKE_DOM + USAGE_CARD + r"""
const none = copy(report);
none.claude_usage.headline = {fresh_per_task: null, cache_read_per_task: null, tasks: 0, absent: 4, by_model: null,
                              approximate: true, whose: "Claude's"};
none.claude_usage.baseline.notes = %s;
const unmeasured = copy(none);
unmeasured.claude_usage.baseline = {fresh_per_task: null, cache_read_per_task: null, tasks: 0, absent: 2,
                                    by_model: null, latest: null, subagents: null,
                                    notes: ["No ended direct run has a figure, so there is no baseline.", "a second"]};
emit({none: usageCard(none), unmeasured: usageCard(unmeasured)});
""" % json.dumps(BASELINE_NOTES))
    why = "1 task(s) have no figure: the session file its record names is not on this machine. Absent is not zero."
    none = out["none"]
    assert none["visible"] == ["Claude's own cost of delegating per merged task", why, HOW_LABEL] + BASELINE_LINES
    assert [fold["label"] for fold in none["folds"]] == [HOW_LABEL]
    assert none["folds"][0]["lines"] == BASELINE_NOTES and none["folds"][0]["under"] == BASELINE_NOTES
    assert none["folds"][0]["open"] is False
    unmeasured = out["unmeasured"]
    assert unmeasured["folds"] == []
    assert unmeasured["visible"] == [
        "Claude's own cost of delegating per merged task", why,
        "No direct work has been measured on this machine yet, so nothing measured stands beside it.",
        "No ended direct run has a figure, so there is no baseline."]


def test_a_headline_with_nothing_to_fold_has_no_fold():
    out = node_view(FAKE_DOM + USAGE_CARD + r"""
const plain = copy(report);
plain.claude_usage.tasks = plain.claude_usage.tasks.filter(t => t.fresh !== null);
plain.claude_usage.headline.absent = 0;
plain.claude_usage.headline.approximate = false;
plain.claude_usage.headline.rebuilt_tasks = 0;
plain.claude_usage.headline.rebuilt_per_task = 0;
// No figure at all: the card says why from the reading's own first note, as it did.
const none = copy(report);
none.claude_usage.headline = {fresh_per_task: null, cache_read_per_task: null, tasks: 0, absent: 4, by_model: null,
                              approximate: true, whose: "Claude's"};
const old = copy(report);
delete old.claude_usage;
emit({plain: usageCard(plain), none: usageCard(none), old: usageCard(old), before: usageCard(null)});
""")
    assert out["plain"]["visible"] == ["Claude's own cost of delegating per merged task", "over 3 merged tasks", FIGURE,
                                       EXACT_LINE, REMAINDER_LINE, CACHE_LINE, BY_MODEL_LINE] + BASELINE_LINES
    for name in ("plain", "none", "old", "before"):
        assert out[name]["folds"] == [], name
    assert out["none"]["visible"][:2] == [
        "Claude's own cost of delegating per merged task",
        "1 task(s) have no figure: the session file its record names is not on this machine. Absent is not zero."]


# ---------------------------------------------------------------- the headline: the cost of delegating (ROU-196)


# The founder's yes of 2026-10-22 to the words sheet (docs/reviews/words-2026-10-22/WORDS.md, rows 4 to 15): the
# card says what `report` says, in `report`'s words, from the loop's keys `report --json` already carries.
KEPT_TWO = ("2 tasks had their figure kept before the rule that counts the delegation itself and have no session to "
            "read again.")
KEPT_ONE = ("1 task had its figure kept before the rule that counts the delegation itself and has no session to read "
            "again.")


def test_the_card_leads_with_the_delegation_itself_the_remainder_beneath_and_the_rebuild_under_the_fold():
    """Rows 5 to 8: where every counted task has a loop, the figure is the loop's mean and its exact line says
    so; the cache reads are over each task's whole window; the remainder is on the card beneath the figure;
    the cache write on the first turn back is under "How the figure is counted", never on the card (his 3 C of
    2026-10-21). A remainder that is absent is not said; nor is a rebuild on none of the tasks."""
    out = node_view(FAKE_DOM + USAGE_CARD + r"""
const r = copy(report);
r.claude_usage.tasks = r.claude_usage.tasks.filter(t => t.fresh !== null);
r.claude_usage.headline.absent = 0;
r.claude_usage.headline.approximate = false;
const noRemainder = copy(r);
noRemainder.claude_usage.headline.remainder_per_task = null;
const one = copy(r);
one.claude_usage.headline.tasks = 1;
const none = copy(r);
none.claude_usage.headline.rebuilt_tasks = 0;
emit({card: usageCard(r), noRemainder: usageCard(noRemainder), one: usageCard(one), none: usageCard(none)});
""")
    card = out["card"]
    assert card["visible"] == ["Claude's own cost of delegating per merged task", "over 3 merged tasks", FIGURE,
                               EXACT_LINE, REMAINDER_LINE, CACHE_LINE, BY_MODEL_LINE, HOW_LABEL] + BASELINE_LINES
    assert [fold["label"] for fold in card["folds"]] == [HOW_LABEL]
    assert card["folds"][0]["lines"] == [REBUILT_LINE] and card["folds"][0]["under"] == [REBUILT_LINE]
    assert REBUILT_LINE not in card["visible"], "the rebuild is under the fold, never on the card"
    assert out["noRemainder"]["visible"] == [words for words in card["visible"] if words != REMAINDER_LINE]
    assert out["one"]["folds"][0]["lines"] == [REBUILT_LINE.replace("on 1 of 3 tasks", "on 1 of 1 task")]
    assert out["none"]["folds"] == [], "no session written again, and nothing else to open"
    assert not [words for words in out["none"]["visible"] if words.startswith("Of the figure")]


def test_the_tasks_kept_before_the_rule_are_said_under_the_fold_and_never_on_the_card():
    """Row 9: `kept_before_the_rule`, under the fold after the rebuild and before the other caveats, where the
    count is not 0; with the figure and in row 10's form alike, as `report` says it in both."""
    out = node_view(FAKE_DOM + USAGE_CARD + r"""
const r = copy(report);
r.claude_usage.tasks = r.claude_usage.tasks.filter(t => t.fresh !== null);
r.claude_usage.headline.absent = 0;
const two = copy(r);
two.claude_usage.headline.kept_before_the_rule = 2;
const one = copy(r);
one.claude_usage.headline.kept_before_the_rule = 1;
const without = copy(two);
Object.assign(without.claude_usage.headline, {loop_per_task: null, remainder_per_task: null, rebuilt_per_task: null,
                                              without_loop: 2});
const model = at("#overview", {runs, attention, report: r, disk}).page.tiles.claude;
emit({two: usageCard(two), one: usageCard(one), without: usageCard(without), approximate: model.approximate});
""")
    approximate = out["approximate"]
    assert approximate.startswith("Approximate: ")
    assert out["two"]["folds"][0]["lines"] == [REBUILT_LINE, KEPT_TWO, approximate]
    assert out["one"]["folds"][0]["lines"] == [REBUILT_LINE, KEPT_ONE, approximate]
    assert out["without"]["folds"][0]["lines"] == [KEPT_TWO, approximate]
    for name in ("two", "one", "without"):
        assert out[name]["folds"][0]["label"] == HOW_LABEL, name
        assert not [words for words in out[name]["visible"] if "kept before the rule" in words], name


def test_where_some_counted_task_has_no_reading_of_the_delegation_the_card_says_no_figure_and_the_window_usage():
    """Row 10: one figure, not two (his rule of 2026-10-19). The figure area says "No figure" with the count that
    has no reading of the delegation itself, and the line beneath names what was kept as the usage inside the
    window, never as the cost of delegating: no remainder, no rebuild and no cache line of its own beside it."""
    out = node_view(FAKE_DOM + USAGE_CARD + r"""
const r = copy(report);
r.claude_usage.tasks = r.claude_usage.tasks.filter(t => t.fresh !== null);
Object.assign(r.claude_usage.headline, {fresh_per_task: 363546, cache_read_per_task: 123, tasks: 4, absent: 0,
                                        approximate: false, loop_per_task: null, remainder_per_task: null,
                                        rebuilt_per_task: null, rebuilt_tasks: 1, without_loop: 2});
const one = copy(r);
Object.assign(one.claude_usage.headline, {tasks: 1, without_loop: 1});
emit({card: usageCard(r), one: usageCard(one)});
""")
    card = out["card"]
    assert card["visible"] == [
        "Claude's own cost of delegating per merged task", "over 4 merged tasks", "No figure",
        "2 of the 4 merged tasks with a figure have no reading of the delegation itself.",
        "Their figure is the Controller's usage inside the task's window: 363,546 fresh tokens per task (123 cache "
        "reads beside it), over 4 merged tasks.", BY_MODEL_LINE] + BASELINE_LINES
    assert card["folds"] == [], "no rebuild is said where there is no loop's mean"
    one = out["one"]["visible"]
    assert one[2:5] == ["No figure", "1 of the 1 merged task with a figure has no reading of the delegation itself.",
                        "Their figure is the Controller's usage inside the task's window: 363,546 fresh tokens per "
                        "task (123 cache reads beside it), over 1 merged task."]


def test_the_split_by_controller_says_the_loop_where_a_part_has_one_and_the_window_usage_where_not():
    """Row 11, `report`'s line 7: each Controller's part says the loop's mean where every task of it has one,
    else its usage inside the window named as such, with how many of its tasks have no reading."""
    out = node_view(r"""
function tile(split) {
  const r = copy(report);
  r.claude_usage.headline.whose = "your Controllers'";
  r.claude_usage.headline.by_controller = split;
  return at("#overview", {runs, attention, report: r, disk}).page.tiles.claude.byController;
}
const claude = {who: "Claude", tasks: 2, fresh_per_task: 45375, cache_read_per_task: 1300000, loop_per_task: 40000,
                without_loop: 0};
emit({mixed: tile({"claude-code": claude, "codex": {who: "Codex", tasks: 1, fresh_per_task: 33000,
                   cache_read_per_task: 1000000, loop_per_task: null, without_loop: 1}}),
      many: tile({"claude-code": claude, "codex": {who: "Codex", tasks: 3, fresh_per_task: 33000,
                  cache_read_per_task: 1000000, loop_per_task: null, without_loop: 2}}),
      both: tile({"claude-code": claude, "codex": {who: "Codex", tasks: 1, fresh_per_task: 33000,
                  cache_read_per_task: 1000000, loop_per_task: 30000, without_loop: 0}})});
""")
    assert out["mixed"] == ("By Controller: Claude 40,000 fresh tokens per task, over 2 tasks; Codex 33,000 fresh "
                            "tokens per task inside the window, over 1 task, 1 of them with no reading of the "
                            "delegation itself.")
    assert out["many"] == ("By Controller: Claude 40,000 fresh tokens per task, over 2 tasks; Codex 33,000 fresh "
                           "tokens per task inside the window, over 3 tasks, 2 of them with no reading of the "
                           "delegation itself.")
    assert out["both"] == ("By Controller: Claude 40,000 fresh tokens per task, over 2 tasks; Codex 30,000 fresh "
                           "tokens per task, over 1 task.")


def test_the_baseline_is_placed_by_the_same_rule_and_says_the_window_usage_where_a_run_has_no_reading_by_it():
    """Row 15, `report`'s lines 8 and 9: the baseline follows the card's figure, with the remainder in brackets
    where it has one; where some counted direct run has no reading by the rule, the usage inside the window,
    with how many have none."""
    out = _claude_tiles(r"""
const noRemainder = copy(report);
noRemainder.claude_usage.baseline.remainder_per_task = null;
const without = copy(report);
Object.assign(without.claude_usage.baseline, {fresh_per_task: 20, cache_read_per_task: 5, tasks: 1,
                                              latest: "2026-09-20T10:00:00+00:00", loop_per_task: null,
                                              remainder_per_task: null, rebuilt_per_task: null, without_loop: 1});
const many = copy(without);
Object.assign(many.claude_usage.baseline, {tasks: 3, without_loop: 2});
got.with = tiles(report).claude.baseline.line;
got.noRemainder = tiles(noRemainder).claude.baseline.line;
got.without = tiles(without).claude.baseline.line;
got.many = tiles(many).claude.baseline.line;
""")
    assert out["with"] == BASELINE_LINES[0]
    assert out["noRemainder"] == ("Measured on this machine: the Controller's own direct work, placed by the same "
                                  "rule, cost 60,000 fresh tokens per task, over 1 task, the latest ended yesterday, "
                                  "18:20.")
    assert out["without"] == ("Measured on this machine: the Controller's own direct work cost 20 fresh tokens per "
                              "task inside the window, over 1 task, 1 of them with no reading by the rule, the latest "
                              "ended 20 Sep, 10:00.")
    assert out["many"] == ("Measured on this machine: the Controller's own direct work cost 20 fresh tokens per task "
                           "inside the window, over 3 tasks, 2 of them with no reading by the rule, the latest ended "
                           "20 Sep, 10:00.")



def test_a_report_without_the_loops_keys_is_said_as_the_window_usage_and_no_count_is_made_up():
    """A document with no loop's keys (one written before the loop round) has no reading of the delegation itself:
    the card says "No figure" and the window usage beneath it, the split and the baseline say the window usage, and
    the count of tasks without a reading, which the document does not give, is not said at all."""
    out = node_view(FAKE_DOM + USAGE_CARD + r"""
const r = copy(report);
r.claude_usage.tasks = r.claude_usage.tasks.filter(t => t.fresh !== null);
r.claude_usage.headline.absent = 0;
r.claude_usage.headline.approximate = false;
const keys = ["loop_per_task", "remainder_per_task", "rebuilt_per_task", "rebuilt_tasks", "without_loop",
              "kept_before_the_rule"];
for (const key of keys) { delete r.claude_usage.headline[key]; delete r.claude_usage.baseline[key]; }
const split = copy(r);
split.claude_usage.headline.whose = "your Controllers'";
split.claude_usage.headline.by_controller = {
  "claude-code": {who: "Claude", tasks: 2, fresh_per_task: 45375, cache_read_per_task: 1300000},
  "codex": {who: "Codex", tasks: 1, fresh_per_task: 33000, cache_read_per_task: 1000000}};
emit({card: usageCard(r), split: at("#overview", {runs, attention, report: split, disk}).page.tiles.claude.byController});
""")
    assert out["card"]["visible"] == [
        "Claude's own cost of delegating per merged task", "over 3 merged tasks", "No figure", IN_WINDOW_LINE,
        BY_MODEL_LINE,
        "Measured on this machine: the Controller's own direct work cost 96,400 fresh tokens per task inside the "
        "window, over 1 task, the latest ended yesterday, 18:20."] + BASELINE_LINES[1:]
    assert out["card"]["folds"] == []
    assert out["split"] == ("By Controller: Claude 45,375 fresh tokens per task inside the window, over 2 tasks; "
                            "Codex 33,000 fresh tokens per task inside the window, over 1 task.")

def test_the_lines_under_the_headlines_fold_have_a_gap_and_a_long_folder_never_widens_the_card():
    """Looked at in a browser, 24 notes under the fold ran together with nothing between them, so the lines
    under it have one rule: a line each with the gap the card's own lines have, and a folder's long name
    wraps inside the card at a phone's width. No colour of its own: its lines use the page's tokens, each of
    which has a dark twin, and the line that opens is one of the page's own folding lines."""
    css = _read("console.css")
    rule = re.search(r"\.tile-notes-body\s*\{([^}]*)\}", css)
    assert rule, "the lines under the headline's fold have no rule"
    assert "flex-direction: column" in rule.group(1) and re.search(r"\bgap: [1-9]\d*px", rule.group(1))
    assert "overflow-wrap: anywhere" in rule.group(1)
    assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|rgb|color", rule.group(1)), "a colour of its own, with no dark twin"
    out = node_view(FAKE_DOM + USAGE_CARD + r"""
const tileNode = usageTile(withNoFigure(["No figure: one. Absent is not zero."]));
const fold = foldsOf(tileNode)[0];
emit({fold: fold.classes, body: fold.children.slice(1).map(c => [c.tagName, c.classes]),
      lines: fold.children[1].children.map(c => [c.tagName, c.classes])});
""")
    assert out["fold"] == ["fold", "fold-more"] and out["body"] == [["DIV", ["tile-notes-body"]]]
    assert out["lines"] == [["P", ["tile-small"]]] * 4, "the note, the rebuild's line and the two caveats"
    for known in (r"\.fold-more > \.fold-summary", r"\.fold-more\[open\] > \.fold-summary", r"\.tile-small"):
        assert re.search(known + r"[^{]*\{", css), known


def test_the_headlines_fold_stays_as_the_reader_left_it_when_the_view_is_drawn_again():
    """It is one of the page's own folding lines, with a key of its own: closed at first, open again after a
    poll draws the view anew once the reader has opened it, and closed again once the reader has closed it."""
    out = node_view(FAKE_DOM + USAGE_CARD + r"""
const r = withNoFigure(["No figure: one. Absent is not zero.", "No figure: two. Absent is not zero."]);
const later = copy(r);                 // a poll changes what the view shows, so the whole view is drawn again
later.claude_usage.headline.loop_per_task = 50000;
const seen = {there: foldsOf(usageTile(r)).length};
if (seen.there === 1) {
  const first = foldsOf(usageTile(r))[0];
  seen.atFirst = first.open === true;
  first.open = true;                     // the reader opens it
  const again = foldsOf(usageTile(later))[0];
  seen.drawnAgain = again !== first;
  seen.stillOpen = again.open === true;
  // Narrowed to one delegate it is the same line, and is as the reader left it.
  seen.narrowed = foldsOf(usageTile(later, "#overview~kimi-code-plan-global~k3"))[0].open === true;
  foldsOf(usageTile(later))[0].open = false;   // the reader closes it
  seen.closedStays = foldsOf(usageTile(r))[0].open === true;
}
emit(seen);
""")
    assert out == {"there": 1, "atFirst": False, "drawnAgain": True, "stillOpen": True, "narrowed": True,
                   "closedStays": False}


def test_the_headlines_fold_is_closed_on_every_first_load_of_the_page():
    """Loaded by the page's own loop from the four documents, the line is closed; and closed again when the
    page is loaded anew after the reader had opened it, because what is open is kept in memory only."""
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + USAGE_CARD + r"""
(async () => {
  const r = withNoFigure(["No figure: one. Absent is not zero.", "No figure: two. Absent is not zero."]);
  const later = copy(r);
  later.claude_usage.headline.loop_per_task = 50000;
  function theFold() {
    let tileNode = null;
    walk(hosts["view"], n => { if (n.classes && n.classes.includes("tile-claude")) tileNode = n; });
    return tileNode ? foldsOf(tileNode)[0] || null : null;
  }
  const seen = {};
  for (const name of ["first", "anew"]) {
    document.getElementById("view").replaceChildren();   // a page just loaded holds nothing of the one before it
    load();
    answer("/api/runs", runs); answer("/api/attention", attention); answer("/api/report", r); answer("/api/disk", disk);
    await flush();
    const fold = theFold();
    seen[name] = {there: fold !== null, open: fold !== null && fold.open === true,
                  atFirst: fold === null ? "no fold" : fold.getAttribute("data-open-at-first")};
    if (fold === null) { continue; }
    fold.open = true;                         // the reader opens it
    timers.filter(t => t.ms === 60000).pop().fn();   // the once-a-minute poll brings a report that changed
    answer("/api/report", later); answer("/api/disk", disk);
    await flush();
    seen[name].drawnAgain = theFold() !== fold;
    seen[name].stillOpen = theFold().open === true;
  }
  emit(seen);
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
""")
    once = {"there": True, "open": False, "atFirst": None, "drawnAgain": True, "stillOpen": True}
    assert out == {"first": once, "anew": once}


def test_the_headline_is_drawn_whole_and_the_delegates_figure_is_beneath_it():
    out = node_view(FAKE_DOM + r"""
mod.draw(at("#overview"));
const texts = [];
let tileNode = null;
walk(hosts["view"], n => { if (n.classes && n.classes.includes("tile-claude")) tileNode = n; });
walk(tileNode, n => { if (n.nodeType === 3) texts.push(n.textContent); });
emit({texts, classes: tileNode.classes});
""")
    said = " ".join(out["texts"])
    for words in ("Claude's own cost of delegating per merged task", FIGURE, EXACT_LINE, REMAINDER_LINE,
                  "over 3 merged tasks", "1,200,000 per task", "claude-sonnet-5 10,000 fresh",
                  "Measured on this machine: the Controller's own direct work, placed by the same rule, cost 60,000 "
                  "fresh tokens per task"):
        assert words in said, words
    assert "tile-claude" in out["classes"]


def test_the_headline_names_the_controller_it_was_read_from_and_splits_a_mixed_figure_by_controller():
    """The sweep, item 7 (the founder, 2026-10-01, the walks, A; MEAS-7 as reworded): the tile says "Codex's
    own usage" when the report names Codex, "Your Controllers' own usage" when mixed, with the split by
    Controller beneath the figure, and "Your Controller's" where the report names none. The page takes the
    name from the report and decides nothing about it."""
    out = node_view(FAKE_DOM + r"""
function tiles(r) { return at("#overview", {runs, attention, report: r, disk}).page.tiles; }
const codex = copy(report);
codex.claude_usage.headline.whose = "Codex's";
const mixed = copy(report);
mixed.claude_usage.headline.whose = "your Controllers'";
mixed.claude_usage.headline.by_controller = {
  "claude-code": {who: "Claude", tasks: 2, fresh_per_task: 45375, cache_read_per_task: 1300000, loop_per_task: 45375,
                  without_loop: 0},
  "codex": {who: "Codex", tasks: 1, fresh_per_task: 33000, cache_read_per_task: 1000000, loop_per_task: null,
            without_loop: 1}};
Object.assign(mixed.claude_usage.headline, {loop_per_task: null, remainder_per_task: null, rebuilt_per_task: null,
                                            without_loop: 1});
const nameless = copy(report);
delete nameless.claude_usage.headline.whose;
const nothing = copy(nameless);
nothing.claude_usage.headline.fresh_per_task = null;
nothing.claude_usage.notes = [];
mod.draw(at("#overview", {runs, attention, report: mixed, disk}));
let tileNode = null;
walk(hosts["view"], n => { if (n.classes && n.classes.includes("tile-claude")) tileNode = n; });
const texts = [];
walk(tileNode, n => { if (n.nodeType === 3) texts.push(n.textContent); });
emit({codex: tiles(codex).claude, mixed: tiles(mixed).claude, nameless: tiles(nameless).claude,
      nothing: tiles(nothing).claude, texts,
      narrowed: at("#overview~kimi-code-plan-global~k3", {runs, attention, report: codex, disk}).page.tiles.claude});
""")
    assert out["codex"]["label"] == "Codex's own cost of delegating per merged task"
    assert out["codex"]["byController"] is None, "one Controller needs no split"
    assert out["narrowed"]["scope"] == "For all delegates: Codex's own cost of delegating is not kept per delegate."
    mixed = out["mixed"]
    assert mixed["label"] == "Your Controllers' own cost of delegating per merged task"
    assert mixed["byController"] == BY_CONTROLLER_LINE
    assert mixed["byController"] in out["texts"], "the split is drawn beneath the figure"
    assert out["nameless"]["label"] == "Your Controller's own cost of delegating per merged task"
    assert out["nothing"]["empty"] == "No merged task has a figure for your Controller's own cost of delegating yet."


def test_a_run_page_names_the_controller_its_tasks_figure_was_read_from():
    out = node_view(r"""
const tip = "20260924T013743-c1d64d";
function claudeOf(r) { return at("#run-" + tip, {runs, attention, report: r, disk, run: {[tip]: runDoc}}).page.claude; }
const codex = copy(report);
codex.claude_usage.tasks[0].controller = "codex";
codex.claude_usage.tasks[0].who = "Codex";
const nameless = copy(report);
nameless.claude_usage.tasks[0].who = null;
emit({claude: claudeOf(report), codex: claudeOf(codex), nameless: claudeOf(nameless)});
""")
    assert out["claude"]["title"] == "Claude's own usage inside this task's window"
    assert out["codex"]["title"] == "Codex's own usage inside this task's window"
    assert out["codex"]["line"].startswith("Codex used 52,310 fresh tokens on this task"), out["codex"]["line"]
    assert out["nameless"]["title"] == "Your Controller's own usage inside this task's window"
    assert out["nameless"]["line"].startswith("Your Controller used 52,310 fresh tokens"), out["nameless"]["line"]


def test_the_delegates_figure_is_kept_beneath_the_headline_as_a_plain_fact_set_against_nothing():
    """The founder, 2026-10-07 (6b A) and 2026-10-08 (2 A): the Controller's up-front estimate is kept on
    every record and in every document, and shown nowhere. The delegate's tokens stand under the headline
    as a plain fact set against nothing (MEAS-6, MEAS-7 as reworded on his yes of 2026-10-08)."""
    out = _claude_tiles(r"""
got.moved = tiles(report).moved;
got.recorded = report.delegated.merged_totals.controller_estimate;
const r3 = copy(report);
r3.delegated.merged_totals.tokens_moved_to_delegate = null;
got.absent = tiles(r3).moved;
""")
    moved = out["moved"]
    assert out["recorded"] == 50000, "the premise: the document the page reads still carries the estimate"
    assert moved["label"] == "The delegate's tokens on those tasks"
    assert moved["figure"] == "247k"
    # The sweep, item 2: what the delegate spent, and that it is its harness's count, a sentence each, and
    # no "approximate" without saying to what.
    assert moved["exact"] == "246,572 tokens, as the delegate's own harness counted them."
    assert moved["side"] == "on 4 merged tasks"
    assert moved["cache"] == "Its cache reads, 1,356,288, are beside the figure, never in it."
    assert moved["approximate"] == _fixture("report.json")["approximate"]
    assert "estimate" not in moved, "the Controller's estimate is on the record and not shown"
    said = json.dumps(moved).lower()
    assert "reckoned" not in said and "estimate" not in said and "50,000" not in said, said
    assert out["absent"]["empty"] == "No merged task has a figure for what the delegate spent."
    assert "figure" not in out["absent"], "an absent figure drawn as a number"


def test_no_page_shows_the_controllers_estimate_while_every_document_still_carries_it():
    """Everything shown (his 2 A): the overview's tile, the projects table, a project's and a delegate's
    tiles and tables, a task's row and the run page's facts and spend card. The documents keep
    `controller_estimate`; the page reads it nowhere."""
    out = node_view(FAKE_DOM + r"""
globalThis.location = {hash: "#overview"};
const docs = Object.assign({run: {"20260924T013743-c1d64d": runDoc}}, ALL);
const texts = [];
for (const route of ["#overview", "#projects", "#project-proj", "#runs", "#delegate-kimi-code-plan-global~k3",
                     "#run-20260924T013743-c1d64d"]) {
  location.hash = route;
  mod.draw(at(route, docs));
  texts.push(...textsOf(hosts["view"]));
}
emit({texts, recorded: [report.delegated.merged_totals.controller_estimate, report.projects[0].controller_estimate,
                        report.track_record.by_delegate[0].controller_estimate, runDoc.controller_estimate],
      row: at("#project-proj").page.tasks.rows[0], spend: at("#run-20260924T013743-c1d64d", docs).page.spend,
      facts: at("#run-20260924T013743-c1d64d", docs).page.facts.map(f => f.label),
      delegateTile: at("#delegate-kimi-code-plan-global~k3").page.tiles.moved.line,
      kind: at("#delegate-kimi-code-plan-global~k3").page.kinds[0]});
""")
    assert all(isinstance(n, int) for n in out["recorded"]), out["recorded"]
    assert out["delegateTile"] == "Over 4 merged tasks, as its harness counted them"
    assert "estimate" not in out["kind"]
    said = "\n".join(out["texts"])
    assert "reckoned" not in said.lower() and "estimate" not in said.lower(), said
    assert "Estimate" not in out["texts"], "a column of the estimate is still drawn"
    assert "estimate" not in out["row"] and "estimate" not in out["spend"]
    assert "Controller's estimate" not in out["facts"]
    text = CONSOLE_JS.read_text(encoding="utf-8")
    for gone in ("reckoned", "estimateWords", "estimateOnTask", '"Estimate"', "No estimate was recorded"):
        assert gone not in text, f"console.js still carries {gone!r}"


def test_narrowed_to_one_delegate_the_headline_says_it_is_for_all_delegates():
    """The Controller's own usage is not kept per delegate: no document has it, and the page works out no mean."""
    out = _claude_tiles(r"""got.narrowed = tiles(report, "#overview~kimi-code-plan-global~k3").claude;""")
    narrowed = out["narrowed"]
    assert narrowed["figure"] == FIGURE
    # Finding 5 of track C's review: narrowed, the side label still says how many tasks the figure is over.
    assert narrowed["side"] == "over 3 merged tasks · all delegates"
    assert narrowed["scope"] == "For all delegates: Claude's own cost of delegating is not kept per delegate."


def test_a_run_page_says_what_claude_used_on_its_task_and_nothing_when_absent():
    out = node_view(r"""
const tip = "20260924T013743-c1d64d";
const first = "20260924T013000-aa0001";
function claudeOf(r, id, withDoc) {
  const docs = {runs, attention, report: r, disk};
  if (withDoc) docs.run = {[id]: runDoc};
  return at("#run-" + id, docs).page.claude;
}
const absent = copy(report);
absent.claude_usage.tasks = absent.claude_usage.tasks.filter(t => t.run !== first);
const noFigure = copy(report);
noFigure.claude_usage.tasks[0].fresh = null;
noFigure.claude_usage.tasks[0].cache_read = null;
emit({tip: claudeOf(report, tip, true), first: claudeOf(report, first, true),
      withoutDoc: claudeOf(report, tip, false), absent: claudeOf(absent, tip, true),
      noFigure: claudeOf(noFigure, tip, true),
      other: claudeOf(report, "20260924T151000-77cc99", false)});
""")
    tip = out["tip"]
    assert tip["line"] == ("Claude used 52,310 fresh tokens on this task (1,480,220 cache reads beside); its window "
                           "opened today, 01:29, at the turn that wrote its contract.")
    assert tip["why"] == "Opened at 2026-09-24T01:29:41+00:00, the first Controller turn that wrote this task's " \
                         "contract: its task, scope and acceptance."
    assert tip["notes"] == [_fixture("report.json")["claude_usage"]["tasks"][0]["notes"][0]]
    assert out["first"] == tip, "matched on the task's runs, whichever attempt is asked"
    assert out["withoutDoc"] == tip
    assert out["absent"] is None and out["noFigure"] is None and out["other"] is None


def test_the_run_pages_card_of_claudes_own_usage_is_drawn_and_no_card_when_absent():
    """Finding 1 of track C's review: the card is tested where it is DRAWN, not only in the view."""
    out = node_view(FAKE_DOM + r"""
const tip = "20260924T013743-c1d64d";
function drawn(r) {
  mod.draw(at("#run-" + tip, {runs, attention, report: r, disk, run: {[tip]: runDoc}}));
  const texts = [];
  let cards = 0;
  walk(hosts["view"], n => { if (n.nodeType === 3) texts.push(n.textContent);
                             if (n.classes && n.classes.includes("card-claude")) cards += 1; });
  return {texts, cards};
}
const absent = copy(report);
absent.claude_usage.tasks = [];
emit({shown: drawn(report), absent: drawn(absent)});
""")
    said = out["shown"]["texts"]
    assert ("Claude used 52,310 fresh tokens on this task (1,480,220 cache reads beside); its window opened "
            "today, 01:29, at the turn that wrote its contract.") in said
    assert "Claude's own usage inside this task's window" in said
    assert _fixture("report.json")["claude_usage"]["tasks"][0]["notes"][0] in said
    assert out["shown"]["cards"] == 1
    assert out["absent"]["cards"] == 0, "a task without a figure draws no card: absent says nothing here"
    assert not any(text.startswith("Claude used") for text in out["absent"]["texts"])


def test_the_old_controller_fields_still_never_reach_the_page():
    """Only `report.claude_usage` brings Claude's figure to the page: the Controller's recorded counters and
    estimate-era fields that other documents carry stay off it, on every route."""
    out = node_view(r"""
const report2 = copy(report);
report2.controller_usage = {total_tokens: 777123123};
report2.delegated.controller_tokens = 777123124;
report2.delegated.merged_totals.controller = {fresh: 777123127};
const attention2 = copy(attention);
attention2.controller_cost = {tokens: 777123125};
attention2.asking[0].controller_tokens = 777123126;
const doc = copy(runDoc);
doc.controller_usage = {fresh: 777123128};
const texts = [];
for (const route of %s) {
  texts.push(JSON.stringify(mod.view({runs, attention: attention2, report: report2, disk,
                                      run: {"20260924T013743-c1d64d": doc}}, null, NOW, {route, zone: "UTC"})));
}
emit({leaked: texts.some(t => /7771231(2[3-8])/.test(t))});
""" % json.dumps(ROUTES))
    assert out == {"leaked": False}


def test_each_field_of_claude_usage_the_page_reads_changes_what_it_shows():
    """The proof, field by field, that the headline's and the run page's fields are used (Codex finding 5's rule)."""
    out = node_view(r"""
const tip = "20260924T013743-c1d64d";
function shown(r) {
  const t = at("#overview", {runs, attention, report: r, disk}).page.tiles.claude;
  const p = at("#run-" + tip, {runs, attention, report: r, disk, run: {[tip]: runDoc}}).page.claude;
  return JSON.stringify([t, p]);
}
const base = shown(report);
const changed = {};
function change(name, fn) { const r = copy(report); fn(r.claude_usage); changed[name] = shown(r) !== base; }
// From a report in which some counted task has no reading of the delegation itself, where the usage inside the
// window is what the card says, and from one whose split by Controller has a part of each kind.
function changeFrom(start, name, fn) {
  const before = copy(report); start(before.claude_usage);
  const after = copy(before); fn(after.claude_usage);
  changed[name] = shown(after) !== shown(before);
}
function noLoop(u) { Object.assign(u.headline, {loop_per_task: null, remainder_per_task: null, rebuilt_per_task: null,
                                                without_loop: 1}); }
function baselineNoLoop(u) { Object.assign(u.baseline, {loop_per_task: null, remainder_per_task: null,
                                                        rebuilt_per_task: null, without_loop: 1}); }
function split(u) { u.headline.whose = "your Controllers'";
                    u.headline.by_controller = {
                      "claude-code": {who: "Claude", tasks: 2, fresh_per_task: 9, cache_read_per_task: 1,
                                      loop_per_task: 5, without_loop: 0},
                      "codex": {who: "Codex", tasks: 1, fresh_per_task: 7, cache_read_per_task: 1,
                                loop_per_task: null, without_loop: 1}}; }
change("reading", u => { u.reading = "whole window"; });
change("headline.fresh_per_task", u => { u.headline.fresh_per_task = null; });
changeFrom(noLoop, "headline.fresh_per_task, with no loop", u => { u.headline.fresh_per_task = 1; });
change("headline.loop_per_task", u => { u.headline.loop_per_task = 1; });
change("headline.remainder_per_task", u => { u.headline.remainder_per_task = 1; });
change("headline.rebuilt_per_task", u => { u.headline.rebuilt_per_task = 1; });
change("headline.rebuilt_tasks", u => { u.headline.rebuilt_tasks = 0; });
change("headline.paused_per_task, and paused_tasks", u => { u.headline.paused_per_task = 1; u.headline.paused_tasks = 1; });
change("baseline.paused_per_task, and paused_tasks", u => { u.baseline.paused_per_task = 1; u.baseline.paused_tasks = 1; });
change("headline.kept_before_the_rule", u => { u.headline.kept_before_the_rule = 1; });
changeFrom(noLoop, "headline.without_loop", u => { u.headline.without_loop = 2; });
changeFrom(split, "headline.by_controller.loop_per_task",
           u => { u.headline.by_controller["claude-code"].loop_per_task = 6; });
changeFrom(split, "headline.by_controller.without_loop", u => { u.headline.by_controller.codex.without_loop = 2; });
change("baseline.loop_per_task", u => { u.baseline.loop_per_task = 1; });
change("baseline.remainder_per_task", u => { u.baseline.remainder_per_task = 1; });
changeFrom(baselineNoLoop, "baseline.without_loop", u => { u.baseline.without_loop = 2; });
change("headline.cache_read_per_task", u => { u.headline.cache_read_per_task = 1; });
change("headline.tasks", u => { u.headline.tasks = 9; });
change("headline.absent", u => { u.headline.absent = 0; });
change("headline.by_model", u => { u.headline.by_model = null; });
change("headline.approximate", u => { u.headline.approximate = false; });
change("headline.whose", u => { u.headline.whose = "Codex's"; });
change("headline.by_controller", u => { u.headline.by_controller = {codex: {who: "Codex", tasks: 3, fresh_per_task: 1,
                                                                            cache_read_per_task: 1}}; });
changeFrom(baselineNoLoop, "baseline.fresh_per_task", u => { u.baseline.fresh_per_task = 1; });
change("baseline.cache_read_per_task", u => { u.baseline.cache_read_per_task = 1; });
change("baseline.tasks", u => { u.baseline.tasks = 9; });
change("baseline.absent", u => { u.baseline.absent = 1; u.baseline.fresh_per_task = null; });
change("baseline.latest", u => { u.baseline.latest = "2026-09-20T10:00:00+00:00"; });
change("baseline.subagents", u => { u.baseline.subagents = null; });
change("baseline.notes", u => { u.baseline.fresh_per_task = null; u.baseline.absent = 1; u.baseline.notes = ["x"]; });
change("notes", u => { u.headline.fresh_per_task = null; u.notes = ["a reason"]; });
// A task is found by its first run or by its runs: each alone finds it, where neither does not.
function only(fn) { const r = copy(report); const t = r.claude_usage.tasks[0]; t.run = "20260924T000000-000000"; t.runs = [];
                    fn(t); return shown(r); }
const unmatched = only(t => {});
changed["tasks.run"] = only(t => { t.run = "20260924T013000-aa0001"; }) !== unmatched;
changed["tasks.runs"] = only(t => { t.runs = ["20260924T013000-aa0001", "20260924T013743-c1d64d"]; }) !== unmatched;
change("tasks.fresh", u => { u.tasks[0].fresh = 1; });
change("tasks.cache_read", u => { u.tasks[0].cache_read = 1; });
change("tasks.window.from", u => { u.tasks[0].window.from = "2026-09-24T02:00:00+00:00"; });
change("tasks.window.opened", u => { u.tasks[0].window.opened = "began"; });
change("tasks.window.why", u => { u.tasks[0].window.why = "another reason"; });
change("tasks.notes", u => { u.tasks[0].notes = []; });
change("tasks.who", u => { u.tasks[0].who = "Codex"; });
change("tasks.by_model", u => { u.tasks[0].by_model["claude-sonnet-5"] = {input: 1, output: 1, cache_write: 1, cache_read: 1}; });
emit(changed);
""")
    assert {name: moved for name, moved in out.items() if not moved} == {}, "a field that changes nothing"


# The fields of `claude_usage` the page does not show, each with its reason (MEAS-7's reading is
# `report`'s to print whole; the page shows the headline, the baseline and a run's own figure).
# The loop's figures (MEAS-7 as reworded on 2026-10-21): the headline's and the baseline's means are read by the
# card since the words round of 2026-10-22 (ROU-196), as `report` reads them. A task's own loop figures are not:
# its run page shows the usage inside its window, and the task's notes say the loop in words.
CLAUDE_NOT_SHOWN = {
    "top": {"sessions"},  # how each session was read: `report`'s
    "task": {"task_run",  # the same as `run`, its first attempt
             "exact", "alone", "shared", "subagents",  # the task's notes say each part in words
             "project", "session", "runs_count",  # the run page says these
             "loop", "remainder", "rebuilt", "study", "paused"},  # the loop's figures, as above; the task's notes say them
    "window": {"to"},  # a task's window closes at its merge, which the run page shows
}
# Until 2026-10-07 `direct`, and a row's `merged_at`, `controller` and `ended_at`, were set aside here too. The
# Controllers page reads them now (which Controller a row is, and when it did its last task), with the new
# `controller_versions`: the proof is `test_each_field_of_the_reports_rows_the_controllers_page_reads...`.


def _claude_keys(usage: dict) -> dict[str, set[str]]:
    rows = list(usage["tasks"]) + list(usage["direct"])
    return {"top": set(usage), "headline": set(usage["headline"]), "baseline": set(usage["baseline"]),
            "task": _keys_of(rows), "window": _keys_of([row["window"] for row in rows]),
            "session": _keys_of(usage["sessions"])}


def test_the_fixtures_claude_usage_has_exactly_the_shape_measure_builds(tmp_path, monkeypatch):
    """The fixture is hand-written; this ties it to what `measure.claude_usage` returns over a synthetic
    session (`test_claude_usage`'s), key for key, so a key the function adds or drops fails here first."""
    import test_claude_usage
    from routemark import measure

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    _, records = test_claude_usage._one_session(tmp_path)
    built = _claude_keys(measure.claude_usage(records))
    fixture = _claude_keys(_fixture("report.json")["claude_usage"])
    assert fixture == built
    absent = measure.claude_usage({})
    assert set(absent) == built["top"] and set(absent["headline"]) == built["headline"]
    assert set(absent["baseline"]) == built["baseline"]


def test_a_session_never_opened_with_no_count_of_subagent_files_changes_nothing_on_the_page():
    """Track MF: `sessions[].subagent_files` is None for a session never opened (absent, not 0). The page
    sets `sessions` aside whole, so neither None nor a session list it cannot read changes any route."""
    out = node_view(r"""
function shown(r) {
  const docs = {runs, attention, report: r, disk, run: {"20260924T013743-c1d64d": runDoc}};
  return %s.map(route => JSON.stringify(mod.view(docs, null, NOW, {route, zone: "UTC"}).page));
}
const base = shown(report);
const none = copy(report);
for (const entry of none.claude_usage.sessions) entry.subagent_files = null;
const odd = copy(report);
odd.claude_usage.sessions = null;
emit({none: JSON.stringify(shown(none)) === JSON.stringify(base),
      odd: JSON.stringify(shown(odd)) === JSON.stringify(base)});
""" % json.dumps(ROUTES))
    assert out == {"none": True, "odd": True}


def test_every_field_of_claude_usage_is_named_on_the_page_or_set_aside_with_its_reason():
    """A tripwire, as for the other documents: a key `measure.claude_usage` sends that console.js never names,
    and that is not set aside above with its reason, fails here (U2)."""
    js = _read("console.js")
    keys = _claude_keys(_fixture("report.json")["claude_usage"])
    keys.pop("session")  # `sessions` is set aside whole
    unread = {part: sorted(key for key in names - CLAUDE_NOT_SHOWN.get(part, set())
                           if not re.search(r"[.]%s\b|\"%s\"" % (re.escape(key), re.escape(key)), js))
              for part, names in keys.items()}
    assert {part: names for part, names in unread.items() if names} == {}, "fields the page never reads"



# ---------------------------------------------------------------- waiting on you


def _waiting_detail(key: str, docs: str = "ALL"):
    return node_view(r"""
emit(at("#waiting-%s", %s).page.detail);
""" % (key, docs))


def test_waiting_opens_the_personal_step_first_and_keeps_commands_under_their_own_headings():
    out = node_view(FAKE_DOM + r"""
mod.draw(at("#waiting"));
const view = hosts.view;
const panel = withClass(view, "detail")[0];
const folds = withClass(panel, "brief-fold");
const rows = withClass(view, "queue-row");
const result = {
  groups: withClass(view, "queue-group").map(g => textsOf(g)),
  first: rows[0].getAttribute("href"), selected: rows[0].getAttribute("aria-current"),
  hidden: hosts.window.hidden, headings: headings(panel, "H2"),
  findings: withClass(panel, "queue-found").map(n => textsOf(n)),
  closed: folds.every(f => !f.open), actions: folds.map(f => withClass(f, "brief-title")[0].textContent),
  commands: folds.map(f => codes(f))
};
mod.draw(at("#waiting-review~" + attention.review[0].run));
const review = withClass(view, "detail")[0];
result.review = [withClass(review, "queue-action")[0].children[0].textContent,
                 withClass(review, "brief-fold").map(f => codes(f))];
emit(result);
""")
    a = _fixture("attention.json")
    cred, review = a["credential_findings"][0], a["review"][0]
    assert out["groups"] == [["Only you", "1"], ["For the Controller", "7"], ["For information", "1"]]
    assert out["first"] == "#waiting-credential~" + cred["run"] and out["selected"] == "true"
    assert out["hidden"] and out["headings"] == ["Check 2 credential findings"]
    assert out["findings"][0] == ["1", "an assignment of a secret at config/settings.py line 12"]
    assert out["closed"] and out["actions"] == ["Clear and merge", "Other options", "Run details"]
    assert out["commands"] == [[cred["command"]], [cred["abandon_command"]], []]
    assert out["review"] == ["For the Controller", [[review["controller_command"]],
                                                    [review["waiver_command"], review["abandon_command"]], []]]


def test_the_queue_project_filter_keeps_the_run_and_open_details_until_another_project_is_chosen():
    out = node_view(FAKE_DOM + r"""
const docs = copy(ALL);
docs.attention.review[0].project = "/work/reports";
const route = "#waiting-review~" + docs.attention.review[0].run;
globalThis.location = {hash:route};
mod.draw(at(route, docs));
const view = hosts.view;
const pick = () => withClass(view, "window-pick")[0].children[0];
function choose(value) {
  const select = pick();
  select.value = value;
  select.listeners.change[0]();
}
const fold = () => withClass(view, "brief-fold")[0];
fold().open = true;
choose("reports");
mod.draw(at(route, docs, null, "2026-09-24T22:00:00+00:00"));
const filtered = [pick().value, withClass(view, "queue-row").length, fold().open, location.hash === route];
choose("This machine");
mod.draw(at(location.hash, docs));
const machine = [location.hash, pick().value, codes(view), !!fold().open];
mod.draw(at("#waiting-question~" + docs.attention.asking[0].run + "~1", docs));
const linked = [pick().value, withClass(view, "queue-row").length, codes(view)];
emit({filtered, machine, linked});
""")
    a = _fixture("attention.json")
    assert out["filtered"] == ["reports", 1, True, True]
    assert out["machine"] == ["#waiting-skills", "This machine", [a["skills"]["command"]], False]
    assert out["linked"] == ["", 9, [a["asking"][0]["command"]]]


def test_a_missing_queue_item_has_no_substitute_commands_and_unread_runs_never_mean_all_clear():
    out = node_view(FAKE_DOM + r"""
mod.draw(at("#waiting-review~20260924T000000-aaaaaa"));
const v = hosts.view;
const missing = [withClass(v, "notice").length, codes(v), withClass(v, "is-selected").length];
const docs = {runs:{runs:[], unreadable:["20260924T000000-aaaaaa"]}, attention:{}, report, disk};
mod.draw(at("#waiting", docs));
const partial = [withClass(v, "queue-counts")[0].textContent, headings(v, "H2")];
docs.runs.unreadable = [];
mod.draw(at("#waiting", docs));
emit({missing, partial, clear: headings(v, "H2")});
""")
    assert out["missing"] == [1, [], 0]
    assert out["partial"] == ["Incomplete records", ["Queue status incomplete"]]
    assert out["clear"] == ["Nothing waiting"]


def test_the_queue_preserves_unscanned_paths_and_long_questions_with_their_own_commands():
    out = node_view(FAKE_DOM + r"""
const docs = copy(ALL);
const finding = docs.attention.credential_findings[0];
finding.findings = [{number: 1, said: "1. src/Parser.py could not be scanned (too large)"}];
mod.draw(at("#waiting", docs));
const view = hosts.view;
const path = textsOf(withClass(view, "queue-found")[0]);
const q = docs.attention.asking[1];
mod.draw(at("#waiting-question~" + q.run + "~" + q.number, docs));
const folds = withClass(view, "brief-fold");
emit({path, quote: headings(folds[0], "BLOCKQUOTE"), action: withClass(view, "queue-next")[0].textContent,
      title: withClass(folds[1], "brief-title")[0].textContent, command: codes(folds[1])});
""")
    question = _fixture("attention.json")["asking"][1]
    assert out["path"] == ["1", "src/Parser.py could not be scanned (too large)"]
    assert out["quote"] == [question["question"]]
    assert "ended" in out["action"]
    assert out["title"] == "Continue with an answer" and out["command"] == [question["command"]]


def test_the_waiting_queue_holds_every_entry_in_the_documents_order():
    out = node_view(r"""
emit(at("#waiting").page.items.map(i => [i.kind, i.run]));
""")
    assert out == [
        ["question", "20260924T201500-ab12cd"], ["question", "20260924T140000-ee00ff"],
        ["credential", "20260924T190000-00aa11"], ["credential", "20260924T185000-00bb22"],
        ["review", "20260924T180000-11bb22"], ["review", "20260924T175000-11cc33"],
        ["moved", "20260924T170000-22cc33"], ["overlap", None], ["skills", None],
    ]


def test_every_command_says_whose_it_is_as_its_entry_says():
    """Contract C: whose it is on the answer, branch-moved and skills commands, and the abandon command
    beside a credential finding. Clearing a finding and waiving a review are the user's, in person."""
    out = node_view(r"""
const keys = at("#waiting").page.items.map(i => i.key);
const got = {};
for (const key of keys) {
  for (const c of at("#waiting-" + key).page.detail.commands) got[c.text] = [c.whose, c.label];
}
const bare = copy(attention);
for (const e of bare.asking) delete e.whose;
for (const e of bare.branch_moved) delete e.whose;
delete bare.skills.whose;
for (const e of bare.credential_findings) delete e.abandon_command;
const unlabelled = {};
for (const key of keys) {
  for (const c of at("#waiting-" + key, {runs, attention: bare, report, disk}).page.detail.commands) {
    unlabelled[c.text] = c.whose;
  }
}
emit({got, unlabelled});
""")
    got, unlabelled = out["got"], out["unlabelled"]
    clear = ('routemark merge --run 20260924T190000-00aa11 --clear-credential 1:"$WHY_NOT_A_CREDENTIAL_1" '
             '--clear-credential 2:"$WHY_NOT_A_CREDENTIAL_2" --cleared-by "$YOUR_NAME" '
             "--tree 3f2c9d0e1a2b3c4d5e6f708192a3b4c5d6e7f809")
    waive = 'routemark merge --run 20260924T180000-11bb22 --waive-review --waived-by "$YOUR_NAME" --reason "$WHY"'
    answer = 'routemark answer --run 20260924T201500-ab12cd --question 1 --answer "$ANSWER_FILE"'
    assert got[clear] == ["person", "Yours, in person, in a terminal of your own"]
    assert got[waive][0] == "person"
    assert got["routemark abandon --run 20260924T190000-00aa11"] == ["controller", "The Controller's: let it go"]
    assert got["routemark abandon --run 20260924T185000-00bb22"][0] == "controller"
    assert got["routemark judge --run 20260924T185000-00bb22"][0] == "controller"
    assert got[answer][0] == "controller"
    assert got["routemark merge --run 20260924T170000-22cc33"][0] == "controller"
    assert got["routemark skills install"][0] == "controller"
    # Where the entry does not say, the page does not guess: the command is shown unlabelled.
    assert unlabelled[answer] is None
    assert unlabelled["routemark merge --run 20260924T170000-22cc33"] is None
    assert unlabelled["routemark skills install"] is None
    assert "routemark abandon --run 20260924T190000-00aa11" not in unlabelled
    assert unlabelled[clear] == "person", "the credential entry's own whose is still read"


def test_a_credential_finding_says_which_tree_and_never_the_value():
    """A9: after the branch moved, the plain merge is the Controller's, never "yours, in person"."""
    out = node_view(r"""
const one = [{number: 1, said: "1. an assignment of a secret at config/settings.py line 12"}];
function entry(run, facts) {
  return Object.assign({run, project: "/p", judged: "2026-09-24T19:20:00+00:00", tree: "3f".repeat(20),
                        on: "judged", onto: null, branch_moved: false, findings: one}, facts);
}
const a = copy(attention);
a.asking = []; a.review = []; a.branch_moved = []; a.skills = null;
a.credential_findings = [
  entry("moved", {branch_moved: true, command: "routemark merge --run moved", whose: "the Controller's"}),
  entry("cannot-tell", {branch_moved: null, command: "routemark merge --run cannot-tell", whose: "the Controller's"}),
  entry("combined", {on: "combined", onto: "c0".repeat(20), branch_moved: true, tree: "e3".repeat(20),
                     command: "routemark merge --run combined --clear-credential x --tree " + "e3".repeat(20),
                     whose: "you, in person"}),
  entry("still", {command: "routemark merge --run still --clear-credential x --tree y", whose: "you, in person"}),
  entry("unsaid", {command: "routemark merge --run unsaid --clear-credential x --tree y"})
];
const out = {};
for (const run of ["moved", "cannot-tell", "combined", "still", "unsaid"]) {
  const d = at("#waiting-credential~" + run, {runs, attention: a, report, disk}).page.detail;
  out[run] = {facts: d.facts, findings: d.findings, whose: d.commands.map(c => c.whose), notes: d.notes};
}
emit(out);
""")
    assert out["moved"]["whose"] == ["controller"]
    assert out["cannot-tell"]["whose"] == ["controller"]
    assert out["combined"]["whose"] == ["person"]
    assert out["unsaid"]["whose"] == [None], "the page worked out whose it is from the entry's shape"
    assert any("judged tree" in f and "moved" in f for f in out["moved"]["facts"])
    assert any("could not be read" in f for f in out["cannot-tell"]["facts"])
    assert any("c0" * 20 in f and "e3" * 20 in f and "combined tree" in f for f in out["combined"]["facts"])
    assert any("has not moved" in f for f in out["still"]["facts"])
    for run in ("moved", "cannot-tell", "combined", "still"):
        assert out[run]["findings"] == [{"number": 1, "where": "1. an assignment of a secret at config/settings.py line 12",
                                         "what": None}], run
        assert "The value itself is never shown." in out[run]["notes"], run


def test_a_question_is_quoted_whole_as_written_and_says_its_run_ended_and_its_cut():
    """B8: a question whose run has ended was not said so, and "(cut)" did not give the size the CLI gives."""
    attention = _fixture("attention.json")
    out = node_view(r"""
const keys = at("#waiting").page.items.filter(i => i.kind === "question").map(i => i.key);
emit(keys.map(k => ({detail: at("#waiting-" + k).page.detail,
                     item: at("#waiting").page.items.filter(i => i.key === k)[0]})));
""")
    live, ended = out
    assert live["detail"]["quote"] == {"text": attention["asking"][0]["question"].replace("\\n", "\n"), "cut": None}
    # The founder's words, agreed 2026-10-09, in place of "The delegate is
    # waiting.": a real run that day stopped waiting for its answer four minutes after it asked,
    # and went on. Held once in the page (`MAY_STILL_BE_WAITING`), and said in both places.
    may_still = "The run is still going; the delegate may still be waiting for the answer."
    assert live["item"]["state"] == may_still
    assert live["detail"]["notes"] == [may_still + " The command gives it the answer from a file."]
    # The fact line stops at when it was asked: whether the run is going or has ended is said once,
    # by the note under it (the founder, 2026-10-09: the view said "The run is still going." twice).
    assert live["detail"]["facts"][0] == "Run 20260924T201500-ab12cd, through opencode, asked today, 20:31."
    # A question on a run that has ended is said as it was.
    assert ended["item"]["state"] == "The run has ended; nobody is waiting for the answer."
    assert ended["detail"]["notes"] == ["The run ended with this question unanswered. The command carries the work "
                                        "on, with the answer as its instruction."]
    assert ended["detail"]["facts"][0] == "Run 20260924T140000-ee00ff, through opencode, asked today, 14:20."
    assert ended["detail"]["quote"]["cut"] == f"(longer than {asks.CAP // 1024} KiB, so cut)"
    assert ended["detail"]["quote"]["text"] == attention["asking"][1]["question"]


def test_an_empty_question_is_said_as_empty_never_as_a_quoted_nothing():
    """F37: an empty question file is still being written, or a write that failed."""
    out = node_view(r"""
const a = copy(attention);
a.asking = [{run: "20260925T100000-aa11bb", project: "/p", harness: "opencode", number: 3, at: NOW, question: null,
             empty: true, cut: false, run_ended: false, command: "routemark answer --run 20260925T100000-aa11bb --question 3"}];
const r = copy(runs);
r.runs[0].waiting = [1, 3];
r.runs[0].waiting_empty = [3];
const docs = {runs: r, attention: a, report, disk};
emit({detail: at("#waiting-question~20260925T100000-aa11bb~3", docs).page.detail,
      running: at("#runs", docs).page.running.rows[0].asked});
""")
    said = "Question 3's file is there and empty: still being written, or a write that failed."
    assert said in out["detail"]["notes"]
    assert out["detail"]["quote"] is None
    assert out["running"] == ["It asked question 1 and it has no answer yet.", said + " It has no answer yet."]


def test_nothing_is_waiting_is_said_only_once_both_documents_have_answered_and_nothing_went_unread():
    """B6-B7 and C3: said before `/api/runs` had answered, and when part of `/api/attention` was unread."""
    out = node_view(r"""
const empty = {now: NOW, asking: [], credential_findings: [], review: [], branch_moved: [], skills: null,
               finished: [], finished_more: 0, failures_by_project: [], used: [], could_not_say: []};
const noRuns = {runs: [], unreadable: [], live_together: []};
const unread = Object.assign(copy(empty), {could_not_say: ["The skills copy could not be read."]});
function said(docs) {
  const o = at("#overview", docs).page;
  const w = at("#waiting", docs).page;
  return {tile: o.tiles.waiting.empty || null, loaded: o.tiles.waiting.loaded, panel: o.waiting.empty,
          unsaid: o.waiting.unsaid, page: w.empty, lead: o.waiting.lead};
}
emit({before: said({runs: null, attention: empty, report, disk}),
      both: said({runs: noRuns, attention: empty, report, disk}),
      unread: said({runs: noRuns, attention: unread, report, disk})});
""")
    nothing = "Nothing is waiting on you."
    assert out["before"]["loaded"] is False and out["before"]["tile"] is None
    assert out["before"]["panel"] is None and out["before"]["page"] is None
    assert out["both"] == {"tile": nothing, "loaded": True, "panel": nothing, "unsaid": [], "page": nothing,
                           "lead": None}
    assert out["unread"]["tile"] == "Some records could not be read."
    assert out["unread"]["panel"] is None and out["unread"]["page"] is None
    assert out["unread"]["unsaid"] == ["The skills copy could not be read."]


def test_overview_leads_with_a_personal_action_and_keeps_the_queue_order():
    """The summary leads with a personal action even when it comes after the first four items."""
    out = node_view(r"""
const page = at("#overview").page;
const many = copy(ALL);
many.attention.asking = many.attention.asking.concat(many.attention.asking);
const controller = copy(ALL);
controller.attention.credential_findings = [];
emit({count: page.tiles.waiting.count, lead: page.waiting.lead, panel: page.waiting.items.map(i => i.run),
      more: page.waiting.more, queue: at("#waiting").page.items.length,
      later: at("#overview", many).page.waiting.lead, other: at("#overview", controller).page.waiting.lead});
""")
    assert out["count"] == 9
    assert out["lead"]["owner"] == "person" and out["lead"]["pill"] == "Credential"
    assert out["later"]["href"] == out["lead"]["href"]
    assert out["other"]["pill"] == "Question" and out["other"]["owner"] == "controller"
    # The overview's panel lists the first four in the documents' order; the queue lists every one.
    assert out["panel"] == ["20260924T201500-ab12cd", "20260924T140000-ee00ff", "20260924T190000-00aa11",
                            "20260924T185000-00bb22"]
    assert out["more"] == 5
    assert out["queue"] == 9


# ---------------------------------------------------------------- running now


def test_a_running_run_shows_its_task_name_and_routemarks_own_finishing():
    """Contract B: `runs[].kind` (the page showed the run id) and `runs[].finishing` (b10's row 5)."""
    runs_doc = _fixture("runs.json")
    out = node_view(r"""
const bare = copy(runs);
for (const r of bare.runs) { delete r.kind; delete r.finishing; }
emit({rows: at("#runs").page.running.rows, bare: at("#runs", {runs: bare, attention, report, disk}).page.running.rows});
""")
    first, second = out["rows"]
    assert first["task"] == "models refactor"
    assert first["finishing"] is None and first["stage"] == "asked"
    assert second["task"] is None, "no task name recorded: the page shows the run id and invents none"
    assert second["finishing"] == runs_doc["runs"][1]["finishing"]
    assert second["stage"] == "finishing"
    assert [r["task"] for r in out["bare"]] == [None, None]
    assert [r["finishing"] for r in out["bare"]] == [None, None]
    assert out["bare"][1]["stage"] == "working"


def test_running_rows_state_each_fact_as_runs_py_does():
    out = node_view(r"""
function run(id, seconds, alive) {
  return {run: id, project: "/p", controller: "c", direct: false, harness: "h", provider: "pr", model: "m",
          started: "2026-09-24T20:00:00+00:00", since_last_said: seconds, alive: alive, after: null, waiting: []};
}
const direct = {run: "d1", project: "/p", controller: "claude-code", direct: true, harness: null, provider: null,
                model: null, started: null, since_last_said: null, alive: null, after: null, waiting: []};
const waitingOn = Object.assign(run("w", 10, "alive"), {waiting_on: {seconds: 125, directory: "/Users/me/p",
                                                                      interpreter: "/usr/bin/python3"}});
const r = {runs: [run("s", 42.5, "alive"), run("m", 450, "not alive"), run("h", 8100, "alive"),
                  run("none", null, "cannot tell"), direct, waitingOn], unreadable: ["20260924T100000-dead00"],
           live_together: []};
const page = at("#runs", {runs: r, attention, report, disk}).page;
emit({rows: page.running.rows, unreadable: page.running.unreadable, count: page.running.count});
""")
    rows = {row["run"]: row for row in out["rows"]}
    assert rows["s"]["said"] == "It last said something 42s ago."
    assert rows["m"]["said"] == "It last said something 8 min ago."
    assert rows["h"]["said"] == "It last said something 2.2 hours ago."
    assert rows["none"]["said"] == "It has said nothing yet."
    assert rows["m"]["alive"] == "Its process is not alive."
    assert rows["none"]["alive"] == "Whether its process is still going: cannot tell (this machine would not say)."
    assert rows["d1"]["said"] == "Work the Controller is doing itself: no harness, no private copy, no process to watch."
    assert rows["d1"]["delegate"] is None
    assert rows["w"]["waitingOn"].startswith("Routemark's launcher has been waiting 2 min to read /Users/me/p.")
    assert out["unreadable"] == ["The record of run 20260924T100000-dead00 could not be read."]
    assert out["count"] == "6 running"


def test_the_stop_command_is_offered_only_for_a_run_whose_process_is_alive():
    out = node_view(r"""
emit({alive: at("#run-20260924T201500-ab12cd").page.stop, cannot: at("#run-20260924T202000-cd34ef").page.stop});
""")
    assert out["alive"]["text"] == "routemark stop --run 20260924T201500-ab12cd"
    assert out["cannot"] is None


# ---------------------------------------------------------------- finished since you last looked


def test_first_visit_shows_the_ten_newest_and_counts_the_rest():
    out = node_view(r"""
const f = at("#overview").page.finished;
emit({mode: f.mode, runs: f.rows.map(r => r.run), more: f.more, sub: f.sub});
""")
    assert out["mode"] == "never"
    assert out["runs"][0] == "20260924T160000-33dd44"
    assert out["runs"][9] == "20260924T120000-bb2233"
    assert len(out["runs"]) == 10
    assert out["more"] == 5  # 13 held less the 10 shown, plus finished_more 2


def test_nothing_newer_says_so_then_shows_the_newest():
    out = node_view(r"""
const f = at("#overview", ALL, "2026-09-25T00:00:00Z").page.finished;
emit({mode: f.mode, first: f.rows[0].run, sub: f.sub, more: f.more, count: f.count});
""")
    assert out["mode"] == "none-since"
    assert out["sub"].startswith("Nothing has finished since you last looked")
    assert out["first"] == "20260924T160000-33dd44"
    assert out["more"] == 5


def test_some_newer_shows_only_those_and_a_same_second_finish_is_among_them():
    """C6: a run that finished in the same second as the page last looked is new since you looked (>=)."""
    out = node_view(r"""
const f = at("#overview", ALL, "2026-09-24T16:00:00.000Z").page.finished;
emit({mode: f.mode, runs: f.rows.map(r => r.run), more: f.more});
""")
    assert out["mode"] == "since"
    assert out["runs"] == ["20260924T160000-33dd44", "20260924T155000-33ee55", "20260924T154000-44ff66",
                           "20260924T153000-55aa77", "20260924T152000-66bb88"]
    assert out["more"] == 0


def test_times_are_compared_as_times_and_a_time_without_an_offset_is_never_new():
    """B13: a time without an offset was read as the browser's local time."""
    out = node_view(r"""
function entry(run, at) {
  return {run, project: "/p", controller: "c", harness: "h", provider: "p", model: "m", what: "merged", at, by: null,
          exit_code: 0, did_work: true, failed: false, whose: null, why: null, attributed_by: null,
          carried_on_by: null, next: null};
}
const a = copy(attention);
a.finished = [entry("newer", "2026-09-24T17:00:00-02:00"), entry("older", "2026-09-24T17:00:00+02:00"),
              entry("local", "2026-09-24T23:00:00")];
a.finished_more = 0;
const f = at("#overview", {runs, attention: a, report, disk}, "2026-09-24T16:00:00Z").page.finished;
emit({runs: f.rows.map(r => r.run), at: at("#runs", {runs, attention: a, report, disk}).page.finished.rows[2].at});
""")
    assert out["runs"] == ["newer"]
    assert out["at"] == "2026-09-24T23:00:00", "an unreadable time is shown as sent"


def test_all_newer_counts_what_the_document_did_not_list():
    out = node_view(r"""
function entry(run, at) {
  return {run, project: "/p", controller: "c", harness: "h", provider: "p", model: "m", what: "merged", at, by: null,
          exit_code: 0, did_work: true, failed: false, whose: null, why: null, attributed_by: null,
          carried_on_by: null, next: null};
}
const a = copy(attention);
a.finished = [entry("newest", "2026-09-24T20:00:00+00:00"), entry("newer", "2026-09-24T19:00:00+00:00")];
a.finished_more = 3;
const f = at("#overview", {runs, attention: a, report, disk}, "2026-09-24T16:00:00Z").page.finished;
emit({runs: f.rows.map(r => r.run), more: f.more, count: f.count});
""")
    assert out == {"runs": ["newest", "newer"], "more": 3, "count": "5 finished"}


def test_a_finished_row_says_whose_a_failure_was_as_the_controller_attributed_it():
    """F11: a reason that ends in a full stop is not given a second."""
    out = node_view(r"""
const rows = at("#runs").page.finished.rows;
const a = copy(attention);
a.finished = [Object.assign(copy(attention.finished[1]), {why: "it reached outside its copy."})];
emit({rows: rows.slice(0, 6), stop: at("#runs", {runs, attention: a, report, disk}).page.finished.rows[0].failure,
      next: ["#run-20260924T154000-44ff66", "#run-20260924T153000-55aa77", "#run-20260924T160000-33dd44"]
            .map(r => at(r).page.route.end.command)});
""")
    merged, abandoned, stopped, unattributed, _, interrupted = out["rows"]
    assert merged["pill"] == {"tone": "merged", "label": "Merged"}
    assert abandoned["failure"]["owner"] == "The delegate's"
    assert abandoned["failure"]["text"] == "it reached outside its copy"
    assert abandoned["failure"]["by"] == "claude-code"
    assert stopped["by"] == "By round 4 dogfood agent"
    assert unattributed["failure"]["whose"] == "unattributed"
    # What comes next for a finished run is on its own view, as Routemark printed it.
    assert [row["hasNext"] for row in (merged, stopped, unattributed)] == [False, True, True]
    stopped_next, unattributed_next, merged_next = out["next"]
    assert stopped_next["text"] == ("routemark delegate --project /private/tmp/rm-demo/proj --after "
                                    '20260924T154000-44ff66 --instruction "$INSTRUCTION_FILE"')
    assert unattributed_next["text"] == "routemark judge --run 20260924T153000-55aa77"
    assert merged_next is None
    assert interrupted["by"] == "By SIGINT"
    assert out["stop"]["text"] == "it reached outside its copy"


# ---------------------------------------------------------------- one run: its own document (contract A)


def test_the_run_view_draws_each_attempt_from_the_run_document():
    doc = _fixture("run.json")
    out = node_view(r"""
const docs = Object.assign({run: {"20260924T013743-c1d64d": runDoc}}, ALL);
emit(at("#run-20260924T013743-c1d64d", docs).page);
""")
    assert out["title"] == "same-line pair demo" and out["isKind"] is True
    assert out["status"]["label"] == "Merged" and out["route"]["end"]["at"] == "today, 01:52"
    assert out["route"]["note"] is None
    facts = {f["label"]: f for f in out["facts"]}
    assert facts["Delegate"]["value"] == "k3"
    assert facts["Delegate"]["sub"] == "kimi-code-plan-global, through opencode"
    assert facts["Controller"]["value"] == "claude-code"
    assert facts["Attempts"]["value"] == "2" and facts["Attempts"]["squares"] == ["failed", "merged"]
    # The sweep, item 2 (the founder: "not very clear"): what the delegate spent on this task, and that it is
    # its harness's own count. The Controller's estimate is on the document and not shown (his 6b A).
    assert facts["The delegate spent on this task"]["value"] == "75k"
    assert facts["The delegate spent on this task"]["sub"] == "Tokens, as the delegate's own harness counted them."
    assert "approximate" not in facts["The delegate spent on this task"]["sub"]
    assert "Controller's estimate" not in facts and not any("estimate" in f["sub"].lower() for f in out["facts"])
    first, second = out["route"]["legs"]
    assert [s["kind"] for s in first["stops"]] == ["started", "asked", "asked", "asked", "asked", "ended", "judged",
                                                   "reviewed"]
    assert [s["text"] for s in first["stops"]] == [
        "Started", "Asked permission: bash", "Asked question 1", "Question 1 answered", "Asked question 2",
        "Ended, exit code 0", "Judged: 1 of 2 checks passed; the credential scan had 1 finding",
        "Reviewed by claude-opus-5-5 through claude-code"]
    assert second["stops"][0]["text"] == "Carried on from attempt 1"
    assert first["checks"] == [{"name": "pytest -q", "said": "exit code 1", "passed": False},
                               {"name": "ruff check <img src=x onerror=alert(3)>", "said": "exit code 0", "passed": True}]
    assert {"label": "work", "value": "did work"} in first["facts"]
    assert {"label": "steps", "value": "21"} in first["facts"]
    assert first["verdict"] == {"tone": "failed", "label": "Review: fail", "by": "claude-opus-5-5 through claude-code \u00b7\u2009 3 findings"}
    assert second["verdict"]["label"] == "Review: pass with findings"
    assert first["why"]["owner"] == "The delegate's" and first["why"]["text"] == "it changed the second line as well as the first"
    assert second["why"] is None and second["shape"] == "Resumed its session"
    assert out["route"]["end"]["commit"] == "62d5c2b" and out["route"]["end"]["branch"] == "main"
    assert out["route"]["end"]["lines"] == ["2 findings of the review accepted at merge"]
    rows = out["spend"]["rows"]
    assert rows[0]["label"] == "38k · cache reads 402k"
    assert rows[0]["usage"] == "input 36,900 · output 1,250 · reasoning 60"
    assert [c["text"] for c in out["commands"]] == ["routemark progress --run 20260924T013743-c1d64d",
                                                    doc["read_command"], "routemark report --json"]
    assert out["unsaid"] == doc["could_not_say"]


def test_the_selected_attempt_has_its_own_result_and_a_link_to_the_later_merge():
    out = node_view(FAKE_DOM + r"""
const doc = copy(runDoc);
doc.could_not_say = [];
const [first, last] = doc.attempts.map(a => a.run);
function show(id) {
  mod.draw(at("#run-" + id, {...ALL, run: {[id]: {...doc, run: id}}}));
  const host = hosts.view;
  const top = withClass(host, "attempt-top")[0];
  const folds = host.querySelectorAll("[data-open]");
  const more = withClass(top, "attempt-next")[0];
  return {status: withClass(top, "pill")[0].textContent, crumbs: textsOf(withClass(top, "crumbs")[0]),
          context: withClass(top, "attempt-context")[0].textContent, next: more && more.getAttribute("href"),
          metrics: withClass(top, "attempt-cell").map(textsOf), history: textsOf(withClass(host, "attempt-history")[0]),
          commands: codes(top), details: codes(withClass(host, "attempt-detail")[0]),
          selected: withClass(host, "attempt-leg").map(n => n.getAttribute("href")),
          open: folds.some(n => n.open), hidden: hosts.window.hidden, labels: withClass(host, "brief-title").map(textsOf)};
}
emit({first: show(first), last: show(last), ids: [first, last]});
""")
    first, last = out["first"], out["last"]
    assert first["status"] == "Sent back" and first["crumbs"][-1] == "Attempt 1 of 2"
    assert first["next"] == "#run-" + out["ids"][1] and "Merged" not in first["context"]
    assert first["selected"] == [None, first["next"]]
    assert first["metrics"][1:] == [["Checks passed", "1 of 2"], ["Review", "Fail"], ["Working time", "5 min 52 s"]]
    assert last["status"] == "Merged" and last["crumbs"][-1] == "Attempt 2 of 2"
    assert "2 review findings accepted at merge" in last["context"] and "next" not in last
    assert last["selected"] == ["#run-" + out["ids"][0], None]
    assert last["metrics"][1:] == [["Checks passed", "2 of 2"], ["Review", "Pass with findings"],
                                   ["Working time", "6 min 42 s"]]
    for view in (first, last):
        assert "12 min 34 s working" in "".join(view["history"]) and "75k delegate tokens" in "".join(view["history"])
        assert view["hidden"] and not view["open"] and not view["commands"]
        assert ["Run evidence"] in view["labels"] and ["Full timeline"] in view["labels"]
        assert "routemark report --json" in view["details"]


def test_run_detail_leads_to_its_queue_item_and_only_offers_stop_for_a_live_process():
    out = node_view(FAKE_DOM + r"""
function show(id) {
  mod.draw(at("#run-" + id, {...ALL, run: {[id]: null}}));
  const host = hosts.view, link = withClass(host, "attempt-call")[0];
  return {action: link && link.getAttribute("href"), title: link && link.textContent,
          history: withClass(host, "attempt-history").length, cmds: codes(host),
          cells: withClass(host, "attempt-cell").map(textsOf)};
}
emit({live: show(runs.runs[0].run), unsure: show(runs.runs[1].run), waiting: show(attention.review[0].run)});
""")
    live, unsure, waiting = out["live"], out["unsure"], out["waiting"]
    assert live["action"] == "#waiting-question~20260924T201500-ab12cd~1" and "Open question" in live["title"]
    assert ["Last output", "42s ago"] in live["cells"]
    assert live["cmds"].count("routemark stop --run 20260924T201500-ab12cd") == 1
    assert not any("routemark stop" in cmd for cmd in unsure["cmds"])
    assert waiting["action"] == "#waiting-review~20260924T180000-11bb22" and "Open review" in waiting["title"]
    assert "routemark progress --run 20260924T180000-11bb22" in waiting["cmds"]
    assert not live["history"] and not waiting["history"]


def test_run_detail_does_not_borrow_a_previous_judgement_or_count_missing_time_as_zero():
    out = node_view(FAKE_DOM + r"""
const doc = copy(runDoc);
doc.could_not_say = [];
doc.merge = null;
const id = doc.run;
Object.assign(doc.attempts[1], {review: null, judged: null, seconds: null, steps: null});
mod.draw(at("#run-" + id, {...ALL, run: {[id]: doc}}));
emit({cells: withClass(hosts.view, "attempt-cell").map(textsOf),
      history: withClass(hosts.view, "attempt-history")[0].textContent,
      checks: withClass(hosts.view, "attempt-check").length,
      time: withClass(hosts.view, "fact").find(n => n.textContent.startsWith("Working time")).textContent});
""")
    assert ["Checks", "Not judged"] in out["cells"] and not out["checks"]
    assert not any(label in ("Working time", "Checks passed") for label, _ in out["cells"])
    assert "working" not in out["history"] and out["time"] == "Working time—Step count unavailable"


def test_only_a_judged_attempts_checks_are_a_result_on_the_run_view():
    """Codex finding 3: an attempt not yet judged carries an empty `checks`; that is no result, and never
    "0 of 0" or "passed on every attempt"."""
    out = node_view(r"""
const id = "20260924T013743-c1d64d";
function passing(a) { a.checks.forEach(c => { c.exit_code = 0; }); return a; }
function running(a) { a.judged = null; a.checks = []; a.ended = null; a.exit_code = null; a.review = null;
                      a.credential_findings = null; return a; }
function view(change) {
  const doc = copy(runDoc); change(doc.attempts);
  const page = at("#run-" + id, Object.assign({run: {[id]: doc}}, ALL)).page;
  const checks = page.facts.filter(f => f.label === "Checks")[0];
  return {value: checks.value, sub: checks.sub, legs: page.route.legs.map(l => [l.checks, l.facts])};
}
emit({
  asIs: view(() => {}),
  secondRunning: view(a => { passing(a[0]); running(a[1]); }),
  firstFailedSecondRunning: view(a => { running(a[1]); }),
  bothPassed: view(a => { passing(a[0]); }),
  noneJudged: view(a => { running(a[0]); running(a[1]); }),
  twoPassedThirdRunning: view(a => { passing(a[0]); const third = running(copy(a[1])); third.run = "20260924T020000-000003";
                                     third.after = a[1].run; a.push(third); }),
  unjudgedWithChecks: view(a => { a[1].judged = null; }),
});
""")
    assert out["asIs"] == {"value": "2 of 2", "sub": "on the last attempt", "legs": out["asIs"]["legs"]}
    assert out["secondRunning"]["value"] == "2 of 2"
    assert out["secondRunning"]["sub"] == "on attempt 1, the latest judged"
    assert out["firstFailedSecondRunning"]["value"] == "1 of 2"
    assert out["firstFailedSecondRunning"]["sub"] == "on attempt 1, the latest judged"
    assert out["bothPassed"]["value"] == "2 of 2"
    assert out["bothPassed"]["sub"] == "passed on every attempt"
    assert out["noneJudged"]["value"] == "—"
    assert out["noneJudged"]["sub"] == "no judged result yet"
    assert out["twoPassedThirdRunning"]["value"] == "2 of 2"
    assert out["twoPassedThirdRunning"]["sub"] == "on attempt 2, the latest judged; passed on every judged attempt"
    # A leg shows checks and a checks fact only for an attempt that was judged.
    checks, facts = out["unjudgedWithChecks"]["legs"][1]
    assert checks == [] and [f for f in facts if f["label"] == "checks"] == []
    assert out["unjudgedWithChecks"]["value"] == "1 of 2"
    assert out["unjudgedWithChecks"]["sub"] == "on attempt 1, the latest judged"


def test_a_run_document_that_does_not_hold_the_asked_run_is_not_used():
    out = node_view(r"""
const doc = copy(runDoc);
doc.attempts = doc.attempts.slice(0, 1);
doc.task_run = "20260924T000000-000000";
const docs = Object.assign({run: {"20260924T013743-c1d64d": doc}}, ALL);
emit(at("#run-20260924T013743-c1d64d", docs).page.route);
""")
    assert out["note"] is not None


def test_a_run_the_console_has_no_document_for_says_so_and_shows_what_the_other_documents_say():
    """A 404 from `/api/run/<id>`, or no answer, is said plainly on the run view, never as the console ending."""
    out = node_view(r"""
const id = "20260924T151000-77cc99";
function page(state) {
  const run = {}; if (state !== "missing-key") run[id] = state;
  return at("#run-" + id, Object.assign({run}, ALL)).page;
}
emit({none: page(null), failed: page(false), asking: page(undefined), unknown: page("missing-key")});
""")
    none = out["none"]
    assert none["route"]["note"] == ("The console has no document for this run: it answered that there is no such "
                                     "run. What follows is what the other documents say.")
    assert out["failed"]["route"]["note"] == ("The console did not give this run's own document. What follows is "
                                              "what the other documents say.")
    assert out["asking"]["route"]["note"] == "Asking the console for this run's own document…"
    assert out["unknown"]["route"]["note"] == out["asking"]["route"]["note"]
    assert [leg["run"] for leg in none["route"]["legs"]] == ["20260924T151000-77cc99", "20260924T155500-88dd00"]


def test_a_run_nobody_knows_is_not_found():
    out = node_view(r"""
emit(at("#run-20260924T999999-000000", Object.assign({run: {"20260924T999999-000000": null}}, ALL)).page);
""")
    assert out["kind"] == "missing"
    assert out["words"] == "No run 20260924T999999-000000 is in the records the console reads."


# ---------------------------------------------------------------- projects, delegates, this machine


def test_projects_keep_the_documents_order_and_an_absent_figure_is_not_zero():
    out = node_view(r"""
emit({rows: at("#projects").page.table.rows, failures: at("#projects", {runs, attention, report: reportF, disk}).page.table.rows});
""")
    assert [r["path"] for r in out["rows"]] == [
        "/private/tmp/rm-r23-fan/proj", "/private/tmp/rm-demo/proj",
        "/Users/someone/Production/routemark/.claude/worktrees/wf_2abede9c-a4e-2"]
    assert out["rows"][0]["moved"] == "247k" and out["rows"][0]["label"] == "4 of 4 merged"
    assert out["rows"][2]["disk"] == "112.9 MB"
    first = [r for r in out["failures"] if r["path"].endswith("wf_6e5bdec3-bc5-2")][0]
    assert first["moved"] == "—"


def test_a_projects_page_says_its_figures_and_whose_its_failures_were():
    out = node_view(r"""
emit({fan: at("#project-proj").page, demo: at("#project-proj~2").page});
""")
    fan, demo = out["fan"], out["demo"]
    assert fan["path"] == "/private/tmp/rm-r23-fan/proj"
    assert fan["tiles"]["tasks"] == {"figure": "4", "line": "All four merged"}
    # His 6b A: the tile's line says how many merged tasks the figure is over and whose count it is; the
    # Controller's estimate the document carries is not shown.
    assert fan["tiles"]["moved"]["line"] == "Over 4 merged tasks, as their harnesses counted them"
    assert demo["path"] == "/private/tmp/rm-demo/proj"
    assert demo["tiles"]["failed"]["figure"] == "4"
    assert [r["whose"] for r in demo["failures"]["rows"]][:2] == ["Delegate", "Not attributed"]
    assert demo["failures"]["rows"][0]["why"] == "it reached outside its copy"
    assert len(demo["waiting"]) > 0 and len(demo["running"]) == 2


def test_disk_room_is_said_in_its_units():
    out = node_view(r"""
const disk2 = [{project: "/gb", bytes: 2500000000, runs: 1}, {project: "/mb", bytes: 112901653, runs: 2},
               {project: "/kb", bytes: 1500, runs: 3}, {project: "/b", bytes: 900, runs: 4}];
emit(at("#machine", {runs: null, attention: null, report: null, disk: disk2}).page.disk.rows.map(r => [r.size, r.runs]));
""")
    assert out == [["2.5 GB", "1 run"], ["112.9 MB", "2 runs"], ["1.5 kB", "3 runs"], ["900 B", "4 runs"]]


def test_delegates_keep_the_order_rows_arrive_in_and_each_ones_kinds_under_it():
    """B3: `by_kind`, as `routemark report` says it under each delegate, never re-sorted."""
    out = node_view(r"""
const r2 = copy(report);
function row(model) {
  return {harness: "h", provider: "p", model, tasks: 1, merged: 1, abandoned: 0, set_aside: 0, in_flight: 0,
          attempts: 1, failed: 0, failed_by: {delegate: 0, routemark: 0, contract: 0, environment: 0, unattributed: 0},
          tokens_moved_to_delegate: 1, tokens_moved_to_delegate_tasks: 1, too_few_to_compare: false, by_kind: []};
}
r2.track_record.by_delegate = [row("zeta"), row("mike"), row("alpha")];
const r3 = copy(report);
const d = r3.track_record.by_delegate[0];
d.by_kind = [d.by_kind[1], d.by_kind[0]];
emit({order: at("#delegates", {runs: null, attention: null, report: r2, disk: null}).page.table.rows.map(r => r.model),
      kinds: at("#delegate-kimi-code-plan-global~k3").page.kinds.map(k => [k.kind, k.tooFew]),
      arrived: at("#delegate-kimi-code-plan-global~k3", {runs, attention, report: r3, disk}).page.kinds.map(k => k.kind),
      tooFew: at("#delegates", {runs, attention, report: reportF, disk}).page.table.rows.map(r => [r.tooFew, r.moved])});
""")
    assert out["order"] == ["p/zeta", "p/mike", "p/alpha"]
    assert out["kinds"] == [["fan-out demo", True], ["same-line pair demo", True]]
    assert out["arrived"] == ["same-line pair demo", "fan-out demo"]
    assert out["tooFew"] == [[True, "—"], [True, "—"]]


def test_narrowing_the_overview_to_one_delegate():
    out = node_view(r"""
emit({narrow: at("#overview~kimi-code-plan-global~k3").page.narrow,
      moved: at("#overview~kimi-code-plan-global~k3").page.tiles.moved.side,
      missing: at("#overview~nobody~none").page.narrow});
""")
    assert out["narrow"]["label"] == "Showing kimi-code-plan-global/k3 only"
    assert out["narrow"]["page"] == "delegate-kimi-code-plan-global~k3"
    assert out["moved"] == "on 4 merged tasks"
    assert out["missing"]["missing"] == "No delegate nobody~none is in the records the console reads."


def test_this_machine_says_what_it_used_its_reviewers_and_what_could_not_be_read():
    """The "Harnesses and models used" card went on 2026-10-07: the Delegates card holds what it held, here
    from the records alone, before the harnesses have answered."""
    attention = _fixture("attention.json")
    out = node_view(r"""
emit(at("#machine").page);
""")
    assert "used" not in out
    assert [(h["name"], q["name"] + "/" + m["model"], m["lastUsed"]) for h in out["delegates"]["lines"]
            for q in h["providers"] for m in q["models"]] == [
        ("opencode", "kimi-code-plan-global/k3", "today, 16:39"), ("opencode", "ollama-cloud/kimi-k3", "today, 15:29")]
    assert out["reviewers"]["rows"] == [{"harness": "claude-code", "model": "claude-opus-5-5", "reviews": 5,
                                         "rejected": 0, "adversarial": 0}]
    assert out["unsaid"] == attention["could_not_say"]
    assert out["skills"]["command"]["whose"] == "controller"


# ---------------------------------------------------------------- this machine: harnesses, providers, models


MACHINE_ASKING = ("Asking each harness for its version and the models it lists, and each Controller's command for "
                  "its version. This takes a few seconds; what the records say is shown meanwhile.")
MACHINE_FAILED = ("The console did not answer when asked what this machine's harnesses list and which versions "
                  "its Controllers' commands answer. What follows is what the records say. Reload the page to ask "
                  "again.")
LIMIT = "Desktop apps have their own versions. Routemark sees an app update after its next task."
CONTROLLER_CACHE = ("Cache reads averaged 1,200,000 per task across 3 tasks. "
                    "They cover each task’s full window and are excluded from fresh tokens.")


def _page(route: str, docs: str = "HELD"):
    return node_view(r"""emit(at("%s", %s).page);""" % (route, docs))


def test_the_delegates_page_gives_each_harness_its_version_its_logins_and_its_providers():
    """CON-1 as reworded on 2026-10-07: each harness with its version, the providers and models it lists and
    which of them were used here with their track record. Providers and models keep the harness's own order,
    in two groups: used here, then listed and never used here. Nothing is sorted by a figure."""
    machine = _fixture("machine.json")
    page = _page("#delegates")
    assert page["kind"] == "delegates"
    assert page["asked"] == {"state": "held", "said": None,
                             "at": "The harnesses and the Controllers' commands were asked today, 17:00."}
    opencode, prime = page["harnesses"]
    assert (opencode["name"], opencode["version"], opencode["executable"]) == (
        "opencode", "1.18.34", "/Users/someone/.local/bin/opencode")
    # Logins as the harness words them, one by one, and joined to no provider.
    assert opencode["logins"] == {"names": ["Ollama Cloud", "Nvidia", "Kimi For Coding (kimi.ai)"], "none": None}
    assert opencode["noVersion"] is None and opencode["unread"] is None and opencode["loginsUnread"] is None
    assert "problem" not in opencode and "problemCommand" not in opencode
    assert opencode["summary"] == "4 providers listed · 3 models used here · 4 tasks · 0 failed attempts · 1 sent back by review"
    # The harness lists opencode, ollama-cloud, kimi-code-plan-global, nvidia, in that order, and the records
    # give kimi-code-plan-global before ollama-cloud: the used group keeps the LIST's order.
    assert [(q["name"], q["used"], q["state"], q["counts"]) for q in opencode["providers"]] == [
        ("ollama-cloud", True, "used", "2 used · 3 listed"),
        ("kimi-code-plan-global", True, "used", "1 used · 2 listed"),
        ("opencode", False, "never used here", "2 listed"),
        ("nvidia", False, "never used here", "2 listed")]
    ollama, kimi, own, nvidia = opencode["providers"]
    assert ollama["models"] == [
        {"model": "kimi-k3", "lastUsed": "today, 15:29", "record": "No task of its is in the track record.",
         "href": "delegate-ollama-cloud~kimi-k3", "said": None},
        # A used model the list does not name: its line stays, with the server's sentence exactly as given.
        {"model": "qwen4-coder", "lastUsed": "20 Sep, 09:12", "record": "No task of its is in the track record.",
         "href": None, "said": machine["discover"]["used"][2]["said"]}]
    assert ollama["more"] == {"label": "2 more it lists, never used here", "names": ["glm-5.3", "glm-5.3-flash"]}
    assert kimi["models"] == [
        {"model": "k3", "lastUsed": "today, 16:39", "record": "4 tasks · 1.3 attempts per task · 0 failed attempts · 1 sent back by review",
         "href": "delegate-kimi-code-plan-global~k3", "said": None}]
    assert kimi["more"] == {"label": "1 more it lists, never used here", "names": ["k3-thinking"]}
    assert own["models"] == []
    assert own["more"] == {"label": "2 models it lists, never used here", "names": ["big-pickle", "grok-code"]}
    # The provider is the text before the FIRST slash, the model everything after it; a name shaped like
    # markup is a name.
    assert nvidia["more"]["names"] == ["meta/llama-4-maverick", "<img src=x onerror=alert(1)>"]
    assert len({q["key"] for h in page["harnesses"] for q in h["providers"]}) == 5, "each line has a key of its own"


def test_a_harness_whose_list_could_not_be_read_says_so_and_is_never_an_empty_list_or_a_zero():
    machine = _fixture("machine.json")
    page = _page("#delegates")
    prime = page["harnesses"][1]
    assert (prime["name"], prime["version"]) == ("prime", "0.9.8")
    assert prime["unread"] == "Its list of models was not read, so nothing is said here about what it lists."
    assert prime["logins"] is None, "logins that could not be read are not said to be none"
    assert prime["noVersion"] is None and prime["loginsUnread"] is None
    # The adapter's own sentence was written for a terminal ("above", "in your own terminal", a sandbox as a
    # possibility): the page says its own line from the facts, and that sentence is nowhere on the card.
    assert machine["discover"]["harnesses"][1]["problem"] not in json.dumps(prime)
    assert "problem" not in prime and "problemCommand" not in prime
    assert prime["summary"] == "its list was not read · 1 model used here"
    assert prime["providers"] == [
        {"key": "prime|openrouter", "name": "openrouter", "used": True, "state": "used",
         "counts": "1 used · its list was not read",
         "models": [{"model": "moonshotai/kimi-k3", "lastUsed": "22 Sep, 11:05",
                     "record": "No task of its is in the track record.", "href": None,
                     "said": machine["discover"]["used"][3]["said"]}],
         "more": None}]
    text = json.dumps(prime)
    assert "0 listed" not in text and "0 providers" not in text and "no model" not in text.lower()
    tiles = page["tiles"]
    assert "prime's list of models was not read." in tiles["harnesses"]["notes"]
    # A harness that reports no login and has no problem does say so.
    out = node_view(r"""
const m = copy(machineDoc);
m.discover.harnesses[0].logins = [];
m.discover.harnesses[0].models = [];
const h = at("#delegates", Object.assign({}, ALL, {machine: m})).page.harnesses[0];
emit({logins: h.logins, empty: h.empty, summary: h.summary, counts: h.providers.map(q => q.counts)});
""")
    assert out["logins"] == {"names": [], "none": "It reports no login."}
    assert out["summary"].startswith("it lists no model · 3 models used here")
    assert out["counts"] == ["1 used · not in its list today", "2 used · not in its list today"]


def test_a_used_harness_no_longer_found_gets_a_card_of_its_own():
    machine = _fixture("machine.json")
    page = _page("#delegates")
    assert page["gone"] == [
        {"key": "aider", "name": "aider", "said": [machine["discover"]["used"][4]["said"]],
         "summary": "not found on this machine now · 1 model used here",
         "providers": [{"key": "aider|openai", "name": "openai", "used": True, "state": "used", "counts": "1 used",
                        "models": [{"model": "gpt-5.6-sol", "lastUsed": "19 Sep, 08:00",
                                    "record": "No task of its is in the track record.", "href": None,
                                    "said": None}],
                        "more": None}]}]
    assert "aider was used here and is not found on this machine now." in page["tiles"]["harnesses"]["notes"]
    # Where the server gave no sentence, the page says the one fact it was told.
    out = node_view(r"""
const m = copy(machineDoc);
delete m.discover.used[4].said;
emit(at("#delegates", Object.assign({}, ALL, {machine: m})).page.gone[0].said);
""")
    assert out == ["aider is not found on this machine now."]


def test_the_sections_tiles_count_what_was_used_here_and_say_what_the_harnesses_list_as_a_fact_of_its_own():
    """Big figures first. The figure is how many were used here. How many the harnesses list today is another
    fact, said in a sentence of its own and never laid out as "K of N": the two are not a ratio, because a
    provider or model used here need not be in any list read today, and how many are not is said too."""
    out = node_view(r"""
emit({delegates: at("#delegates", HELD).page.tiles, machine: at("#machine", HELD).page.tiles,
      failures: at("#delegates", {runs, attention, report: reportF, disk, machine: machineDoc}).page.tiles});
""")
    tiles = out["delegates"]
    assert list(tiles) == ["harnesses", "providers", "models", "tasks", "failed", "sentBack"]
    assert list(out["machine"]) == ["harnesses", "providers", "models", "controllers", "skills"]
    for name in ("harnesses", "providers", "models"):
        assert {k: v for k, v in out["machine"][name].items() if k != "jump"} == \
               {k: v for k, v in tiles[name].items() if k != "jump"}, name
    harnesses, providers, models = tiles["harnesses"], tiles["providers"], tiles["models"]
    assert (harnesses["label"], harnesses["figure"], harnesses["line"]) == ("Harnesses", "2", "opencode and prime")
    assert (providers["label"], providers["figure"], providers["side"]) == ("Providers used", "4", None)
    assert providers["notes"] == ["The harnesses list 4 providers today.", "2 used here are in no list read today."]
    assert (models["label"], models["figure"], models["side"]) == ("Models used", "5", None)
    assert models["notes"] == ["The harnesses list 9 models today.", "3 used here are in no list read today."]
    for tile in (providers, models):
        assert not re.search(r"\bof \d+\b", json.dumps(tile)), "a count laid out as K of N"
    assert (tiles["tasks"]["label"], tiles["tasks"]["figure"], tiles["tasks"]["line"]) == ("Tasks", "4", "All four merged")
    assert (tiles["failed"]["label"], tiles["failed"]["figure"], tiles["failed"]["line"]) == ("Failed attempts", "0", "None")
    assert (tiles["sentBack"]["label"], tiles["sentBack"]["figure"], tiles["sentBack"]["line"]) == (
        "Sent back by review", "1", "Delegate 1")
    failed = out["failures"]["failed"]
    assert (failed["figure"], failed["line"]) == ("0", "None")
    sent = out["failures"]["sentBack"]
    assert (sent["figure"], sent["line"]) == ("2", "Environment 1 · not attributed 1")
    assert [(r["key"], r["n"]) for r in sent["split"] if r["n"]] == [("environment", 1), ("unattributed", 1)]
    # Each tile of the overview leads to the page that holds its detail.
    assert [out["machine"][name]["jump"]["href"] for name in out["machine"]] == [
        "delegates", "delegates", "delegates", "controllers", "skills"]


def test_providers_and_models_are_never_ordered_by_a_figure():
    """The list's order within each group, whatever was used most, most recently or first by the alphabet."""
    out = node_view(r"""
const m = copy(machineDoc);
m.discover.harnesses = [{name: "h", executable: "/bin/h", version: "1", logins: [],
                         models: ["b/z", "a/y", "c/x", "a/w", "c/v"]}];
m.discover.used = [
  {harness: "h", provider: "c", model: "v", last_used: "2026-09-24T16:00:00+00:00", harness_found: true, listed: true},
  {harness: "h", provider: "c", model: "x", last_used: "2026-09-01T16:00:00+00:00", harness_found: true, listed: true},
  {harness: "h", provider: "a", model: "w", last_used: "2026-09-10T16:00:00+00:00", harness_found: true, listed: true},
  {harness: "h", provider: "q", model: "u", last_used: "2026-09-23T16:00:00+00:00", harness_found: true, listed: false}];
const h = at("#delegates", Object.assign({}, ALL, {machine: m})).page.harnesses[0];
emit(h.providers.map(q => [q.name, q.state, q.models.map(x => x.model), q.more ? q.more.names : null]));
""")
    assert out == [["a", "used", ["w"], ["y"]], ["c", "used", ["x", "v"], None],
                   ["q", "used", ["u"], None], ["b", "never used here", [], ["z"]]]


def test_until_the_harnesses_answer_the_section_says_they_are_being_asked_and_shows_what_the_records_say():
    """Asking the harnesses takes seconds. Until the first answer the section says so in plain words, and a
    failed ask says that; either way what the records hold is shown, and nothing is said about a list."""
    out = node_view(r"""
const failed = Object.assign({machine: false}, ALL);
const section = ["#machine", "#delegates", "#controllers"];
emit({asking: section.map(r => at(r, ALL).page.asked), failed: section.map(r => at(r, failed).page.asked),
      delegates: at("#delegates", ALL).page, failedTiles: at("#delegates", failed).page.tiles,
      nothing: at("#delegates", {}).page});
""")
    assert out["asking"] == [{"state": "asking", "said": MACHINE_ASKING, "at": None}] * 3
    assert out["failed"] == [{"state": "failed", "said": MACHINE_FAILED, "at": None}] * 3
    page = out["delegates"]
    assert [(h["name"], h["version"], h["logins"], h["noVersion"], h["unread"], h["loginsUnread"])
            for h in page["harnesses"]] == [("opencode", None, None, None, None, None)]
    assert page["harnesses"][0]["summary"] == "2 models used here · 4 tasks · 0 failed attempts · 1 sent back by review"
    assert [(q["name"], q["counts"], [m["model"] for m in q["models"]], q["more"])
            for q in page["harnesses"][0]["providers"]] == [
        ("kimi-code-plan-global", "1 used", ["k3"], None), ("ollama-cloud", "1 used", ["kimi-k3"], None)]
    assert page["gone"] == []
    tiles = page["tiles"]
    assert "figure" not in tiles["harnesses"] and tiles["harnesses"]["empty"] == "Asking the harnesses\u2026"
    assert (tiles["providers"]["figure"], tiles["providers"]["side"], tiles["providers"]["notes"]) == ("2", None, [])
    assert (tiles["models"]["figure"], tiles["models"]["side"], tiles["models"]["notes"]) == ("2", None, [])
    assert out["failedTiles"]["harnesses"]["empty"] == "The console did not answer."
    assert out["nothing"]["harnesses"] == [] and out["nothing"]["tiles"]["providers"] == {
        "loaded": False, "label": "Providers used"}
    assert page["table"]["rows"][0]["model"] == "kimi-code-plan-global/k3", "the flat track record stays"


def test_delegates_shows_results_then_model_comparison_then_harness_details():
    machine = _fixture("machine.json")
    out = node_view(FAKE_DOM + r"""
mod.draw(at("#delegates", HELD));
const view = hosts["view"];
const summary = withClass(view, "delegates-summary")[0];
const tileLabels = headings(summary, "H2");
const lower = view.querySelectorAll("[data-delegate-lower]")[0];
const order = lower.children.map(n => n.classes);
const closed = withClass(view, "brief-fold").every(node => !node.open);
const folds = withClass(view, "fold").map(f => [f.tagName, f.getAttribute("data-open"), f.children[0].tagName,
                                                 f.children[0].textContent]);
const links = [];
walk(view, n => { if (n.tagName === "A") links.push(n.attributes.href); });
emit({tileLabels, order, closed, picker: summary.contains(hosts.window), h1: headings(view, "H1"), h2: headings(view, "H2"), folds, texts: textsOf(view), links,
      imgs: made.filter(el => el.tagName === "IMG").length});
""")
    assert out["h1"] == ["Delegates"]
    assert out["tileLabels"] == ["Tasks merged", "Delegate tokens", "Failed attempts", "Sent back by review"]
    assert out["closed"] and out["picker"]
    assert "delegates-compare" in out["order"][0] and "delegates-inventory" in out["order"][1]
    assert out["h2"] == out["tileLabels"] + ["Track record by model", "Every model used, side by side", "Harnesses and providers"]
    texts = out["texts"]
    said = "\n".join(texts)
    for words in ("1.18.34", "/Users/someone/.local/bin/opencode", "Logins it reports:", "Ollama Cloud", "Nvidia",
                  "Kimi For Coding (kimi.ai)", "ollama-cloud", "never used here", "2 used · 3 listed",
                  "last used today, 15:29", "4 tasks · 1.3 attempts per task · 0 failed attempts · 1 sent back by review",
                  "2 more it lists, never used here", "glm-5.3-flash", "k3-thinking", "meta/llama-4-maverick",
                  "<img src=x onerror=alert(1)>", "moonshotai/kimi-k3", "gpt-5.6-sol",
                  "Checked today, 17:00",
                  "Its list of models was not read, so nothing is said here about what it lists."):
        assert words in texts or words in said, words
    for entry in machine["discover"]["used"]:
        if "said" in entry:
            assert entry["said"] in texts, "the server's sentence, whole and as given"
    assert machine["discover"]["harnesses"][1]["problem"] not in said, "the adapter's sentence, written for a terminal"
    assert out["imgs"] == 0, "a model name shaped like markup made a picture"
    # Every provider is a line that opens in place, with a key of its own; a provider with models used here
    # has one more line inside it for those it lists and never used.
    keys = [key for tag, key, summary, words in out["folds"]]
    assert all(tag == "DETAILS" and summary == "SUMMARY" for tag, key, summary, words in out["folds"])
    assert len(keys) == len(set(keys)) and all(key for key in keys)
    for key in ("delegates/account", "delegates/all", "delegates/harness/opencode", "delegates/harness/prime",
                "delegates/harness/aider", "delegates/provider/opencode|ollama-cloud", "delegates/more/opencode|ollama-cloud",
                "delegates/provider/opencode|nvidia", "delegates/provider/prime|openrouter",
                "delegates/provider/aider|openai", "delegates/basis"):
        assert key in keys, key
    assert "delegates/more/opencode|nvidia" not in keys, "a provider never used here opens straight to its names"
    assert "#delegate-kimi-code-plan-global~k3" in out["links"] and "#delegate-ollama-cloud~kimi-k3" in out["links"]


def test_task_type_filters_only_the_comparison_with_each_kinds_counts_and_minimum():
    out = node_view(FAKE_DOM + r"""
const r = copy(report);
const first = r.track_record.by_delegate[0];
const second = copy(first);
second.harness = "second";
second.effort = "high";
second.by_kind = [second.by_kind[1]];
const unusual = "<b>Check</b>";
first.by_kind[0].kind = unusual;
first.by_kind[1].kind = second.by_kind[0].kind = "__proto__";
Object.assign(second.by_kind[0], {merged: 3, tasks: 4, failed: 1, sent_back: 0,
                                 tokens_moved_to_delegate: null, too_few_to_compare: false});
r.track_record.by_delegate.push(second);
const docs = {...HELD, report: r};
const before = JSON.stringify(r);
mod.draw(at("#delegates", docs));
const section = name => withClass(hosts.view, "delegates-" + name)[0];
const pick = withClass(section("select"), "window-pick")[0].children[1];
function choose(i) {
  pick.selectedIndex = i;
  pick.listeners.change[0]();
  return withClass(hosts.view, "delegates-row").map(n => ({
    href:n.attributes.href, merged:withClass(n, "delegates-outcome")[0].textContent,
    stats:withClass(n, "delegates-stat").map(c => c.children[1].textContent),
    small:withClass(n, "delegates-sample").map(m => m.textContent), bars:withClass(n, "bar").length
  }));
}
const total = () => section("summary").textContent;
const full = () => withClass(hosts.view, "t-delegates-full")[0].textContent;
const initial = [total(), full()];
const all = choose(0), one = choose(1), two = choose(2);
const unchanged = JSON.stringify(initial) === JSON.stringify([total(), full()]);
const changed = copy(docs); changed.machine.now = "2026-09-24T18:00:00Z";
mod.draw(at("#delegates", changed));
const kept = withClass(section("select"), "window-pick")[0].children[1].value;
changed.report.track_record.by_delegate = [copy(first)];
changed.report.track_record.by_delegate[0].by_kind.pop();
mod.draw(at("#delegates", changed));
emit({all, one, two, unchanged, kept, reset:withClass(section("select"), "window-pick")[0].children[1].value,
      kinds:pick.children.map(n=>n.textContent), untouched:before === JSON.stringify(r)});
""")
    assert out["unchanged"] and out["untouched"]
    assert out["kinds"] == ["All task types", "<b>Check</b>", "__proto__"]
    assert out["kept"] == "__proto__" and out["reset"] == ""
    assert len(out["one"]) == 1 and len(out["all"]) == len(out["two"]) == 2
    assert out["one"][0]["stats"] == ["0", "0", "134k"]
    assert [r["href"] for r in out["two"]] == ["#delegate-kimi-code-plan-global~k3",
                                               "#delegate-kimi-code-plan-global~k3~high"]
    assert out["two"][0]["stats"] == ["0", "1", "112k"]
    assert out["two"][0]["bars"] == 0 and "Minimum 3 tasks" in out["two"][0]["small"][0]
    assert out["two"][1]["stats"] == ["1", "0", "—"]
    assert out["two"][1]["merged"] == "3 of 4 merged" and out["two"][1]["bars"] == 1


def test_delegates_first_setup_needs_a_known_empty_machine_and_record():
    out = node_view(FAKE_DOM + r"""
const m = copy(machineDoc);
m.discover = {harnesses: [], used: []};
const docs = {...ALL, machine:m, attention:{...attention, used:[]},
              report:{...report, track_record:{by_delegate:[]}, delegated:{chains_total:0, merged:0, tasks:[]}}};
function shown(changes) {
  mod.draw(at("#delegates", {...docs,...changes}));
  return {setup:withClass(hosts.view, "delegates-start").length,
          rows:withClass(hosts.view, "delegates-row").length,
          inventory:withClass(hosts.view, "delegates-inventory").length};
}
emit({first:shown({}), failed:shown({machine:false}), pending:shown({machine:null}),
      used:shown({machine:machineDoc}), results:shown({machine:false,report})});
""")
    assert out["first"] == {"setup": 1, "rows": 0, "inventory": 0}
    for name in ("failed", "pending", "used", "results"):
        assert out[name]["setup"] == 0 and out[name]["inventory"] == 1
    assert out["results"]["rows"] == 1


def test_a_servers_sentence_about_a_used_model_is_shown_whole_and_no_command_is_lifted_out_of_it():
    """The sentence the server gives about a used model is shown exactly as given, backticks and all. The
    page makes no command box out of words inside it: it once lifted the text between backticks into a box
    with Copy, which was the page writing a command the document never gave it as one."""
    machine = _fixture("machine.json")
    out = node_view(FAKE_DOM + r"""
mod.draw(at("#delegates", HELD));
const view = hosts["view"];
const models = [];
for (const h of at("#delegates", HELD).page.harnesses) for (const q of h.providers) models.push(...q.models);
emit({codes: codes(view), copies: withClass(view, "copy").length, texts: textsOf(view),
      keys: models.map(m => Object.keys(m)), said: models.map(m => m.said)});
""")
    assert out["codes"] == [] and out["copies"] == 0, "a command box made from a sentence's words"
    given = [entry["said"] for entry in machine["discover"]["used"] if "said" in entry]
    assert len(given) == 3 and all("`routemark try " in said or "aider" in said for said in given)
    for said in given:
        assert said in out["texts"], "the server's sentence, whole and as given"
    assert all(keys == ["model", "lastUsed", "record", "href", "said"] for keys in out["keys"])
    assert _read("console.js").count("saidCommand") == 0


NO_VERSION = "It did not answer --version."
UNREAD_LIST = "Its list of models was not read, so nothing is said here about what it lists."
UNREAD_LOGINS = "Its logins could not be read just now."


def test_a_harness_question_that_went_unanswered_is_said_in_the_pages_own_line_from_the_facts():
    """The adapter's `problem` sentence was written for a terminal: it says "above", tells the reader to run
    `routemark discover` "yourself, in your own terminal", and offers a sandbox as a possibility. None of
    that is true of a page. So the page says one short line of its own for each fact the document holds, and
    names no cause: no version; a question unanswered and no list; a question unanswered, the list read and
    no login. Whatever the sentence says, it is not shown, and changes nothing but that it is there."""
    out = node_view(FAKE_DOM + r"""
const TERMINAL = "Routemark read opencode's version and its list of models, but could not read its logins " +
  "(`opencode auth list`). So \"logins: none reported\" above means they could not be read, not that there " +
  "are none. To see what is there, run `routemark discover` yourself, in your own terminal: if your " +
  "Controller runs Routemark inside its own sandbox, that sandbox may be what stopped the read.";
function card(change) {
  const m = copy(machineDoc);
  change(m.discover.harnesses[0]);
  const docs = Object.assign({}, ALL, {machine: m});
  const h = at("#delegates", docs).page.harnesses[0];
  const drawn = {};
  for (const route of ["#delegates", "#machine"]) { mod.draw(at(route, docs)); drawn[route] = textsOf(hosts["view"]); }
  return {noVersion: h.noVersion, unread: h.unread, loginsUnread: h.loginsUnread, logins: h.logins,
          version: h.version, keys: Object.keys(h), drawn};
}
emit({
  TERMINAL,
  fine: card(h => {}),
  noVersion: card(h => { h.version = null; h.problem = "/bin/opencode is there but did not answer `--version`. It may be broken."; }),
  noVersionNoLogins: card(h => { h.version = null; h.logins = []; h.problem = "It may be broken."; }),
  noList: card(h => { h.models = []; h.logins = []; h.problem = TERMINAL; }),
  noLogins: card(h => { h.logins = []; h.problem = TERMINAL; }),
  noneReported: card(h => { h.logins = []; }),
  versionGone: card(h => { delete h.version; }),
});
""")
    def lines(seen):
        return (seen["noVersion"], seen["unread"], seen["loginsUnread"])

    assert lines(out["fine"]) == (None, None, None)
    assert lines(out["noVersion"]) == (NO_VERSION, None, None)
    # The one question known to be unanswered is the version's: nothing is said of its logins either way.
    assert lines(out["noVersionNoLogins"]) == (NO_VERSION, None, None) and out["noVersionNoLogins"]["logins"] is None
    assert lines(out["noList"]) == (None, UNREAD_LIST, None) and out["noList"]["logins"] is None
    assert lines(out["noLogins"]) == (None, None, UNREAD_LOGINS) and out["noLogins"]["logins"] is None
    # No question went unanswered: the harness reports no login, and that is said as it always was.
    assert lines(out["noneReported"]) == (None, None, None)
    assert out["noneReported"]["logins"] == {"names": [], "none": "It reports no login."}
    # A document that leaves the version out says nothing of it: only its own null is "did not answer".
    assert lines(out["versionGone"]) == (None, None, None) and out["versionGone"]["version"] is None
    for name, said in (("noVersion", NO_VERSION), ("noList", UNREAD_LIST), ("noLogins", UNREAD_LOGINS)):
        seen = out[name]
        assert "problem" not in seen["keys"] and "problemCommand" not in seen["keys"]
        for route, texts in seen["drawn"].items():
            assert said in texts, (name, route)
            whole = "\n".join(texts)
            # ("above" is not looked for: the server's sentence about a used model, shown as given, has it.)
            for words in ("your own terminal", "sandbox", "routemark discover", "It may be broken", "none reported",
                          out["TERMINAL"]):
                assert words not in whole, (name, route, words)
    for said in (NO_VERSION, UNREAD_LIST, UNREAD_LOGINS):
        assert said.count(".") == 1, "one short sentence each"
        assert not WORDS_NEVER_SAID_OF_A_LIST.search(said)


WORDS_NEVER_SAID_OF_A_LIST = re.compile(r"\b(configured|available|supported|enabled|working)\b", re.I)


def test_the_section_says_lists_and_used_and_never_more_of_a_listed_name():
    """The founder's rule of 2026-09-20: Routemark concludes nothing from a harness's list. A harness LISTS a
    model; the one indicator is "used" or "never used here". And a login is never joined to a provider: the
    harness names each in its own way and nothing it prints links them."""
    out = node_view(FAKE_DOM + r"""
// What the section says of harnesses, providers, models and Controllers: its heads, its tiles and its cards.
// (This machine's overview also holds the disk, the reviewers and the report's own definitions, as before.)
const said = {};
for (const [name, docs] of [["held", HELD], ["asking", ALL], ["failed", Object.assign({machine: false}, ALL)]]) {
  for (const route of ["#machine", "#delegates", "#controllers"]) {
    mod.draw(at(route, docs));
    said[name + route] = [];
    for (const cls of ["page-head", "reading", "notice", "tiles", "controllers-summary", "card-harnesses",
                       "card-controllers", "controllers-panel", "asked-at", "page-note", "machine-tools",
                       "machine-recent", "machine-notices", "delegates-inventory", "delegates-compare"]) {
      for (const part of withClass(hosts["view"], cls)) said[name + route].push(...textsOf(part));
    }
  }
}
mod.draw(at("#delegates", HELD));
const lines = withClass(hosts["view"], "fold").map(f => [f.getAttribute("data-open"), f.textContent]);
const pills = withClass(hosts["view"], "pill").map(q => q.textContent);
emit({said, lines, pills, logins: withClass(hosts["view"], "login").map(l => l.textContent)});
""")
    for where, texts in out["said"].items():
        for text in texts:
            assert not WORDS_NEVER_SAID_OF_A_LIST.search(text), (where, text)
    assert set(out["pills"]) == {"used", "never used here"}, "the one indicator"
    assert out["logins"] == ["Ollama Cloud", "Nvidia", "Kimi For Coding (kimi.ai)"], "as the harness words them"
    for key, text in out["lines"]:
        if key.startswith("delegates/provider/"):
            assert not any(login in text for login in out["logins"]), f"a login beside the provider {key}"
    held = "\n".join(out["said"]["held#delegates"])
    assert "lists" in held and "used here" in held
    assert all(len(texts) > 10 for texts in out["said"].values()), "the parts read here are the parts drawn"


MACHINE_FIELDS = r"""
const changes = {
  "now": m => { m.now = "2026-09-23T10:00:00+00:00"; },
  "could_not_say": m => { m.could_not_say = ["A thing could not be read."]; },
  "discover.harnesses": m => { m.discover.harnesses = [m.discover.harnesses[0]]; },
  "discover.used": m => { m.discover.used = [m.discover.used[0]]; },
  "harness.name": m => { m.discover.harnesses[1].name = "another"; },
  "harness.executable": m => { m.discover.harnesses[0].executable = "/opt/bin/opencode"; },
  "harness.version": m => { m.discover.harnesses[0].version = "9.9.9"; },
  "harness.models": m => { m.discover.harnesses[0].models.push("opencode/one-more"); },
  "harness.logins": m => { m.discover.harnesses[0].logins.push("Another Login"); },
  // Its words are not shown (they were written for a terminal); that it is there is what the page reads.
  "harness.problem": m => { delete m.discover.harnesses[1].problem; },
  "used.harness": m => { m.discover.used[1].harness = "prime"; },
  "used.provider": m => { m.discover.used[1].provider = "nvidia"; },
  "used.model": m => { m.discover.used[1].model = "glm-5.3"; },
  "used.last_used": m => { m.discover.used[1].last_used = "2026-09-21T10:00:00+00:00"; },
  "used.harness_found": m => { m.discover.used[4].harness_found = true; },
  "used.listed": m => { m.discover.used[2].listed = true; },
  "used.said": m => { m.discover.used[2].said = "Another sentence."; },
  "versions_ran": m => { m.versions_ran = []; },
  "ran.harness": m => { m.versions_ran[0].harness = "prime"; },
  "ran.last_merged": m => { m.versions_ran[0].last_merged = "1.18.30"; },
  "controllers": m => { m.controllers = [m.controllers[0]]; },
  "controller.name": m => { m.controllers[0].name = "Another Controller"; },
  "controller.recorded_as": m => { m.controllers[0].recorded_as = "another"; },
  "controller.command": m => { m.controllers[1].command = "another"; },
  "controller.executable": m => { m.controllers[0].executable = "/opt/bin/claude"; },
  "controller.version": m => { m.controllers[0].version = "9.9.9"; },
};
function shown(m) {
  const docs = Object.assign({}, ALL, {machine: m});
  return JSON.stringify(["#machine", "#delegates", "#controllers"].map(route => at(route, docs).page));
}
"""


def test_each_field_of_the_machine_document_changes_what_the_section_shows():
    """The proof, field by field, as for the other documents (Codex finding 5's rule): a field the page names
    and does not use fails here."""
    out = node_view(MACHINE_FIELDS + r"""
const base = shown(machineDoc);
const moved = {};
for (const name of Object.keys(changes)) { const m = copy(machineDoc); changes[name](m); moved[name] = shown(m) !== base; }
emit(moved);
""")
    assert {name: changed for name, changed in out.items() if not changed} == {}, "a field that changes nothing"
    machine = _fixture("machine.json")
    # `versions_ran`'s `in_image` is null for the machine, which has no one image (ROU-220): nothing for the page
    # to show, so no change of it moves the section.
    sent = {"now", "could_not_say", "controllers", "versions_ran"} \
        | {f"discover.{key}" for key in machine["discover"]} \
        | {f"harness.{key}" for key in _keys_of(machine["discover"]["harnesses"])} \
        | {f"used.{key}" for key in _keys_of(machine["discover"]["used"])} \
        | {f"ran.{key}" for key in _keys_of(machine["versions_ran"]) if key != "in_image"} \
        | {f"controller.{key}" for key in _keys_of(machine["controllers"])}
    assert sent == set(out) | {"discover.harnesses", "discover.used"} and set(machine) == {
        "now", "discover", "versions_ran", "controllers", "could_not_say"}, \
        "a field of the agreed shape this test does not change"


def test_every_field_of_the_machine_document_is_named_on_the_page():
    """A tripwire, as for the other documents: a key the agreed shape carries that console.js never names."""
    js = _read("console.js")
    machine = _fixture("machine.json")
    keys = set(machine) | set(machine["discover"]) | _keys_of(machine["discover"]["harnesses"]) \
        | _keys_of(machine["discover"]["used"]) | _keys_of(machine["controllers"])
    unread = sorted(key for key in keys if not re.search(r"[.]%s\b|\"%s\"" % (re.escape(key), re.escape(key)), js))
    assert unread == [], "fields of /api/machine the page never reads"


def test_any_part_of_the_machine_document_can_be_null_or_missing_and_the_section_still_draws():
    """Any part can be null or missing: the page says what could not be read and never breaks."""
    out = node_view(FAKE_DOM + MACHINE_FIELDS + r"""
const odd = [null, undefined, 7, "text", [], {}, [null], [7, "x", {}], {a: 1}, true];
const paths = [["now"], ["discover"], ["controllers"], ["could_not_say"], ["discover", "harnesses"], ["discover", "used"],
  ["discover", "harnesses", 0], ["discover", "harnesses", 0, "name"], ["discover", "harnesses", 0, "models"],
  ["discover", "harnesses", 0, "logins"], ["discover", "harnesses", 0, "version"],
  ["discover", "harnesses", 0, "executable"], ["discover", "harnesses", 1, "problem"],
  ["discover", "used", 0], ["discover", "used", 0, "harness"], ["discover", "used", 0, "provider"],
  ["discover", "used", 0, "model"], ["discover", "used", 0, "last_used"], ["discover", "used", 4, "harness_found"],
  ["discover", "used", 2, "listed"], ["discover", "used", 2, "said"],
  ["controllers", 0], ["controllers", 0, "name"], ["controllers", 0, "recorded_as"], ["controllers", 0, "command"],
  ["controllers", 0, "executable"], ["controllers", 0, "version"]];
const bad = [];
let drawn = 0;
for (const path of paths) {
  for (const value of odd) {
    const m = copy(machineDoc);
    let at_ = m;
    for (const step of path.slice(0, -1)) at_ = at_[step];
    if (value === undefined) delete at_[path[path.length - 1]]; else at_[path[path.length - 1]] = value;
    for (const docs of [Object.assign({}, ALL, {machine: m}), {machine: m}]) {
      for (const route of ["#machine", "#delegates", "#controllers"]) {
        try {
          const v = at(route, docs);
          const text = JSON.stringify(v);
          if (text !== JSON.stringify(JSON.parse(text)) || /undefined|\[object Object\]|NaN/.test(text)) {
            bad.push([path.join("."), JSON.stringify(value), route, "the view"]);
          }
          mod.draw(v);
          drawn += 1;
          if (/undefined|\[object Object\]|NaN/.test(hosts["view"].textContent)) {
            bad.push([path.join("."), JSON.stringify(value), route, "the drawing"]);
          }
        } catch (error) {
          bad.push([path.join("."), JSON.stringify(value), route, String(error && error.message)]);
        }
      }
    }
  }
}
const gone = copy(machineDoc);
gone.discover = null;
gone.controllers = null;
emit({bad: bad.slice(0, 12), count: bad.length, drawn,
      unsaid: at("#machine", Object.assign({}, ALL, {machine: gone})).page.unsaid,
      tiles: at("#machine", Object.assign({}, ALL, {machine: gone})).page.tiles});
""")
    assert out["count"] == 0, out["bad"]
    assert out["drawn"] == 27 * 10 * 2 * 3
    said = [line for line in out["unsaid"] if line.startswith("The console's answer does not say")]
    assert len(said) == 2, "each missing part is said, once"
    assert out["tiles"]["harnesses"]["empty"] == "The console's answer does not say which harnesses are here."
    assert out["tiles"]["controllers"]["empty"] == "The console's answer does not say which Controllers are here."


def test_each_field_of_the_reports_rows_the_controllers_page_reads_changes_what_it_shows():
    """`controller_versions`, new on every row on 2026-10-07, and the fields the page set aside until it had a
    Controllers page: a row's Controller, when its task merged, when its direct work ended, and the direct rows."""
    out = node_view(r"""
function shown(r) { return JSON.stringify(at("#controllers", Object.assign({}, HELD, {report: r})).page); }
const base = shown(report);
const moved = {};
function change(name, fn) { const r = copy(report); fn(r.claude_usage); moved[name] = shown(r) !== base; }
change("tasks.controller_versions", u => { u.tasks[0].controller_versions = ["9.9.9"]; });
change("tasks.controller", u => { u.tasks[0].controller = "codex"; });
change("tasks.merged_at", u => { u.tasks[0].merged_at = "2026-09-24T02:22:00+00:00"; });
change("tasks.who", u => { u.tasks.forEach(t => { t.who = "Somebody"; }); });
change("tasks.by_model", u => { u.tasks[0].by_model = {"another-model": {input: 1}}; });
change("direct", u => { u.direct = []; });
change("direct.controller", u => { u.direct[0].controller = "codex"; });
change("direct.controller_versions", u => { u.tasks.forEach(t => { t.controller_versions = null; });
                                           u.direct[0].controller_versions = ["9.9.9"]; });
change("direct.ended_at", u => { u.tasks.forEach(t => { t.controller_versions = null; });
                                 u.direct[0].ended_at = "2026-09-22T18:20:00+00:00"; });
emit(moved);
""")
    assert {name: changed for name, changed in out.items() if not changed} == {}, "a field that changes nothing"


# ---------------------------------------------------------------- this machine: its Controllers


CONTROLLERS = r"""
function claudeWith(change) {
  const r = copy(report); change(r.claude_usage);
  return at("#controllers", Object.assign({}, HELD, {report: r})).page.controllers[0];
}
function commandWith(change) {
  const m = copy(machineDoc); change(m.controllers[0]);
  return at("#controllers", Object.assign({}, HELD, {machine: m})).page.controllers[0];
}
"""


def test_a_controller_card_says_the_version_it_did_its_last_task_as_and_the_one_for_the_terminal():
    """The founder, 2026-10-07, C: both, labelled. "Did its last task as", with its date, from the Controller's
    own session (the report's rows carry it); and the version of the command on the PATH, as the console's
    answer gives it. The page says the one limit once: Routemark cannot ask a desktop app's own copy."""
    page = _page("#controllers")
    assert page["kind"] == "controllers"
    claude, codex = page["controllers"]
    assert (claude["key"], claude["name"], claude["recordedAs"]) == ("claude-code", "Claude Code", "claude-code")
    # The LAST entry of the newest row's list, which the report orders by when each was last named: the
    # version that task ended as. Nothing is said of the versions before it: the list is not a history.
    assert claude["last"] == "Did its last task as 2.1.289, today, 01:52."
    assert "lastWent" not in claude and "ran as" not in json.dumps(page)
    # His words, and the version exactly as the console's answer gives it.
    assert claude["terminal"] == "Installed for the terminal: 2.1.288 (Claude Code)"
    assert claude["where"] == "/Users/someone/.local/bin/claude"
    assert (codex["name"], codex["recordedAs"]) == ("Codex", "codex")
    assert codex["last"] == "No task of its in the report names a version yet."
    assert codex["terminal"] == "No codex command on this machine's PATH."
    assert codex["where"] is None
    assert page["limit"] == LIMIT
    out = node_view(CONTROLLERS + r"""
const later = copy(report.claude_usage.direct[0]);
emit({
  newestEmpty: claudeWith(u => { u.tasks[0].controller_versions = []; }),
  newestNull: claudeWith(u => { u.tasks[0].controller_versions = null; }),
  onlyDirect: claudeWith(u => { for (const t of u.tasks) t.controller_versions = null; }),
  directNewer: claudeWith(u => { later.ended_at = "2026-09-24T20:00:00+00:00"; later.controller_versions = ["2.1.290"];
                                 u.direct.unshift(later); }),
  none: claudeWith(u => { for (const t of u.tasks.concat(u.direct)) t.controller_versions = []; }),
  absent: claudeWith(u => { for (const t of u.tasks.concat(u.direct)) delete t.controller_versions; }),
  earlier: claudeWith(u => { u.tasks[0].merged_at = "2026-09-25T01:52:10+00:00";
                             u.tasks[0].controller_versions = ["2.1.300"]; }),
  undated: claudeWith(u => { u.tasks = [u.tasks[0]]; u.direct = []; u.tasks[0].merged_at = null; }),
  silent: commandWith(c => { c.version = null; }),
  notThere: commandWith(c => { c.executable = null; c.version = null; }),
});
""")
    # "Did its last task as" is said only of its newest work. When newer work of its names no version (an
    # empty list, or none), the version is the last one a task of its names, and the card says exactly that:
    # an older task's version is never given as the last task's (Codex, 2026-10-07).
    named = "The last task of its that names a version was done as "
    assert out["newestEmpty"]["last"] == named + "2.1.288, today, 01:31. Its newer work names none."
    assert out["newestNull"]["last"] == named + "2.1.288, today, 01:31. Its newer work names none."
    assert out["onlyDirect"]["last"] == named + "2.1.286, yesterday, 18:20. Its newer work names none."
    assert out["directNewer"]["last"] == "Did its last task as 2.1.290, today, 20:00."
    assert out["none"]["last"] == out["absent"]["last"] == "No task of its in the report names a version yet."
    assert out["earlier"]["last"] == "Did its last task as 2.1.300, on 25 Sep, 01:52."
    assert out["undated"]["last"] == "Did its last task as 2.1.289; the report gives it no date."
    assert out["silent"]["terminal"] == "Its claude command did not answer --version."
    assert out["silent"]["where"] == "/Users/someone/.local/bin/claude"
    assert out["notThere"]["terminal"] == "No claude command on this machine's PATH."


def test_a_controller_card_says_what_it_started_its_own_usage_and_the_models_it_ran_on():
    page = _page("#controllers")
    claude, codex = page["controllers"]
    # Nothing of Routemark's skills is counted per Controller (taken out on 2026-10-07: nobody asked for it,
    # and it read "0 linked, 0 not linked" where the skills were never installed). What is true of the skills
    # is said once, on This machine's "Skills and records" card, from the console's own entry.
    for card in (claude, codex):
        assert not [key for key in card if "skill" in key.lower()], "a Controller's card says something of skills"
    assert list(claude) == ["key", "name", "recordedAs", "counts", "version", "last", "lastCompleted", "terminal",
                            "where", "merged", "started", "startedReading", "usage", "usageNone", "models", "modelsSaid"]
    assert claude["started"] == "4 tasks merged · 1 running now · 1 piece of work done directly"
    assert claude["startedReading"] is False and claude["merged"] == "4 tasks merged"
    assert codex["started"] == "0 tasks merged · 1 running now · 0 pieces of work done directly"
    # Its own usage per merged task, worded as the overview's tile words it: here the headline's caption
    # names this one Controller.
    assert claude["usage"]["label"] == "Claude's own cost of delegating per merged task"
    assert claude["usage"]["figure"] == "24,750"
    assert claude["usage"]["exact"] == EXACT_LINE
    assert claude["usage"]["side"] == "over 3 merged tasks"
    assert claude["usage"]["cache"] == CONTROLLER_CACHE
    assert "approximate" in claude["usage"]["approximate"]
    assert claude["usageNone"] is None
    assert codex["usage"] is None
    assert codex["usageNone"] == "The report has no figure of its own cost of delegating per merged task."
    assert claude["models"] == ["claude-opus-5-5", "claude-sonnet-5"]
    assert claude["modelsSaid"] == "It ran on claude-opus-5-5 and claude-sonnet-5."
    assert codex["models"] == [] and codex["modelsSaid"] == "No task of its in the report names a model."
    out = node_view(CONTROLLERS + r"""
const mixed = copy(report);
mixed.claude_usage.headline.whose = "your Controllers'";
mixed.claude_usage.headline.approximate = false;
// Claude's part has the loop's mean (40,000 of its 45,375 inside the window); Codex's task has no reading of the
// delegation itself, so the headline has no loop's mean either (MEAS-7).
mixed.claude_usage.headline.by_controller = {
  "claude-code": {who: "Claude", tasks: 2, fresh_per_task: 45375, cache_read_per_task: 1300000, loop_per_task: 40000,
                  without_loop: 0},
  "codex": {who: "Codex", tasks: 1, fresh_per_task: 33000, cache_read_per_task: 1000000, loop_per_task: null,
            without_loop: 1}};
Object.assign(mixed.claude_usage.headline, {loop_per_task: null, remainder_per_task: null, rebuilt_per_task: null,
                                            without_loop: 1});
mixed.claude_usage.tasks[2].controller = "codex";
mixed.claude_usage.tasks[2].who = "Codex";
const split = at("#controllers", Object.assign({}, HELD, {report: mixed})).page.controllers;
// Two of Codex's three tasks with a figure have no such reading.
const many = copy(mixed);
Object.assign(many.claude_usage.headline.by_controller.codex, {tasks: 3, without_loop: 2});
// One Controller, its caption naming it, and one of its tasks with no reading of the delegation itself.
const oneWithout = copy(report);
Object.assign(oneWithout.claude_usage.headline, {loop_per_task: null, remainder_per_task: null,
                                                 rebuilt_per_task: null, without_loop: 1});
const other = copy(report);
other.claude_usage.headline.whose = "Codex's";
const old = copy(report);
delete old.claude_usage;
emit({split: split.map(c => [c.usage, c.started, c.last, c.models]),
      many: at("#controllers", Object.assign({}, HELD, {report: many})).page.controllers[1].usage,
      oneWithout: at("#controllers", Object.assign({}, HELD, {report: oneWithout})).page.controllers[0].usage,
      other: at("#controllers", Object.assign({}, HELD, {report: other})).page.controllers.map(c => c.usage),
      old: at("#controllers", Object.assign({}, HELD, {report: old})).page.controllers.map(c => [c.usage, c.usageNone])});
""")
    claude_split, codex_split = out["split"]
    assert claude_split[0] == {
        "hasLoop": True, "measured": 2, "withoutLoop": 0, "missing": 1, "fullTask": "45,375",
        "label": "Claude's own cost of delegating per merged task", "figure": "40,000",
        "exact": "40,000 fresh tokens per task: the delegation itself (input, output and cache writes)",
        "side": "over 2 merged tasks",
        "cache": ("Cache reads averaged 1,300,000 per task across 2 tasks. "
                  "They cover each task’s full window and are excluded from fresh tokens."),
        "approximate": None}
    assert codex_split[0]["label"] == "Codex's own cost of delegating per merged task"
    assert (codex_split[0]["figure"], codex_split[0]["side"]) == ("No figure", "over 1 merged task")
    assert codex_split[0]["exact"] == ("1 of its 1 merged task with a figure has no reading of the delegation itself; "
                                       "their usage inside the window is 33,000 fresh tokens per task.")
    assert out["many"]["figure"] == "No figure"
    assert out["many"]["exact"] == ("2 of its 3 merged tasks with a figure have no reading of the delegation itself; "
                                    "their usage inside the window is 33,000 fresh tokens per task.")
    assert (out["oneWithout"]["label"], out["oneWithout"]["figure"]) == (
        "Claude's own cost of delegating per merged task", "No figure")
    assert out["oneWithout"]["exact"] == ("1 of its 3 merged tasks with a figure has no reading of the delegation "
                                          "itself; their usage inside the window is 41,250 fresh tokens per task.")
    assert codex_split[1] == "1 task merged · 1 running now · 0 pieces of work done directly"
    assert codex_split[2] == "Did its last task as 2.1.288, today, 01:31."
    assert codex_split[3] == ["claude-opus-5-5"]
    assert out["other"] == [None, None], "a headline that names another Controller is not this one's"
    assert out["old"] == [[None, "The report the console served carries no reading of your Controller's own cost of delegating."]] * 2


def test_a_controller_name_on_a_record_that_matches_none_found_gets_a_line_of_its_own():
    page = _page("#controllers")
    assert page["others"] == [
        {"name": "<img src=x onerror=alert(1)>",
         "said": "Work is recorded under the name \u201c<img src=x onerror=alert(1)>\u201d, which is not a "
                 "Controller Routemark finds on this machine."}]
    # Before the console has answered, the page cannot say which are found: a card per name on the records,
    # with nothing said of a command, and no name called unfound.
    asking = _page("#controllers", "ALL")
    assert [c["name"] for c in asking["controllers"]] == ["claude-code", "codex", "<img src=x onerror=alert(1)>"]
    assert all(c["terminal"] is None and c["where"] is None for c in asking["controllers"])
    assert asking["controllers"][0]["last"] == "Did its last task as 2.1.289, today, 01:52."
    assert asking["others"] == []
    assert asking["asked"]["state"] == "asking" and asking["asked"]["said"]
    failed = _page("#controllers", "Object.assign({machine: false}, ALL)")
    assert failed["asked"]["state"] == "failed" and failed["asked"]["said"]
    assert all(c["version"]["terminal"] is None for c in failed["controllers"])
    assert failed["others"] == []
    # A run whose Controller was not recorded carries the server's plain words for that, "not recorded"
    # (`progress._who_started_it`): that is no name, so it gets no card and is never called a Controller that
    # is not found. The page says once that some work names none.
    out = node_view(r"""
const r = copy(runs);
r.runs[1].controller = "not recorded";
const a = copy(attention);
a.finished[0].controller = "not recorded";
const docs = {runs: r, attention: a, report, disk};
emit({held: at("#controllers", Object.assign({machine: machineDoc}, docs)).page,
      asking: at("#controllers", docs).page});
""")
    unnamed = {"name": None, "said": "Some work on the records names no Controller."}
    assert out["held"]["others"] == [unnamed]
    assert [c["name"] for c in out["held"]["controllers"]] == ["Claude Code", "Codex"]
    assert [c["name"] for c in out["asking"]["controllers"]] == ["claude-code"]
    assert out["asking"]["others"] == [unnamed]


def test_work_on_the_report_that_names_no_controller_is_counted_and_said_once():
    """The first tile counts every merged task; a card counts those whose row names its Controller. A row that
    names none is on no card, so the page says how many there are, once, beside the cards: otherwise the
    figures above and below do not add up and nothing says why."""
    out = node_view(r"""
function others(change, docs) {
  const r = copy(report); change(r.claude_usage);
  const held = Object.assign({}, docs || HELD, {report: r});
  return {controllers: at("#controllers", held).page.others, machine: at("#machine", held).page.controllers.others};
}
const direct = copy(report.claude_usage.direct[0]);
const notRecorded = copy(runs);
notRecorded.runs[1].controller = "not recorded";
emit({
  none: others(u => {}),
  one: others(u => { u.tasks[3].controller = null; }),
  two: others(u => { u.tasks[3].controller = null; delete u.tasks[2].controller; }),
  withDirect: others(u => { u.tasks[3].controller = null; direct.controller = null; u.direct.push(direct, copy(direct)); }),
  onlyDirect: others(u => { u.direct[0].controller = null; }),
  serversWords: others(u => { u.tasks[3].controller = "not recorded"; }),
  asking: others(u => { u.tasks[3].controller = null; }, ALL),
  aRunToo: others(u => { u.tasks[3].controller = null; }, Object.assign({}, HELD, {runs: notRecorded})),
  onlyARun: others(u => {}, Object.assign({}, HELD, {runs: notRecorded})),
});
""")
    def unnamed(seen):
        assert seen["machine"] == seen["controllers"], "the overview and the Controllers page say the same"
        return [other["said"] for other in seen["controllers"] if other["name"] is None]

    assert unnamed(out["none"]) == []
    one = "1 merged task names no Controller, so it is counted for none of them."
    assert unnamed(out["one"]) == [one]
    assert unnamed(out["two"]) == ["2 merged tasks name no Controller, so they are counted for none of them."]
    assert unnamed(out["withDirect"]) == ["1 merged task and 2 pieces of work done directly name no Controller, "
                                          "so they are counted for none of them."]
    assert unnamed(out["onlyDirect"]) == ["1 piece of work done directly names no Controller, so it is counted "
                                          "for none of them."]
    assert unnamed(out["serversWords"]) == [one], "the server's plain words for no name are no name either"
    assert unnamed(out["asking"]) == [one], "the report says it, whether or not the console has answered"
    # Said once: where the report gives a count, that is the line; a run that names none adds no second one.
    assert unnamed(out["aRunToo"]) == [one]
    assert unnamed(out["onlyARun"]) == ["Some work on the records names no Controller."]


def test_the_line_for_work_that_names_no_controller_is_drawn_and_is_not_counted_as_a_name():
    """It is drawn on both pages, once. On the Controllers page it stands under "Other names on the records",
    whose count is of names: work that names none is not one more name."""
    out = node_view(FAKE_DOM + r"""
const r = copy(report);
r.claude_usage.tasks[3].controller = null;
const docs = Object.assign({}, HELD, {report: r});
const lone = copy(r);
for (const row of lone.claude_usage.tasks.concat(lone.claude_usage.direct)) {
  if (row.controller !== null && row.controller !== "claude-code" && row.controller !== "codex") row.controller = "codex";
}
const a = copy(attention); a.finished = [];
function counts(d) {
  mod.draw(at("#controllers", d));
  const other = withClass(hosts.view, "fold").find(n => n.getAttribute("data-open") === "controllers/others");
  return other && !other.open ? withClass(other, "brief-summary")[0].textContent : null;
}
const seen = {named: counts(docs), lone: counts({runs: {runs: []}, attention: a, report: lone, disk, machine: machineDoc})};
for (const route of ["#controllers", "#machine"]) { mod.draw(at(route, docs)); seen[route] = textsOf(hosts["view"]); }
emit(seen);
""")
    line = "1 merged task names no Controller, so it is counted for none of them."
    for route in ("#controllers", "#machine"):
        assert out[route].count(line) == 1, route
    assert out["named"] == "1 name · Across the whole record"
    assert out["lone"] == "Across the whole record", "with no other name there is nothing to count"


def test_a_controllers_card_says_a_document_is_being_read_until_the_page_holds_it():
    """An absent document is never a zero. What a card says of a Controller's tasks comes from the report, and
    how many of its runs are going now from the runs: until each has come the card says it is being read, as
    the tiles above it do, and states no count and no "none yet"."""
    out = node_view(FAKE_DOM + r"""
function seen(docs) {
  const card = at("#controllers", docs).page.controllers[0];
  // Read the actual rows on both pages, independently of the results above them.
  const drawn = {};
  for (const [route, cls] of [["#controllers", "controller-row"], ["#machine", "card-controllers"]]) {
    mod.draw(at(route, docs));
    drawn[route] = [];
    for (const part of withClass(hosts["view"], cls)) drawn[route].push(...textsOf(part));
  }
  return {last: card.last, merged: card.merged, started: card.started, startedReading: card.startedReading,
          usage: card.usage, usageNone: card.usageNone, modelsSaid: card.modelsSaid, terminal: card.terminal, drawn};
}
emit({READING: mod.READING,
      held: seen(HELD),
      noReport: seen({runs, attention, disk, machine: machineDoc}),
      noRuns: seen({attention, report, disk, machine: machineDoc}),
      neither: seen({attention, disk, machine: machineDoc})});
""")
    reading = out["READING"]
    held = out["held"]
    assert (held["last"], held["merged"]) == ("Did its last task as 2.1.289, today, 01:52.", "4 tasks merged")
    assert (held["started"], held["startedReading"]) == (
        "4 tasks merged · 1 running now · 1 piece of work done directly", False)
    no_report = out["noReport"]
    assert (no_report["last"], no_report["merged"]) == (None, None)
    assert (no_report["started"], no_report["startedReading"]) == ("1 running now", True)
    assert (no_report["usage"], no_report["usageNone"], no_report["modelsSaid"]) == (None, None, None)
    assert no_report["terminal"] == "Installed for the terminal: 2.1.288 (Claude Code)", "what the page does hold"
    no_runs = out["noRuns"]
    assert (no_runs["last"], no_runs["merged"]) == (held["last"], held["merged"])
    assert (no_runs["started"], no_runs["startedReading"]) == (
        "4 tasks merged · 1 piece of work done directly", True)
    assert (out["neither"]["started"], out["neither"]["startedReading"]) == (None, True)
    for name in ("noReport", "noRuns", "neither"):
        for route, texts in out[name]["drawn"].items():
            assert texts and reading in texts, f"{name}, {route}: the card does not say the records are being read"
    for route, texts in held["drawn"].items():
        assert texts and reading not in texts, route


def test_the_controllers_page_opens_with_its_three_figures():
    page = _page("#controllers")
    tiles = page["tiles"]
    assert list(tiles) == ["merged", "direct", "running"]
    assert (tiles["merged"]["label"], tiles["merged"]["figure"], tiles["merged"]["line"]) == (
        "Tasks merged", "4", "of 4 delegated")
    assert (tiles["direct"]["label"], tiles["direct"]["figure"], tiles["direct"]["line"]) == (
        "Direct work", "0", "None recorded")
    assert (tiles["running"]["label"], tiles["running"]["figure"], tiles["running"]["line"]) == (
        "Running now", "2", "Across all dates")
    out = node_view(r"""
const r = copy(report);
r.direct = {total: 3, ended: 2};
emit(at("#controllers", Object.assign({}, HELD, {report: r})).page.tiles.direct);
""")
    assert (out["figure"], out["line"]) == ("3", "2 ended")


def test_controllers_opens_with_work_then_versions_and_keeps_details_in_closed_rows():
    out = node_view(FAKE_DOM + r"""
mod.draw(at("#controllers", HELD));
const view = hosts.view;
const summary = withClass(view, "controllers-summary")[0];
const rows = withClass(view, "controller-row");
const folds = view.querySelectorAll("[data-open]");
emit({h1: headings(view, "H1"), h2: headings(view, "H2"), texts: textsOf(view), codes: codes(view),
      first: view.children[0] === summary, picker: summary.contains(hosts.window),
      labels: headings(summary, "H2"), numbers: withClass(summary, "brief-num").map(n => n.textContent),
      links: withClass(view, "brief-go").map(a => a.getAttribute("href")),
      closed: folds.every(n => n.tagName === "DETAILS" && !n.open && n.children[0].tagName === "SUMMARY"),
      keys:rows.map(n => n.getAttribute("data-open")), summaries:rows.map(n => textsOf(n.children[0])),
      details:rows.map(n => textsOf(n.children[1])),
      copies: withClass(view, "copy").length, imgs: made.filter(el => el.tagName === "IMG").length});
""")
    assert out["h1"] == ["Controllers"] and out["first"] and out["picker"]
    assert out["labels"] == ["Tasks merged", "Direct work", "Running now"]
    assert out["numbers"] == ["4", "0", "2"]
    assert out["h2"] == out["labels"] + ["Work by Controller", "Versions"] and out["links"] == ["#runs"]
    assert out["closed"]
    assert out["keys"] == ["controllers/usage/claude-code", "controllers/usage/codex",
                           "controllers/versions/claude-code", "controllers/versions/codex"]
    work, unused, version, missing = out["summaries"]
    assert work == ["Claude Code", "Merged", "4", "Direct", "1", "Running now", "1",
                    "Fresh tokens per merge", "24,750 fresh tokens", "Approx. · 3 of 4 measured"]
    assert "No merges" in unused
    assert version == ["Claude Code", "Last recorded version", "2.1.289", "today, 01:52", "Terminal now",
                       "2.1.288 (Claude Code)"]
    assert "No version recorded" in missing and "No codex command on this machine's PATH." in missing
    assert EXACT_LINE in out["details"][0] and CONTROLLER_CACHE in out["details"][0]
    assert "claude-opus-5-5 · claude-sonnet-5" in out["details"][0]
    assert "Recorded as claude-code" in out["details"][2] and "/Users/someone/.local/bin/claude" in out["details"][2]
    texts = out["texts"]
    for words in ("Did its last task as 2.1.289, today, 01:52.", "No task of its in the report names a version yet.",
                  "The harnesses and the Controllers' commands were asked today, 17:00."):
        assert words in texts, words
    assert texts.count(LIMIT) == 1, "the one sentence of limit, once on the page"
    assert any("<img src=x onerror=alert(1)>" in text for text in texts) and out["imgs"] == 0
    said = "\n".join(texts)
    assert "ran as" not in said, "the versions before the last are not read as a history"
    assert "skills" not in said.lower(), "a Controller's card says nothing of skills"
    # The card hands the reader no command: the one about the skills is on This machine's own card.
    assert out["codes"] == [] and out["copies"] == 0


def test_controller_coverage_separates_window_only_readings_missing_costs_and_unknown_counts():
    out = node_view(FAKE_DOM + r"""
function seen(change) {
  const r = copy(report);
  change(r.claude_usage, r);
  mod.draw(at("#controllers", {...HELD, report:r}));
  const row = withClass(hosts.view, "controller-row")[0];
  return {work:textsOf(row.children[0]), details:textsOf(row.children[1]),
          version:textsOf(withClass(hosts.view, "controller-row")[2].children[0])};
}
emit({partial:seen(u => {u.headline.without_loop=1; u.tasks[0].controller_versions=[];}),
      noLoop:seen(u => {u.headline.loop_per_task=null; u.headline.without_loop=3;}),
      noReading:seen(u => {u.reading=null; u.headline={};}),
      noRows:seen((u,r) => {delete r.claude_usage;}),
      empty:seen((u,r) => {r.delegated.merged=0; u.tasks=[]; u.direct=[]; u.reading=null; u.headline={};})});
""")
    assert "Approx. · 2 of 4 measured" in out["partial"]["work"]
    assert "Newer work has no version" in out["partial"]["version"]
    assert "No figure" in out["noLoop"]["work"]
    assert any("41,250 fresh tokens" in text for text in out["noLoop"]["details"])
    assert out["noReading"]["work"][2:5] == ["4", "Direct", "1"]
    assert out["noRows"]["work"][2:5] == ["Unknown", "Direct", "Unknown"]
    assert out["empty"]["work"][2:5] == ["0", "Direct", "0"]
    assert "No merges" in out["empty"]["work"]


def test_this_machine_opens_with_setup_and_recent_use_then_expandable_details():
    """The overview keeps each harness and Controller's breakdown in Versions and paths."""
    out = node_view(FAKE_DOM + r"""
const page = at("#machine", HELD).page;
mod.draw(at("#machine", HELD));
const view = hosts["view"];
const links = [];
walk(view, n => { if (n.tagName === "A") links.push(n.attributes.href); });
emit({page, delegates: at("#delegates", HELD).page, controllers: at("#controllers", HELD).page,
      h2: headings(view, "H2"), setup: withClass(view, "machine-item").map(a => a.attributes.href),
      lead: view.children[0].children.map(n => n.classes[1]),
      titles: withClass(view, "brief-title").map(n => n.textContent),
      closed: withClass(view, "brief-fold").every(d => !d.open),
      picker: withClass(view, "machine-details")[0].contains(hosts["window"]),
      folds: withClass(view, "fold").map(f => f.getAttribute("data-open")), texts: textsOf(view), links});
""")
    page = out["page"]
    assert list(page) == ["kind", "brief", "asked", "unsaid", "tiles", "delegates", "controllers", "disk", "reviewers",
                          "skills", "facts", "definitions"]
    assert page["delegates"]["lines"] == out["delegates"]["harnesses"]
    assert page["delegates"]["gone"] == out["delegates"]["gone"]
    assert page["delegates"]["count"] == "2 harnesses"
    assert page["controllers"]["lines"] == out["controllers"]["controllers"]
    assert page["controllers"]["others"] == out["controllers"]["others"]
    assert page["controllers"]["count"] == "2 Controllers"
    tile = page["tiles"]["controllers"]
    assert (tile["label"], tile["figure"], tile["line"]) == ("Controllers", "2", "Claude Code and Codex")
    assert out["lead"][-3:] == ["machine-notices", "machine-tools", "machine-recent"]
    assert out["setup"] == ["#delegates", "#controllers", "#skills"]
    assert out["closed"] and out["picker"]
    assert out["titles"] == ["Check your Routemark skills", "Check delegates", "Versions and paths",
                             "Storage and cleanup", "Reviewers", "Records and definitions"]
    assert out["h2"] == ["Recently used models", "Details", "Delegates", "Controllers", "Disk, per project",
                         "Reviewers", "Records", "What the figures count"]
    # One line per harness that opens to its providers, each of which opens to its models; one per Controller.
    for key in ("machine/harness/opencode", "machine/provider/opencode|ollama-cloud",
                "machine/more/opencode|ollama-cloud", "machine/harness/prime", "machine/harness/aider",
                "machine/controller/claude-code", "machine/controller/codex"):
        assert key in out["folds"], key
    assert len(out["folds"]) == len(set(out["folds"]))
    texts = out["texts"]
    for words in ("opencode", "version 1.18.34", "4 providers listed · 3 models used here · 4 tasks · 0 failed attempts · 1 sent back by review",
                  "its list was not read · 1 model used here", "not found on this machine now · 1 model used here",
                  "Claude Code", "Did its last task as 2.1.289, today, 01:52.",
                  "Installed for the terminal: 2.1.288 (Claude Code)", "4 tasks merged",
                  "No codex command on this machine's PATH.", "It ran on claude-opus-5-5 and claude-sonnet-5.", LIMIT):
        assert words in texts, words
    assert "#delegates" in out["links"] and "#controllers" in out["links"]
    assert "Harnesses and models used" not in texts, "that card went: the Delegates card holds what it held"


def test_machine_recent_use_preserves_identity_and_leaves_discovery_order_alone():
    out = node_view(FAKE_DOM + r"""
const m = copy(machineDoc);
const used = m.discover.used;
used[2].last_used = "not a timestamp";
used[3].last_used = "2026-09-24T14:00:00-04:00";
used.push({...used[0], effort: "high", last_used: "2026-09-24T17:00:00Z"});
const a = copy(attention);
a.used = copy(used);
const before = JSON.stringify(m);
const model = at("#machine", {...HELD, machine: m, attention: a});
mod.draw(model);
const table = withClass(hosts.view, "machine-table")[0];
const rows = table.children[1].children;
emit({same: before === JSON.stringify(m), rows: rows.map(row => textsOf(row)),
      links: rows.map(row => row.children[0].children[0].getAttribute("href")),
      checks: model.page.brief.checks, unlisted: model.page.brief.unlisted});
""")
    assert out["same"]
    assert out["rows"] == [
        ["moonshotai/kimi-k3", "openrouter", "prime", "today, 18:00"],
        ["k3, effort level high", "kimi-code-plan-global", "opencode", "today, 17:00"],
        ["k3", "kimi-code-plan-global", "opencode", "today, 16:39"],
    ]
    assert out["links"][1:] == ["#delegate-kimi-code-plan-global~k3~high", "#delegate-kimi-code-plan-global~k3"]
    assert out["checks"] == "1 harness not found · Model list incomplete · 1 used model not listed"
    assert out["unlisted"] == ["opencode does not list ollama-cloud/qwen4-coder."]


def test_machine_setup_notices_and_missing_discovery_do_not_hide_usage_or_invent_counts():
    out = node_view(FAKE_DOM + r"""
function shown(docs) {
  mod.draw(at("#machine", docs));
  const host = hosts.view;
  return {notices: withClass(host, "machine-notices").map(textsOf),
          tools: textsOf(withClass(host, "machine-tools")[0]), codes: codes(host),
          recent: textsOf(withClass(host, "machine-recent")[0])};
}
const a = {...attention, skills: null};
const docs = {...SKILLED, machine: false, attention: a};
const first = copy(skillsDoc);
first.shipped.copied = false;
emit({failed: shown(docs), setup: shown({...docs, skills: first}), stale: shown(SKILLED),
      empty: shown({...docs, attention: {...a, used: []}}), loading: shown({})});
""")
    failed = out["failed"]
    assert not failed["notices"] and failed["tools"].count("The console did not answer.") == 2
    assert "k3" in failed["recent"] and "8 skills" in failed["tools"]
    assert "Set up Routemark skills" in out["setup"]["notices"][0]
    for case in ("setup", "stale"):
        assert out[case]["codes"].count("routemark skills install") == 1
    assert "No model has been used here yet." in out["empty"]["recent"]
    assert "No model has been used here yet." not in out["loading"]["recent"]
    assert not any("0 " in t for t in out["loading"]["tools"] + out["loading"]["recent"])


# ---------------------------------------------------------------- Runs and Projects: the figures first


def test_runs_opens_with_live_work_and_the_queue_then_finished_runs_then_attempt_outcomes():
    out = node_view(FAKE_DOM + r"""
const docs = copy(ALL);
docs.runs.unreadable = [];
docs.runs.waiting_for_a_decision = [];
docs.attention.could_not_say = [];
const page = at("#runs", docs).page;
mod.draw(at("#runs", docs));
const view = hosts["view"];
const first = cls => withClass(view, cls)[0];
const live = first("runs-live"), done = first("runs-list");
const link = n => n.getAttribute("href");
const earlier = withClass(done, "brief-fold")[0];
const top = {stats: textsOf(first("runs-stats")), queue: link(first("brief-go")),
             notices: withClass(first("runs-alerts"), "runs-alert").map(link),
             running: withClass(live, "runs-row").map(link),
             recent: done.children.filter(n => n.classes.includes("runs-row")).map(link),
             earlier: withClass(earlier, "runs-row").map(link),
             closed: view.querySelectorAll("[data-open]").every(d => !d.open),
             heads: headings(view, "H2"), labels: headings(view, "H3")};
mod.draw(at("#runs"));
const incomplete = textsOf(first("runs-live"));
const none = copy(runs);
none.waiting_for_a_decision = null;
const two = copy(runs);
two.waiting_for_a_decision = [attention.review[0], attention.review[1]];
emit({tiles: page.tiles, top, incomplete, lead: page.items[0],
      runs: runs.runs.map(r => "#run-" + r.run), finished: attention.finished.map(r => "#run-" + r.run),
      unknown: at("#runs", {runs: none, attention, report, disk}).page.tiles.decisions,
      two: at("#runs", {runs: two, attention, report, disk}).page.tiles.decisions,
      failures: at("#runs", {runs, attention, report: reportF, disk}).page.tiles.failed,
      sent: at("#runs", {runs, attention, report: reportF, disk}).page.tiles.sentBack,
      before: at("#runs", {}).page.tiles});
""")
    tiles = out["tiles"]
    assert list(tiles) == ["running", "decisions", "finished", "failed", "sentBack"]
    top = out["top"]
    assert top["heads"] == ["Finished runs", "Attempt outcomes"]
    assert top["labels"] == ["Failed attempts", "Sent back by review"]
    assert top["stats"] == ["2 running", "·", "No ended runs need a decision"]
    assert top["queue"] == "#waiting" and len(top["notices"]) == 2
    assert out["lead"]["owner"] == "person" and top["notices"][0] == "#" + out["lead"]["href"]
    assert top["running"] == out["runs"] and top["closed"]
    assert top["recent"] == out["finished"][:5] and top["earlier"] == out["finished"][5:]
    assert "Decisions unknown" in out["incomplete"] and "Run count incomplete" in out["incomplete"]
    running, decisions, finished, failed, sent = (tiles[name] for name in tiles)
    # Two projects the page shows are both called "proj", so each is named with the folder above it.
    assert (running["figure"], running["line"], running["side"]) == ("2", "On rm-demo/proj", "longest 45 min")
    assert (decisions["figure"], decisions["line"]) == ("0", "No run that is over waits for a decision.")
    assert (out["two"]["figure"], out["two"]["line"]) == ("2", "Over, and neither merged nor abandoned.")
    assert "figure" not in out["unknown"]
    assert out["unknown"]["empty"] == "Which runs wait for a decision could not be worked out."
    # How each one ended, from each entry's own word, in one fixed order and never by size.
    assert (finished["figure"], finished["line"]) == (
        "13", "6 merged · 3 abandoned · 1 stopped · 1 interrupted · 2 ended")
    assert finished["notes"] == ["And 2 more, older, that the console does not list."]
    assert (failed["figure"], failed["line"]) == ("0", "None")
    assert (sent["figure"], sent["line"]) == ("1", "Delegate 1")
    assert (out["failures"]["figure"], out["failures"]["line"]) == ("0", "None")
    assert (out["sent"]["figure"], out["sent"]["line"]) == ("2", "Environment 1 · not attributed 1")
    assert all(tile == {"loaded": False, "label": tile["label"]} for tile in out["before"].values())


def test_runs_filters_all_finished_rows_together_and_keeps_the_choices_on_refresh():
    out = node_view(FAKE_DOM + r"""
const docs = copy(ALL);
const last = docs.attention.finished[12];
last.project = "/tmp/beta";
mod.draw(at("#runs", docs));
const view = hosts["view"];
function pickers() { return withClass(view, "runs-filters")[0].children.map(n => n.children[0]); }
function choose(i, value) {
  const pick = pickers()[i];
  pick.value = value;
  pick.listeners.change[0]();
}
const result = () => withClass(withClass(view, "runs-list")[0], "runs-row").map(n => n.getAttribute("href"));
choose(0, "beta");
const project = result();
choose(1, "Failed");
const empty = textsOf(withClass(view, "runs-list")[0]);
const before = pickers()[0];
docs.runs.runs[0].since_last_said = 314;
mod.draw(at("#runs", docs));
const stable = pickers()[0] === before;
docs.attention.finished[0].at = "2026-09-24T16:07:00+00:00";
mod.draw(at("#runs", docs));
const chosen = pickers().map(n => n.value);
const refreshed = result();
choose(0, "");
const failed = result();
choose(1, "");
emit({project, empty, stable, chosen, refreshed, failed, all: result().length, last: "#run-" + last.run,
      active: withClass(withClass(view, "runs-live")[0], "runs-row").length});
""")
    assert out["project"] == [out["last"]]
    assert out["empty"] == ["No finished runs match these filters."]
    assert out["stable"] and out["chosen"] == ["beta", "Failed"] and out["refreshed"] == []
    assert out["failed"] == ["#run-20260924T153000-55aa77", "#run-20260924T152000-66bb88"]
    assert out["all"] == 13 and out["active"] == 2


def test_runs_numbers_only_complete_attempts_and_links_a_decision_once_even_between_polls():
    out = node_view(r"""
const docs = copy(ALL);
const [tip, prev] = docs.attention.finished;
prev.carried_on_by = tip.run;
const task = docs.report.delegated.tasks[0];
Object.assign(task, {run: tip.run, attempts: 2});
const decision = docs.attention.review[0];
docs.runs.waiting_for_a_decision = [decision];
const page = () => at("#runs", docs).page;
const positions = () => page().finished.rows.slice(0, 2).map(row => row.position);
const complete = positions();
task.attempts = 3;
const short = positions();
const notices = () => page().items.filter(i => i.run === decision.run && i.kind !== "question").map(i => i.href);
const both = notices();
docs.attention = null;
emit({complete, short, both, fallback: notices(), run: decision.run});
""")
    assert out["complete"] == ["2 of 2", "1 of 2"] and out["short"] == [None, None]
    assert len(out["both"]) == 1 and out["both"][0].startswith("waiting-")
    assert out["fallback"] == ["run-" + out["run"]]


def test_projects_opens_with_results_and_live_work_then_keeps_folders_and_counting_under_details():
    out = node_view(FAKE_DOM + r"""
const docs = copy(ALL);
docs.runs.unreadable = [];
docs.attention.could_not_say = [];
mod.draw(at("#projects", docs));
const view = hosts["view"];
const entries = withClass(view, "projects-row");
const folds = withClass(view, "brief-fold");
emit({labels: withClass(view, "brief-cell").map(n => headings(n, "H2")[0]), figures: withClass(view, "brief-num").map(textsOf),
      names: entries.map(e => e.getAttribute("href")), rows: entries.map(textsOf),
      folders: withClass(view, "projects-storage").map(textsOf), folds: folds.map(f => f.open === true),
      summaries: withClass(view, "fold-summary").map(textsOf),
      lead: withClass(view, "projects-queue")[0].getAttribute("href"),
      before: at("#projects", {}).page.table.loaded, empty: at("#projects", {...docs, disk: []}).page.disk});
""")
    assert out["labels"] == ["Tasks merged", "Delegate tokens", "Failed attempts", "Running now"]
    assert out["figures"] == [["4", "of 4"], ["247k"], ["0"], ["2"]]
    assert out["names"][:2] == ["#project-proj", "#project-proj~2"]
    assert "Last ·\u2009 same-line pair demo" in out["rows"][0] and "Now ·\u2009 models refactor" in out["rows"][1]
    assert "2 running" in out["rows"][1] and out["lead"] == "#waiting"
    assert "4 of 4" in out["rows"][0] and "All 4 merges" in out["rows"][0]
    assert out["folds"] == [False, False]
    assert out["summaries"][0] == ["Folders, storage and failed attempts", "112.9 MB kept ·\u2009 Whole record"]
    assert out["summaries"][1][0] == "How these figures are counted"
    assert out["folders"][0][0] == "/private/tmp/rm-r23-fan/proj"
    assert all(folder[0] not in row for folder, row in zip(out["folders"], out["rows"]))
    assert "4 failed attempts" in out["folders"][1]
    assert out["before"] is False and out["empty"] is None


def test_project_filters_only_change_the_list_and_keep_the_selection_on_refresh():
    out = node_view(FAKE_DOM + r"""
const docs = copy(ALL);
docs.attention = {asking: [attention.asking[0]], skills: attention.skills};
docs.runs.live_together = [];
docs.runs.unreadable = [];
mod.draw(at("#projects", docs));
const view = hosts["view"];
function names() { return withClass(view, "projects-row").map(n => n.getAttribute("href")); }
function chooseFilter(n) {
  const pick = withClass(view, "delegates-select")[0].children[0].children[0];
  pick.selectedIndex = n;
  pick.listeners.change[0]();
  return names();
}
const queue = withClass(view, "projects-queue")[0];
const queued = chooseFilter(1), live = chooseFilter(2), merged = chooseFilter(3);
docs.report.projects[0].tokens_moved_to_delegate_tasks = 2;
docs.report.delegated.merged_totals.tokens_moved_to_delegate_tasks = 2;
mod.draw(at("#projects", docs));
const refreshed = names();
const coverage = textsOf(view).filter(t => t === "2 of 4 merges").length;
const all = chooseFilter(0);
emit({queued, live, merged, refreshed, all, coverage, lead: queue.getAttribute("href"),
      summary: textsOf(withClass(view, "brief-num")[3])});
""")
    assert out["queued"] == out["live"] == ["#project-proj~2"]
    assert out["merged"] == out["refreshed"] == ["#project-proj"]
    assert len(out["all"]) == 3 and out["coverage"] == 2
    assert out["lead"].startswith("#waiting-question~") and out["summary"] == ["2"]


def test_project_bars_are_relative_to_each_project_and_missing_readings_are_not_zero():
    out = node_view(FAKE_DOM + r"""
const r = copy(report);
const first = r.projects[0];
r.projects.push({...first, project:"/smaller", merged:1, chains_total:2, tokens_moved_to_delegate:null,
                 tokens_moved_to_delegate_tasks:0});
mod.draw(at("#projects", {report:r}));
const view = hosts["view"];
const rows = withClass(view, "projects-row");
const bars = withClass(view, "fill-merged").map(n => n.getAttribute("width"));
const missing = textsOf(rows[1]);
const running = textsOf(withClass(view, "brief-num")[3]);
mod.draw(at("#projects", {report:{projects:[], delegated:{chains_total:0, merged:0}}, runs:{runs:[]}, attention:{}}));
emit({bars, missing, running, empty: textsOf(view), metrics: withClass(view,"brief-num").length});
""")
    assert out["bars"] == ["100.00%", "50.00%"]
    assert "No readings" in out["missing"] and "—" in out["missing"]
    assert "Unknown" in out["missing"] and out["running"] == ["—"]
    assert "Projects appear here after their first run." in out["empty"] and out["metrics"] == 0


# ---------------------------------------------------------------- opened lines stay open


def test_a_line_the_reader_opened_is_still_open_after_the_view_is_drawn_again():
    """`draw` replaces the whole view whenever what it shows changes, and a poll can change it, which would
    close every line the reader opened. Each line has a key of its own; the open ones are open again after a
    redraw, in memory only: the page keeps nothing in storage."""
    out = node_view(FAKE_DOM + r"""
function fold(key) { return withClass(hosts["view"], "fold").filter(f => f.getAttribute("data-open") === key)[0]; }
const KEY = "delegates/provider/opencode|ollama-cloud";
const INNER = "delegates/more/opencode|ollama-cloud";
const OTHER = "delegates/provider/opencode|nvidia";
const seen = {};
mod.draw(at("#delegates", HELD));
const first = fold(KEY);
seen.atFirst = [first.open === true, fold(OTHER).open === true];
first.open = true;
fold(INNER).open = true;
// A poll changes what the view shows (a failure in the report), so the whole view is drawn again.
mod.draw(at("#delegates", Object.assign({}, HELD, {report: reportF})));
seen.drawnAgain = fold(KEY) !== first;
seen.stillOpen = [fold(KEY).open === true, fold(INNER).open === true, fold(OTHER).open === true];
// The reader closes one: the next redraw leaves it closed.
fold(KEY).open = false;
mod.draw(at("#delegates", HELD));
seen.closedStays = [fold(KEY).open === true, fold(INNER).open === true];
// Another page of the section and back: this page's open line is open again, and the other page's are its own.
mod.draw(at("#machine", HELD));
seen.elsewhere = withClass(hosts["view"], "fold").filter(f => f.open === true).length;
const basis = "machine/definition/0";
fold(basis).open = true;
mod.draw(at("#delegates", HELD));
seen.back = [fold(KEY).open === true, fold(INNER).open === true];
mod.draw(at("#machine", HELD));
seen.definition = fold(basis).open === true;
emit(seen);
""")
    assert out == {"atFirst": [False, False], "drawnAgain": True, "stillOpen": [True, True, False],
                   "closedStays": [False, True], "elsewhere": 0, "back": [False, True], "definition": True}
    js = _read("console.js")
    assert "localStorage" not in js and "sessionStorage" not in js, "what is open is kept in memory only"


# ---------------------------------------------------------------- fields the page never read (U2)


def test_every_field_the_page_once_left_unread_changes_what_it_shows():
    """U2: `asking.harness`, `asking.run_ended`, `finished.exit_code`, `finished.did_work`, and `view`'s `now`."""
    out = node_view(r"""
const id = "20260924T151000-77cc99";
function leg(a) { return at("#run-" + id, Object.assign({run: {[id]: null}}, {runs, attention: a, report, disk})).page.route.legs[0].facts; }
const a1 = copy(attention); const a2 = copy(attention);
const e2 = a2.finished.filter(e => e.run === id)[0];
e2.exit_code = 7; e2.did_work = false;
const q = copy(attention); q.asking[0].harness = "prime"; q.asking[0].run_ended = true;
const key = "#waiting-question~20260924T201500-ab12cd~1";
emit({legs: [leg(a1), leg(a2)],
      question: [at(key).page.detail.facts[0], at(key, {runs, attention: q, report, disk}).page.detail.facts[0]],
      now: [at("#waiting").page.items[0].age, at("#waiting", ALL, null, "2026-09-24T23:00:00+00:00").page.items[0].age]});
""")
    assert {"label": "exit code", "value": "-2"} in out["legs"][0]
    assert {"label": "work", "value": "did work"} in out["legs"][0]
    assert {"label": "exit code", "value": "7"} in out["legs"][1]
    assert {"label": "work", "value": "did none"} in out["legs"][1]
    # The harness is on the question's fact line; the run's state is the note's to say, once.
    assert "through opencode" in out["question"][0] and "The run" not in out["question"][0]
    assert "through prime" in out["question"][1] and "The run" not in out["question"][1]
    assert out["now"] == ["29 min", "2.5 hours"]


# ---------------------------------------------------------------- drawing: text only, and Copy


def test_draw_puts_everything_in_as_text_and_copy_gives_the_exact_command():
    out = node_view(FAKE_DOM + r"""
(async () => {
  const shown = [];
  const clicked = [];
  let texts = "";
  const keys = at("#waiting").page.items.map(i => "#waiting-" + i.key);
  const docs = Object.assign({run: {"20260924T013743-c1d64d": runDoc}}, SKILLED);
  for (const route of ["#overview", "#runs", "#run-20260924T013743-c1d64d", "#run-20260924T160000-33dd44",
                       "#projects", "#project-proj~2",
                       "#delegates", "#delegate-kimi-code-plan-global~k3", "#machine", "#controllers",
                       "#skills", "#skill-" + SKILL_KEY].concat(keys)) {
    const v = at(route, docs);
    mod.draw(v);
    texts += hosts["view"].textContent + "\n";
    const expected = [];
    (function find(value) {
      if (Array.isArray(value)) value.forEach(find);
      else if (value && typeof value === "object") {
        if (typeof value.text === "string" && typeof value.key === "string" && "whose" in value) expected.push(value.text);
        for (const k of Object.keys(value)) find(value[k]);
      }
    })(v.page);
    const drawn = codes(hosts["view"]);
    for (const text of expected) if (!drawn.includes(text)) shown.push(route + ": " + text);
    const buttons = [];
    walk(hosts["view"], el => { if (el.tagName === "BUTTON" && el.classes.includes("copy")) buttons.push(el); });
    for (const b of buttons) {
      // A command's Copy gives the command; the Copy beside words to say to the Controller gives those words.
      const said = withClass(b.parent, "say-words")[0];
      clicked.push(said ? said.textContent : codes(b.parent)[0]);
      b.click();
    }
  }
  await flush();
  emit({missing: shown,
        scriptAsText: texts.includes("<script>alert(1)</script>"),
        imgAsText: texts.includes("<img src=x onerror=alert(1)>") && texts.includes("<img src=x onerror=alert(3)>"),
        noImgs: made.filter(el => el.tagName === "IMG").length,
        questionBroken: texts.includes("</script> first?\nOr leave"),
        copiedAll: clicked.length >= 15 && JSON.stringify(copied) === JSON.stringify(clicked)});
})();
""")
    assert out["missing"] == [], "a command in the view that was not drawn as a command"
    assert out["scriptAsText"] is True
    assert out["imgAsText"] is True
    assert out["noImgs"] == 0, "drawing a view made a picture"
    assert out["questionBroken"] is True, "F27: the question's escaped line feed is drawn as a line break"
    assert out["copiedAll"] is True


def test_copy_says_copied_and_a_refused_copy_selects_the_command_and_says_so():
    """B4: the Copy button gave no feedback, and a refused clipboard write failed silently."""
    out = node_view(FAKE_DOM + r"""
(async () => {
  mod.draw(at("#waiting-credential~20260924T190000-00aa11"));
  function first() {
    let box = null;
    walk(hosts["view"], el => { if (!box && el.classes && el.classes.includes("command")) box = el; });
    const find = cls => { let f = null; walk(box, el => { if (!f && el.classes && el.classes.includes(cls)) f = el; }); return f; };
    return {button: find("copy"), code: find("command-text"), message: find("copy-failed")};
  }
  let c = first();
  c.button.click();
  await flush();
  const worked = {button: c.button.textContent, copied: c.button.classes.includes("copied"), message: c.message.hidden,
                  text: copied[copied.length - 1]};
  clipboardRefuses = true;
  mod.draw(at("#waiting-review~20260924T180000-11bb22"));
  c = first();
  c.button.click();
  await flush();
  emit({worked, refused: {button: c.button.textContent, hidden: c.message.hidden, message: c.message.textContent,
                          selected: selected[selected.length - 1] === c.code, marked: c.code.classes.includes("is-selected")},
        words: mod.COPY_FAILED});
})();
""")
    assert out["worked"]["button"] == "Copied" and out["worked"]["copied"] is True
    assert out["worked"]["message"] is True
    assert out["worked"]["text"].startswith("routemark merge --run 20260924T190000-00aa11 --clear-credential")
    refused = out["refused"]
    assert refused["hidden"] is False and refused["message"] == out["words"]
    assert refused["selected"] is True and refused["marked"] is True
    assert refused["button"] == "Copy"


def test_a_command_is_drawn_word_by_word_so_it_wraps_only_between_words():
    """R1: the drawn command's text is the command exactly, each word in a span kept whole."""
    out = node_view(FAKE_DOM + r"""
mod.draw(at("#waiting-credential~20260924T190000-00aa11"));
let code = null;
walk(hosts["view"], el => { if (!code && el.tagName === "CODE") code = el; });
emit({text: code.textContent, words: code.children.filter(c => c.nodeType === 1).map(c => [c.classes, c.textContent]),
      command: at("#waiting-credential~20260924T190000-00aa11").page.detail.commands[0].text});
""")
    assert out["text"] == out["command"]
    assert all(classes == ["command-word"] and " " not in word for classes, word in out["words"])
    assert " ".join(word for _, word in out["words"]) == out["command"]


def test_a_poll_that_changed_nothing_leaves_the_view_as_it_was():
    """B1: the view is drawn again only when what it shows changed, so a selection or a focus survives."""
    out = node_view(FAKE_DOM + r"""
mod.draw(at("#overview"));
const before = withClass(hosts.view, "brief-live")[0];
const picker = hosts.window.parent;
mod.draw(at("#overview", copy(ALL)));
const same = withClass(hosts.view, "brief-live")[0] === before;
const changed = copy(ALL);
changed.attention.asking.push({run: "20260924T210000-ee0011", project: "/p", harness: "opencode", number: 1, at: NOW,
  question: "A new question?", cut: false, run_ended: false, command: "routemark answer --run 20260924T210000-ee0011"});
mod.draw(at("#overview", changed));
emit({same, redrawn: withClass(hosts.view, "brief-live")[0] !== before, shown: hosts.view.textContent.includes("3 questions"),
      kept: picker === hosts.window.parent && hosts.view.contains(picker)});
""")
    assert out == {"same": True, "redrawn": True, "shown": True, "kept": True}


def test_every_panel_says_something_before_and_after_its_document_loads():
    """B11: with nothing to show a panel says so; before its document has loaded it says it is reading."""
    out = node_view(FAKE_DOM + r"""
function panels(docs) {
  mod.draw(at("#overview", docs));
  const said = [];
  walk(hosts["view"], el => {
    if (el.tagName === "SECTION" && el.classes.includes("card")) {
      const h2 = el.children.find(c => c.classes && c.classes.includes("card-head"));
      said.push([h2 ? h2.textContent : "", el.textContent.length > (h2 ? h2.textContent.length : 0)]);
    }
  });
  return said;
}
const empty = {
  runs: {runs: [], unreadable: [], live_together: []},
  attention: {now: NOW, asking: [], credential_findings: [], review: [], branch_moved: [], skills: null,
              finished: [], finished_more: 0, failures_by_project: [], used: [], could_not_say: []},
  report: {projects: [], delegated: {chains_total: 0, tasks: []}, failures: {counted: 0, by_attribution: {}},
           track_record: {by_delegate: []}, reviewers: {by_reviewer: []}},
  disk: []
};
emit({before: panels({}), loaded: panels(empty), reading: mod.READING,
      text: hosts["view"].textContent});
""")
    assert len(out["before"]) == 5 and all(said for _, said in out["before"])
    assert len(out["loaded"]) == 5 and all(said for _, said in out["loaded"])
    for sentence in ("Nothing waiting", "No runs in progress", "No task has finished yet.",
                     "No attempt has failed or been sent back.", "No delegate has been used yet.", "No project has a run yet.",
                     "Nothing has finished yet."):
        assert sentence in out["text"], sentence


# ---------------------------------------------------------------- the loop: documents, ended, last looked, theme


def test_the_warning_names_just_the_failed_documents_until_their_next_success():
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + r"""
(async () => {
  const wired = load();
  const ended = document.getElementById("ended");
  const seen = {};
  seen.fourAtOnce = pending.map(r => r.path).join(",") === "/api/runs,/api/attention,/api/report,/api/disk" &&
    pending.every(r => r.opts.cache === "no-store" && r.opts.credentials === "same-origin" && !r.opts.method &&
                       !("body" in r.opts));
  answer("/api/attention", null);
  answer("/api/runs", {runs: [], unreadable: [], live_together: []});
  answer("/api/report", {});
  answer("/api/disk", []);
  await flush();
  seen.shown = ended.hidden === false && ended.textContent.includes("Queue and recent activity") &&
               !ended.textContent.includes(wired.ENDED_LINE) && !codes(ended).length;
  const fast = timers.filter(t => t.ms === 5000);
  const slow = timers.filter(t => t.ms === 60000);
  seen.timers = fast.length === 1 && slow.length === 1;
  fast[0].fn();
  answer("/api/runs", {runs: [], unreadable: [], live_together: []});
  answer("/api/attention", {now: NOW, asking: [], finished: []});
  await flush();
  seen.hidden = ended.hidden === true;
  slow[0].fn();
  answer("/api/report", {});
  answer("/api/disk", null);
  await flush();
  seen.again = ended.hidden === false && ended.textContent.includes("Storage") &&
               ended.textContent.includes("Last updated") && !codes(ended).length;
  slow[0].fn();
  answer("/api/report", {});
  answer("/api/disk", []);
  await flush();
  seen.hiddenAgain = ended.hidden === true;
  emit(seen);
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
""")
    assert out == {"fourAtOnce": True, "shown": True, "timers": True, "hidden": True, "again": True,
                   "hiddenAgain": True}


# A poll's tick while that document's last ask has not answered, counted by the asks of its path.
ONE_AT_A_TIME = r"""
function asksOf(path) { return pending.filter(r => r.path === path).length; }
function fire(timer, times) { for (let i = 0; i < times; i++) timer.fn(); }
"""


def test_a_document_is_asked_for_again_only_once_its_last_ask_has_answered():
    """The speed round, part C (ROU-165, cause 4): a slow answer no longer piles asks up behind it. With a
    `fetch` that never answers, three ticks of the five-second poll add no ask for `/api/runs`, and three of
    the once-a-minute poll none for `/api/report`; once the ask has answered, the next tick asks again."""
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + ONE_AT_A_TIME + r"""
(async () => {
  load();
  const seen = {};
  const fast = timers.filter(t => t.ms === 5000)[0];
  const slow = timers.filter(t => t.ms === 60000)[0];
  seen.atLoad = [asksOf("/api/runs"), asksOf("/api/attention"), asksOf("/api/report"), asksOf("/api/disk")];
  fire(fast, 3);
  fire(slow, 3);
  await flush();
  seen.whileUnanswered = [asksOf("/api/runs"), asksOf("/api/attention"), asksOf("/api/report"), asksOf("/api/disk")];
  answer("/api/runs", runs); answer("/api/attention", attention);
  answer("/api/report", report); answer("/api/disk", disk);
  await flush();
  fire(fast, 1);
  fire(slow, 1);
  await flush();
  seen.afterAnAnswer = [asksOf("/api/runs"), asksOf("/api/attention"), asksOf("/api/report"), asksOf("/api/disk")];
  seen.drawn = hosts["view"].textContent.includes("kimi-code-plan-global");
  emit(seen);
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
""")
    assert out["atLoad"] == [1, 1, 1, 1]
    assert out["whileUnanswered"] == [1, 1, 1, 1], "a tick finds the ask still out and adds none"
    assert out["afterAnAnswer"] == [2, 2, 2, 2], "the next tick after an answer asks again"
    assert out["drawn"] is True


def test_an_ask_that_fails_frees_its_document_so_the_next_tick_asks_again():
    """A refused answer (not ok) and a promise that rejects each end the ask: the name is free again, `failed`
    says so as before, and the next tick asks; one still out keeps its tick from asking."""
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + ONE_AT_A_TIME + r"""
(async () => {
  load();
  const ended = document.getElementById("ended");
  const seen = {};
  const fast = timers.filter(t => t.ms === 5000)[0];
  const slow = timers.filter(t => t.ms === 60000)[0];
  answer("/api/runs", 500);                 // refused
  answer("/api/attention", null);           // the promise rejects
  answer("/api/report", 503);
  answer("/api/disk", null);
  await flush();
  seen.saidEnded = !ended.hidden && codes(ended).join() === "routemark console";
  fire(fast, 1);
  fire(slow, 1);
  await flush();
  seen.afterFailures = [asksOf("/api/runs"), asksOf("/api/attention"), asksOf("/api/report"), asksOf("/api/disk")];
  answer("/api/runs", runs);                // attention's second ask stays out
  answer("/api/report", report);            // disk's second ask stays out
  await flush();
  fire(fast, 2);
  fire(slow, 2);
  await flush();
  seen.oneStillOut = [asksOf("/api/runs"), asksOf("/api/attention"), asksOf("/api/report"), asksOf("/api/disk")];
  seen.stillPartial = !ended.hidden && !codes(ended).length && ended.textContent.includes("Storage") &&
                      !ended.textContent.includes("Report could not");
  answer("/api/attention", attention); answer("/api/disk", disk);
  await flush();
  seen.hiddenOnceAllAnswered = ended.hidden === true;
  emit(seen);
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
""")
    assert out["saidEnded"] is True
    assert out["afterFailures"] == [2, 2, 2, 2], "a failed ask frees the name"
    assert out["oneStillOut"] == [3, 2, 3, 2], "an answered name is asked again; one still out is not"
    assert out["stillPartial"] is True
    assert out["hiddenOnceAllAnswered"] is True


def test_an_ask_that_never_settles_is_let_go_after_a_minute_and_the_next_tick_asks_again():
    """The speed round's review (finding 6 of the first reviewer): an ask that never settled pinned its
    document for the life of the page. A tick clears a name whose ask began more than `COUNT_EVERY_MS` ago,
    the page's own constant, and asks again; the let-go ask's late answer, if it ever comes, is not taken."""
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + ONE_AT_A_TIME + r"""
let clock = 1700000000000;
Date.now = () => clock;
(async () => {
  load();
  const seen = {};
  const fast = timers.filter(t => t.ms === 5000)[0];
  const slow = timers.filter(t => t.ms === 60000)[0];
  clock += 59000;
  fire(fast, 3);
  fire(slow, 1);
  await flush();
  seen.underAMinute = [asksOf("/api/runs"), asksOf("/api/attention"), asksOf("/api/report"), asksOf("/api/disk")];
  clock += 1001;
  fire(fast, 1);
  fire(slow, 1);
  await flush();
  seen.overAMinute = [asksOf("/api/runs"), asksOf("/api/attention"), asksOf("/api/report"), asksOf("/api/disk")];
  fire(fast, 2);
  fire(slow, 2);
  await flush();
  seen.theNewAskStillOut = [asksOf("/api/runs"), asksOf("/api/attention"), asksOf("/api/report"), asksOf("/api/disk")];
  answer("/api/runs", {now: NOW, runs: [{run: "20260924T151000-aa11bb", project: "/late", controller: "x",
    harness: "opencode", provider: "p", model: "m", started: NOW, since_last_said: 1, alive: true, task: null,
    delegate_usage: null, budget: null}], unreadable: [], live_together: []});   // the let-go ask answers late
  await flush();
  seen.lateAnswerNotTaken = !hosts["view"].textContent.includes("/late");
  answer("/api/runs", runs);                                                          // the current ask answers
  await flush();
  seen.currentAnswerTaken = hosts["view"].textContent.includes("kimi-code-plan-global");
  fire(fast, 1);
  await flush();
  seen.asksAgainAfterTheAnswer = asksOf("/api/runs");
  emit(seen);
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
""")
    assert out["underAMinute"] == [1, 1, 1, 1], "under a minute, an ask still out is not let go"
    assert out["overAMinute"] == [2, 2, 2, 2], "over a minute, the tick lets the ask go and asks again"
    assert out["theNewAskStillOut"] == [2, 2, 2, 2]
    assert out["lateAnswerNotTaken"] is True
    assert out["currentAnswerTaken"] is True
    assert out["asksAgainAfterTheAnswer"] == 3


def test_a_run_document_that_is_not_there_or_does_not_come_never_says_the_console_ended():
    """Only the four documents' polls decide the ended line; `/api/run/<id>` answering 404 or failing does not."""
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + r"""
(async () => {
  location.hash = "#run-20260924T151000-77cc99";
  load();
  const ended = document.getElementById("ended");
  const seen = {};
  seen.asked = pending.map(r => r.path).includes("/api/run/20260924T151000-77cc99");
  answer("/api/runs", runs); answer("/api/attention", attention); answer("/api/report", report); answer("/api/disk", disk);
  answer("/api/run/20260924T151000-77cc99", 404);
  await flush();
  seen.after404 = {hidden: ended.hidden, note: hosts["view"].textContent.includes("The console has no document for this run")};
  location.hash = "#run-20260924T155500-88dd00";
  for (const fn of window.listeners.hashchange) fn();
  answer("/api/run/20260924T155500-88dd00", null);
  await flush();
  seen.afterFailure = {hidden: ended.hidden, note: hosts["view"].textContent.includes("did not give this run's own document")};
  location.hash = "#run-20260924T013743-c1d64d";
  for (const fn of window.listeners.hashchange) fn();
  answer("/api/run/20260924T013743-c1d64d", runDoc);
  await flush();
  seen.withDocument = hosts["view"].textContent.includes("Carried on from attempt 1") &&
                      hosts["view"].textContent.includes("same-line pair demo");
  seen.status = document.getElementById("status-text").textContent;
  emit(seen);
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
""")
    assert out["asked"] is True
    assert out["after404"] == {"hidden": True, "note": True}
    assert out["afterFailure"] == {"hidden": True, "note": True}
    assert out["withDocument"] is True
    assert not out["status"].startswith("Not reading")


def test_a_run_document_the_page_holds_is_kept_while_it_is_asked_for_again_and_when_that_fails():
    """The 60-second poll asks for the run's document again; the one held is replaced only by an answer."""
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + r"""
(async () => {
  const RUN = "20260924T013743-c1d64d";
  location.hash = "#run-" + RUN;
  load();
  const seen = {};
  const drawn = () => hosts["view"].textContent;
  answer("/api/runs", runs); answer("/api/attention", attention); answer("/api/report", report); answer("/api/disk", disk);
  answer("/api/run/" + RUN, runDoc);
  await flush();
  seen.first = drawn().includes("Carried on from attempt 1");
  const slow = timers.filter(t => t.ms === 60000)[0];
  slow.fn();
  answer("/api/report", report); answer("/api/disk", disk);
  await flush();
  seen.whileAskedAgain = drawn().includes("Carried on from attempt 1") && !drawn().includes("Asking the console");
  answer("/api/run/" + RUN, null);
  await flush();
  seen.afterAFailedAskAgain = drawn().includes("Carried on from attempt 1") &&
                              !drawn().includes("did not give this run's own document");
  slow.fn();
  answer("/api/report", report); answer("/api/disk", disk);
  answer("/api/run/" + RUN, 404);
  await flush();
  seen.afterA404 = drawn().includes("The console has no document for this run");
  emit(seen);
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
""")
    assert out == {"first": True, "whileAskedAgain": True, "afterAFailedAskAgain": True, "afterA404": True}


MACHINE_LOOP = r"""
let clock = 1700000000000;
Date.now = () => clock;
const ASKING = %s;
const FAILED = %s;
function go(hash) { location.hash = hash; for (const fn of window.listeners.hashchange) fn(); }
const asks = () => pending.filter(r => r.path === "/api/machine");
const drawn = () => hosts["view"].textContent;
function four() {
  answer("/api/runs", runs); answer("/api/attention", attention); answer("/api/report", report); answer("/api/disk", disk);
}
""" % (json.dumps(MACHINE_ASKING), json.dumps(MACHINE_FAILED))


def test_the_machine_document_is_asked_only_in_its_section_never_twice_at_once_and_never_by_a_poll():
    """Asking the harnesses takes seconds. `/api/machine` is asked only while the address is in the This
    machine section, and then only when the page holds no answer or its answer is older than a minute; never
    from the page's two regular polls; never two asks at once."""
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + MACHINE_LOOP + r"""
(async () => {
  load();
  const seen = {};
  four();
  await flush();
  const fast = timers.filter(t => t.ms === 5000)[0];
  const slow = timers.filter(t => t.ms === 60000)[0];
  seen.timers = timers.map(t => t.ms);
  function polls() { fast.fn(); slow.fn(); four(); }
  polls();
  await flush();
  go("#runs"); go("#projects"); go("#waiting"); go("#overview");
  polls();
  await flush();
  seen.outside = asks().length;
  go("#machine");
  seen.entering = [asks().length, asks()[0].opts.cache, asks()[0].opts.credentials, "method" in asks()[0].opts,
                   "body" in asks()[0].opts];
  seen.saysItIsAsking = drawn().includes(ASKING);
  go("#delegates"); go("#controllers");
  polls();
  await flush();
  seen.whileOneIsOut = asks().length;
  answer("/api/machine", machineDoc);
  await flush();
  seen.shown = drawn().includes("2.1.288 (Claude Code)") && !drawn().includes(ASKING);
  go("#delegates"); go("#machine");
  polls();
  await flush();
  seen.heldAndYoung = asks().length;
  clock += 61000;
  polls();
  await flush();
  seen.oldButNoPollAsks = asks().length;
  go("#runs");
  seen.oldAndOutside = asks().length;
  go("#delegates");
  seen.oldAndInside = asks().length;
  seen.heldWhileAskedAgain = drawn().includes("version 1.18.34") && !drawn().includes(ASKING);
  emit(seen);
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
""")
    assert out["timers"].count(5000) == 1 and out["timers"].count(60000) == 1, "no third poll was added"
    assert out["outside"] == 0, "asked outside the section"
    assert out["entering"] == [1, "no-store", "same-origin", False, False]
    assert out["saysItIsAsking"] is True
    assert out["whileOneIsOut"] == 1, "a second ask while one was out, or a poll asked"
    assert out["shown"] is True
    assert out["heldAndYoung"] == 1, "asked again within a minute"
    assert out["oldButNoPollAsks"] == 1, "a poll asked"
    assert out["oldAndOutside"] == 1
    assert out["oldAndInside"] == 2, "older than a minute and in the section: asked again"
    assert out["heldWhileAskedAgain"] is True


def test_a_failed_ask_of_the_machine_document_leaves_what_the_page_holds_and_never_says_the_console_ended():
    """As a run's own document: only the four documents' polls decide the ended line."""
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + MACHINE_LOOP + r"""
(async () => {
  location.hash = "#machine";
  load();
  const ended = document.getElementById("ended");
  const status = () => document.getElementById("status-text").textContent;
  const seen = {};
  seen.atLoad = pending.map(r => r.path);
  four();
  answer("/api/machine", null);
  await flush();
  seen.firstFailed = {says: drawn().includes(FAILED), records: drawn().includes("kimi-code-plan-global"),
                      ended: ended.hidden, reading: !status().startsWith("Not reading")};
  go("#delegates");
  seen.askedAgain = [asks().length, drawn().includes(ASKING), drawn().includes(FAILED)];
  answer("/api/machine", 500);
  await flush();
  seen.refused = {says: drawn().includes(FAILED), ended: ended.hidden};
  go("#controllers");
  answer("/api/machine", machineDoc);
  await flush();
  seen.held = drawn().includes("2.1.288 (Claude Code)") && !drawn().includes(FAILED);
  clock += 61000;
  go("#machine");
  seen.again = asks().length;
  answer("/api/machine", null);
  await flush();
  seen.afterALaterFailure = {held: drawn().includes("version 1.18.34"), says: drawn().includes(FAILED),
                             ended: ended.hidden, reading: !status().startsWith("Not reading")};
  go("#delegates");
  seen.andAgain = asks().length;
  answer("/api/machine", {now: NOW, discover: null, controllers: null, could_not_say: ["x could not be read."]});
  await flush();
  seen.replaced = !drawn().includes("version 1.18.34") && drawn().includes("x could not be read.");
  emit(seen);
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
""")
    # (The section's overview also asks for the list of skills, for its Skills tile: the Skills round, 2026-10-07.)
    assert sorted(out["atLoad"]) == ["/api/attention", "/api/disk", "/api/machine", "/api/report", "/api/runs",
                                     "/api/skills"], \
        "the address is in the section when the page loads, so it is asked then"
    assert out["firstFailed"] == {"says": True, "records": True, "ended": True, "reading": True}
    assert out["askedAgain"] == [2, True, False], "it holds none, so the next page of the section asks again"
    assert out["refused"] == {"says": True, "ended": True}
    assert out["held"] is True
    assert out["again"] == 4
    assert out["afterALaterFailure"] == {"held": True, "says": False, "ended": True, "reading": True}
    assert out["andAgain"] == 5
    assert out["replaced"] is True, "an answer replaces what was held, whatever it holds"


def test_last_looked_is_written_only_with_the_time_of_an_attention_document_that_loaded():
    """B2: never the browser's clock, never before a successful `/api/attention`: its `now`, then and on hide."""
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + r"""
cookieJar = "routemark_console_last_looked=2026-09-20T10:00:00+00:00";
const listeners = {};
document.addEventListener = function (type, fn) { (listeners[type] = listeners[type] || []).push(fn); };
function hide() {
  document.hidden = true;
  for (const fn of listeners.visibilitychange || []) fn();
  document.hidden = false;
}
const SHOWN = "2026-09-24T21:00:00+00:00";
(async () => {
  const wired = load();
  const seen = {};
  const looked = () => written.filter(w => w.startsWith("routemark_console_last_looked="));
  seen.atLoad = looked();
  answer("/api/runs", {runs: [], unreadable: [], live_together: []});
  answer("/api/attention", null);
  answer("/api/report", {});
  answer("/api/disk", []);
  await flush();
  hide();
  seen.afterAFailedAttentionAndAHide = looked();
  const fast = timers.filter(t => t.ms === 5000)[0];
  fast.fn();
  answer("/api/runs", {runs: [], unreadable: [], live_together: []});
  answer("/api/attention", {now: SHOWN, asking: [], finished: []});
  await flush();
  seen.afterAnAttentionLoad = looked();
  fast.fn();
  answer("/api/runs", {runs: [], unreadable: [], live_together: []});
  answer("/api/attention", null);
  await flush();
  hide();
  seen.afterALaterFailureAndAHide = looked();
  fast.fn();
  answer("/api/runs", {runs: [], unreadable: [], live_together: []});
  answer("/api/attention", {now: "not a time; Path=/", asking: [], finished: []});
  await flush();
  seen.afterANowThatIsNotATime = looked();
  seen.cookie = wired.lastLookedCookie(SHOWN);
  emit(seen);
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
""")
    cookie = out["cookie"]
    assert out["atLoad"] == []
    assert out["afterAFailedAttentionAndAHide"] == []
    assert out["afterAnAttentionLoad"] == [cookie]
    assert out["afterALaterFailureAndAHide"] == [cookie, cookie]
    assert out["afterANowThatIsNotATime"] == [cookie, cookie]


def test_the_theme_switch_goes_system_light_dark_and_keeps_the_choice():
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + r"""
cookieJar = "routemark_console_theme=dark";
load();
const seen = [root.getAttribute("data-theme")];
const button = hosts["theme"];
for (let i = 0; i < 3; i++) { button.click(); seen.push(root.getAttribute("data-theme")); }
emit({seen, written: written.filter(w => w.startsWith("routemark_console_theme=")).map(w => w.split(";")[0]),
      label: button.attributes["aria-label"]});
""")
    assert out["seen"] == ["dark", None, "light", "dark"]
    assert out["written"] == ["routemark_console_theme=system", "routemark_console_theme=light",
                              "routemark_console_theme=dark"]
    assert out["label"] == "Theme: Dark. Changes to System."


# ---------------------------------------------------------------- B16: what the server builds, read by the page


def _served_for_a_built_home(machine) -> dict:
    """The four documents exactly as the console sends them, for a home built by the console's own tests."""
    from test_console import a_machine_with_everything

    return {"ids": a_machine_with_everything(machine),
            "docs": {name: json.loads(console.out(build())) for name, build in (
                ("attention", console.attention), ("runs", console.DOCUMENTS["/api/runs"]),
                ("report", console.DOCUMENTS["/api/report"]), ("disk", console.DOCUMENTS["/api/disk"]))}}


# Fields the server sends that the page does not show, each with its reason.
NOT_SHOWN = {
    "live_together": {"live", "merged", "merged_more", "overlaps"},  # `between` says what overlaps; the rest is `runs`'
    # The Controller's up-front estimate stays in every document as the record it is and is shown nowhere
    # (the founder, 2026-10-07, 6b A; 2026-10-08, 2 A): a key kept, not a field the page forgot.
    "tasks": {"controller_estimate"},
}


def _keys_of(entries: list) -> set[str]:
    return {key for entry in entries if isinstance(entry, dict) for key in entry}


def test_the_page_reads_what_the_server_builds_for_a_built_home_without_a_gap(machine):
    """B16: the page's tests used hand-written fixtures only; nothing tied them to what the server builds."""
    served = _served_for_a_built_home(machine)
    docs = served["docs"]
    run_id = docs["attention"]["finished"][0]["run"]
    if find_spec("routemark.run_document") is not None:  # Track R's module, once integrated
        from routemark import run_document

        finished = [e["run"] for e in docs["attention"]["finished"]]
        built = run_document.build(finished[0]) if finished else None
        if built is not None:
            docs["run"] = {finished[0]: json.loads(console.out(built))}
            run_id = finished[0]
    if "/api/machine" in console.DOCUMENTS:  # the server's track of the This-machine round, once integrated
        docs["machine"] = json.loads(console.out(console.DOCUMENTS["/api/machine"]()))
    if "/api/skills" in console.DOCUMENTS:  # the server's track of the Skills round, once integrated
        # (The tie of the two skills documents, key by key and through the console's own door, is
        # tests/test_console_page_skills.py's; here the list only joins the others on every route.)
        docs["skills"] = json.loads(console.out(console.DOCUMENTS["/api/skills"]()))
    out = node_view(r"""
const docs = %s;
const routes = ["#overview", "#waiting", "#runs", "#projects", "#delegates", "#machine", "#controllers", "#skills",
                "#run-%s"];
const base = mod.view(docs, null, docs.attention.now, {route: "#overview", zone: "UTC"});
const waiting = mod.view(docs, null, docs.attention.now, {route: "#waiting", zone: "UTC"}).page;
for (const item of waiting.items) routes.push("#waiting-" + item.key);
const runsPage = mod.view(docs, null, docs.attention.now, {route: "#runs", zone: "UTC"}).page;
for (const row of runsPage.finished.rows) if (row.href) routes.push("#" + row.href);
for (const row of runsPage.running.rows) if (row.href) routes.push("#" + row.href);
const projects = mod.view(docs, null, docs.attention.now, {route: "#projects", zone: "UTC"}).page;
for (const row of projects.table.rows) routes.push("#" + row.href);
const delegates = mod.view(docs, null, docs.attention.now, {route: "#delegates", zone: "UTC"}).page;
for (const row of delegates.table.rows) if (row.href) routes.push("#" + row.href);
const bad = [];
const kinds = {};
for (const route of routes) {
  const v = mod.view(docs, null, docs.attention.now, {route, zone: "UTC"});
  const text = JSON.stringify(v);
  if (/undefined|\[object Object\]|NaN/.test(text) || text !== JSON.stringify(JSON.parse(text))) bad.push(route);
  kinds[route] = v.page.kind;
}
const controllers = mod.view(docs, null, docs.attention.now, {route: "#controllers", zone: "UTC"}).page;
emit({bad, kinds, waiting: waiting.items.map(i => i.run), finished: runsPage.finished.rows.map(r => r.run),
      running: runsPage.running.rows.map(r => r.run), projects: projects.table.rows.map(r => r.path),
      delegates: delegates.table.rows.map(r => r.model), tiles: base.page.tiles,
      harnesses: delegates.harnesses.map(h => h.name), asked: delegates.asked.state,
      controllers: controllers.controllers.map(c => c.name)});
""" % (json.dumps(docs), run_id))
    attention, runs_doc, report_doc = docs["attention"], docs["runs"], docs["report"]
    assert out["bad"] == []
    assert [kind for route, kind in out["kinds"].items() if kind in ("missing", "reading")] == []
    for listed in ("asking", "credential_findings", "review", "branch_moved"):
        for entry in attention[listed]:
            assert entry["run"] in out["waiting"], (listed, entry["run"])
    assert out["finished"] == [entry["run"] for entry in attention["finished"]]
    assert out["running"] == [entry["run"] for entry in runs_doc["runs"]]
    assert [p["project"] for p in report_doc["projects"]] == out["projects"][:len(report_doc["projects"])]
    assert out["delegates"] == [f"{d['provider']}/{d['model']}" for d in report_doc["track_record"]["by_delegate"]]
    assert all(tile["loaded"] for tile in out["tiles"].values())
    # A tripwire for a field the server starts sending that the page's author never met: every field in
    # these lists is NAMED in console.js, or above with its reason. A name proves the word is there, not
    # that the page uses it; the proof, field by field, is the test below (Codex finding 5).
    js = _read("console.js")
    sent = {"asking": _keys_of(attention["asking"]), "credential_findings": _keys_of(attention["credential_findings"]),
            "review": _keys_of(attention["review"]), "branch_moved": _keys_of(attention["branch_moved"]),
            "finished": _keys_of(attention["finished"]), "used": _keys_of(attention["used"] or []),
            "failures_by_project": _keys_of(attention["failures_by_project"]),
            "runs": _keys_of(runs_doc["runs"]), "live_together": _keys_of(runs_doc["live_together"]),
            "tasks": _keys_of(report_doc["delegated"]["tasks"])}
    unread = {name: sorted(key for key in keys - NOT_SHOWN.get(name, set())
                           if not re.search(r"[.]%s\b|\"%s\"" % (re.escape(key), re.escape(key)), js))
              for name, keys in sent.items()}
    assert {name: keys for name, keys in unread.items() if keys} == {}, "fields the page never reads (U2)"
    assert all(sent[name] for name in ("asking", "credential_findings", "review", "finished", "runs", "tasks")), \
        "the built home put nothing in a list this test reads"
    if "machine" in docs:
        # What the server builds for this machine, read by the page: every harness it found is a card, every
        # Controller it found is a card, and every key it sends is named in console.js.
        built = docs["machine"]
        assert out["asked"] == "held"
        assert out["harnesses"] == [h["name"] for h in built["discover"]["harnesses"]]
        assert out["controllers"] == [c["name"] for c in built["controllers"]]
        keys = set(built) | set(built["discover"]) | _keys_of(built["discover"]["harnesses"]) \
            | _keys_of(built["discover"]["used"]) | _keys_of(built["controllers"])
        unnamed = sorted(key for key in keys
                         if not re.search(r"[.]%s\b|\"%s\"" % (re.escape(key), re.escape(key)), js))
        assert unnamed == [], "fields of /api/machine the server sends and the page never reads"


def test_each_field_the_redesign_round_added_changes_what_the_page_shows():
    """Codex finding 5: each field the round added, changed or removed in the documents, changes what the
    page shows. `runs[].kind` and `runs[].finishing`; `credential_findings[].abandon_command`; `whose` on
    the answer, branch-moved and skills entries; and `questions_unread`, which reaches the page as a line
    of `could_not_say`."""
    out = node_view(r"""
const answer = attention.asking[0].command;
const moved = attention.branch_moved[0].command;
const skills = attention.skills.command;
const unreadLine = attention.could_not_say.filter(l => l.indexOf("more questions in its ask folder") >= 0)[0];
function shown(a, r) {
  const docs = {runs: r, attention: a, report, disk};
  const rows = at("#runs", docs).page.running.rows;
  const commands = {};
  for (const item of at("#waiting", docs).page.items) {
    for (const c of at("#waiting-" + item.key, docs).page.detail.commands) commands[c.text] = [c.whose, c.label];
  }
  const machine = at("#machine", docs).page;
  return {task: rows.map(x => x.task), finishing: rows.map(x => x.finishing), commands,
          skills: machine.skills.command ? [machine.skills.command.whose, machine.skills.command.label] : null,
          waitingUnsaid: at("#waiting", docs).page.unsaid, machineUnsaid: machine.unsaid};
}
const got = {asIs: shown(attention, runs)};
function change(name, fn) { const a = copy(attention); const r = copy(runs); fn(a, r); got[name] = shown(a, r); }
change("kindChanged", (a, r) => { r.runs[0].kind = "another task"; });
change("kindRemoved", (a, r) => { delete r.runs[0].kind; });
change("finishingChanged", (a, r) => { r.runs[0].finishing = "Routemark is finishing its own checks."; });
change("finishingRemoved", (a, r) => { delete r.runs[1].finishing; });
change("abandonChanged", (a, r) => { a.credential_findings[1].abandon_command = "routemark abandon --run changed"; });
change("abandonRemoved", (a, r) => { delete a.credential_findings[1].abandon_command; });
change("askingWhoseChanged", (a, r) => { a.asking[0].whose = "you, in person"; });
change("askingWhoseRemoved", (a, r) => { delete a.asking[0].whose; });
change("movedWhoseChanged", (a, r) => { a.branch_moved[0].whose = "you, in person"; });
change("movedWhoseRemoved", (a, r) => { delete a.branch_moved[0].whose; });
change("skillsWhoseChanged", (a, r) => { a.skills.whose = "you, in person"; });
change("skillsWhoseRemoved", (a, r) => { delete a.skills.whose; });
change("unreadRemoved", (a, r) => { a.could_not_say = a.could_not_say.filter(l => l !== unreadLine); });
emit({got, answer, moved, skills, unreadLine, abandon: attention.credential_findings[1].abandon_command});
""")
    got, answer, moved, abandon = out["got"], out["answer"], out["moved"], out["abandon"]
    person = ["person", "Yours, in person, in a terminal of your own"]
    controller = ["controller", "The Controller's"]
    as_is = got["asIs"]
    # runs[].kind: the running row's task name.
    assert as_is["task"][0] == "models refactor"
    assert got["kindChanged"]["task"][0] == "another task"
    assert got["kindRemoved"]["task"][0] is None
    # runs[].finishing: Routemark's own words while it finishes its checks.
    assert as_is["finishing"] == [None, _fixture("runs.json")["runs"][1]["finishing"]]
    assert got["finishingChanged"]["finishing"][0] == "Routemark is finishing its own checks."
    assert got["finishingRemoved"]["finishing"][1] is None
    # credential_findings[].abandon_command: the Controller's "let it go" beside a finding.
    assert as_is["commands"][abandon] == ["controller", "The Controller's: let it go"]
    assert got["abandonChanged"]["commands"]["routemark abandon --run changed"] == as_is["commands"][abandon]
    assert abandon not in got["abandonChanged"]["commands"] and abandon not in got["abandonRemoved"]["commands"]
    # whose, on the answer, branch-moved and skills entries: the command's owner and its label.
    assert as_is["commands"][answer] == controller
    assert got["askingWhoseChanged"]["commands"][answer] == person
    assert got["askingWhoseRemoved"]["commands"][answer] == [None, None]
    assert as_is["commands"][moved] == controller
    assert got["movedWhoseChanged"]["commands"][moved] == person
    assert got["movedWhoseRemoved"]["commands"][moved] == [None, None]
    assert as_is["skills"] == controller and as_is["commands"][out["skills"]] == controller
    assert got["skillsWhoseChanged"]["skills"] == person
    assert got["skillsWhoseChanged"]["commands"][out["skills"]] == person
    assert got["skillsWhoseRemoved"]["skills"] == [None, None]
    assert got["skillsWhoseRemoved"]["commands"][out["skills"]] == [None, None]
    # questions_unread, as the server says it in could_not_say: said on the waiting page and on this machine.
    assert out["unreadLine"] in as_is["waitingUnsaid"] and out["unreadLine"] in as_is["machineUnsaid"]
    assert out["unreadLine"] not in got["unreadRemoved"]["waitingUnsaid"]
    assert out["unreadLine"] not in got["unreadRemoved"]["machineUnsaid"]


def test_what_a_runs_controller_was_told_changes_what_the_page_shows_one_click_down():
    """OBS-9: `controller_told`, the sentences of `wake.told_said`, on a running run, on a run waiting on a
    decision and on a finished one, is shown one click down (the founder: figures first, notes one click
    down): on the running row in full, on the waiting run's own page, and where a finished run's route ends.
    Null, as on every run with no wake, shows nothing."""
    out = node_view(r"""
const live = runs.runs[0].run;
const waitingRun = attention.review[0].run;
const finishedRun = attention.finished.filter(f => !f.carried_on_by)[0].run;
const SAID = "Its Controller (Codex chat 01a13db7…) was told at 10:40:03 UTC that it ended.";
function shown(a, r) {
  const docs = {runs: r, attention: a, report, disk};
  const row = at("#runs", docs).page.running.rows.filter(x => x.run === live)[0];
  const items = at("#waiting", docs).page.items.filter(i => i.run === waitingRun);
  return {row: row.told, facts: at("#waiting-" + items[0].key, docs).page.detail.facts,
          end: at("#run-" + finishedRun, docs).page.route.end.lines};
}
const got = {asIs: shown(attention, runs)};
function change(name, fn) { const a = copy(attention); const r = copy(runs); fn(a, r); got[name] = shown(a, r); }
change("running", (a, r) => { r.runs[0].controller_told = [SAID]; });
change("waiting", (a, r) => { a.review[0].controller_told = [SAID]; });
change("finished", (a, r) => { a.finished.filter(f => f.run === finishedRun)[0].controller_told = [SAID]; });
emit({got, SAID});
""")
    got, said = out["got"], out["SAID"]
    as_is = got["asIs"]
    assert as_is["row"] == [] and said not in as_is["facts"] and said not in as_is["end"], as_is
    assert got["running"]["row"] == [said], got["running"]
    assert said in got["waiting"]["facts"], got["waiting"]
    assert said in got["finished"]["end"], got["finished"]


# ---------------------------------------------------------------- an in-flight task, counted neither way (P2)


IN_FLIGHT = r"""
function inFlight() {
  const r = copy(report);
  const merged = copy(r.delegated.tasks[0]);
  const going = copy(merged);
  going.run = "20260924T200000-ff0001"; going.attempts = 1; going.outcome = "in-flight";
  going.delegate_usage = null; going.tokens_moved_to_delegate = null; going.controller_estimate = null;
  going.note = "in flight: not yet merged or abandoned";
  r.delegated.tasks = [going, merged];
  Object.assign(r.delegated, {chains_total: 2, merged: 1, abandoned: 0, in_flight: 1, attempts_total: 3,
                              attempts_per_merged_task: "2.00", attempts_of_finished_tasks: 2});
  const d = r.track_record.by_delegate[0];
  Object.assign(d, {tasks: 1, merged: 1, abandoned: 0, in_flight: 1, attempts: 3});
  Object.assign(r.projects[0], {chains_total: 2, merged: 1, in_flight: 1});
  return {runs, attention, report: r, disk};
}
"""


def test_project_separates_live_work_from_finished_tasks_and_counts_only_first_attempt_merges():
    out = node_view(IN_FLIGHT + FAKE_DOM + r"""
const docs = inFlight();
const [open, merged] = docs.report.delegated.tasks;
const first = {...merged, run:"20260924T000000-ff0002", attempts:1};
const abandoned = {...first, run:"20260924T000000-ff0003", outcome:"abandoned", tokens_moved_to_delegate:null};
docs.report.delegated.tasks.push(first, abandoned);
Object.assign(docs.report.projects[0], {chains_total:4, merged:2, abandoned:1, tokens_moved_to_delegate_tasks:1});
docs.runs = {runs:[{...runs.runs[0], project:open.project, run:open.run}]};
docs.attention = {asking:[{...attention.asking[0], project:open.project, run:open.run}]};
mod.draw(at("#project-proj", docs));
const view = hosts["view"];
const metrics = () => withClass(view, "brief-num").map(textsOf);
const folds = withClass(view, "brief-fold");
const facts = {labels:withClass(view,"brief-cell").map(n => headings(n,"H2")[0]), metrics:metrics(), summary:withClass(view,"brief-sub").map(textsOf),
               tasks:withClass(view,"detail-task").map(n => n.getAttribute("href")),
               run:withClass(view,"detail-live")[0].getAttribute("href"),
               lead:withClass(view,"detail-focus")[0].getAttribute("href"),
               open:withClass(view,"detail-open").length, closed:folds.every(f => !f.open),
               detail:folds.map(textsOf), dots:withClass(view,"dots").length};
docs.runs.runs = [];
docs.attention.asking = [];
first.attempts = null;
mod.draw(at("#project-proj", docs));
emit({facts, unknown:metrics()[1], hidden:withClass(view,"detail-open").map(n => n.getAttribute("href")),
      missing:withClass(view,"brief-summary").map(textsOf)});
""")
    shown = out["facts"]
    assert shown["labels"] == ["Tasks merged", "First-attempt merges", "Delegate tokens", "Running now"]
    assert shown["metrics"] == [["2", "of 4"], ["1", "of 2"], ["247k"], ["1"]]
    assert shown["summary"][1:] == [["1 merged after retries"], ["1 of 2 merges"], ["1 in the queue"]]
    assert shown["run"] == "#run-20260924T200000-ff0001" and shown["open"] == 0
    assert shown["lead"].startswith("#waiting-question~20260924T200000-ff0001~")
    assert shown["tasks"] == ["#run-20260924T013743-c1d64d", "#run-20260924T000000-ff0002", "#run-20260924T000000-ff0003"]
    assert shown["closed"] and shown["dots"] == 0 and "4 attempts on 3 finished tasks" in shown["detail"][1]
    assert out["unknown"] == ["—"] and out["hidden"] == [shown["run"]]
    assert ["Attempts unavailable"] in out["missing"]


def test_project_filters_before_folding_older_tasks_and_remembers_each_projects_own_view():
    out = node_view(FAKE_DOM + r"""
const docs = copy(ALL);
const rows = docs.report.delegated.tasks;
for (let j=0; j<3; j++) {
  rows.push({...rows[0], run:"20260924T010000-ff000"+j, attempts:1, outcome:j===2?"abandoned":"merged"});
}
Object.assign(docs.report.projects[0], {chains_total:7, merged:6, abandoned:1});
mod.draw(at("#project-proj", docs));
const view = hosts["view"];
function recent() {
  const body = withClass(view, "detail-body")[0];
  return body.children.filter(n=>n.classes.includes("detail-task")).map(n=>n.getAttribute("href"));
}
function choose(index) {
  const filter = withClass(view,"delegates-select")[0].children[0].children[0];
  filter.selectedIndex = index;
  filter.listeners.change[0]();
  return recent();
}
const earlier = withClass(view,"brief-fold")[0];
const before = [recent(),withClass(earlier,"detail-task").length,!!earlier.open];
earlier.open = true;
const one = choose(2);
const restored = choose(0).length===5 && withClass(view,"brief-fold")[0].open;
choose(2);
mod.draw(at("#project-proj~2",docs));
const other = {heading:headings(view,"H1"), runs:withClass(view,"running-row").length,
               waiting:withClass(view,"waiting-row").length, failures:withClass(view,"detail-failure").length};
mod.draw(at("#project-proj",docs));
emit({before, one, restored, other, back:recent(), title:headings(view,"H1"), metrics:withClass(view,"brief-num").map(textsOf)});
""")
    assert len(out["before"][0]) == 5 and out["before"][1:] == [2, False]
    assert out["one"] == out["back"] == ["#run-20260924T010000-ff0002"] and out["restored"]
    assert out["metrics"][0] == ["6", "of 7"]
    assert "rm-demo/proj" in out["other"]["heading"][0] and "rm-r23-fan/proj" in out["title"][0]
    assert out["other"]["runs"] == 2 and out["other"]["waiting"] > 1 and out["other"]["failures"] == 4


def test_an_in_flight_tasks_attempts_are_not_counted_per_task_where_its_task_is_not():
    """The fixes run of 2026-10-01: during a running task the delegates table read "1 task, 100% merged,
    3.0 attempts per task": attempts counted the in-flight run's, tasks did not. The report's track record
    says in-flight tasks are not counted, so neither is: one merged task of two attempts, one in flight."""
    out = node_view(IN_FLIGHT + r"""
const docs = inFlight();
const row = at("#delegates", docs).page.table.rows[0];
const overview = at("#overview", docs).page;
const narrowed = at("#overview~kimi-code-plan-global~k3", docs).page.tiles.attempts;
const project = at("#project-proj", docs).page.tiles.attempts;
const delegate = at("#delegate-kimi-code-plan-global~k3", docs).page.tiles.attempts;
const plain = at("#delegates").page.table.rows[0];
emit({row: [row.tasks, row.attempts, row.inFlight], overviewRow: overview.delegates.rows[0].attempts,
      whole: [overview.tiles.attempts.perTask, overview.tiles.attempts.line, overview.tiles.attempts.splitLine],
      narrowed: [narrowed.perTask, narrowed.line], project, delegate, plain: [plain.attempts, plain.inFlight]});
""")
    assert out["row"] == [1, "2.0", "1 in flight, not counted"]
    assert out["overviewRow"] == "2.0"
    # The whole machine's tile is the report's figure, attempts per merged task, as it was published.
    assert out["whole"][0] == "2.00"
    assert out["whole"][1] == ("2 attempts over 1 merged task, abandoned tasks' attempts included. ·\u2009 1 in "
                               "flight, not counted")
    assert out["whole"][2] == "0 in one attempt ·\u2009 1 in two ·\u2009 0 in three"
    assert out["narrowed"] == ["2.0", "per task, over 1 task ·\u2009 1 in flight, not counted"]
    assert out["project"] == {"figure": "2", "line": "2.0 per task · none in one attempt · 1 in flight, not counted"}
    assert out["delegate"]["figure"] == "2.0"
    assert out["delegate"]["line"] == "2 attempts · 1 in flight, not counted"
    assert out["plain"] == ["1.3", None], "nothing in flight: as before"


def test_the_delegates_table_draws_the_in_flight_words_beside_attempts_per_task():
    out = node_view(FAKE_DOM + IN_FLIGHT + r"""
mod.draw(at("#delegates", inFlight()));
const texts = [];
walk(hosts["view"], n => { if (n.nodeType === 3) texts.push(n.textContent); });
emit(texts);
""")
    assert "2.0" in out and "1 in flight, not counted" in out


# ---------------------------------------------------------------- two wording rows


def test_a_judged_attempt_that_ran_no_checks_says_no_checks_ran():
    """Not "0 of 0, passed on every attempt": nothing was checked, so nothing passed."""
    out = node_view(r"""
const id = "20260924T013743-c1d64d";
function view(change) {
  const doc = copy(runDoc); change(doc.attempts);
  const page = at("#run-" + id, Object.assign({run: {[id]: doc}}, ALL)).page;
  const checks = page.facts.filter(f => f.label === "Checks")[0];
  return {value: checks.value, sub: checks.sub,
          judged: page.route.legs.map(l => l.stops.filter(s => s.kind === "judged").map(s => s.text)[0])};
}
emit({none: view(a => { a[0].checks = []; a[1].checks = []; }),
      lastNone: view(a => { a[0].checks.forEach(c => { c.exit_code = 0; }); a[1].checks = []; }),
      firstNone: view(a => { a[0].checks = []; a[1].checks.forEach(c => { c.exit_code = 0; }); })});
""")
    assert out["none"]["value"] == "None"
    assert out["none"]["sub"] == "no checks ran"
    assert all(text.startswith("Judged: no checks ran") for text in out["none"]["judged"]), out["none"]["judged"]
    assert out["lastNone"] == {"value": "None", "sub": "no checks ran", "judged": out["lastNone"]["judged"]}
    assert out["firstNone"]["value"] == "2 of 2"
    assert out["firstNone"]["sub"] == "on the last attempt", "an attempt that ran none did not pass every check"


def test_beside_what_is_kept_on_disk_the_page_says_what_clean_up_takes_back():
    """`routemark clean-up` (cli.py) takes no project: the bare command, with Copy."""
    out = node_view(FAKE_DOM + r"""
const machine = at("#machine").page;
const project = at("#project-proj", {runs, attention, report,
                   disk: [{project: "/private/tmp/rm-r23-fan/proj", bytes: 1500, runs: 2}]}).page.tiles.disk;
mod.draw(at("#machine"));
const texts = [];
walk(hosts["view"], n => { if (n.nodeType === 3) texts.push(n.textContent); });
// Finding 2 of track C's review: the project's storage note, tested where it is DRAWN.
mod.draw(at("#project-proj", {runs, attention, report,
                              disk: [{project: "/private/tmp/rm-r23-fan/proj", bytes: 1500, runs: 2}]}));
const projectTexts = [];
walk(hosts["view"], n => { if (n.nodeType === 3) projectTexts.push(n.textContent); });
emit({cleanUp: machine.disk.cleanUp, project, texts, projectTexts,
      empty: at("#machine", {runs, attention, report, disk: []}).page.disk.cleanUp});
""")
    clean = out["cleanUp"]
    # Finding 3 of track C's review: clean-up takes back what an attempt left in its working area, and the
    # run records stay, so the figure beside it (records and working areas) never falls to nothing.
    assert clean["said"] == ("The figures count the run records and the working areas. routemark clean-up takes "
                             "back what a merged or abandoned attempt left in its working area; the run records "
                             "stay. Nothing of a run that is neither merged nor abandoned is touched.")
    assert clean["command"]["text"] == "routemark clean-up"
    assert clean["command"]["whose"] is None
    assert clean["command"]["label"] == "Takes back what merged or abandoned attempts left in their working areas"
    assert out["project"]["note"] == ("routemark clean-up takes back what a merged or abandoned attempt left in its "
                                      "working area; the run records stay.")
    assert out["project"]["line"] == "Kept for 2 runs"
    assert clean["said"] in out["texts"]
    assert out["project"]["note"] in out["projectTexts"]
    assert out["empty"] is None, "nothing kept: nothing to reclaim"


if __name__ == "__main__":  # pragma: no cover
    sys.exit(pytest.main([__file__, "-q"]))


# ---------------------------------------------------------------- ROU-199: a review that said fail

# The founder's yes to the words sheet (2026-10-24), abandon second: the card leads with carry on and abandon,
# the verdict command is a correction, and what merged on the project since it was judged is said.
FAIL_RUN = "20260924T175000-11cc33"
FAIL_KEY = "#waiting-review~" + FAIL_RUN
CARRY_ON = ('routemark delegate --project /private/tmp/rm-demo/proj --after ' + FAIL_RUN +
            ' --instruction "$INSTRUCTION_FILE"')
CARRY_ON_NOTE = ("$INSTRUCTION_FILE stands for a file holding your new instruction as plain text, and goes in "
                 "place of the variable. The delegate is given the review's findings with it.")
FAIL_SCRIPT = r"""
function failEntry(a) { return a.review.filter(e => e.fact === "fail")[0]; }
function withFail(change) {
  const a = copy(attention);
  const e = failEntry(a);
  e.after_command = %s;
  e.merged_since = [];
  e.merged_since_more = 0;
  change(e);
  return {runs, attention: a, report, disk};
}
function card(docs) {
  const item = at("#waiting", docs).page.items.filter(i => i.run === %s)[0];
  const detail = at(%s, docs).page.detail;
  return {state: item.state, facts: detail.facts, notes: detail.notes,
          commands: detail.commands.map(c => [c.text, c.whose, c.label])};
}
""" % (json.dumps(CARRY_ON), json.dumps(FAIL_RUN), json.dumps(FAIL_KEY))


def _fact_text(fact) -> str:
    """A fact line as read: a string, or its parts with each run link read as the run it names."""
    if isinstance(fact, str):
        return fact
    return "".join(part if isinstance(part, str) else part["run"] for part in fact)


def test_the_fail_card_says_whose_each_step_is_and_offers_the_four_commands_in_the_sheets_order():
    out = node_view(FAIL_SCRIPT + r"""
emit(card(withFail(e => {})));
""")
    assert out["state"] == ("The Controller's to carry on, to abandon, or to correct its review; yours, in person, "
                            "to waive")
    verdict = ('routemark verdict --run ' + FAIL_RUN + ' "$VERDICT" --harness "$REVIEWER_HARNESS" --model '
               '"$REVIEWER_MODEL" --tree 3f2c9d0e1a2b3c4d5e6f708192a3b4c5d6e7f809')
    waiver = 'routemark merge --run ' + FAIL_RUN + ' --waive-review --waived-by "$YOUR_NAME" --reason "$WHY"'
    assert out["commands"] == [
        [CARRY_ON, "controller", "The Controller's: carry it on with the findings"],
        ["routemark abandon --run " + FAIL_RUN, "controller", "The Controller's: let it go"],
        [verdict, "controller", "The Controller's: correct its review"],
        [waiver, "person", "Yours, in person, in a terminal of your own: merge without a review"],
    ]


def test_the_fail_card_says_what_merged_on_the_project_since_it_was_judged_each_run_a_link():
    out = node_view(FAIL_SCRIPT + FAKE_DOM + r"""
const docs = withFail(e => {
  e.merged_since = [{run: "20260924T184000-aa0001", controller: "Sam's Controller", merged: "2026-09-24T18:40:00+00:00"},
                    {run: "20260924T190000-aa0002", controller: "not recorded", merged: null}];
  e.merged_since_more = 3;
});
const shown = card(docs);
const none = card(withFail(e => {}));
const unsaid = card(withFail(e => { e.merged_since = null; e.merged_since_more = null; }));
mod.draw(at(FAIL_KEY_ROUTE, docs));
const links = [];
walk(hosts["view"], el => { if (el.tagName === "A" && /^#run-20260924T1[89]/.test(el.attributes.href || "")) {
  links.push([el.attributes.href, el.textContent]); } });
emit({shown, links, none, unsaid});
""".replace("FAIL_KEY_ROUTE", json.dumps(FAIL_KEY)))
    facts = [_fact_text(fact) for fact in out["shown"]["facts"]]
    assert facts[0] == f"Run {FAIL_RUN}, judged today, 17:55. Its review said fail, recorded today, 18:05."
    assert facts[1] == ("Since it was judged, 5 run(s) merged on this project: run 20260924T184000-aa0001, started by "
                        "Sam's Controller, merged today, 18:40; run 20260924T190000-aa0002, started by not recorded, "
                        "merged not recorded; 3 more.")
    assert facts[2] == "The judged tree: 3f2c9d0e1a2b3c4d5e6f708192a3b4c5d6e7f809"
    assert ["#run-20260924T184000-aa0001", "20260924T184000-aa0001"] in out["links"], out["links"]
    assert ["#run-20260924T190000-aa0002", "20260924T190000-aa0002"] in out["links"], out["links"]
    # Nothing merged since, or a document that does not say: no line.
    for shown in (out["none"], out["unsaid"]):
        assert [_fact_text(fact) for fact in shown["facts"]] == [
            f"Run {FAIL_RUN}, judged today, 17:55. Its review said fail, recorded today, 18:05.",
            "The judged tree: 3f2c9d0e1a2b3c4d5e6f708192a3b4c5d6e7f809"]


def test_the_instruction_file_note_is_on_the_fail_card_only_with_the_carry_on_command():
    out = node_view(FAIL_SCRIPT + r"""
const with_ = card(withFail(e => {}));
const without = card(withFail(e => { e.after_command = null; }));
const others = at("#waiting-review~20260924T180000-11bb22").page.detail.notes;
emit({with_, without, others});
""")
    assert CARRY_ON_NOTE in out["with_"]["notes"], out["with_"]["notes"]
    assert CARRY_ON_NOTE not in out["without"]["notes"]
    assert [command[0] for command in out["without"]["commands"]][0] == "routemark abandon --run " + FAIL_RUN
    assert CARRY_ON_NOTE not in out["others"], "a no-review entry carries no carry-on"


def test_stacked_queue_moves_to_the_selected_detail_and_back_without_jumping_on_poll():
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + r"""
(async () => {
  window.matchMedia = () => ({matches: true});
  location.hash = "#waiting";
  load();
  answer("/api/runs", runs); answer("/api/attention", attention);
  await flush();
  const view = hosts["view"];
  const row = () => withClass(view, "queue-row")[2];
  location.hash = row().getAttribute("href");
  window.listeners.hashchange[0]();
  const atDetail = () => document.activeElement === withClass(view, "detail")[0];
  const opened = atDetail() && scrolled.at(-1) === document.activeElement;
  const back = withClass(view, "queue-back")[0];
  if (back) back.click();
  const returned = document.activeElement === row() && scrolled.at(-1) === row();
  const count = scrolled.length;
  answer("/api/report", report); answer("/api/disk", disk);
  await flush();
  const stayed = scrolled.length === count;
  row().click(); // Same fragment, no hashchange.
  emit({opened, returned, stayed, reopened: atDetail()});
})();
""")
    assert out == dict(opened=True, returned=True, stayed=True, reopened=True)


def test_both_local_pages_have_five_mobile_destinations_and_a_theme_switch():
    for page in ("index.html", "team.html"):
        html = _read(page)
        bar = re.search(r'<nav class="tabbar"[^>]*>(.*?)</nav>', html, re.S)
        assert bar, page
        assert [href.lstrip("/") for href in re.findall(r'href="([^"]+)"', bar[1])] == [
            "#overview", "#machine", "#projects", "#runs", "team"]
        assert 'id="theme"' in html


def test_long_harness_versions_and_jump_links_can_wrap_on_small_screens():
    rules = _css_rules(_read("console.css"))

    def declarations(selector):
        return " ".join(body for selectors, body in rules if selector in selectors)

    assert "overflow-wrap: anywhere" in declarations(".delegates-inventory .brief-summary")
    assert "white-space: normal" in declarations(".delegates-inventory .brief-summary")
    assert "white-space: nowrap" not in declarations(".runs-alert")


def test_phone_bar_retains_full_names_and_has_short_labels_for_the_narrowest_screens():
    for page in ("index.html", "team.html"):
        bar = re.search(r'<nav class="tabbar"[^>]*>(.*?)</nav>', _read(page), re.S)[1]
        assert re.findall(r'<span class="tab-short">([^<]+)</span>', bar) == ["Machine", "Orgs"]
        assert 'aria-label="This machine"' in bar and 'aria-label="Organisations"' in bar


def test_disk_usage_fits_the_card_and_the_machine_summary_wraps_the_version_sentence():
    rules = _css_rules(_read("console.css"))
    assert any(".tile-disk .figure" in selectors and "cqi" in body for selectors, body in rules)
    assert all("white-space: nowrap" not in body for selectors, body in rules if ".fold-version" in selectors)


def test_stacked_queue_does_not_jump_past_the_notice_for_a_missing_item():
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + r"""
(async () => {
  window.matchMedia = () => ({matches: true});
  load();
  answer("/api/runs", runs); answer("/api/attention", attention);
  await flush();
  location.hash = "#waiting-review~20260924T000000-aaaaaa";
  window.listeners.hashchange[0]();
  emit([withClass(hosts["view"], "notice").length, scrolled.length]);
})();
""")
    assert out == [1, 0]


def test_a_link_to_a_queue_item_waits_for_its_detail_and_scrolls_once():
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + r"""
(async () => {
  window.matchMedia = () => ({matches: true});
  location.hash = "#waiting-credential~20260924T190000-00aa11";
  load();
  answer("/api/runs", runs);
  await flush();
  const before = scrolled.length;
  answer("/api/attention", attention);
  await flush();
  answer("/api/report", report); answer("/api/disk", disk);
  await flush();
  emit([before, scrolled.length, document.activeElement === withClass(hosts["view"], "detail")[0]]);
})();
""")
    assert out == [0, 1, True]


def test_delegate_summary_recent_task_links_outcome_filter_and_disclosures():
    out = node_view(FAKE_DOM + r"""
const route = "#delegate-kimi-code-plan-global~k3", docs = copy(HELD);
const row = docs.report.track_record.by_delegate[0];
Object.assign(row, {tasks:7, merged:6, abandoned:1, attempts:9, tokens_moved_to_delegate_tasks:4});
const tasks = docs.report.delegated.tasks;
tasks.push(...["fifth", "sixth", "seventh"].map(run=>({...tasks[0],run})));
tasks[6].outcome="abandoned";
mod.draw(at(route, docs));
const view=hosts.view;
const historyBody=withClass(view, "detail-body")[0];
const first=historyBody.children.filter(n=>n.classes.includes("detail-task"));
const earlier=withClass(historyBody,"brief-fold")[0];
const initial={metrics:withClass(view,"brief-num").map(textsOf), texts:textsOf(view),
               closed:withClass(view,"brief-fold").every(n=>!n.open),
               links:first.map(n=>[n.tagName,n.getAttribute("role"),n.getAttribute("href")]),
               more:withClass(earlier,"detail-task").length};
const filter=withClass(view,"delegates-select")[0].children[0].children[0];
function choose(i){filter.selectedIndex=i;filter.listeners.change[0]();}
earlier.open=true;
choose(2);
const filtered=withClass(historyBody,"detail-task").map(n=>n.getAttribute("href"));
choose(0);
const restored=withClass(historyBody,"brief-fold")[0].open;
Object.assign(row,{too_few_to_compare:true,tokens_moved_to_delegate:null,tokens_moved_to_delegate_tasks:0});
mod.draw(at(route,docs));
emit({initial,filtered,restored,limited:textsOf(view),unmeasured:withClass(view,"brief-num").map(textsOf)});
""")
    initial = out["initial"]
    assert initial["metrics"] == [["6", "of 7"], ["1.3"], ["247k"]]
    assert "4 of 6 merges measured" in initial["texts"]
    assert initial["closed"] and initial["more"] == 2 and len(initial["links"]) == 5
    assert all(tag == "A" and role is None and href.startswith("#run-") for tag, role, href in initial["links"])
    assert out["filtered"] == ["#run-seventh"] and out["restored"]
    assert "Too few finished tasks to compare this delegate yet." in out["limited"]
    assert "No readings" in out["limited"] and out["unmeasured"][-1] == ["—"]


def test_controller_detail_links_to_the_merged_attempt_and_filters_only_its_history():
    out = node_view(FAKE_DOM + r"""
const docs = copy(HELD), route = "#controller-claude-code";
mod.draw(at("#controllers", docs));
const view = hosts.view;
const links = withClass(view, "controller-link").map(n => n.getAttribute("href"));
const model = at(route, docs);
mod.draw(model);
const metrics = () => withClass(view, "brief-num").map(textsOf);
const current = {metrics:metrics(), text:textsOf(view), first:withClass(view,"detail-task")[0].getAttribute("href"),
                 closed:withClass(view, "brief-fold").every(n=>!n.open), count:withClass(view,"model-live").length};
const usage = docs.report.claude_usage;
for (let i=0; i<3; i++) {
  const project = "/work/demo", run = "merge-"+i;
  usage.tasks.push({...usage.tasks[1], run, runs:[run], project});
  docs.report.delegated.tasks.push({...docs.report.delegated.tasks[1], run, project});
}
mod.draw(at(route,docs));
const history = withClass(view,"detail-body")[0], earlier = withClass(history,"brief-fold")[0];
const before = metrics();
const projectFilter = withClass(view,"delegates-select")[0].children[0].children[0];
projectFilter.selectedIndex = 2;
projectFilter.listeners.change[0]();
emit({current, links, before, after:metrics(), more:withClass(earlier,"detail-task").length,
      filtered:withClass(history,"detail-task").map(n=>n.getAttribute("href")),
      missing:at("#controller-missing",docs).page, empty:at("#controller-codex",docs).page});
""")
    assert out["links"] == ["#controller-claude-code", "#controller-codex"]
    current = out["current"]
    assert current["metrics"] == [["4"], ["24,750", "fresh tokens"], ["1"]]
    assert current["closed"] and current["count"] == 1
    assert current["first"] == "#run-20260924T013743-c1d64d"
    for words in ("31,386", "74,745", "Approx. · 3 of 4 merges measured", "1 merge has no Controller token reading.",
                  "2.1.288 (Claude Code)", "2.1.289 · today, 01:52", CONTROLLER_CACHE):
        assert words in current["text"]
    assert out["before"] == out["after"] and out["more"] == 2
    assert out["filtered"] == ["#run-merge-0", "#run-merge-1", "#run-merge-2"]
    assert out["missing"]["back"] == {"label": "Controllers", "href": "controllers"}
    assert out["empty"]["rows"] == [] and out["empty"]["direct"] == {} and len(out["empty"]["open"]) == 1


def test_controller_detail_keeps_full_task_usage_separate_and_uses_only_its_own_readings():
    out = node_view(FAKE_DOM + r"""
const docs = copy(HELD), usage = docs.report.claude_usage;
usage.headline.by_controller = {
  "claude-code":{who:"Claude",tasks:2,loop_per_task:0,fresh_per_task:500,without_loop:1},
  codex:{who:"Codex",tasks:1,loop_per_task:null,fresh_per_task:37215,without_loop:1}
};
Object.assign(usage.tasks[0], {controller:"codex", who:"Codex", loop:null, fresh:37215});
Object.assign(usage.tasks[1], {loop:0, fresh:500});
usage.tasks[2].loop=null;
function show(id) {
  const model = at("#controller-"+id, docs);
  mod.draw(model);
  return {metrics:withClass(hosts.view,"brief-num").map(textsOf), text:textsOf(hosts.view),
          history:textsOf(withClass(hosts.view,"detail-history")[0] || hosts.view)};
}
const claude=show("claude-code"), codex=show("codex");
delete docs.report.claude_usage;
emit({claude,codex,absent:show("claude-code")});
""")
    assert out["claude"]["metrics"] == [["3"], ["0", "fresh tokens"], ["1"]]
    assert "37,215" not in " ".join(out["claude"]["text"])
    assert "1 merge has a full task reading only. The average excludes this work." in out["claude"]["text"]
    assert out["codex"]["metrics"] == [["1"], ["—"], ["0"]]
    assert "37,215 fresh tokens" in " ".join(out["codex"]["text"])
    assert "Attempts" in out["codex"]["history"] and "Controller tokens" not in out["codex"]["history"]
    assert out["absent"]["metrics"] == [["Unknown"], ["—"], ["Unknown"]]


def test_overview_uses_same_queue_owners_as_details_and_keeps_focus_on_the_expanded_row():
    out = node_view(FAKE_DOM + r"""
const previous = at("#overview", ALL);
mod.draw(previous);
const view = hosts.view;
const first = withClass(view, "brief-task")[0];
const same = () => withClass(view, "waiting-row").find(a => a.getAttribute("href") === first.getAttribute("href"));
same().focus();
const docs = copy(ALL);
docs.attention.now = "2026-09-24T21:05:00+00:00";
docs.attention.asking[0].question = "Updated question";
mod.draw(at("#overview", docs));
const queue = at("#waiting", docs).page.items;
emit({owners: previous.page.waiting.owners, groups: queue.map(it => it.group),
      focus: same() === document.activeElement, refreshed: view.textContent.includes("Updated question")});
""")
    assert out["focus"] and out["refreshed"]
    labels = {"person": "for you", "controller": "for the Controller", "info": "for information"}
    assert out["owners"] == " · ".join(
        f"{out['groups'].count(group)} {label}" for group, label in labels.items() if group in out["groups"]
    )


def test_the_overview_summary_respects_partial_token_coverage_and_missing_counts():
    out = node_view(FAKE_DOM + r"""
const docs = copy(ALL);
const d = docs.report.delegated;
const summary = () => at("#overview", docs).page.summary;
d.merged = 4;
d.merged_at_the_first_attempt = 3;
d.merged_after_more_than_one = 1;
d.merged_totals.tokens_moved_to_delegate = 1122;
d.merged_totals.tokens_moved_to_delegate_tasks = 2;
const partial = summary();
delete d.merged_at_the_first_attempt;
delete d.merged_totals.tokens_moved_to_delegate_tasks;
const missing = summary();
d.merged = 0;
emit({partial, missing, none: summary()});
""")
    assert out["partial"] == "4 tasks merged, 3 on the first attempt. Delegates used 1,122 tokens on 2 of those 4 tasks."
    assert out["missing"] == "4 tasks merged."
    assert out["none"] is None


def test_getting_started_copies_the_displayed_prompt():
    out = node_view(FAKE_DOM + r"""
const screen = at("#overview", ALL);
screen.page.firstUse = true;
mod.draw(screen);
const box = withClass(hosts.view, "brief-start")[0];
withClass(box, "copy")[0].click();
emit({words: withClass(box, "say-words")[0].textContent, copied});
""")
    assert out["words"].startswith("What can Routemark use")
    assert out["copied"] == [out["words"]]
