---
name: dvm-workflow
description: How to do work in a dev VM that a person reviews and lands from their host with dvm. Use when working in a repository whose branches the user reviews with `dvm use` / `dvm land`, when delegating work to subagents or worktrees there, when naming branches (wip-, numbered), or when telling the user what to run next.
---

# Working in a dev VM with dvm

You work on a VM. A person reviews each change on their host with `dvm` and
lands it. This is how the pieces fit and how to behave so they can trust
what they are shown.

## The pieces

- **`rebase-target`**: the VM's base branch. It only ever points at commits
  the person has signed; only their `dvm land` moves it. Never move it,
  never commit to it, never push it.
- **Numbered branches** (`10-tooling`, `20-ui`): ready to review, in review
  order, each started from `rebase-target` and kept rebased on it, ready for
  `git merge --ff-only`. The number is the order the person reviews in. A
  numbered branch is a promise: complete, checked, safe to land.
- **`wip-<name>` branches**: work that is not finished. No number. Agents
  work on these. A person never sees them as something to land.
- **The hook** (`hooks/post-receive`, installed with `core.hooksPath` in each
  repository the host pushes to): when a landing moves `rebase-target`, it
  rebases every other branch onto it, deletes branches that have landed (with
  their worktree) and leaves alone any branch that is checked out in a
  working copy, has a dirty worktree, or conflicts ("left for a person").
  It never rebases or deletes a `wip-` branch: keep those up to date
  yourself, and delete one whose work has landed.
- **The host** commands: `dvm ls` (graph of every `devvm*` remote), `dvm use
  N` (make the host's `rebase-target` that branch, rebased on its `main`),
  `dvm land` (re-sign, push as the VM's `rebase-target`, move `main`;
  `dvm land N` does `use` first), `dvm outgoing` / `dvm publish` (what is
  not yet on `origin`; push `main` there), `dvm ss` (screenshots to the VM),
  `dvm allow` (network the VM asked for). Several VMs per repository are
  several remotes named `devvm-<name>`.

## Branch lifecycle

1. Start every piece of work as `wip-<name>` from `rebase-target`, in its own
   worktree under `.claude/worktrees/<name>`. The hook never rebases or
   deletes a `wip-` branch, so a landing does not move it under you; for a
   numbered branch it only handles worktrees there (one made elsewhere is
   "checked out, left alone" forever).
2. While it is wip: commit freely. Do not run the full test suite after every
   edit or commit; it costs minutes. Run only what shows your change works.
3. When the work is complete, run the full checks ONCE, in parallel (separate
   scratch worktrees for separate commits, the targets as concurrent jobs),
   on every commit: each commit must pass on its own, with its docs.
4. Do not rename a wip branch to a numbered one yourself, and do not rebase
   it onto `rebase-target` yourself unless you are the coordinator doing the
   fan-in below.
5. Remove your worktrees and stop any background job before you report. A
   finished agent that still holds a shell shows as "waiting"; stop it.

## Delegating (the coordinator)

The main conversation stays free for the person: significant work goes to
background subagents.

- One agent per change, small tasks, run in parallel. Do not queue a long
  list of requests behind one agent; each added request adds a whole
  check-and-commit cycle. Small edits (a text change) take a minute: do them
  yourself.
- Brief an agent like a peer: the goal, what is already known or ruled out,
  the files to read first, its wip branch name and worktree path, the commit
  rules, "do not push, land, rename, or touch `rebase-target` or other
  branches", "run the full checks once at the end, in parallel", and what to
  report (tips, check results, what stays unverified, what it did not do).
  The agent's report is its own claim: check the branch before you trust it
  (tips, base, that the checks really ran on the final commits).
- If the person says to wrap up, tell the agent to finish the item it is on,
  skip what it has not started, run the final checks once and report.

## Fan-in (the coordinator, when agents report)

1. Take the finished wip branches and make one linear history on top of
   `rebase-target`, in the order the person should review them: stack the
   branches, one numbered branch per review step (`git rebase`, or
   `--update-refs` from the top of a stacked chain).
2. Resolve conflicts keeping both sides' intent. Re-run the checks on the
   commits where you resolved a conflict, on anything after them that could
   be affected, and on the final tip. A commit with no conflict keeps the
   pass it already has.
3. Rename to the numbered names only now (`git branch -m`), remove the
   worktrees, and tell the person which branches are ready.
4. A landing by the person triggers the hook; it rebases the remaining
   branches itself, except those it leaves for a person (conflicts): rebase
   those yourself before you tell the person to go on.

## Commits

One logical change per commit, each passing the project's checks on its own,
its docs in the same commit. Subject `area: imperative summary`, about 60
characters, no full stop. The body, wrapped at 72 columns, says what was
wrong or missing and why this fixes it, then a final "Not verified"
paragraph naming only what will still be unverified when it lands (what the
playtest will check is not listed). Stage files by name, read
`git diff --cached` before every commit, never `git add -A`. History is
rewritten freely before landing (the reflog is the backup: no backup
branches). Never use bare `git stash` (it is shared across worktrees); set
work aside with a WIP commit.

## Telling the person what to do

The person runs commands as they read them, top to bottom, and acts as they
read. So:

- Put any "wait" or "do not yet" FIRST. Never write a command with a caveat
  after it.
- List a command only when it is safe to run right now. Never write "you can
  `dvm land N`" as a maybe: it will be run. Check that no agent is rewriting
  branches before telling them to land.
- One branch at a time, in order: `dvm use N`, what to look at and report,
  then `dvm land`. Give in-game or in-app steps as short, exact lines.
- Say plainly when a branch is ready, and never land with known bugs. Fold
  playtest fixes into the branch before it lands.
- Keep replies short. State what was verified (mocks and source review are
  not client verification) and what was not.

## Network

The VM has no open network. Queue each host you need as
`HOST<TAB>reason` in the VM's request file (`/tmp/devvm-allow-requests`);
the person runs `dvm allow`. Never put the person's or the project's
details in requests to outside services.
