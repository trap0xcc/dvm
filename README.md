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
  along with its worktree. `wip-` branches are left alone.

## Install

On the host:

```sh
git clone <the VM's dvm repository> ~/src/dvm
make -C ~/src/dvm install          # links dvm into ~/.local/bin
```

`make uninstall` removes that link (and only a link to this checkout).

In each project checkout, add the VM's repository as a remote named `devvm`.
With several VMs for one repository, name them `devvm-auras`, `devvm-portals`
and so on: dvm reads every remote named `devvm` or starting with `devvm-`
(or set `DEVVM_REMOTE` to use exactly one).

On the VM, install the hook in each repository the host pushes to. The path is
absolute: the hook lives in a checkout of this repository, outside the
repository it serves.

```sh
git -C <repository> config core.hooksPath <dvm checkout>/hooks
```

Pull that checkout to update the hook. It works in a working copy and in a
bare repository.

## Working with an agent

`skills/dvm-workflow/SKILL.md` tells a coding agent on the VM how to work
with dvm: `wip-` branches in worktrees while unfinished, numbered branches
only when complete and checked, how to delegate to subagents and fan their
work into one chain, and how to tell you what to run next. To load it as a
Claude Code skill on the VM:

```sh
make install-skill                 # links it into ~/.claude/skills
```

`make uninstall-skill` removes that link (and only a link to this checkout).

## Commands

`dvm` with no command prints the full help. A command can be typed as the
start of its name when only one command starts that way (`dvm sh` is
`dvm show`).

| Command | What it does |
|---|---|
| `dvm ls` | The branches of every VM as a graph, from `main` up |
| `dvm ls -l` | The branches in review order, per VM, with what is new |
| `dvm show [BRANCH]` | A branch's commits, each with its diff |
| `dvm diff [BRANCH]` | A branch's changes as one diff |
| `dvm use BRANCH` | Check a branch out here to review |
| `dvm next` | `dvm use` on the next branch to land |
| `dvm reuse` | `dvm use` again, for the VM's newer copy |
| `dvm reset` | Back to `main` after testing, without landing |
| `dvm land` | Land the branch checked out here, to its VM |
| `dvm land BRANCH` | `dvm use BRANCH`, then land it |
| `dvm publish [REMOTE]` | Push `main` to `origin` (alias `push`) |
| `dvm outgoing [REMOTE]` | What `publish` would push, and what it lacks (`out`) |
| `dvm ss` | Copy recent screenshots to the VM |
| `dvm allow` | Grant the network access the VM asked for |
| `dvm disallow` | Remove access granted to the VM |

A branch is named by its whole name, its number or any part of it
(`dvm use 10`, `dvm show notes`). `show` and `diff` take `--stat` and
`-- PATH...`.

**Several VMs.** Every `devvm*` remote is fetched, and `dvm ls` draws one graph
of all their branches, each ref with its remote's name (with one remote the
names stay bare). A branch is found across the remotes. When a name or number
is on more than one, dvm lists them as `remote/branch` and stops; name one
(`dvm use devvm-portals/10`). `dvm use` records the remote it took the branch
from (`git config dvm.remote`, next to `dvm.branch`), and `reuse`, `land` and
the `(old)` mark use it: `land` pushes `rebase-target` to that VM first.
Then it pushes it to every other `devvm*` remote too (each VM's hook rebases
its own branches onto it), with a plain push, never forced. A remote already
at or ahead of the landed commit is passed over quietly. One whose
`rebase-target` is not an ancestor of it (work not landed there yet), or that
cannot be reached, is skipped with one line on stderr naming it and why; the
landing has happened, so dvm still exits 0. With `DEVVM_REMOTE` set, there is
no other remote.
`dvm next` takes the lowest number of all, and stops on a tie between
remotes.
`dvm ss` and `dvm allow` go to one VM: the recorded one, or the only remote;
with several and none recorded they ask for `dvm use` first or `DEVVM_REMOTE`.

**Publishing.** `dvm publish` (or `dvm push`) pushes `main` (`DEVVM_MAIN`) to
`origin`, or to the remote named as its argument, under the same branch name;
a branch `origin` lacks is created. It never forces, pushes only that branch
(no tags, no other branches), and refuses a `devvm*` remote. It fetches first
and refuses, changing nothing, when the remote's branch is not an ancestor of
`main` (someone else pushed, or history was rewritten: look at it). When
`main` is already there it says nothing to push; otherwise it lists the
commits (the count, then up to 20, then `... and N more`) and pushes without
asking. Over ssh, its fetch and push (and `dvm outgoing`'s fetch) give up when
the host cannot be reached within 10 seconds: dvm adds `-o ConnectTimeout=10`
to the ssh command git would use (`GIT_SSH_COMMAND`, `core.sshCommand`, or
`ssh`; a `ConnectTimeout` already in it wins, and `GIT_SSH` is left alone).
Only the connection is timed, not a slow push once connected.

**Outgoing.** `dvm outgoing` (`dvm out`, or `dvm o`) shows what `dvm publish`
would do, and writes nothing. It fetches `origin` (or the remote named),
saying so, and prints one line: `main is 3 ahead of origin/main, 0 behind`,
`main is up to date with origin/main`, or that the remote has no such branch
and `publish` would create it. Then the commits `main` has that the remote
lacks (the newest 20); and, when the remote has commits `main` lacks (someone
else pushed, or history diverged), those under their own heading, with a note
that `publish` would refuse. `--stat` shows the files of the push instead of
the commits, `-p` (`--diff`) its changes as one diff, and `-s` (`--show`) each
commit in full with its diff; `-- PATH...` limits them to those paths. A
`devvm*` remote is refused, as for `publish`.

**Network requests.** The VM asks for a host by adding a line
`HOST<TAB>reason` to its request file (`/tmp/devvm-allow-requests`).
`dvm allow` reads the file over ssh, asks about each host, runs
`devvm network allow HOST` for a yes, and clears what it read.

## Settings

Read from the environment (a project's `.envrc` can set them):

| Variable | Default |
|---|---|
| `DEVVM_REMOTE` | every `devvm`, `devvm-*` remote |
| `DEVVM_BASE` | `rebase-target` |
| `DEVVM_MAIN` | `main` |
| `DEVVM_USE_CMD` | none |
| `DEVVM_SSH` | the host of the VM remote's URL |
| `DEVVM_ALLOW_FILE` | `/tmp/devvm-allow-requests` |
| `SHOTS_DIR` | `~/Pictures/screenshots` |
| `SHOTS_DEST` | the VM, `:/tmp/` |
| `SHOTS_MAX` | `10` |

`DEVVM_REMOTE`, when set, means exactly that one remote.
`DEVVM_USE_CMD` runs after `dvm use`, `dvm reset` and `dvm land` (once, on what
landed), for example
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
- A `wip-` branch is never rebased or deleted, even when `rebase-target`
  contains it, nor moved by the rebase of a branch built on it: an agent may be
  rewriting it in a worktree.

It works in a worktree of its own under the git directory and never runs the
tests. What it did goes to the pusher as `remote:` lines and to
`auto-rebase.log` in the git directory.

## Tests

`make test` runs dvm and the hook against scratch repositories, with stand-ins
for ssh and devvm. It needs Python 3 and git.
