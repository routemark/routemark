"""Harness adapters. One module per harness; the rest of Routemark never names one (SETUP-3).

An adapter is a module in this package. It is thin: it knows the harness's
command line and its output, and nothing about projects, copies or records.

    NAME                     the harness's name
    look()                   None when the harness is not on this machine, otherwise
                             {"name", "executable", "version", "models", "logins"} and,
                             when the harness did not answer, "problem"
    command(executable, task, provider, model, session=None, effort=None)
                             (argv, on_stdin): the argv that runs the harness without
                             interaction, and the text Routemark writes to its STANDARD
                             INPUT and then closes -- the task, unless the harness takes
                             it another way. Routemark runs the argv with the private
                             copy as the working directory. The task belongs on standard
                             input where the harness will take it there: a command line
                             is readable by every user of the machine through `ps`, and a
                             `pkill -f` matching any phrase of the contract ends the
                             harness from outside its own process tree (pilot 2, finding
                             N). A harness that takes nothing that way says so with None,
                             and is given /dev/null as before. Nothing is written to a
                             file on the way: SAFE-4 holds that every byte reaching the
                             disk has been through the redactor, and a task in a
                             temporary file would be the other kind.
                             With `session` -- an id an earlier `read()` returned -- the
                             argv continues that same session instead of starting one,
                             so the delegate keeps what it has already read; every step
                             of the continued session sends all of that again
                             (DELEG-8). A harness that cannot continue a session says so
                             by not taking the argument at all: its `command` keeps the
                             four-argument shape, and Routemark then gives the new
                             attempt a fresh copy and tells the user why.
                             With `effort` -- a level the user gave, a word Routemark
                             passes as it was typed and never maps, names or checks
                             (DELEG-4) -- the argv carries it where the harness's own
                             command line takes the model's effort or thinking level.
                             None is the argv exactly as it is without the argument. A
                             harness whose `command` does not take the argument is given
                             no level, and a level asked of it is a loud Problem naming
                             its skill: the harness accepts, changes or refuses a level,
                             and what it did is stated, never Routemark's to decide
    read(output)             what the harness's output says:
                             {"message": its final words, "usage": {"input", "output", ...}
                             in tokens as the harness reports them or None,
                             "session": an id to continue from or None}, and, only when
                             they apply, FACTS read off the harness's own machine-readable
                             events and never off a tool's output or the model's prose
                             (FIX-2): "harness_error" {"name", "status", "message"}, its
                             own report of a failure; "last_step" {"reason", "output",
                             "said", "called_a_tool", "thought"}, how its last step ended,
                             and with them, where the harness reported both as numbers,
                             {"input", "cache_read"}: what that one step was sent fresh and
                             what it re-read, in tokens, off the same step event (MEAS-9).
                             Together they are the size its session stands at; they are
                             the last step's own, never a sum over steps, and a value that
                             is not a number leaves both out, never guessed. A call the
                             provider refused that reported nothing of its own is not a
                             step: the pair is left as it stood, never made of its zeros;
                             "unreadable", how many lines looked like its events and could
                             not be read; "effort_applied", the level the harness's own event
                             says it is using, a short word, where it says one (never
                             guessed from the level passed, and absent where the harness
                             says none). None of them is a status or a cause
    read_command(session, home=None)
                             The harness's own command for its record of one
                             session, narrowed to an outline, as text, or None. Routemark
                             PRINTS it and never runs it (FIX-2). `home` is a sandboxed
                             chain's private home, where that chain's harness kept it
    read_command_may_write() OPTIONAL. For a harness whose `read_command` does not only
                             read: what it may write, as one clause of text in the
                             adapter's words. Routemark says it in the line it prints the
                             command in, and does not call that command read-only. An
                             adapter without this function, or one that answers None, has
                             a command the line calls read-only
    forget_command(session)  OPTIONAL. The harness's own command for deleting one of
                             its sessions, as text for the user to run. Routemark
                             never runs it (Q-12: a harness's own sessions stay with
                             the harness and the user). A harness whose adapter does
                             not offer this simply has nothing to show for it.
    told_to_the_delegate()   OPTIONAL. One paragraph, as text, that every delegate this harness
                             runs is given, open project or sandboxed, just before how to
                             ask its Controller (delegate.ASKING): what the harness itself
                             does to a delegate that the delegate cannot see coming, in
                             plain words, read from the harness's source. Harness knowledge
                             belongs in its adapter, so the rest of Routemark passes it on
                             without naming the harness. An adapter without this function,
                             or one that answers None, adds nothing.
    inside_a_sandbox(executable)
                             OPTIONAL. What this harness must reach, from inside a sandbox
                             with a PRIVATE home, to still be the user's own harness
                             (SAFE-1). Asked of the harness, never assumed. Paths only, as
                             text: never a value, and Routemark never opens one (SETUP-2).
                             An adapter without this function, or one that answers None,
                             has no answer yet: Routemark says that this harness cannot
                             run on a sandboxed project, and open projects are untouched.
                             Otherwise a dict:
                               "login"        real files the sandboxed harness may READ and
                                              that hold its login. The delegate can read
                                              them too, and Routemark says so to the user.
                               "settings"     real files or directories it may READ:
                                              configuration, a model catalogue.
                               "links"        {a path relative to the private home: a real
                                              path}: symlinks Routemark makes before launch,
                                              for a harness that cannot be pointed by its
                                              environment. Every target is in "login" or
                                              "settings". Inside the private home the four
                                              XDG directories are pinned to their defaults
                                              (.local/share, .config, .cache, .local/state),
                                              so that is where a link goes.
                               "said"         OPTIONAL: sentences, in the adapter's words, that
                                              Routemark prints when a sandboxed run starts, after
                                              what the sandbox gives: what of the user's own the
                                              harness also reads that the sandbox does not show,
                                              and whose decision opening it is (never a stop, never
                                              a grant; the founder's 5 C of 2026-10-19). Each goes
                                              through the credential remover.
                               "environment"  {name: value} added to the launch environment.
                                              Values are paths, or None: a None REMOVES that
                                              variable from the launch, for a harness whose own
                                              variable would otherwise point a sandboxed copy of
                                              it at the user's real files (Codex's review of the
                                              Pi round, 2026-10-18). It cannot move HOME, TMPDIR
                                              or an XDG directory: Routemark's own win.
                                              No path in "login", "settings" or a link's target
                                              is ever the user's home or a directory above it:
                                              `safe_to_grant` below says, and an adapter that
                                              would otherwise hand such a path in answers None
                                              for it instead.
                               "settings_files" OPTIONAL: the harness's own settings files, by
                                              path, each under "settings". The adapter opens
                                              none (DISC-5): Routemark reads each narrowly and
                                              hands the parsed document to `keys_named` below,
                                              for the key files it names (the founder's K1 of
                                              2026-11-10), and on an image project to
                                              `settings_without_typed_values` below, whose
                                              answer goes in as a copy in the file's place. One
                                              Routemark cannot read to its shape is masked whole
                                              on an image project (ROU-213).
                               "read_at_the_top" OPTIONAL: {a folder among "settings": the names of
                                              the files directly in it that the harness reads},
                                              measured, never assumed. On an image project every
                                              other file at the top of that folder reads as empty
                                              inside and is said by name; its folders go in as
                                              they are (the founder's "B: mask the rest" of
                                              2026-11-14). A file the harness needs that is not
                                              listed reads as empty until the list gains it. An
                                              adapter without it has nothing masked by this rule.
                               "not_in_an_image" OPTIONAL: paths from "settings" that an image
                                              run leaves out: none of them is mounted as the
                                              harness's own, and no "environment" variable whose
                                              value is one of them is set inside. A path the
                                              project lists as readable is the user's, as ever,
                                              and goes in at its own path. Measured 2026-11-13:
                                              a harness
                                              inside a container takes such a file in place of
                                              its build's own list, and a file written by a
                                              newer build on the machine is one an older build
                                              in the image cannot read. A sandboxed run keeps
                                              them; a path not in "settings" is ignored.
                             There is no "write": nothing outside the delegate's work area
                             is writable, and that is the founder's to change, not an
                             adapter's. An empty "login" is a harness given none of the
                             user's logins: Routemark says so when the run starts, and
                             starts it (ROU-181).
    keys_named(document, folder, home)
                             OPTIONAL, beside `inside_a_sandbox`. What ONE parsed settings file (a
                             JSON object, in `folder`, for a user whose home is `home`) names of
                             keys: {"key_files": paths on this machine the harness would read a
                             provider's key from, "typed_keys": the names of providers whose key is
                             written in the file itself, "mcp_values": the names of MCP servers
                             whose headers or environment hold a value written in the file itself
                             ("" for a name not to be printed)}. Paths and names only, never a
                             value. On an image project Routemark masks each such file a mount
                             would carry inside and says each at the start; a typed key and the
                             MCP servers' values are said as left out of the copy that goes in
                             (`settings_without_typed_values`). An adapter without it has none
                             masked and none said; one that leaves out "mcp_values" has no MCP
                             server said.
    settings_without_typed_values(document)
                             OPTIONAL, beside `keys_named`. ONE parsed settings file as it goes into
                             an image run's container: the same document with each value
                             `keys_named` calls typed taken out, the entry with it, in the same
                             places and no others, and everything else as it was; a part of another
                             shape left as it is. It opens no file and keeps no value. Routemark
                             writes the answer as plain JSON to a file of its own in the run's box
                             and mounts it read-only over the settings file at every place a mount
                             carries it (the founder's "C: keep them out" of 2026-11-13); the user's
                             own file is never written. An adapter without it has no copy made: its
                             settings files go in as they are.
    IN_THE_RECIPES           OPTIONAL constant, True for a harness the recipes Routemark ships
                             install: said where an image from one of them holds no command of
                             another harness's name (the founder's K2 of 2026-11-10).
    through_the_proxy(provider)
                             OPTIONAL, beside `inside_a_sandbox`. How this harness is pointed at
                             Routemark's proxy for API keys on a sandboxed or an image project
                             (SETUP-2's one exception, `routemark.proxy`), for a provider's name as
                             the harness uses it in harness/provider/model. None for a provider it
                             does not cover, and an adapter without this function covers none: such
                             a run goes as it always has, with an exported key inside the sandbox
                             (on an image project, with no key inside the container), and Routemark
                             says so. Names and addresses only, never a value. A dict:
                               "variable"     the NAME of the environment variable the harness takes
                                              this provider's key from. The delegate is given the
                                              run's pass under that name; the key stays outside.
                               "upstream"     the provider's own origin, `https://host`: the ONE place
                                              the proxy sends this provider's requests. It comes from
                                              here alone; no setting or variable changes it.
                               "header"       the request header the key travels in.
                               "prefix"       what stands before the key in that header ("Bearer ",
                                              or "" for a header that holds the key alone).
                               "path"         the path of the harness's own default address for this
                                              provider: the address the harness is given is the proxy's
                                              origin and this, and the proxy sends the path it is asked
                                              for unchanged to the upstream.
                             The address reaches the harness in ONE of two ways:
                               "file"         the harness's models file, a path relative to the PRIVATE
                                              home, which Routemark writes whole for each attempt (the
                                              founder's 1 A of 2026-10-19: never a file of the user's).
                               "text"         a function of that address giving the file's whole text:
                                              it sets this provider's address and nothing else, so the
                                              harness keeps its built-in models and login rules.
                             or, for a harness that takes the address from a variable (the image
                             round, ROU-200), with no "file" and no "text":
                               "environment"  {NAME: a function of that address giving the variable's
                                              value}: laid over the delegate's launch with the pass, by
                                              the same rule, and setting this provider's address and
                                              nothing else. A NAME the user has exported already is not
                                              replaced: the run then goes as it always has, and
                                              Routemark says so. On an image project nothing of the
                                              machine's environment enters the container, so the user's
                                              own `OPENCODE_CONFIG_CONTENT` is not inside either way and
                                              the proxy's value is the only one there.
                               "taken_first"  NAMES of variables the harness takes before "variable" for
                                              this provider. When one of them is set the harness would
                                              send that and not the pass, so the run goes as it always
                                              has, and Routemark says so.
                               "measured_on"  OPTIONAL: the version NUMBER of the harness this way was
                                              measured on with a real run (the founder's 2 A of
                                              2026-10-30: "recorded with it"). Recorded on the run beside
                                              the proxy's count; a fact, never a reason to refuse (DISC-4).
                             What an answer holds is read in the harness's source and then measured
                             against the real harness, never assumed.
    no_sandbox_answer(executable)
                             OPTIONAL, beside `inside_a_sandbox`. When that has no answer:
                             (what the harness's own commands printed, in shape, and what
                             Routemark needed, as one sentence with no full stop; the one
                             command the user can run to see it themselves). Said in
                             `delegate`'s stop. Every name it took from the harness's
                             output goes through the remover first (SAFE-4).
    mcp_log()                OPTIONAL (ROU-200, the founder's 7 A of 2026-10-30). Where the harness keeps a
                             run's own log, as a path relative to its PRIVATE home, and how one of its lines
                             says an MCP server connected or did not: {"directory": text, "line": a function
                             of one line giving (`connected` or `not_connected`, the server's name, a status
                             word or None), or None for any other line}. Measured on the real harness, never
                             assumed. The adapter opens no file: Routemark reads the log, narrowly
                             (`image.mcp_servers`), and states the servers by name, never a tool's content
    kept_of_a_stream()       OPTIONAL. For a harness whose stream repeats itself: what of it
                             Routemark keeps (OBS-1). Asked once for each of the harness's
                             two streams, and the answer is handed every line of that stream
                             as the harness wrote it. `line(raw)` gives back what is kept of
                             the line: the line itself, or the line's OWN CHARACTERS with a
                             part cut out. Never the line read and written again: what is
                             kept goes through the credential remover next, and the remover
                             must see the form the stream carried (SAFE-4). `ended()`, asked
                             when the stream has stopped, gives back one more line, whole,
                             or None: it is kept as every other line is. What is kept is
                             what `read` is given and what is scanned when the attempt
                             stops, and, through the remover, what reaches the run's log.
                             One thing more is the remover's and not the adapter's (SAFE-4,
                             the founder's answer of 2026-10-09). Where a line as the
                             harness wrote it holds a private key block's first line, and
                             it is a line the adapter cut, the line `ended()` gives back,
                             or a last line the stream stopped in the middle of, which no
                             adapter can cut, what was kept of it is still given to `read`
                             and to the scan, and is not written to the log: one line
                             reading `[removed]` stands for it there. A line the adapter
                             kept whole goes through the remover as every line does. An
                             adapter without this function keeps every line whole, has
                             none of that, and nothing outside an adapter knows a
                             harness's event names.
    carries_usage(raw)       Whether one line of the harness's output, as kept, is an event
                             that carries usage (DELEG-11): the adapter names the event, for
                             the same reason as above. Routemark compares the budget with
                             `reading`'s cumulative figure at each such line and at no other.
    reading()                `read`, one line at a time: `line(raw, arriving=False)` is fed
                             each kept line as it arrives, and `so_far()` answers exactly what
                             `read` would of the lines fed. `read` IS this, fed every line:
                             one reading, never a second counter, so the figure the hold
                             compares while the run goes is the figure `progress` reads off
                             the whole log and the record keeps at the end.

Installing a harness, giving it a login and repairing it are done by the
Controller with the user, from the harness's skill in
src/routemark/shipped/routemark-<name>/. They are not functions here:
Routemark never handles a credential (SETUP-2) and never installs anything by
itself.

Adding a harness means adding a module here and its skill. Nothing else changes.
"""

from __future__ import annotations

import importlib
import os
import pkgutil
import re
import subprocess
from types import ModuleType

_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def adapters() -> list[ModuleType]:
    names = sorted(m.name for m in pkgutil.iter_modules(__path__) if not m.name.startswith("_"))
    return [importlib.import_module(f"{__name__}.{name}") for name in names]


def reading(name: str | None):
    """The `read` of the harness of that name, for a caller that has only what a record says.

    Not a fifth verb: it is the four-verb contract above, looked up by name. A
    record can name a harness this machine has no skill for -- it was delegated
    on another machine, or the skill has been taken away -- and reading its
    output then says nothing rather than raising, because nothing being known
    about a run is a fact a reader reports, not a reason to stop.
    """
    for adapter in adapters():
        if adapter.NAME == name:
            return adapter.read
    return lambda _output: {"message": None, "usage": None, "session": None}


def lines_of(output: str | None):
    """Each line of a harness's output, with whether it is the LAST line and has not ended yet.

    A reader counts the lines that looked like one of the harness's events and could not be read
    (FIX-2: a line the remover broke is otherwise lost without a word). The line a harness is
    still writing is not one of those: `progress` reads the kept log while the run is going, and
    its last line can be half of an event that is still arriving.
    """
    text = output or ""
    lines = text.splitlines()
    unended = bool(text) and not text.endswith(("\n", "\r"))
    for number, line in enumerate(lines):
        yield line, unended and number == len(lines) - 1


def safe_to_grant(path: str) -> bool:
    """Whether a path an adapter would grant a sandboxed harness may be granted at all (SAFE-1).

    Never the user's home, a directory above it, or the root: a grant there is the whole machine's
    files, every login included, however the adapter arrived at it (a program kept directly in the
    home; a link in a harness's own directory that leads back up). And never anything DIRECTLY
    under the home, file or folder: that is where every tool keeps its whole state and its keys
    (a harness's own hidden folder, a shell's credential file), and no installer puts a program's
    code there (Codex's re-check, finding B: Prime's keys folder was also its program's folder).
    Resolved as the sandbox will meet it, so a link to such a place is refused with it.
    """
    real = os.path.realpath(path)
    home = os.path.realpath(os.path.expanduser("~"))
    # By IDENTITY where the path exists, never by spelling alone: on a case-insensitive filesystem
    # `/users/someone` is `/Users/someone`, and `realpath` keeps the spelling it was given (Codex's
    # third look, finding D). The spelling checks stay for a path that does not exist yet.
    if real == "/" or same_place(real, "/") or is_or_above(real, home):
        return False
    return os.path.dirname(real) != home and not same_place(os.path.dirname(real), home)


def same_place(a: str, b: str) -> bool:
    """Whether two paths name one and the same directory or file, by the filesystem's own identity."""
    try:
        return os.path.samestat(os.stat(a), os.stat(b))
    except OSError:
        return False


def is_or_above(path: str, other: str) -> bool:
    """Whether `path` is `other` itself or a directory above it, by identity first and spelling second."""
    real, target = os.path.realpath(path), os.path.realpath(other)
    if real == target or target.startswith(os.path.join(real, "")) or same_place(real, target):
        return True
    here = target
    while True:
        parent = os.path.dirname(here)
        if parent == here:
            return False
        if same_place(parent, real):
            return True
        here = parent


def ask(argv: list[str], timeout: float = 30) -> str | None:
    """Run a harness's own command and return what it printed, or None if it did not answer."""
    try:
        done = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return _ANSI.sub("", done.stdout) if done.returncode == 0 else None
