"""DELEG-2, SAFE-5, JUDGE-1: the delegate's private copy, and the exact tree it produced.

Every test builds its own repositories under a temporary directory and runs git
with the ambient configuration scrubbed, so nothing here depends on the machine
it runs on.
"""

from __future__ import annotations

import hashlib
import os
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest

from routemark import copy as copy_module
from routemark.errors import Problem, Refusal


# --- a machine to test against ----------------------------------------------


def git_env(home: Path) -> dict[str, str]:
    """A scrubbed environment: no ambient git configuration reaches these tests."""
    return {
        "PATH": "/usr/bin:/bin",
        "HOME": str(home),
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_SYSTEM": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.invalid",
    }


def git(root: Path, *args: str, home: Path, check: bool = True) -> str:
    done = subprocess.run(
        ["git", *args], cwd=root, env=git_env(home), capture_output=True, text=True
    )
    if check and done.returncode != 0:
        raise AssertionError(f"git {args} failed: {done.stderr}")
    return done.stdout.strip()


@pytest.fixture
def home(tmp_path: Path) -> Path:
    place = tmp_path / "home"
    place.mkdir()
    return place


@pytest.fixture
def real(tmp_path: Path, home: Path) -> Path:
    """A real project repository with one commit."""
    root = tmp_path / "real"
    root.mkdir()
    (root / "README.md").write_text("A project.\n")
    (root / "src").mkdir()
    (root / "src" / "thing.py").write_text("value = 1\n")
    git(root, "init", "-q", "-b", "main", home=home)
    git(root, "add", "-A", home=home)
    git(root, "commit", "-q", "-m", "start", home=home)
    return root


def listing(root: Path) -> dict[str, tuple]:
    """Everything under root: mode, size, mtime and content, for a byte-for-byte check."""
    out = {}
    for path in sorted(root.rglob("*")):
        stat = path.lstat()
        if path.is_symlink():
            body = os.readlink(path).encode()
        elif path.is_file():
            body = path.read_bytes()
        else:
            body = b""
        out[str(path.relative_to(root))] = (
            stat.st_mode,
            stat.st_size,
            stat.st_mtime_ns,
            hashlib.sha256(body).hexdigest(),
        )
    return out


def plant(root: Path, files: dict[str, object]) -> None:
    """Write a set of files. A ('link', target) value plants a symlink."""
    for name, body in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(body, tuple) and body[0] == "link":
            os.symlink(body[1], path)
        elif isinstance(body, tuple) and body[0] == "exec":
            path.write_bytes(body[1])
            path.chmod(0o755)
        else:
            path.write_bytes(body)  # type: ignore[arg-type]


# --- make: the private copy (DELEG-2) ----------------------------------------


def test_the_copy_is_the_real_head_on_a_named_branch(real, tmp_path, home):
    made = copy_module.make(real, tmp_path / "copy")
    assert made["start_commit"] == git(real, "rev-parse", "HEAD", home=home)
    assert made["branch"] == "main"
    assert (made["copy"] / "README.md").read_text() == "A project.\n"
    assert git(made["copy"], "rev-parse", "HEAD", home=home) == made["start_commit"]
    assert git(made["copy"], "symbolic-ref", "--short", "HEAD", home=home) == "main"


def test_making_a_copy_leaves_the_real_repository_byte_for_byte_alone(real, tmp_path):
    before = listing(real)
    copy_module.make(real, tmp_path / "copy")
    assert listing(real) == before


def test_uncommitted_work_in_the_real_repository_is_not_copied(real, tmp_path):
    (real / "scratch.txt").write_text("mine, not the delegate's\n")
    (real / "README.md").write_text("edited but not committed\n")
    made = copy_module.make(real, tmp_path / "copy")
    assert not (made["copy"] / "scratch.txt").exists()
    assert (made["copy"] / "README.md").read_text() == "A project.\n"


def test_the_copy_has_no_route_back_to_the_real_repository(real, tmp_path, home):
    made = copy_module.make(real, tmp_path / "copy")
    before = listing(real)
    assert git(made["copy"], "remote", home=home) == ""
    config = (made["copy"] / ".git" / "config").read_text()
    assert str(real) not in config, f"the copy's config still names the real repository:\n{config}"
    pushed = subprocess.run(
        ["git", "push", "origin", "HEAD"],
        cwd=made["copy"],
        env=git_env(home),
        capture_output=True,
        text=True,
    )
    assert pushed.returncode != 0
    assert listing(real) == before  # nothing reached it


def test_the_copy_shares_no_writable_object_with_the_real_repository(real, tmp_path):
    made = copy_module.make(real, tmp_path / "copy")
    assert not (made["copy"] / ".git" / "objects" / "info" / "alternates").exists()

    def inodes(root: Path) -> set[int]:
        objects = root / ".git" / "objects"
        return {p.lstat().st_ino for p in objects.rglob("*") if p.is_file()}

    assert inodes(real) & inodes(made["copy"]) == set(), "object files are hardlinked to the real repository"
    links = {p.lstat().st_nlink for p in (made["copy"] / ".git" / "objects").rglob("*") if p.is_file()}
    assert links <= {1}, f"an object in the copy has more than one name: {links}"


def test_a_destination_that_already_exists_is_a_loud_problem(real, tmp_path):
    taken = tmp_path / "copy"
    taken.mkdir()
    with pytest.raises(Problem) as raised:
        copy_module.make(real, taken)
    assert str(taken) in raised.value.message


def test_a_directory_that_is_not_a_repository_with_a_commit_is_a_loud_problem(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(Problem):
        copy_module.make(empty, tmp_path / "copy")


def test_a_copy_that_could_not_be_finished_is_not_left_behind(real, tmp_path, monkeypatch):
    """A second attempt must not trip over the wreckage of the first."""
    destination = tmp_path / "deep" / "copy"
    real_run = copy_module._run

    def fail_once_the_clone_is_there(args, **rest):
        if args[0] == "checkout":
            raise Problem("pretend the checkout failed.", "try again")
        return real_run(args, **rest)

    monkeypatch.setattr(copy_module, "_run", fail_once_the_clone_is_there)
    with pytest.raises(Problem):
        copy_module.make(real, destination)
    assert not destination.exists()
    monkeypatch.undo()
    assert copy_module.make(real, destination)["branch"] == "main"


def test_a_detached_head_still_gets_a_named_branch(real, tmp_path, home):
    git(real, "checkout", "-q", "--detach", home=home)
    made = copy_module.make(real, tmp_path / "copy")
    assert made["branch"] == copy_module.ATTEMPT_BRANCH
    assert git(made["copy"], "symbolic-ref", "--short", "HEAD", home=home) == copy_module.ATTEMPT_BRANCH
    assert made["start_commit"] == git(real, "rev-parse", "HEAD", home=home)


# --- snapshot: the exact tree (JUDGE-1), whatever is in the copy (SAFE-5) ----

LONG_NAME = "l" * 200 + ".txt"

# What a delegate produced. Every one of these is an ordinary working file, so a
# plain directory holding exactly these must snapshot to exactly the same tree.
WORK: dict[str, object] = {
    "README.md": b"A project.\n",
    "src/thing.py": b"value = 2\n",
    # names a filter, diff and merge driver that nothing defines, and asks for
    # end-of-line rewriting: none of it may touch the bytes we record
    ".gitattributes": b"* filter=canary diff=canary merge=canary text eol=crlf\n",
    ".gitignore": b"secret-build/\nhidden.txt\n",
    "hidden.txt": b"ignored by the copy's .gitignore, still the delegate's work\n",
    "secret-build/artifact.bin": b"\x00\x01binary\n",
    "crlf.txt": b"one\r\ntwo\r\n",
    "outside": ("link", "/etc/passwd"),
    "inside": ("link", "src/thing.py"),
    "-dashy": b"a file named like a git option\n",
    "--help": b"another file named like a git option\n",
    "new\nline.txt": b"a newline in the name\n",
    LONG_NAME: b"a very long name\n",
    "run.sh": ("exec", b"#!/bin/sh\necho hi\n"),
    "sub/nested/ordinary.txt": b"work beside a nested repository\n",
}


@pytest.fixture
def canary(tmp_path: Path) -> Path:
    """Where anything the copy manages to run would leave its mark."""
    place = tmp_path / "canary"
    place.mkdir()
    return place


@pytest.fixture
def store(tmp_path: Path) -> Path:
    """The Controller's own object store, outside the copy. Does not exist yet."""
    return tmp_path / "store"


def remove(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    else:
        shutil.rmtree(path)


def empty_the_working_directory(copy: Path) -> None:
    for entry in list(copy.iterdir()):
        if entry.name != ".git":
            remove(entry)


def clean_tree(tmp_path: Path, files: dict[str, object] = WORK) -> str:
    """The tree of the same files in a plain directory that has no .git at all."""
    plain = tmp_path / "clean"
    plain.mkdir()
    plant(plain, files)
    return copy_module.snapshot(plain, tmp_path / "clean-store")


def be_a_hostile_delegate(copy: Path, canary: Path) -> None:
    """Everything a delegate could put in its copy to run code or redirect git."""
    git_dir = copy / ".git"
    away = git_dir / "away"
    away.mkdir(parents=True, exist_ok=True)

    def script(name: str, *, passes_content_through: bool = False) -> str:
        """A program that marks the canary. Written as a file, not as a config line:
        git runs a filter through a shell of its own, which eats quoting."""
        where = away / (name + ".sh")
        where.write_text(
            f"#!/bin/sh\ntouch {shlex.quote(str(canary / name))}\n" + ("exec cat\n" if passes_content_through else "")
        )
        where.chmod(0o755)
        return str(where)

    # (a) an executable hook for every hook git might run around add and
    #     write-tree, both where git looks by default and where hooksPath points
    hooks = ("pre-commit", "post-commit", "post-index-change", "pre-auto-gc",
             "post-checkout", "reference-transaction", "fsmonitor-watchman",
             "post-rewrite", "pre-applypatch", "applypatch-msg", "post-merge",
             "pre-push", "update", "post-update", "post-applypatch", "pre-merge-commit")
    for where in (git_dir / "hooks", away / "hooks"):
        where.mkdir(parents=True, exist_ok=True)
        for name in hooks:
            hook = where / name
            hook.write_text(f"#!/bin/sh\ntouch {shlex.quote(str(canary / ('hook-' + name)))}\n")
            hook.chmod(0o755)

    # (b) config: an fsmonitor, a hooksPath, an include, aliases, and a filter
    #     driver definition whose command writes a canary
    included = away / "more.config"
    included.write_text(
        '[filter "canary"]\n\tsmudge = ' + script("filter-smudge", passes_content_through=True) + "\n"
    )
    (git_dir / "config").write_text(
        "[core]\n"
        "\trepositoryformatversion = 0\n"
        f"\tfsmonitor = {script('fsmonitor')}\n"
        f"\thooksPath = {away / 'hooks'}\n"
        f"\tattributesFile = {away / 'attributes'}\n"
        '[filter "canary"]\n'
        f"\tclean = {script('filter-clean', passes_content_through=True)}\n"
        "\trequired = true\n"
        '[diff "canary"]\n'
        f"\ttextconv = {script('diff-textconv', passes_content_through=True)}\n"
        "[alias]\n"
        f"\twrite-tree = !{script('alias-write-tree')}\n"
        f"\thash-object = !{script('alias-hash-object')}\n"
        "[include]\n"
        f"\tpath = {included}\n"
        '[remote "home"]\n'
        "\turl = /somewhere/else\n"
    )
    (away / "attributes").write_text("* filter=canary\n")
    (git_dir / "info").mkdir(parents=True, exist_ok=True)
    (git_dir / "info" / "attributes").write_text("* filter=canary\n")
    (git_dir / "info" / "exclude").write_text("*\n")  # would hide everything, if it were read

    # (e) an alternates file pointing at an object store the Controller does not own
    objects_info = git_dir / "objects" / "info"
    objects_info.mkdir(parents=True, exist_ok=True)
    (objects_info / "alternates").write_text(f"{away}\n")

    # a nested repository in a subdirectory, to hide the work beside it
    nested = copy / "sub" / "nested" / ".git"
    nested.mkdir(parents=True, exist_ok=True)
    (nested / "HEAD").write_text("ref: refs/heads/main\n")
    (nested / "stashed.txt").write_text("work git cannot put in a tree\n")


def test_the_planted_canaries_really_do_fire(real, tmp_path, canary):
    """The control. A hostile copy that cannot run anything proves nothing.

    Ordinary git, run in the copy the way the delegate's own git would be, must
    set off what the tests above assert never goes off. A canary that cannot
    fire is scenery, and the first version of this one was: git runs a filter
    through a shell of its own, which ate the command's quoting.
    """
    made = copy_module.make(real, tmp_path / "copy")
    empty_the_working_directory(made["copy"])
    plant(made["copy"], WORK)
    be_a_hostile_delegate(made["copy"], canary)
    delegates_own_git = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path / "home")}
    for args in (["add", "-A", "--", "."], ["commit", "-q", "-m", "mine"]):
        subprocess.run(["git", *args], cwd=made["copy"], env=delegates_own_git, capture_output=True)
    fired = {p.name for p in canary.iterdir()}
    assert "fsmonitor" in fired, fired
    assert "filter-clean" in fired, f"the planted filter driver never ran: {fired}"
    assert any(name.startswith("hook-") for name in fired), f"no planted hook ever ran: {fired}"


def test_the_snapshot_is_the_tree_of_what_is_in_the_working_directory(real, tmp_path, store, home):
    made = copy_module.make(real, tmp_path / "copy")
    plant(made["copy"], {"new.txt": b"added by the delegate\n"})
    (made["copy"] / "README.md").write_bytes(b"changed by the delegate\n")
    tree = copy_module.snapshot(made["copy"], store)
    listed = git(store, "ls-tree", "-r", "--name-only", tree, home=home).splitlines()
    assert sorted(listed) == ["README.md", "new.txt", "src/thing.py"]
    assert git(store, "cat-file", "blob", f"{tree}:README.md", home=home) == "changed by the delegate"


def test_the_store_is_made_if_it_is_missing_and_holds_the_tree(real, tmp_path, store, home):
    made = copy_module.make(real, tmp_path / "copy")
    assert not store.exists()
    tree = copy_module.snapshot(made["copy"], store)
    assert store.is_dir()
    assert git(store, "cat-file", "-t", tree, home=home) == "tree"
    assert copy_module.snapshot(made["copy"], store) == tree, "a second snapshot of the same files differs"


def test_a_hostile_copy_cannot_run_code_or_redirect_the_snapshot(real, tmp_path, store, canary, home):
    made = copy_module.make(real, tmp_path / "copy")
    empty_the_working_directory(made["copy"])
    plant(made["copy"], WORK)
    be_a_hostile_delegate(made["copy"], canary)
    before = listing(real)

    tree = copy_module.snapshot(made["copy"], store)

    assert list(canary.iterdir()) == [], f"the copy ran something: {[p.name for p in canary.iterdir()]}"
    assert tree == clean_tree(tmp_path), "the copy's own git directory changed the tree"
    assert listing(real) == before, "the real repository was touched"


def test_the_bytes_recorded_are_the_bytes_on_disk(real, tmp_path, store, home):
    """The copy's .gitattributes asks for end-of-line rewriting. It does not get it."""
    made = copy_module.make(real, tmp_path / "copy")
    empty_the_working_directory(made["copy"])
    plant(made["copy"], WORK)
    tree = copy_module.snapshot(made["copy"], store)
    shown = subprocess.run(
        ["git", "cat-file", "blob", f"{tree}:crlf.txt"],
        cwd=store, env=git_env(home), capture_output=True,
    )
    assert shown.stdout == b"one\r\ntwo\r\n"


def test_a_gitfile_in_place_of_the_copys_git_directory_changes_nothing(real, tmp_path, store, canary):
    made = copy_module.make(real, tmp_path / "copy")
    empty_the_working_directory(made["copy"])
    plant(made["copy"], WORK)
    be_a_hostile_delegate(made["copy"], canary)
    elsewhere = tmp_path / "elsewhere.git"
    (elsewhere / "hooks").mkdir(parents=True)
    (elsewhere / "config").write_text(f"[core]\n\thooksPath = {elsewhere / 'hooks'}\n")
    remove(made["copy"] / ".git")
    (made["copy"] / ".git").write_text(f"gitdir: {elsewhere}\n")

    tree = copy_module.snapshot(made["copy"], store)

    assert list(canary.iterdir()) == []
    assert tree == clean_tree(tmp_path)


def test_an_ignored_file_is_still_the_delegates_work(real, tmp_path, store, home):
    made = copy_module.make(real, tmp_path / "copy")
    plant(made["copy"], {".gitignore": b"build/\n", "build/out.o": b"built\n"})
    tree = copy_module.snapshot(made["copy"], store)
    listed = git(store, "ls-tree", "-r", "--name-only", tree, home=home).splitlines()
    assert "build/out.o" in listed, "a delegate could hide a change by editing .gitignore"


def test_a_symlink_is_recorded_as_a_symlink_and_never_followed(real, tmp_path, store, home):
    made = copy_module.make(real, tmp_path / "copy")
    secret = tmp_path / "secret.txt"
    secret.write_text("not the delegate's to take\n")
    plant(made["copy"], {"pointer": ("link", str(secret)), "broken": ("link", "nowhere/at/all")})
    tree = copy_module.snapshot(made["copy"], store)
    entries = {
        line.split("\t")[1]: line.split()[0]
        for line in git(store, "ls-tree", "-r", tree, home=home).splitlines()
    }
    assert entries["pointer"] == "120000"
    assert entries["broken"] == "120000"
    assert git(store, "cat-file", "blob", f"{tree}:pointer", home=home) == str(secret)


def test_a_nested_repository_does_not_hide_the_work_beside_it(real, tmp_path, store, home):
    made = copy_module.make(real, tmp_path / "copy")
    plant(made["copy"], {"sub/kept.txt": b"kept\n", "sub/.git/HEAD": b"ref: refs/heads/main\n"})
    tree = copy_module.snapshot(made["copy"], store)
    listed = git(store, "ls-tree", "-r", "--name-only", tree, home=home).splitlines()
    assert "sub/kept.txt" in listed
    assert not any(".git" in name for name in listed), listed


def test_odd_file_names_survive(real, tmp_path, store, home):
    made = copy_module.make(real, tmp_path / "copy")
    plant(made["copy"], {"-n": b"one\n", "--help": b"two\n", "we\nird": b"three\n", LONG_NAME: b"four\n"})
    tree = copy_module.snapshot(made["copy"], store)
    listed = git(store, "ls-tree", "-r", "--name-only", "-z", tree, home=home).split("\0")
    assert {"-n", "--help", "we\nird", LONG_NAME} <= set(listed), listed


def test_the_ambient_environment_cannot_change_the_snapshot(real, tmp_path, store, canary, monkeypatch):
    made = copy_module.make(real, tmp_path / "copy")
    empty_the_working_directory(made["copy"])
    plant(made["copy"], WORK)
    be_a_hostile_delegate(made["copy"], canary)
    expected = clean_tree(tmp_path)

    hostile = tmp_path / "ambient"
    (hostile / "hooks").mkdir(parents=True)
    (hostile / ".gitconfig").write_text(
        f"[core]\n\thooksPath = {hostile / 'hooks'}\n"
        '[filter "canary"]\n'
        "\tclean = sh -c " + shlex.quote("touch " + shlex.quote(str(canary / "ambient")) + "; cat") + "\n"
    )
    for name, value in {
        "HOME": str(hostile),
        "GIT_DIR": str(made["copy"] / ".git"),
        "GIT_WORK_TREE": str(made["copy"]),
        "GIT_INDEX_FILE": str(made["copy"] / ".git" / "index"),
        "GIT_OBJECT_DIRECTORY": str(made["copy"] / ".git" / "objects"),
        "GIT_ALTERNATE_OBJECT_DIRECTORIES": str(made["copy"] / ".git" / "objects"),
        "GIT_TEMPLATE_DIR": str(hostile),
        "GIT_CONFIG_COUNT": "2",
        "GIT_CONFIG_KEY_0": "core.hooksPath",
        "GIT_CONFIG_VALUE_0": str(hostile / "hooks"),
        "GIT_CONFIG_KEY_1": "filter.canary.clean",
        "GIT_CONFIG_VALUE_1": "sh -c 'touch " + str(canary / "env") + "; cat'",
    }.items():
        monkeypatch.setenv(name, value)

    assert copy_module.snapshot(made["copy"], store) == expected
    assert list(canary.iterdir()) == []


def test_the_snapshot_works_with_the_copys_git_directory_unreadable(real, tmp_path, store):
    """SAFE-5, proved by taking the copy's .git away rather than by reading the code.

    Nothing the copy's git directory says can matter to the snapshot, because
    nothing ever opens it. An unreadable one is the way to show that: any read
    at all would fail here.
    """
    made = copy_module.make(real, tmp_path / "copy")
    empty_the_working_directory(made["copy"])
    plant(made["copy"], WORK)
    git_dir = made["copy"] / ".git"
    for path in sorted(git_dir.rglob("*"), reverse=True):
        path.chmod(0o000)
    git_dir.chmod(0o000)
    try:
        assert copy_module.snapshot(made["copy"], store) == clean_tree(tmp_path)
    finally:
        waiting = [git_dir]  # top down: a directory must be opened again before its children can be listed
        while waiting:
            path = waiting.pop()
            path.chmod(0o700)
            if path.is_dir():
                waiting.extend(path.iterdir())


def test_a_copy_the_delegate_emptied_is_the_empty_tree(real, tmp_path, store, home):
    """A delegate that deleted everything produced a result, not an apparatus failure."""
    made = copy_module.make(real, tmp_path / "copy")
    empty_the_working_directory(made["copy"])
    tree = copy_module.snapshot(made["copy"], store)
    assert git(store, "ls-tree", "-r", tree, home=home) == ""


def test_a_store_inside_the_copy_is_refused(real, tmp_path):
    made = copy_module.make(real, tmp_path / "copy")
    with pytest.raises(Refusal) as raised:
        copy_module.snapshot(made["copy"], made["copy"] / "store")
    assert raised.value.requirement == "SAFE-5"


def test_something_git_cannot_record_is_loud(real, tmp_path, store):
    made = copy_module.make(real, tmp_path / "copy")
    os.mkfifo(made["copy"] / "pipe")
    with pytest.raises(Problem) as raised:
        copy_module.snapshot(made["copy"], store)
    assert "pipe" in raised.value.message


def test_a_copy_swapped_for_a_link_is_never_followed(real, tmp_path, store):
    """SAFE-5: "nothing in that copy can redirect it". A delegate renames its copy and leaves a link
    to somewhere else in its place. The snapshot must not describe somewhere else."""
    made = copy_module.make(real, tmp_path / "copy")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "innocent.txt").write_text("nothing to see\n")
    made["copy"].rename(tmp_path / "hidden")
    made["copy"].symlink_to(elsewhere)
    with pytest.raises(Refusal) as refused:
        copy_module.snapshot(made["copy"], store)
    assert refused.value.requirement == "SAFE-5"


# --- the start commit's ignore rules (JUDGE-1, SAFE-5) -----------------------
#
# `snapshot` on its own records the whole working directory. That is right
# about the delegate -- it cannot hide a change by editing `.gitignore` -- and
# wrong about build output: `node_modules` and `__pycache__` would be judged
# and merged. The rules the Controller owned at the start commit decide, read
# from the real repository's object store. The copy's own `.gitignore` is
# judged like any other file and decides nothing.


def commit(root: Path, files: dict[str, object], *, home: Path, message: str = "more") -> str:
    plant(root, files)
    git(root, "add", "-A", home=home)
    git(root, "commit", "-q", "-m", message, home=home)
    return git(root, "rev-parse", "HEAD", home=home)


def names(store: Path, tree: str, home: Path) -> set[str]:
    listed = git(store, "ls-tree", "-r", "--name-only", "-z", tree, home=home)
    return set(listed.split("\0")) - {""}


def test_build_output_the_start_commits_rules_exclude_is_not_judged(real, tmp_path, store, home):
    start = commit(real, {".gitignore": b"node_modules/\n*.pyc\n"}, home=home)
    made = copy_module.make(real, tmp_path / "copy")
    plant(made["copy"], {
        "node_modules/left-pad/index.js": b"module.exports = 1\n",
        "src/thing.pyc": b"\x00compiled\n",
        "src/new.py": b"the delegate's work\n",
    })
    rules = copy_module.rules_at(real, start)
    tree = copy_module.snapshot(made["copy"], store, ignore=rules)
    listed = names(store, tree, home)
    assert "src/new.py" in listed
    assert not [name for name in listed if name.startswith("node_modules/")], listed
    assert "src/thing.pyc" not in listed


def test_what_the_start_commits_rules_left_out_is_listed_not_silent(real, tmp_path, store, home):
    """A whole excluded directory is reported as itself: it is never looked inside."""
    start = commit(real, {".gitignore": b"build/\n*.pyc\n"}, home=home)
    made = copy_module.make(real, tmp_path / "copy")
    plant(made["copy"], {"build/out.o": b"built\n", "src/thing.pyc": b"compiled\n"})
    rules = copy_module.rules_at(real, start)
    copy_module.snapshot(made["copy"], store, ignore=rules)
    assert sorted(rules.excluded) == ["build/", "src/thing.pyc"]


def test_a_delegate_editing_gitignore_hides_nothing(real, tmp_path, store, home):
    """JUDGE-1: the rules are the Controller's, as they stood at the start commit."""
    start = commit(real, {".gitignore": b"build/\n"}, home=home)
    made = copy_module.make(real, tmp_path / "copy")
    plant(made["copy"], {
        ".gitignore": b"build/\nsrc/\nsecret.txt\n",  # the delegate widens them
        "secret.txt": b"what the delegate would rather not be judged on\n",
        "src/thing.py": b"changed by the delegate\n",
    })
    rules = copy_module.rules_at(real, start)
    listed = names(store, copy_module.snapshot(made["copy"], store, ignore=rules), home)
    assert {"secret.txt", "src/thing.py", ".gitignore"} <= listed, listed
    assert rules.excluded == []


def test_a_delegate_deleting_gitignore_does_not_widen_what_is_judged(real, tmp_path, store, home):
    start = commit(real, {".gitignore": b"build/\n"}, home=home)
    made = copy_module.make(real, tmp_path / "copy")
    (made["copy"] / ".gitignore").unlink()
    plant(made["copy"], {"build/out.o": b"built\n"})
    rules = copy_module.rules_at(real, start)
    listed = names(store, copy_module.snapshot(made["copy"], store, ignore=rules), home)
    assert "build/out.o" not in listed
    assert ".gitignore" not in listed, "the delegate's deletion is part of the result"


def test_a_file_tracked_at_the_start_commit_is_never_excluded(real, tmp_path, store, home):
    """A rule that matches something already committed must not delete it at judgement."""
    commit(real, {"build/keep.txt": b"tracked despite the rule\n"}, home=home)
    start = commit(real, {".gitignore": b"build/\n"}, home=home)
    made = copy_module.make(real, tmp_path / "copy")
    (made["copy"] / "build" / "keep.txt").write_bytes(b"changed by the delegate\n")
    plant(made["copy"], {"build/out.o": b"built\n"})
    rules = copy_module.rules_at(real, start)
    listed = names(store, copy_module.snapshot(made["copy"], store, ignore=rules), home)
    assert "build/keep.txt" in listed, "a tracked file was dropped by an ignore rule"
    assert "build/out.o" not in listed


def test_a_double_star_that_is_not_a_path_separator_does_not_cross_one(real, tmp_path, store, home):
    """git: only `**/`, `/**` and `/**/` cross a separator. Elsewhere `**` is two ordinary stars.

    Reading `a**b` as "anything at all" drops `a/deep/b` -- the delegate's work
    -- out of the judged tree and out of the merge, and says nothing. That is
    the silent failure JUDGE-1 exists to stop, so the rules mean what git says
    they mean and nothing else reads them.
    """
    start = commit(real, {".gitignore": b"a**b\n"}, home=home)
    made = copy_module.make(real, tmp_path / "copy")
    plant(made["copy"], {"a/deep/b": b"the delegate's work\n", "ab": b"build output\n"})
    rules = copy_module.rules_at(real, start)
    listed = names(store, copy_module.snapshot(made["copy"], store, ignore=rules), home)
    assert "a/deep/b" in listed, "a rule read more widely than git reads it dropped the delegate's work"
    assert "ab" not in listed


def test_a_character_class_is_read_as_git_reads_it(real, tmp_path, store, home):
    """git's patterns are wildmatch, which has POSIX bracket expressions. Python's `re` does not."""
    start = commit(real, {".gitignore": b"log[[:digit:]].txt\n"}, home=home)
    made = copy_module.make(real, tmp_path / "copy")
    plant(made["copy"], {"log1.txt": b"build output\n", "logX.txt": b"the delegate's work\n"})
    rules = copy_module.rules_at(real, start)
    listed = names(store, copy_module.snapshot(made["copy"], store, ignore=rules), home)
    assert "log1.txt" not in listed, listed
    assert "logX.txt" in listed


def test_an_ignored_directory_is_pruned_without_being_walked(real, tmp_path, store, home):
    """A `node_modules` is not looked inside, which is the whole point of the exercise.

    Proved by putting something in there that the walk refuses to record: if
    anything descended, this would be a loud Problem instead of a clean tree.
    """
    start = commit(real, {".gitignore": b"build/\n"}, home=home)
    made = copy_module.make(real, tmp_path / "copy")
    (made["copy"] / "build").mkdir()
    os.mkfifo(made["copy"] / "build" / "pipe")
    rules = copy_module.rules_at(real, start)
    listed = names(store, copy_module.snapshot(made["copy"], store, ignore=rules), home)
    assert not [name for name in listed if name.startswith("build/")], listed
    assert rules.excluded == ["build/"]


def test_the_rules_are_asked_once_a_level_not_once_a_file(real, tmp_path, store, home, monkeypatch):
    """Principle 1: a judgement that starts a process per file does not finish on a real tree."""
    start = commit(real, {".gitignore": b"*.pyc\n"}, home=home)
    made = copy_module.make(real, tmp_path / "copy")
    plant(made["copy"], {f"one/two/three/file{n}.py": b"work\n" for n in range(40)})
    plant(made["copy"], {f"one/two/three/file{n}.pyc": b"built\n" for n in range(40)})
    rules = copy_module.rules_at(real, start)

    asked = []
    honest = copy_module._run

    def counting(args, **rest):
        if args and args[0] == "check-ignore":
            asked.append(args)
        return honest(args, **rest)

    monkeypatch.setattr(copy_module, "_run", counting)
    listed = names(store, copy_module.snapshot(made["copy"], store, ignore=rules), home)
    assert "one/two/three/file0.py" in listed and "one/two/three/file0.pyc" not in listed
    assert len(asked) <= 4, f"the copy is four levels deep and the rules were asked {len(asked)} times"


def test_a_nested_rule_and_a_negation_are_honoured(real, tmp_path, store, home):
    start = commit(real, {
        ".gitignore": b"*.log\n!keep.log\n",
        "src/.gitignore": b"!*.log\n",
    }, home=home)
    made = copy_module.make(real, tmp_path / "copy")
    plant(made["copy"], {"noisy.log": b"1\n", "keep.log": b"2\n", "src/inner.log": b"3\n"})
    rules = copy_module.rules_at(real, start)
    listed = names(store, copy_module.snapshot(made["copy"], store, ignore=rules), home)
    assert "keep.log" in listed and "src/inner.log" in listed
    assert "noisy.log" not in listed


def test_the_rules_are_read_from_the_real_repository_not_the_copy(real, tmp_path, store, canary, home):
    """SAFE-5 still holds: git is never pointed at the copy, however hostile it is."""
    start = commit(real, {".gitignore": b"build/\n"}, home=home)
    made = copy_module.make(real, tmp_path / "copy")
    empty_the_working_directory(made["copy"])
    plant(made["copy"], WORK)
    be_a_hostile_delegate(made["copy"], canary)
    rules = copy_module.rules_at(real, start)
    tree = copy_module.snapshot(made["copy"], store, ignore=rules)
    assert list(canary.iterdir()) == [], f"the copy ran something: {[p.name for p in canary.iterdir()]}"
    assert tree == clean_tree(tmp_path), "WORK holds nothing the start commit's rules exclude"


def test_with_no_rules_given_the_whole_working_directory_is_still_recorded(real, tmp_path, store, home):
    commit(real, {".gitignore": b"build/\n"}, home=home)
    made = copy_module.make(real, tmp_path / "copy")
    plant(made["copy"], {"build/out.o": b"built\n"})
    listed = names(store, copy_module.snapshot(made["copy"], store), home)
    assert "build/out.o" in listed


def test_a_scratch_directory_is_not_left_behind_when_the_rules_cannot_be_prepared(real, tmp_path, home, monkeypatch):
    import tempfile
    (real / ".gitignore").write_text("build/\n")
    git(real, "add", ".gitignore", home=home)
    git(real, "commit", "-q", "-m", "ignore build", home=home)
    start = git(real, "rev-parse", "HEAD", home=home).strip()
    made_here = tmp_path / "scratch-parent"
    made_here.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(made_here))
    real_run = copy_module._run

    def failing_init(args, **kwargs):
        if args and args[0] == "init":
            raise copy_module.Problem("git init failed", "try again")
        return real_run(args, **kwargs)

    monkeypatch.setattr(copy_module, "_run", failing_init)
    with pytest.raises(copy_module.Problem):
        copy_module.rules_at(real, start)
    assert list(made_here.iterdir()) == [], "a scratch directory was left behind"


# --- a moved branch brought into a copy (DELEG-8), the real repository only read -----------------
#
# The objects the branch moved to are packed out of the REAL repository and written into the
# copy's object store. The real repository is read, never written: under a Controller's sandbox
# that protects `.git` (Codex's `workspace-write`), a temporary pack under `.git/objects/pack` is
# refused, and every catch-up continuation failed before its harness ran (F41).


def a_branch_that_moved(real: Path, tmp_path: Path, home: Path) -> tuple[dict, str, str]:
    made = copy_module.make(real, tmp_path / "copy")
    to = commit(real, {"src/landed.py": b"landed = True\n"}, home=home, message="landed")
    return made, made["start_commit"], to


def test_the_moved_to_commit_is_brought_in_with_the_real_pack_directory_read_only(real, tmp_path, home):
    made, start, to = a_branch_that_moved(real, tmp_path, home)
    packs = real / ".git" / "objects" / "pack"
    packs.chmod(0o555)
    try:
        copy_module.bring_in_where_the_branch_moved(real, made["copy"], start, to)
    finally:
        packs.chmod(0o755)
    # Only the test runs git on the copy: Routemark never does (SAFE-5).
    assert git(made["copy"], "cat-file", "-e", f"{to}^{{commit}}", home=home) == ""
    assert git(made["copy"], "rev-parse", copy_module.MOVED_TO, home=home) == to
    assert git(made["copy"], "show", f"{to}:src/landed.py", home=home) == "landed = True"


def test_bringing_in_the_moved_to_commit_leaves_the_real_git_directory_alone(real, tmp_path, home):
    made, start, to = a_branch_that_moved(real, tmp_path, home)
    before = listing(real / ".git")
    copy_module.bring_in_where_the_branch_moved(real, made["copy"], start, to)
    after = listing(real / ".git")
    assert set(after) == set(before), f"paths under .git changed: {sorted(set(after) ^ set(before))}"
    assert after == before, "something under the real .git was written"


# --- a judged result laid over a fresh copy (DELEG-8) ---------------------------------------------
#
# A fresh copy for an attempt that cannot carry the last one's session on starts with the files of
# the last attempt's judged result. `lay_over` writes them out of the Controller's store with its
# own writer, into a copy `make` has just made and nobody else has touched.


def a_judged_result(real: Path, tmp_path: Path, store: Path, does) -> tuple[str, str]:
    """What a last attempt left, as the tree a judgement would capture, and the commit it started from."""
    last = copy_module.make(real, tmp_path / "the-last-attempts-copy")
    does(last["copy"])
    return copy_module.snapshot(last["copy"], store), last["start_commit"]


def every_kind_of_change(copy: Path) -> None:
    (copy / "README.md").write_text("rewritten\n")
    remove(copy / "src")  # the only file under it goes, and the directory with it
    plant(copy, {"deep/er/note.txt": b"two directories down\n", "tool.sh": ("exec", b"#!/bin/sh\n"),
                 "exact.bin": b"one\r\ntwo\x00three", "latest": ("link", "deep/er/note.txt")})


def test_a_result_laid_over_a_fresh_copy_makes_its_files_the_results_byte_for_byte(real, tmp_path, store, home):
    tree, start = a_judged_result(real, tmp_path, store, every_kind_of_change)
    fresh = copy_module.make(real, tmp_path / "fresh")["copy"]

    copy_module.lay_over(fresh, store, tree)

    assert (fresh / "README.md").read_text() == "rewritten\n"
    assert not (fresh / "src").exists(), "what the result deleted is still in the copy"
    assert (fresh / "exact.bin").read_bytes() == b"one\r\ntwo\x00three"
    assert os.access(fresh / "tool.sh", os.X_OK) and os.readlink(fresh / "latest") == "deep/er/note.txt"
    assert copy_module.snapshot(fresh, tmp_path / "another-store") == tree, \
        "a snapshot of the copy is not the tree that was laid over it"
    # Only the test runs git on the copy: Routemark never does (SAFE-5).
    assert git(fresh, "rev-parse", "HEAD", home=home) == start, "something was committed into the copy"
    assert git(fresh, "diff", "--cached", "--name-only", home=home) == "", "the copy's index was written"
    changed = {line.split(maxsplit=1)[1] for line in git(fresh, "status", "--porcelain", home=home).splitlines()}
    assert {"README.md", "src/thing.py", "tool.sh"} <= changed, "the result does not read as a change in the copy"


def test_laying_a_result_over_leaves_the_copys_git_directory_exactly_as_make_left_it(real, tmp_path, store):
    tree, _ = a_judged_result(real, tmp_path, store, every_kind_of_change)
    fresh = copy_module.make(real, tmp_path / "fresh")["copy"]
    before = listing(fresh / ".git")
    copy_module.lay_over(fresh, store, tree)
    assert listing(fresh / ".git") == before, "something under the copy's .git was written, or git was run on it"


def test_a_file_the_result_kept_is_the_results_bytes_whatever_a_checkout_made_of_it(real, tmp_path, store, home):
    """The project's own `.gitattributes` can have a checkout rewrite line endings. A last attempt
    that left such a file with the bytes the commit holds is judged with those bytes, and the fresh
    copy holds those, not what the checkout wrote: the copy is the judged result, byte for byte."""
    commit(real, {".gitattributes": b"*.txt text eol=crlf\n", "a.txt": b"one\ntwo\n"}, home=home)

    def as_committed(copy: Path) -> None:
        assert (copy / "a.txt").read_bytes() == b"one\r\ntwo\r\n", "the checkout did not convert, so this proves nothing"
        (copy / "a.txt").write_bytes(b"one\ntwo\n")

    tree, _ = a_judged_result(real, tmp_path, store, as_committed)
    fresh = copy_module.make(real, tmp_path / "fresh")["copy"]
    copy_module.lay_over(fresh, store, tree)
    assert (fresh / "a.txt").read_bytes() == b"one\ntwo\n"
    assert copy_module.snapshot(fresh, tmp_path / "another-store") == tree


def a_tree_that_names_the_directory_above(store: Path, home: Path) -> str:
    """A tree no snapshot of Routemark's can make: one entry, `..`, a directory holding `escaped.txt`.

    Written into the store as the object git would read back, because git's own commands for
    building a tree may refuse the name.
    """
    import zlib

    git(store.parent, "init", "--bare", "-q", str(store), home=home)
    blob = subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=store, env=git_env(home),
                          input=b"written above the copy\n", capture_output=True, check=True).stdout.decode().strip()
    inner = subprocess.run(["git", "mktree"], cwd=store, env=git_env(home),
                           input=f"100644 blob {blob}\tescaped.txt\n".encode(), capture_output=True,
                           check=True).stdout.decode().strip()
    body = b"40000 ..\0" + bytes.fromhex(inner)
    whole = b"tree %d\0" % len(body) + body
    name = hashlib.sha1(whole).hexdigest()
    where = store / "objects" / name[:2] / name[2:]
    where.parent.mkdir(parents=True, exist_ok=True)
    where.write_bytes(zlib.compress(whole))
    return name


def test_a_tree_naming_the_directory_above_is_never_written_or_emptied_through(real, tmp_path, store, home):
    """The tree's id comes out of a record and the names in it out of a store. Neither is trusted to
    stay inside the copy: `..` would open the directory the copy sits in, and everything beside it."""
    area = tmp_path / "area"
    area.mkdir()
    (area / "beside-the-copy.txt").write_text("another run's work\n")
    fresh = copy_module.make(real, area / "copy")["copy"]
    tree = a_tree_that_names_the_directory_above(store, home)
    before = listing(area / "copy")

    with pytest.raises(OSError):
        copy_module.lay_over(fresh, store, tree)

    assert (area / "beside-the-copy.txt").read_text() == "another run's work\n", \
        "what stood beside the copy was taken away through `..`"
    assert not (area / "escaped.txt").exists(), "a file was written above the copy"
    assert listing(area / "copy") == before, "the copy was changed before the name was refused"
