#!/bin/sh
# Runs Routemark's whole test suite on Linux, in containers: Debian 13 (python:3.13-slim, git 2.47)
# and Ubuntu 24.04 LTS (ubuntu:24.04, git 2.43), one after the other.
#
#   scripts/suite_linux.sh                          both, on the docker server's own platform
#   scripts/suite_linux.sh --only ubuntu            one of them: debian or ubuntu
#   scripts/suite_linux.sh --platform linux/amd64   another platform (emulated, slow)
#   scripts/suite_linux.sh -- -rs                   anything after -- goes to pytest
#
# Two, because two gits differ in what Routemark asks of them: git 2.43 wants COMMITS where 2.47
# takes trees in `merge-tree`, and only a run on Ubuntu's git showed it (2026-10-04).
#
# It needs nothing but docker (and sh, tar and tee, which every machine that has docker has).
# The working tree is copied into each container through tar on standard input, never
# bind-mounted: the suite writes into its tree. Inside, as root, it installs git, procps, zsh and
# Python; then, as a user that is not root, it makes a git repository of the copy with one commit
# (the driver needs a repository), installs routemark into a virtual environment as an EDITABLE
# install with the dev dependencies, and runs pytest. It prints each run's pytest output, then one
# line per run naming the image, its platform and pytest's last line, and exits 0 only when every
# run passed.

set -eu

platform=""
only=""
while [ $# -gt 0 ]; do
    case "$1" in
        --platform)
            [ $# -ge 2 ] || { echo "--platform needs a value, for example linux/amd64" >&2; exit 2; }
            platform="$2"; shift 2 ;;
        --platform=*)
            platform="${1#--platform=}"; shift ;;
        --only)
            [ $# -ge 2 ] || { echo "--only needs a value: debian or ubuntu" >&2; exit 2; }
            only="$2"; shift 2 ;;
        --only=*)
            only="${1#--only=}"; shift ;;
        --)
            shift; break ;;
        -h|--help)
            sed -n '2,20p' "$0"; exit 0 ;;
        *)
            echo "unknown argument: $1 (pytest's arguments go after --)" >&2; exit 2 ;;
    esac
done
case "$only" in
    ""|debian|ubuntu) ;;
    *) echo "--only takes debian or ubuntu, not $only" >&2; exit 2 ;;
esac

# A tag such as python:3.13-slim names one platform's image at a time locally, and docker runs
# whatever the tag last pulled. Always name the platform, so the run is on the one meant.
if [ -z "$platform" ]; then
    platform="$(docker version --format '{{.Server.Os}}/{{.Server.Arch}}')"
fi

here="$(cd "$(dirname "$0")/.." && pwd)"

# Every argument for pytest, quoted for the inner shell.
pytest_args=""
for word in "$@"; do
    quoted="$(printf "%s" "$word" | sed "s/'/'\\\\''/g")"
    pytest_args="$pytest_args '$quoted'"
done

# $1 is the packages to install, $2 the Python to make the virtual environment with.
inside='
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq >/dev/null
apt-get install -y -qq --no-install-recommends $1 >/dev/null
useradd --create-home --shell /bin/sh tester
mkdir /home/tester/routemark
tar -x -C /home/tester/routemark --no-same-owner --warning=no-unknown-keyword -f -
chown -R tester:tester /home/tester/routemark
printf "PYTHON=%s\n" "$2" > /home/tester/run.sh
cat >> /home/tester/run.sh <<"RUN"
set -eu
cd "$HOME/routemark"
git init -q -b main .
git add -A
git -c user.name=suite -c user.email=suite@localhost commit -q -m "the tree under test"
"$PYTHON" -m venv "$HOME/venv"
# Ubuntu 24.04 venv pip (24.0) does not know --group; a current one does.
"$HOME/venv/bin/python" -m pip install -q --disable-pip-version-check --upgrade pip
"$HOME/venv/bin/pip" install -q --disable-pip-version-check --group dev -e .
echo "python $("$HOME/venv/bin/python" -c "import platform; print(platform.python_version(), platform.machine())")"
echo "$(git --version)"
set +e
"$HOME/venv/bin/python" -m pytest -q "$@"
code=$?
exit $code
RUN
chown tester:tester /home/tester/run.sh
exec su tester -s /bin/sh -c "sh /home/tester/run.sh '"$pytest_args"'"
'

results=""
failed=0

# One run: a name, the image, the packages it needs, the Python it has.
run_on() {
    name="$1"; image="$2"; packages="$3"; python="$4"
    echo "== $name: $image on $platform =="
    log="$(mktemp "${TMPDIR:-/tmp}/suite_linux.XXXXXX")"
    # COPYFILE_DISABLE keeps macOS tar from adding its ._ files. The exit code goes to a file:
    # sh has no pipefail, and the output also goes to the screen as it comes.
    {
        set +e
        COPYFILE_DISABLE=1 tar -C "$here" -c -f - \
            --exclude ./.git --exclude ./.venv --exclude ./dist --exclude ./.claude \
            --exclude '__pycache__' --exclude '.pytest_cache' --exclude '*.egg-info' . |
            docker run --rm -i --platform "$platform" "$image" sh -c "$inside" inside "$packages" "$python"
        echo $? > "$log.code"
        set -e
    } 2>&1 | tee "$log"
    code="$(cat "$log.code")"
    last="$(tail -n 1 "$log")"
    rm -f "$log" "$log.code"
    [ "$code" = 0 ] || failed=1
    results="$results
$name ($image, $platform): $last"
}

if [ -z "$only" ] || [ "$only" = debian ]; then
    run_on debian python:3.13-slim "git procps zsh python3" python
fi
if [ -z "$only" ] || [ "$only" = ubuntu ]; then
    run_on ubuntu ubuntu:24.04 "git procps zsh python3 python3-venv" python3
fi

echo "== results ==$results"
exit $failed
