# The python-node recipe

A recipe is the text an image is built from, a Dockerfile. Routemark ships recipes and never an image: you build
this one on your own machine, with your own container runtime, and a project whose `routemark.toml` says
`containment = "image"` runs its delegate and its checks in a container from what you built. This one is for a
project with Python and Node in it, a service and a web front end, say.

## What it holds

The tools are pinned exactly: OpenCode, pnpm and Python by the recipe's `ARG` lines, uv and the base image by their
tags. The Debian packages in the table are pinned by the base image's Debian release alone: they are what that
release ships on the day you build, its fixes included. A tag can be moved to another image under the same name, and
npm installs what OpenCode and pnpm depend on at the versions they allow, so two builds of this text on two days can
still differ.

| What | Version | Where it comes from |
|---|---|---|
| The base: Debian 13 with Node 22, npm and npx | `node:22.23.4-trixie-slim` | the image of that name |
| OpenCode, the harness | 2.2.5 | npm, `@opencode/cli` |
| pnpm | 10.32.1 | npm |
| uv and uvx | 0.10.7 | uv's own image, `ghcr.io/astral-sh/uv:0.10.7` |
| Python, installed by uv outside the delegate's home; Python is on the PATH as `python3` and `python` | 3.13.12 | uv |
| ca-certificates | Debian 13's, on the day you build | Debian |
| curl | Debian 13's, on the day you build | Debian |
| git | Debian 13's, on the day you build | Debian |
| just | Debian 13's, on the day you build | Debian |

No compilers: a project whose lock file needs a source build fails `uv sync` inside. The delegate's home inside is
`/home/delegate`, which Routemark mounts as a private folder of the run's, and the run's copy of the project is at
`/work`.

pnpm keeps its store in the delegate's private home, outside the project's copy, so the copy, the judged
tree and the credential scan hold the project's files only. The recipe's `ENV` line
`npm_config_store_dir=/home/delegate/.local/share/pnpm/store` says where: without it, pnpm would put its store
inside the copy as `.pnpm-store`, because the copy is a mount of its own. This recipe's text changed when that
line was added, and a changed recipe is a new image: an image built from the earlier text is not used, and the
first `routemark delegate` after the change stops with the `docker build` command, filled in, so the image is
rebuilt once.

## Building it

Routemark never builds or pulls an image. On a project whose `routemark.toml` says `containment = "image"` and names
this recipe under `[image]` (`recipe = "python-node"`), the first `routemark delegate` stops with the exact command,
filled in. Its TAG is Routemark's own, the recipe's name and the first twelve digits of its digest, and its FOLDER
is this recipe's folder inside the installed package, which Routemark reads at every run and never copies. Its form
is:

```
docker build -t "TAG" "FOLDER"
```

Build it with the command as that stop prints it: an image under a tag of your own is found only when the project
file names it (`name = "TAG"` under `[image]`). The folder is all that goes to the build: nothing of your project or
your home is sent. Routemark never runs this for you.

## When a pin no longer builds

The exact pins are OpenCode's, pnpm's and Python's, each with its `--build-arg` name in the recipe's `ARG` lines
(`OPENCODE_VERSION`, `PNPM_VERSION`, `PYTHON_VERSION`), and uv's and the base image's, written in the recipe's
`COPY` and `FROM` lines with none. When one of them can no longer be had, the build stops and names it. Build with
another version of an `ARG` pin:

```
docker build --build-arg OPENCODE_VERSION="VERSION" -t "TAG" "FOLDER"
```

and change uv's or the base image's in your own copy of the recipe. Either way the image is your own and not the
recipe's: give it a tag of your own as TAG, and name that in the project file, under `[image]`, as `name = "TAG"`.

## A model newer than this OpenCode

The delegate inside has the models built into the OpenCode this image holds, the version in the table above. Your
own OpenCode's list does not go in, so a model it lists can be "Model unavailable" inside. When it is, build with
an OpenCode that has the model, under a tag of your own, and name that tag in the project file, as for a pin that
no longer builds:

```
docker build --build-arg OPENCODE_VERSION="VERSION" -t "TAG" "FOLDER"
```

The first line of a run says which OpenCode is inside.

## What the image takes and how to remove it

The image you build is yours: your container runtime keeps it in its own storage, outside your project and outside
Routemark's state home. Built from this recipe on one Mac (2026-10-31), the image took about 1.4 GB. A rebuild after
a changed recipe leaves the earlier image's layers behind, for the runtime to reclaim. To see the images built from
this recipe, and to remove one, with your own runtime:

```
docker images routemark-recipe/python-node
docker rmi "routemark-recipe/python-node:DIGEST12"
```

with DIGEST12 the tag the first command lists for the one to remove. `routemark disk` says what each image project's
image takes, with its remove command filled in; Routemark never runs it. A container goes when its run or its check
ends. The run's copy and its private home are under Routemark's state home, where `routemark disk` counts them and
`routemark clean-up` takes back what a merged or abandoned attempt left.

## A runtime for a local MCP server

Your harness's settings go into the container read-only, so the delegate has your MCP servers. On OpenCode they
go in as a copy that leaves out every value written as text in a server's headers or environment, so a server
that needs one of them may not work inside; the run's first line names those servers. A remote server that
needs a login does not work either: the
login never goes in, and the harness says the server is unavailable and goes on. A local server is a program the
harness starts inside the container, so it needs its runtime in the image. This recipe has two: Node, for a
server started with `npx`, and uv, for one started with `uvx`. A server that needs another runtime needs a line
in your own copy of this recipe that installs it, pinned by version like the tools here.

Routemark promises nothing about any MCP server and installs nothing: a local server runs inside only if its
runtime is in the image you build.

A changed recipe is yours: keep it outside Routemark's own folder, which `routemark skills install` replaces whole.
