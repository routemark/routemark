"""The delegate's private copy, and the exact tree it produced (DELEG-2, SAFE-5, JUDGE-1).

`make` hands the delegate a real git repository of its own that shares nothing
writable with the project's: no hardlinked objects, no alternates, and no remote
naming the real repository, so a delegate that pushes has nowhere to push to.

`snapshot` reads back what the delegate produced. It is the one place the
Controller looks at a copy after a delegate has had it, and it gives SAFE-5 by
construction rather than by inspection: git is never pointed at the copy's
`.git`, so the copy's config, hooks, fsmonitor, alternates, gitfile redirect and
`info/attributes` are never consulted and cannot run code or send the answer
somewhere else. Git is asked only two things, both harmless: hash these bytes,
and build a tree from this list. Nothing in the copy chooses a path or a
program, and no path from the copy ever reaches a command line.

`rules_at` reads the ignore rules and the tracked paths as they stood at the
run's start commit, out of the real repository's object store. They are the
Controller's, not the delegate's, so build output stays out of the judged tree
while a `.gitignore` the delegate edits changes nothing but its own bytes. Git
itself reads them, in a scratch repository of ours that holds nothing but those
files, so a rule means what git says it means and not what a matcher of ours
guessed.
"""

from __future__ import annotations

import contextlib
import errno
import os
import shutil
import stat
import subprocess
import tempfile
import weakref
from pathlib import Path

from .errors import Problem, Refusal, the_same_command

ATTEMPT_BRANCH = "routemark-attempt"

# Git cannot hold a `.git` component in a tree: `update-index` drops such a path
# with a warning and still exits 0. We therefore never offer it one, and treat a
# path git drops for any other reason as loud rather than let work go missing.
GIT_DIRECTORY = ".git"
DROPPED = "Ignoring path"

# Nothing in the copy can reach these: the only configuration these calls read
# is the store's, which is ours. `core.hooksPath` is not decoration even so --
# `update-index` runs the `post-index-change` hook out of the git directory's
# own hooks, and an empty hooksPath is what stops it.
NEUTRAL = (
    "-c", "core.hooksPath=",
    "-c", "core.fsmonitor=false",
    "-c", "core.attributesFile=/dev/null",
    # The user's own `~/.config/git/ignore` is found by its path, not by the
    # configuration GIT_CONFIG_GLOBAL points at, so it survives a scrubbed
    # environment. The rules that decide a judgement are the project's.
    "-c", "core.excludesFile=/dev/null",
    "-c", "core.autocrlf=false",
    "-c", "core.symlinks=true",
    "-c", "core.pager=cat",
)


def _git() -> str:
    """The git to run.

    `/usr/bin/git` on macOS is the Xcode shim, which matters when git runs
    inside a sandbox profile that cannot read the Xcode bundle. Nothing here
    runs inside one, so the git on PATH is the git the user has.
    """
    found = shutil.which("git")
    if found is None:
        raise Problem("git is not on the PATH.", "Install git, then run the command again.")
    return found


def _environment(**settings: str) -> dict[str, str]:
    """A fresh environment for git: every inherited GIT_* dropped, config off.

    `GIT_DIR` and `GIT_WORK_TREE` would redirect the call, `GIT_TEMPLATE_DIR`
    plants files (hooks included) into a new repository, and
    `GIT_CONFIG_COUNT`/`KEY_n`/`VALUE_n` is a whole configuration supplied by
    the environment. Dropping the prefix covers all of them and the ones we
    have not thought of.
    """
    environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    environment.update(
        {
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_SYSTEM": "/dev/null",
            "GIT_ATTR_NOSYSTEM": "1",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_OPTIONAL_LOCKS": "0",
        }
    )
    environment.update(settings)
    return environment


def _run(args: list[str], *, cwd: Path, stdin: bytes = b"", ok: tuple[int, ...] = (0,),
         **settings: str) -> subprocess.CompletedProcess:
    """One git call. A failure is loud, and says what git said.

    `ok` is which exit codes are an answer rather than a failure: `check-ignore`
    says "none of these is ignored" with 1.
    """
    try:
        done = subprocess.run(
            [_git(), *NEUTRAL, *args],
            cwd=cwd,
            env=_environment(**settings),
            input=stdin,
            capture_output=True,
        )
    except OSError as error:
        raise Problem(f"git could not be run: {error}.", "Check that git works, then try again.") from None
    if done.returncode not in ok:
        said = done.stderr.decode(errors="replace").strip()
        raise Problem(
            f"git {args[0]} failed: {said or 'no reason given'}.",
            "Fix what git reports, then run the command again.",
        )
    return done


def _said(done: subprocess.CompletedProcess) -> str:
    return done.stdout.decode(errors="replace").strip()


# --- the same scrubbed runner, for a repository the Controller owns ----------


def git(args: list[str], *, cwd: Path, stdin: bytes = b"", ok: tuple[int, ...] = (0,),
        **settings: str) -> subprocess.CompletedProcess:
    """One git call on a repository the Controller owns, scrubbed as everything here is.

    The merge needs plumbing of its own -- bring these objects across, build
    this commit, move this branch -- and it must run with the same environment
    and the same neutralising configuration as the rest of this module, or a
    `GIT_DIR` or an `includeIf` in the ambient configuration decides what
    merges. It is never pointed at a delegate's copy: `snapshot` remains the
    one thing that reads one, and it still never lets git near its `.git`.
    """
    return _run(args, cwd=cwd, stdin=stdin, ok=ok, **settings)


def said(done: subprocess.CompletedProcess) -> str:
    """What a git call printed, stripped. Bytes are decoded leniently: a path is arbitrary."""
    return _said(done)


def head_branch(root: Path) -> str | None:
    """The branch `root` has checked out, as a full ref, or None on a detached HEAD.

    The real repository's own answer, and the only thing that says where an
    attempt started from (MERGE-1). The copy's branch is not it: a copy is
    given a name to work on even when the real repository is on none.
    """
    on = _run(["symbolic-ref", "--quiet", "HEAD"], cwd=Path(root), ok=(0, 1))
    branch = _said(on)
    return branch if branch.startswith("refs/heads/") else None


# --- reading a git object store the Controller owns --------------------------
#
# The real repository and the Controller's own store, never a delegate's copy.
# Both are asked the same two questions: list this tree, and give me these
# bytes.


def tree_entries(treeish: str, *, cwd: Path, **settings: str) -> dict[bytes, tuple[bytes, str]]:
    """Every file in `treeish`, as path -> (the mode git records, the blob id).

    `-z` because a path is arbitrary bytes and one of them may be a newline.
    Submodule entries are left out: nothing Routemark builds puts one in a tree.
    """
    listed = _run(["ls-tree", "-r", "-z", "--full-tree", treeish], cwd=cwd, **settings).stdout
    entries: dict[bytes, tuple[bytes, str]] = {}
    for record in listed.split(b"\0"):
        if not record:
            continue
        head, _, path = record.partition(b"\t")
        mode, _, rest = head.partition(b" ")
        kind, _, blob = rest.partition(b" ")
        if kind == b"blob":
            entries[path] = (mode, blob.decode())
    return entries


def submodules_in(commit: str | None, project_root: Path) -> list[str]:
    """The path of every submodule entry in `commit` (HEAD when None) of the real repository, sorted.

    The commit's own tree is what is read, never `.gitmodules`: what a merged result would take
    out of the branch is the entry (DELEG-12). Where git cannot list it (no repository at this
    folder, no commit yet) the answer is none: `make` says each of those in its own words.
    """
    project_root = Path(project_root)
    if not (project_root / GIT_DIRECTORY).exists():
        return []
    # The commit's own tree, never a `refs/replace` stand-in for it: a private copy is cloned from the commit itself.
    listed = _run(["ls-tree", "-r", "-z", "--full-tree", commit or "HEAD"], cwd=project_root, ok=(0, 128),
                  **NO_REPLACEMENTS)
    if listed.returncode != 0:
        return []
    found = []
    for record in listed.stdout.split(b"\0"):
        head, _, path = record.partition(b"\t")
        if head.split(b" ")[1:2] == [b"commit"]:
            found.append(os.fsdecode(path))
    return sorted(found)


def submodules_said(paths: list[str]) -> str:
    """"a submodule at vendor/library", or "3 submodules (vendor/a, vendor/b, vendor/c)": every one named."""
    if len(paths) == 1:
        return f"a submodule at {paths[0]}"
    return f"{len(paths)} submodules ({', '.join(paths)})"


def no_submodule_to_lose(project_root: Path, commit: str | None = None) -> None:
    """DELEG-12: a project whose commit holds a submodule entry is refused before a delegate starts.

    A private copy records files (`tree_entries` keeps blobs alone), so a result merged from it
    would take the entry out of the branch, and no line would name the path. `commit` is the one
    the attempt's change will be read against; HEAD when None. Called before anything is kept,
    so "Nothing was started" is the whole of it: no record, no copy.
    """
    held = submodules_in(commit, project_root)
    if held:
        it = "the submodule" if len(held) == 1 else "them"
        raise Refusal(
            "DELEG-12",
            f"this project's commit holds {submodules_said(held)}, and a delegate's private copy records files "
            f"only, so merging its result would take {it} out of your branch. Nothing was started.",
            "Routemark does not delegate in a project with a submodule yet. This task is the Controller's to do "
            "directly.",
        )


def blobs(wanted: list[str], *, cwd: Path, **settings: str) -> dict[str, bytes]:
    """The bytes of each blob id, exactly as stored. No filter, no attribute, no conversion."""
    unique = list(dict.fromkeys(wanted))
    if not unique:
        return {}
    said = _run(["cat-file", "--batch"], cwd=cwd, stdin="".join(b + "\n" for b in unique).encode(),
                **settings).stdout
    found: dict[str, bytes] = {}
    at = 0
    for blob in unique:
        end = said.find(b"\n", at)
        header = said[at:end].split(b" ") if end >= 0 else []
        if len(header) != 3 or header[2].isdigit() is False:
            raise Problem(
                f"git could not read the object {blob} back out of {cwd}.",
                "This is a fault in Routemark, or a damaged object store. Report it.",
            )
        size = int(header[2])
        found[blob] = said[end + 1:end + 1 + size]
        at = end + 1 + size + 1  # git writes one newline after each object's bytes
    return found


# --- what the start commit held, for SAFE-4 ----------------------------------

NO_REPLACEMENTS = {"GIT_NO_REPLACE_OBJECTS": "1"}


class AtTheStart:
    """What the start commit held at one path, asked by the credential scan (SAFE-4).

    A hit already in the project when the attempt started, unchanged, in the
    same file and no more often, does not block; `credentials.scan` decides
    that, and this answers the one question it asks of a path: what stood
    there. None for nothing, ("directory", None), ("file", its bytes), ("link",
    the text it points at), or ("other", None) for what cannot be compared.

    Read out of the REAL repository -- the project the run started from --
    with Routemark's own scrubbed git, never out of the delegate's copy, the
    judge's store or anything else a delegate could have written into. One
    `ls-tree` for the listing, when this is made, and one `cat-file --batch`
    kept open for the bytes, asked only for the paths a hit was found at. The
    bytes are handed over and never written anywhere.

    Made on a commit that cannot be listed, it raises `Problem`, and the caller
    compares nothing. A path it cannot answer for -- larger than the scanner
    reads (`most`), or an object git will not hand back -- raises `LookupError`,
    and the scan counts that path's hits as brought in.
    """

    def __init__(self, project_root: Path, start_commit: str, most: int):
        self._root, self._most = Path(project_root), most
        # The commit's own objects, never a `refs/replace` stand-in for them: what is
        # compared with is what that commit id names.
        listed = _run(["ls-tree", "-r", "-z", "-l", "--full-tree", start_commit], cwd=self._root,
                      **NO_REPLACEMENTS).stdout
        self._entries: dict[bytes, tuple[bytes, bytes, bytes, bytes]] = {}
        for record in listed.split(b"\0"):
            if not record:
                continue
            head, _, path = record.partition(b"\t")
            fields = head.split()
            if len(fields) == 4:  # anything else is left out, and a path left out compares with nothing
                self._entries[path] = tuple(fields)
        self._directories = {b"/".join(path.split(b"/")[:n])
                             for path in self._entries for n in range(1, path.count(b"/") + 1)}
        self._reader: subprocess.Popen | None = None
        self._broken = False

    def __call__(self, path: bytes):
        if path in self._directories:
            return ("directory", None)
        if path not in self._entries:
            return None
        mode, kind, blob, size = self._entries[path]
        if kind != b"blob" or not (mode == b"120000" or mode.startswith(b"100")):
            return ("other", None)
        if not size.isdigit() or int(size) > self._most:
            raise LookupError("larger than the scanner reads at the start commit")
        return ("link" if mode == b"120000" else "file", self._bytes_of(blob, int(size)))

    def _bytes_of(self, blob: bytes, size: int) -> bytes:
        """One blob out of the `cat-file --batch` kept open. Anything unexpected ends it for good."""
        if self._broken:
            raise LookupError("git stopped answering for the start commit")
        try:
            if self._reader is None:
                self._reader = subprocess.Popen(
                    [_git(), *NEUTRAL, "cat-file", "--batch"], cwd=self._root,
                    env=_environment(**NO_REPLACEMENTS),
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            self._reader.stdin.write(blob + b"\n")
            self._reader.stdin.flush()
            header = self._reader.stdout.readline().split()
            if header != [blob, b"blob", str(size).encode()]:
                raise OSError("git answered for another object")
            body = self._reader.stdout.read(size)
            if len(body) != size or self._reader.stdout.read(1) != b"\n":
                raise OSError("git's answer was cut short")
            return body
        except OSError as error:
            # Out of step with git is out of step for every later answer too: none is trusted.
            self._broken = True
            raise LookupError(f"git could not read the start commit's object back ({error})") from None

    def close(self) -> None:
        reader, self._reader = self._reader, None
        if reader is None:
            return
        try:
            reader.stdin.close()
            reader.wait(timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            reader.kill()
            reader.wait()
        finally:
            reader.stdout.close()

    def __enter__(self) -> "AtTheStart":
        return self

    def __exit__(self, *_) -> None:
        self.close()


# --- the ignore rules the Controller owned at the start commit ---------------


IGNORE_FILE = b".gitignore"

# The only thing that reads a rule is git. `--no-index` because the scratch
# repository has no index and the paths asked about need not exist in it at
# all; `-z` because a path is arbitrary bytes and one of them may be a newline.
CHECK_IGNORE = ["check-ignore", "--no-index", "--stdin", "-z"]


class Ignored:
    """What the start commit's `.gitignore` files exclude, and what it tracked.

    The rules come out of the real repository and are written, as the files
    they are, into a scratch repository of the Controller's that holds nothing
    else. Git answers what they exclude, so a rule means exactly what it means
    for the user: a `**` that does not cross a separator, a POSIX bracket
    expression, a negation, a nested `.gitignore`. The paths asked about are
    names, not files, and none of them exists there.

    Git is still never pointed at the delegate's copy and never reads a byte
    the delegate wrote (SAFE-5): the only thing that crosses is a list of
    relative names, on standard input, out of our own walk.

    Two things are never excluded: a path the start commit tracked (an ignore
    rule must not delete committed work at judgement), and anything at all when
    the start commit had no rules. `excluded` lists what a walk left out, so
    nothing goes missing silently.
    """

    def __init__(self, scratch: Path | None, tracked: frozenset[bytes]):
        self._scratch = scratch
        self.tracked = tracked
        self.directories = {b"/".join(path.split(b"/")[:n])
                            for path in tracked for n in range(1, path.count(b"/") + 1)}
        self.excluded: list[str] = []
        # The scratch repository is the Controller's and nobody else's, so it
        # goes when the rules do -- on `close`, and on collection if a caller
        # forgets, rather than being left in the temporary directory.
        self._remove = weakref.finalize(self, shutil.rmtree, str(scratch), True) if scratch else None

    def close(self) -> None:
        if self._remove is not None:
            self._remove()

    def __enter__(self) -> "Ignored":
        return self

    def __exit__(self, *_) -> None:
        self.close()

    def excludes(self, candidates: list[tuple[bytes, bool]]) -> set[bytes]:
        """Which of these the rules exclude: one `check-ignore` for the whole list.

        Each candidate is a path relative to the copy and whether it is a
        directory. A directory is asked about with a trailing slash, which is
        how `check-ignore` is told it is one -- and it is the trailing slash
        that lets `build/` prune `build` without anything walking into it.
        """
        if self._scratch is None or not candidates:
            return set()
        asked = [path + b"/" if is_dir else path for path, is_dir in candidates]
        # Named, not discovered: git never walks up out of the scratch
        # repository looking for another one whose rules are not this project's.
        said = _run(CHECK_IGNORE, cwd=self._scratch, stdin=b"".join(name + b"\0" for name in asked),
                    ok=(0, 1), GIT_DIR=str(self._scratch / GIT_DIRECTORY),
                    GIT_WORK_TREE=str(self._scratch)).stdout
        ignored = set(said.split(b"\0"))
        return {path for (path, _), name in zip(candidates, asked) if name in ignored}

    def note(self, relative: bytes) -> None:
        self.excluded.append(relative.decode(errors="replace"))


def rules_at(project_root: Path, start_commit: str) -> Ignored:
    """The ignore rules and tracked paths of `start_commit`, from the real repository."""
    entries = tree_entries(start_commit, cwd=Path(project_root))
    wanted = {path: blob for path, (mode, blob) in entries.items()
              if (path == IGNORE_FILE or path.endswith(b"/" + IGNORE_FILE)) and mode.startswith(b"100")}
    if not wanted:
        return Ignored(None, frozenset(entries))
    bodies = blobs(list(wanted.values()), cwd=Path(project_root))
    scratch = Path(tempfile.mkdtemp(prefix="routemark-rules-"))
    try:
        for path, blob in wanted.items():
            where = Path(os.fsdecode(os.fsencode(scratch) + b"/" + path))
            where.parent.mkdir(parents=True, exist_ok=True)
            where.write_bytes(bodies[blob])
        _run(["init", "--quiet", "--", str(scratch)], cwd=scratch.parent)
        # Whatever `init` copied out of git's own template is not this project's.
        (scratch / GIT_DIRECTORY / "info" / "exclude").write_bytes(b"")
    except BaseException:
        shutil.rmtree(scratch, ignore_errors=True)  # nobody owns it yet, so nobody else would remove it
        raise
    return Ignored(scratch, frozenset(entries))


# --- the private copy (DELEG-2) ----------------------------------------------


def make(project_root: Path, destination: Path, at: str | None = None) -> dict:
    """Create the delegate's private copy of `project_root` at `destination`.

    The copy holds the project's current HEAD commit and nothing uncommitted.
    It is a real repository, so a harness working in it sees what it expects,
    but it shares nothing writable with the real one and has no remote, so a
    delegate cannot write to the real repository through it.

    `at` is a commit to start from instead of HEAD: the tip a branch moved to,
    for an attempt carried on to bring its work up to date (DELEG-8). The clone
    holds every branch's commits, so a branch's tip is there to check out.

    Git runs on the copy here because we are the ones creating it and no
    delegate has seen it yet. After this returns git is never run on it again:
    `lay_over` and `bring_in_where_the_branch_moved` write plain files into it,
    and `snapshot` reads it back without letting git read the copy's `.git`.
    """
    # The clone below runs from the destination's parent, so the source must be absolute: a
    # relative project (`--project .`, typed from inside the project) once meant the work area
    # and git said "repository '.' does not exist" (the MacBook trial, 2026-09-23).
    project_root, destination = Path(project_root).resolve(), Path(destination)
    if destination.exists():
        raise Problem(
            f"{destination} already exists, so it was left alone.",
            "Give the attempt a destination of its own that does not exist yet.",
        )
    if not (project_root / GIT_DIRECTORY).exists():
        from . import project  # words only: a folder inside a repository is told its root, never `git init`

        raise Problem(*(project.not_its_root(project_root) or (
            f"{project_root} is not a git repository.",
            "Run `git init` there and commit the work first: a delegate is handed a copy of a commit.",
        )))
    head = subprocess.run(
        [_git(), "rev-parse", "--verify", "--quiet", "HEAD"],
        cwd=project_root,
        env=_environment(),
        capture_output=True,
    )
    start_commit = head.stdout.decode(errors="replace").strip()
    if head.returncode != 0 or not start_commit:
        raise Problem(
            f"{project_root} has no commit yet.",
            "Commit the work first: a delegate is handed a copy of a commit.",
        )
    start_commit = at or start_commit
    target = head_branch(project_root)  # where the attempt starts from, for the merge (MERGE-1)
    branch = target.removeprefix("refs/heads/") if target else ATTEMPT_BRANCH

    # --no-hardlinks, not the default: a local clone hardlinks its object files
    # to the real repository's, and --shared would point an alternates file at
    # them. Either way the delegate's repository would share writable storage
    # with the project's.
    destination.parent.mkdir(parents=True, exist_ok=True)
    _run(["clone", "--no-hardlinks", "--quiet", "--", str(project_root), str(destination)], cwd=destination.parent)
    copy = destination.resolve()
    try:
        # A local clone with --no-hardlinks copies every object, so the start commit is in the copy
        # even when no branch or tag points at it (a detached HEAD, a branch that moved on).
        _run(["checkout", "--quiet", "-B", branch, start_commit, "--"], cwd=copy)
        _run(["remote", "remove", "origin"], cwd=copy)
        _check_nothing_leads_back(copy, project_root)
    except Exception:
        # A half-made copy is not handed over, and it must not be what a second
        # attempt trips over: `make` refuses a destination that already exists.
        shutil.rmtree(copy, ignore_errors=True)
        raise
    # `branch` is the copy's own name for the work; `target_branch` is where the attempt
    # started in the real repository, and is None when it was on no branch at all (MERGE-1).
    return {"copy": copy, "start_commit": start_commit, "branch": branch, "target_branch": target}


def _check_nothing_leads_back(copy: Path, project_root: Path) -> None:
    """The guarantee, read back off the copy we just built rather than assumed."""
    remotes = _said(_run(["remote"], cwd=copy))
    alternates = copy / GIT_DIRECTORY / "objects" / "info" / "alternates"
    if remotes or alternates.exists():
        raise Problem(
            f"the private copy at {copy} still leads back to {project_root} "
            f"({'a remote: ' + remotes if remotes else 'an alternates file'}), so it was not handed over.",
            f"This is a fault in Routemark. Report it, and run {the_same_command()}.",
        )


# --- what a moved branch holds, brought into a copy (DELEG-8) ----------------

# Where the commit a branch moved to is put in a copy carried on to catch up: a ref of Routemark's
# own, never one of the delegate's branches, so nothing the delegate made is moved under it.
MOVED_TO = "refs/routemark/moved-to"


def bring_in_where_the_branch_moved(project_root: Path, copy_dir: Path, start: str, to: str) -> None:
    """Put the commit a branch moved to, and what it needs, into a delegate's copy as `MOVED_TO`.

    A sandboxed delegate cannot reach the real repository, so the work that
    landed while it worked is brought to it (DELEG-8's second reason). The
    objects are packed out of the REAL repository with this module's own git --
    read, never written: the pack goes to standard output and is indexed in a
    scratch repository of ours -- and only those `to` has that `start` has not:
    the copy was made from `start`, or from an earlier catch-up onto it.

    Git is never run on the copy (SAFE-5). Its configuration, its hooks and its
    `insteadOf` rewrites are the delegate's to write, and a fetch into it would
    read every one of them outside any sandbox. So the pack and its index are
    written into the copy's object store, and the ref beside the others, as
    plain files, and the delegate's own git reads them.

    Nothing in the copy redirects those writes either. Every directory on the
    way down from the copy is opened without following a link, relative to the
    one above it, and each file is written under a name of its own and moved
    into place: a link, or a gitfile, where the delegate's git directory should
    be is refused and nothing is written at all, and a name the delegate
    planted is replaced rather than written through.
    """
    root = Path(project_root)
    _run(["cat-file", "-e", f"{to}^{{commit}}"], cwd=root, **NO_REPLACEMENTS)
    have = _run(["cat-file", "-e", f"{start}^{{commit}}"], cwd=root, ok=(0, 1, 128),
                **NO_REPLACEMENTS).returncode == 0
    wanted = f"{to}\n" + (f"^{start}\n" if have else "")
    # To standard output: without `--stdout`, pack-objects writes a temporary pack under the real
    # repository's own `objects/pack` first, which a Controller's sandbox protecting `.git` refuses.
    pack = _run(["pack-objects", "--revs", "--stdout", "-q"], cwd=root, stdin=wanted.encode(),
                **NO_REPLACEMENTS).stdout
    object_format = _said(_run(["rev-parse", "--show-object-format"], cwd=root, **NO_REPLACEMENTS))
    with tempfile.TemporaryDirectory(prefix="routemark-moved-") as scratch:
        # `index-pack --stdin` needs a repository to stand in. A throwaway one of ours, in the
        # scratch: never the user's repository, and never the copy (SAFE-5).
        store, base = Path(scratch) / "store", Path(scratch) / "pack"
        _run(["init", "--bare", "--quiet", f"--object-format={object_format}", "--", str(store)],
             cwd=Path(scratch), **NO_REPLACEMENTS)
        name = _said(_run(["index-pack", "--stdin", f"{base}.pack"], cwd=store, stdin=pack,
                          **NO_REPLACEMENTS)).rsplit("\t", 1)[-1]
        made = {suffix: Path(f"{base}{suffix}").read_bytes() for suffix in (".pack", ".idx")}
    opened: list[int] = []
    try:
        opened.append(os.open(copy_dir, _NO_LINK))
        git_dir = _a_directory_in(opened[0], opened, GIT_DIRECTORY)
        packs = _a_directory_in(_a_directory_in(git_dir, opened, "objects"), opened, "pack")
        for suffix, body in made.items():  # the pack before its index, as git itself writes them
            _put(packs, f"pack-{name}{suffix}", body)
        refs = git_dir
        for part in MOVED_TO.split("/")[:-1]:
            refs = _a_directory_in(refs, opened, part, make=True)
        _put(refs, MOVED_TO.rsplit("/", 1)[1], (to + "\n").encode())
    except OSError as error:
        raise Problem(
            f"The commit the branch moved to could not be brought into the private copy at {copy_dir}: "
            f"{error.strerror or error}. Something in the copy's git directory is not what Routemark made "
            "(a link, or a file where a directory should be), so nothing was written through it.",
            "Look at what the delegate did to its copy's .git. If it cannot be trusted, abandon the "
            "attempt it belongs to and delegate the task again.",
        ) from None
    finally:
        for descriptor in opened:
            os.close(descriptor)


# How a directory of a delegate's copy is opened: as itself, never through a link standing in its place.
_NO_LINK = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def _a_directory_in(parent: int, opened: list[int], name: str | bytes, make: bool = False) -> int:
    """`name` inside the directory `parent` holds open, opened without following a link.

    Made first when `make` says so and it is not there. What is opened is kept
    in `opened`, for whoever opened the first one to close them all.
    """
    if make:
        try:
            os.mkdir(name, 0o755, dir_fd=parent)
        except FileExistsError:
            pass
    descriptor = os.open(name, _NO_LINK, dir_fd=parent)
    opened.append(descriptor)
    return descriptor


def _put(directory: int, name: str, body: bytes) -> None:
    """Write `name` in the directory held open, under a name of its own first, then move it into place."""
    writing = f".{name}.routemark-{os.getpid()}"
    with contextlib.suppress(FileNotFoundError):
        os.unlink(writing, dir_fd=directory)
    descriptor = os.open(writing, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444,
                         dir_fd=directory)
    try:
        written = 0
        while written < len(body):  # whole, or the rename below is never reached
            written += os.write(descriptor, body[written:])
    finally:
        os.close(descriptor)
    os.rename(writing, name, src_dir_fd=directory, dst_dir_fd=directory)


# --- a judged result, laid over a copy nobody has had yet (DELEG-8) ----------


def lay_over(copy_dir: Path, store: Path, tree: str) -> None:
    """Make the files of a copy `make` has just made those of `tree`, byte for byte, out of `store`.

    For an attempt that cannot carry the last one's session on (DELEG-8): its
    fresh copy starts with what the last attempt was judged as, read out of the
    Controller's own store for that run. Everything in the copy a snapshot
    would read is taken away, save a directory the tree has too, and then every
    file and link of the tree is written. So what the result deleted is gone,
    and what it kept is its own bytes whatever a checkout made of them. Our own
    writer, for the reason `judge._write_export` gives: git's would read the
    tree's `.gitattributes`, which the delegate wrote.

    Nothing is committed and git is not run on the copy: its HEAD and its index
    stay at the commit it was made from, so the result reads there, and to the
    next judgement, as a change against that commit.

    The commit the copy was made from is the user's, and a path can be a link
    there and a directory in the result, or the other way about. So nothing is
    written through what was there: each directory is opened relative to the
    one above it without following a link, what stands at a name is removed as
    itself before anything is written at it, and a file is only ever created.
    Nor is a name in the tree trusted to stay inside the copy: one no snapshot
    could have recorded (`..`, `.`, an empty one, a `.git`) is an `OSError`
    before anything is touched. An `OSError` later leaves the copy neither one
    thing nor the other, and it is the caller's to take away.
    """
    entries = tree_entries(tree, cwd=store, GIT_DIR=str(store))
    bodies = blobs([blob for _, blob in entries.values()], cwd=store, GIT_DIR=str(store))
    result: dict = {}
    for path, entry in entries.items():
        *above, name = path.split(b"/")
        if any(part in (b"", b".", b"..") or part.lower() == GIT_DIRECTORY.encode() for part in (*above, name)):
            raise OSError(errno.EINVAL, "the tree holds a name that is not one inside a copy", os.fsdecode(path))
        into = result
        for part in above:
            into = into.setdefault(part, {})
        into[name] = entry
    top = os.open(copy_dir, _NO_LINK)
    try:
        _hold_exactly(top, result, bodies)
    finally:
        os.close(top)


def _hold_exactly(directory: int, result: dict, bodies: dict[str, bytes]) -> None:
    """Make the directory held open hold `result`, and beside it only a `.git` it already had.

    `result` is name -> (mode, blob id) for a file or a link, and name -> the
    same again for a directory. A directory the result has too is gone into;
    anything else standing there is taken away before a name is written.
    """
    for name in os.listdir(directory):
        wanted = result.get(os.fsencode(name))
        if name != GIT_DIRECTORY and not (isinstance(wanted, dict) and _is_a_directory(directory, name)):
            _take_away(directory, name)
    for name, wanted in result.items():
        if isinstance(wanted, dict):
            opened: list[int] = []
            try:
                _hold_exactly(_a_directory_in(directory, opened, name, make=True), wanted, bodies)
            finally:
                for descriptor in opened:
                    os.close(descriptor)
            continue
        mode, blob = wanted
        if mode == b"120000":
            os.symlink(bodies[blob], name, dir_fd=directory)
            continue
        # The mode git's own checkout gives a file, less the user's umask as git's is.
        descriptor = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                             0o777 if mode == b"100755" else 0o666, dir_fd=directory)
        try:
            body, written = bodies[blob], 0
            while written < len(body):
                written += os.write(descriptor, body[written:])
        finally:
            os.close(descriptor)


def _is_a_directory(parent: int, name: str | bytes) -> bool:
    return stat.S_ISDIR(os.stat(name, dir_fd=parent, follow_symlinks=False).st_mode)


def _take_away(parent: int, name: str | bytes) -> None:
    """`name` in the directory held open, removed as itself: a directory emptied first, a link never followed."""
    if not _is_a_directory(parent, name):
        os.unlink(name, dir_fd=parent)
        return
    opened: list[int] = []
    try:
        inside = _a_directory_in(parent, opened, name)
        for entry in os.listdir(inside):
            _take_away(inside, entry)
    finally:
        for descriptor in opened:
            os.close(descriptor)
    os.rmdir(name, dir_fd=parent)


# --- the exact tree (JUDGE-1), taken safely (SAFE-5) -------------------------


def snapshot(copy: Path, store: Path, ignore: Ignored | None = None) -> str:
    """The git tree id of the files now in `copy`'s working directory.

    Everything in the working directory is recorded, including what git would
    call untracked. A delegate that edits `.gitignore` cannot make a change
    invisible to the judgement: its edit is part of the result, and what it
    newly ignores is captured anyway. A `.git` directory is the one exception:
    git cannot hold one in a tree at all.

    With `ignore` -- the rules the Controller owned at the run's start commit,
    from `rules_at` -- build output those rules already excluded stays out, so
    a judgement is not decided by an installed `node_modules` and a merge does
    not carry one. Nothing read here comes from the copy.

    Nothing in the copy decides anything here. The objects go into `store`, a
    bare repository the Controller owns, the index is a temporary file of our
    own, and git is told what to hash by absolute path on its standard input,
    never on a command line. The copy's `.git` is never opened by git.
    """
    if Path(copy).is_symlink():
        raise Refusal(
            "SAFE-5",
            f"{copy} is now a link to somewhere else, so it is not the copy the delegate was given.",
            "Look at what the delegate did to its copy before trusting anything from this attempt.",
        )
    copy, store = Path(copy).resolve(), Path(store)
    if store.resolve() == copy or copy in store.resolve().parents:
        raise Refusal(
            "SAFE-5",
            f"the object store for this snapshot would sit inside the delegate's copy at {copy}, "
            "where the delegate could write to it, so the result could not be trusted.",
            "Give the snapshot a store the Controller owns, outside the copy.",
        )
    if not store.is_dir():
        store.mkdir(parents=True, exist_ok=True)
    if not (store / "HEAD").exists():
        _run(["init", "--bare", "--quiet", "--", str(store)], cwd=store.parent)
    store = store.resolve()

    files, links = _what_is_there(copy, ignore)
    blobs = dict(_hash_files(copy, files, store))
    blobs.update(_hash_links(copy, links, store))

    with tempfile.TemporaryDirectory(prefix="routemark-index-") as scratch:
        index = str(Path(scratch) / "index")
        entries = b"".join(
            mode + b" " + blobs[relative].encode() + b"\t" + relative + b"\0"
            for relative, mode in sorted(files + links)
        )
        written = _run(["update-index", "-z", "--index-info"], cwd=store, stdin=entries,
                       GIT_DIR=str(store), GIT_INDEX_FILE=index)
        _check_nothing_was_dropped(written)
        return _said(_run(["write-tree"], cwd=store, GIT_DIR=str(store), GIT_INDEX_FILE=index))


def _what_is_there(copy: Path, ignore: Ignored | None = None
                   ) -> tuple[list[tuple[bytes, bytes]], list[tuple[bytes, bytes]]]:
    """Every file in the copy, as (path relative to the copy, the mode git records).

    The walk is ours, not git's, so there is nothing in the copy to read that
    could steer it: no ignore file, no attributes file, and no nested repository
    that would turn a directory of the delegate's work into a bare reference to
    a commit we do not have. `ignore`, when it is given, was read from the real
    repository before this walk began and is only asked about names.

    A level of the walk at a time, so the rules are asked once for every name at
    that depth rather than once per file: a judgement that started a process per
    file would not finish on a real tree (principle 1).

    A directory the rules exclude is still walked when the start commit tracked
    something inside it, because a tracked path is never dropped; when it
    tracked nothing there, the whole subtree is left alone, which is the point
    of the exercise on a `node_modules`.
    """
    files: list[tuple[bytes, bytes]] = []
    links: list[tuple[bytes, bytes]] = []
    level = [(copy, False)]
    while level:
        here = []
        for where, inside_excluded in level:
            for entry in _entries_of(where):
                if entry.name == GIT_DIRECTORY:
                    continue  # git cannot put a .git component in a tree
                relative = os.fsencode(os.path.relpath(entry.path, copy))
                mode = entry.stat(follow_symlinks=False).st_mode
                is_dir = not entry.is_symlink() and stat.S_ISDIR(mode)
                here.append((entry, relative, mode, is_dir, inside_excluded))
        # Only what the rules could still decide: a tracked path is never
        # excluded, and what sits under an excluded directory already is.
        ignored = ignore.excludes(
            [(relative, is_dir) for _, relative, _, is_dir, inside in here
             if not inside and relative not in ignore.tracked]
        ) if ignore else set()
        level = []
        for entry, relative, mode, is_dir, inside in here:
            excluded = bool(ignore) and relative not in ignore.tracked and (inside or relative in ignored)
            if is_dir:
                if excluded and relative not in ignore.directories:
                    ignore.note(relative + b"/")
                    continue
                level.append((Path(entry.path), excluded))
            elif excluded:
                ignore.note(relative)
            elif entry.is_symlink():
                links.append((relative, b"120000"))
            elif stat.S_ISREG(mode):
                files.append((relative, b"100755" if mode & 0o111 else b"100644"))
            else:
                raise Problem(
                    f"{entry.path} is not a file, a directory or a link, so git cannot record it.",
                    "Remove it from the attempt's copy, or ask the delegate not to make one, then judge again.",
                )
    return files, links


def _entries_of(where: Path) -> list[os.DirEntry]:
    try:
        return sorted(os.scandir(where), key=lambda entry: entry.name)
    except OSError as error:
        raise Problem(f"the delegate's copy could not be read: {error}.",
                      "Check the attempt's copy is still there, then judge it again.") from None


def _hash_files(copy: Path, files: list[tuple[bytes, bytes]], store: Path) -> list[tuple[bytes, str]]:
    """Write each file into the store as a blob, exactly as it is on disk.

    Paths go to git on its standard input, so a file named like an option is
    just a file. `--no-filters` is what makes the copy's `.gitattributes` inert
    even for the conversion git would otherwise do itself: a `text` attribute
    cannot rewrite the delegate's line endings on the way into the tree.
    """
    # One call for the many, and one call each for the few whose names hold the
    # newline that --stdin-paths reads as a separator. Nothing is skipped.
    plain = [relative for relative, _ in files if b"\n" not in relative]
    named_oddly = [relative for relative, _ in files if b"\n" in relative]
    hashed: list[tuple[bytes, str]] = []
    if plain:
        paths = b"".join(_absolute(copy, relative) + b"\n" for relative in plain)
        said = _said(
            _run(["hash-object", "-w", "--no-filters", "--stdin-paths"], cwd=store, stdin=paths, GIT_DIR=str(store))
        ).splitlines()
        if len(said) != len(plain):
            raise Problem(
                "git did not hash every file in the delegate's copy.",
                "Check the attempt's copy is still there, then judge it again.",
            )
        hashed.extend(zip(plain, said))
    for relative in named_oddly:
        hashed.append((relative, _hash_bytes(_read(copy, relative), store)))
    return hashed


def _hash_links(copy: Path, links: list[tuple[bytes, bytes]], store: Path) -> list[tuple[bytes, str]]:
    """A link is recorded as the path it names. It is never followed."""
    return [
        (relative, _hash_bytes(os.readlink(_absolute(copy, relative)), store))
        for relative, _ in links
    ]


def _hash_bytes(body: bytes, store: Path) -> str:
    return _said(_run(["hash-object", "-w", "--stdin"], cwd=store, stdin=body, GIT_DIR=str(store)))


def _read(copy: Path, relative: bytes) -> bytes:
    try:
        with open(_absolute(copy, relative), "rb") as handle:
            return handle.read()
    except OSError as error:
        raise Problem(
            f"a file in the delegate's copy could not be read: {error}.",
            "Check the attempt's copy is still there, then judge it again.",
        ) from None


def _absolute(root: Path, relative: bytes) -> bytes:
    return os.fsencode(root) + b"/" + relative


def _check_nothing_was_dropped(written: subprocess.CompletedProcess) -> None:
    """`update-index` drops a path it will not hold and still exits 0.

    We never offer it a `.git` component, so anything it drops here is work
    going missing. Missing work is the silent failure JUDGE-1 exists to stop,
    and it is better lost loudly.
    """
    said = written.stderr.decode(errors="replace").strip()
    if DROPPED in said:
        raise Problem(
            f"git would not record part of the delegate's copy: {said}.",
            "Rename what git names, then judge the attempt again.",
        )
