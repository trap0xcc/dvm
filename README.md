# dvm

Helpers for reviewing and landing work done in a dev VM, run from your own
checkout on the host. Work happens on the VM, on numbered branches; you review
each one here, then land it. dvm is one Python script over plain git and ssh,
and a git hook that keeps the VM's branches rebased.

## How work flows

- **On the VM**, each change is a branch named with a number for its review
  order (`10-tooling`, `20-ui`), started from `rebase-target`, kept rebased and
  ready for `git merge --ff-only`. The VM's repositories hold only
  `rebase-target` and those branches.
- **On the host**, `main` is your branch of what has landed. `dvm use 10`
  makes your local `rebase-target` that branch, rebased onto `main`, and can
  install it for a test. `dvm land` re-signs its commits, pushes it as the VM's
  `rebase-target` and moves `main` up to it.
- **The hook** on the VM's repository sees `rebase-target` move and rebases
  every other branch onto it. A branch whose changes have all landed is deleted,
  along with its worktree.

## Install

On the host:

```sh
git clone <the VM's dvm repository> ~/src/dvm
make -C ~/src/dvm install          # links dvm into ~/.local/bin
```

`make uninstall` removes that link (and only a link to this checkout).

In each project checkout, add the VM's repository as a remote named `devvm`
(or set `DEVVM_REMOTE`).

On the VM, install the hook in each repository the host pushes to. The path is
absolute: the hook lives in a checkout of this repository, outside the
repository it serves.

```sh
git -C <repository> config core.hooksPath <dvm checkout>/hooks
```

Pull that checkout to update the hook. It works in a working copy and in a
bare repository.

## Commands

`dvm` with no command prints the full help. A command can be typed as the
start of its name when only one command starts that way (`dvm sh` is
`dvm show`).

| Command | What it does |
|---|---|
| `dvm ls` | The branches as a graph, from `main` up |
| `dvm ls -l` | The branches in review order, with what is new |
| `dvm show [BRANCH]` | A branch's commits, each with its diff |
| `dvm diff [BRANCH]` | A branch's changes as one diff |
| `dvm use BRANCH` | Check a branch out here to review |
| `dvm next` | `dvm use` on the next branch to land |
| `dvm reuse` | `dvm use` again, for the VM's newer copy |
| `dvm land` | Land the branch checked out here |
| `dvm land BRANCH` | `dvm use BRANCH`, then land it |
| `dvm ss` | Copy recent screenshots to the VM |
| `dvm allow` | Grant the network access the VM asked for |
| `dvm disallow` | Remove access granted to the VM |

A branch is named by its whole name, its number or any part of it
(`dvm use 10`, `dvm show notes`). `show` and `diff` take `--stat` and
`-- PATH...`.

**Network requests.** The VM asks for a host by adding a line
`HOST<TAB>reason` to its request file (`/tmp/devvm-allow-requests`).
`dvm allow` reads the file over ssh, asks about each host, runs
`devvm network allow HOST` for a yes, and clears what it read.

## Settings

Read from the environment (a project's `.envrc` can set them):

| Variable | Default |
|---|---|
| `DEVVM_REMOTE` | `devvm` |
| `DEVVM_BASE` | `rebase-target` |
| `DEVVM_MAIN` | `main` |
| `DEVVM_USE_CMD` | none |
| `DEVVM_SSH` | the host of the remote's URL |
| `DEVVM_ALLOW_FILE` | `/tmp/devvm-allow-requests` |
| `SHOTS_DIR` | `~/Pictures/screenshots` |
| `SHOTS_DEST` | the VM, `:/tmp/` |
| `SHOTS_MAX` | `10` |

`DEVVM_USE_CMD` runs after `dvm use`, for example
`export DEVVM_USE_CMD='make install'`. A repository whose branch is still
`master` sets `DEVVM_MAIN=master`.

## The hook

`hooks/post-receive` runs when a push moves `rebase-target`:

- It rebases each branch tip onto it with `--update-refs`, so a branch built on
  another moves with it. Commits that have landed drop out.
- A rebase that conflicts is aborted and left for a person.
- A branch checked out in a working copy is left alone. A clean worktree under
  `.claude/worktrees` is rebased in place.
- A branch whose every change has landed is deleted, with its worktree.

It works in a worktree of its own under the git directory and never runs the
tests. What it did goes to the pusher as `remote:` lines and to
`auto-rebase.log` in the git directory.

## Tests

`make test` runs dvm and the hook against scratch repositories, with stand-ins
for ssh and devvm. It needs Python 3 and git.
