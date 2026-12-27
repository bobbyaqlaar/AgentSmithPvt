# The build loop — a portable playbook

<!-- Generated from the review-lever documents. Do not edit this copy by hand. -->

Where each check in a build runs, how often, and on what. It needs no tool: copy it into any
repository, adopt the levers that fit, and use the hook at the end for derived files.

## Why

A check that runs late, twice on the same tree, or broad where narrow decides the same costs minutes, tokens and attention, and the cost teaches people to skip it. Put each check where it can first fail, run it once per input, and measure what it costs. Two levers elsewhere belong to the same loop: `rebuild-dont-add` (a derived file is checked at the commit) and `dont-redo-finished-work` (a pass is reused for the same tree).

Every check you add runs on every commit, push or pull request from then on. Decide where it first can fail, what it runs on, and what it costs, before you write it.

## The levers

Each lever has a rule, which a review checks, and a reframe, which you apply while you build.

### `generator-reads-the-tree`

**Rule.** A committed generator's output is a function of the tree. One that reads the environment — installed packages, the clock, the host — runs only in the environment it pins, or its output is not committed.

**When you build.** Run the generator twice, in two environments, on one tree. If the outputs differ, pin its environment or stop committing its output.

### `split-by-measured-cost`

**Rule.** Parallel work is split by measured duration, refreshed from real runs. An unmeasured item is estimated from its size, never given a flat default.

**When you build.** Before you shard, record each item's measured duration and its date, and the rule for an item with none; refresh them from the scheduled full run.

### `narrow-locally-broad-in-ci`

**Rule.** Locally, the expensive checks run over what this commit changes; the broad run over the branch is CI's, in parallel. A local run that takes hours is a CI job in the wrong place.

**When you build.** For each slow check, write the local command (this commit's change) and CI's (the whole branch, in parallel). If they are the same command, one of them is in the wrong place.

### `triggers-name-inputs`

**Rule.** A "run everything" trigger lists only files that change what the check selects or executes. A file that changes only its environment is covered by the full run on a schedule, and the residue is said.

**When you build.** For each "run everything" trigger, say what in that file changes the selection or the execution. If the answer is "the environment", it belongs to the scheduled full run.

### `one-command-before-push`

**Rule.** The steps before a push — regenerate, stage, run the suite the push requires — are one command, in the order they depend on each other, with the flags read from config, so the expensive step runs once and with the right flags.

**When you build.** Write the steps before a push in order and make them one command that reads its flags from config. Run it once, after the last commit.

### `debt-ratchet`

**Rule.** Duplication and size budgets are measured by a tool on what a change adds: existing debt is listed, new debt fails. A budget that only warns is a budget nobody keeps.

**When you build.** Measure duplication and size on today's tree first. Fail what the change adds; list what was there.

### `rebuild-dont-add`

**Rule.** A derived file is rebuilt from nothing and compared with a from-nothing build; it holds no clock value and copies nothing that changes on every edit — counts, line numbers, the text of records. One command rebuilds it, and the commit that changes its inputs is refused while it is stale; it is never edited by hand and never first found stale in CI.

**When you build.** For each file you derive, write the function that builds it from nothing; a cache may hold only what depends on one input's bytes. Name the one command that rebuilds it and the commit check that refuses it stale, and list its fields with the question each answers: drop any field nobody reads, above all one that changes on every edit.

### `dont-redo-finished-work`

**Rule.** A retry resumes from what already succeeded. The cache it resumes from is keyed by everything that changes the answer, including model identity and version. A check's pass is recorded against the tree it ran on: the same tree again — a rebase merge, a re-push — reuses it, and any doubt that the trees match runs the check again.

**When you build.** A retry resumes from what already succeeded. The cache it resumes from is keyed by everything that changes the answer, including model identity and version. For a check's result, write down the key it is reused under: the tree hash, not the commit or the branch name, and make "cannot tell" mean "run it".

## Derived files at the commit, by hand

A derived file is one a command writes from other files in the repository: a generated table, a
graph, a registry compiled from a rules file. It is never edited by hand, and the commit that
changes its inputs carries its rebuilt copy.

1. Keep one table of every derived file: its path and the command that rebuilds it from nothing,
   run from the repository root.
2. When a change touches a file's inputs, run that file's command, then `git add` the file. Do this
   for each derived file, before you commit.
3. Refuse the commit while any derived file differs from a fresh build of what is staged. Refuse;
   do not rebuild and stage inside the hook: for `git commit -a` and `git commit <paths>` git hands
   the hook a temporary index, so staging from a hook works on one route and silently not on the
   other, and the commit stops being exactly what was staged.
4. Leave out of that table a builder whose output depends on the machine — installed packages,
   the clock, the host: run it only in the environment it pins (`generator-reads-the-tree`).

The hook below is standard-library Python. Save it as `.git/hooks/pre-commit` (or in the
directory `core.hooksPath` names), make it executable, and replace the example in `DERIVED`. It
builds every derived file in an export of the index being committed and refuses the commit,
naming the command to run and the file to add, when one differs.

```python
#!/usr/bin/env python3
"""pre-commit: refuse a commit whose derived files differ from a fresh build."""
import subprocess
import sys
import tempfile
from pathlib import Path

# Each derived file, and the command that rebuilds it from the repository root.
DERIVED = {
    "docs/api.md": ["python3", "tools/build_api_doc.py"],
}


def main() -> int:
    stale = []
    with tempfile.TemporaryDirectory() as tmp:
        # The index being committed, not the working tree: `git commit -a` and
        # `git commit <paths>` hand the hook a temporary index, and this reads it.
        subprocess.run(["git", "checkout-index", "--all", f"--prefix={tmp}/"], check=True)
        for path, command in DERIVED.items():
            target = Path(tmp, path)
            staged = target.read_bytes() if target.is_file() else None
            try:
                built = subprocess.run(command, cwd=tmp).returncode == 0
            except OSError:  # the builder's program is not installed here
                built = False
            if not built:
                stale.append((path, command, "its build failed"))
            elif staged != (target.read_bytes() if target.is_file() else None):
                stale.append((path, command, "it differs from a fresh build"))
    for path, command, why in stale:
        print(f"refused: {path} — {why}.\n  run:  {' '.join(command)}\n  then: git add {path}",
              file=sys.stderr)
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
```
