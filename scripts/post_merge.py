#!/usr/bin/env python3
"""
scripts/post_merge.py [COMMIT] — did a pull request already test this commit's tree?

.github/workflows/post-merge.yml asks after every push to `main`. A rebase merge
makes new commits, but when `main` has not moved their tree is byte for byte the
one the pull request's Self-Test checked out, and testing it again proves nothing
(.agent-rfc/designs/build-loop-cost.md, C5 and I3).

Each pull-request run of Self-Test records its tree as an artifact named
`tested-tree-<tree>`. This writes `tested=true` to $GITHUB_OUTPUT only when such
a run completed successfully. Everything else is `tested=false`, with the reason
printed: no record, an expired one, a run that failed, was cancelled or is still
going, a run of another workflow or event, a fork's run, any API error. The full
Self-Test then runs. If this script dies there is no output, and the workflow
reads that as `false` too.

A fork's run is not proof because a pull request runs the workflow file it
carries: a fork could record a tree nothing tested.

Reads the API through `gh`, which GitHub's runners carry; it needs GH_TOKEN with
`actions: read`, and GITHUB_REPOSITORY.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from typing import Any

WORKFLOW = ".github/workflows/self-test.yml"
ARTIFACT = "tested-tree-"
_TREE = re.compile(r"[0-9a-f]{40}")


def _output(*command: str) -> str:
    return subprocess.run(command, capture_output=True, text=True, check=True, timeout=60).stdout  # noqa: S603 -- argv list, no shell; callers pass literals, a checked tree and an integer id


def _gh(path: str) -> Any:
    return json.loads(_output("gh", "api", path))


def _refusal(run: dict, repository: str) -> str:
    """Why this run proves nothing about the tree it recorded; "" when it does."""
    if run["path"] != WORKFLOW:
        return f"it ran {run['path']}"
    if run["event"] != "pull_request":
        return f"a {run['event']} event started it"
    if (run["head_repository"] or {}).get("full_name") != repository:
        return "a fork started it"
    if run["status"] != "completed" or run["conclusion"] != "success":
        return f"it is {run['status']}, conclusion {run['conclusion']}"
    return ""


def find_proof(tree: str, repository: str) -> tuple[bool, str]:
    """(tested, why). Asks about every run that recorded `tree` before it
    decides, so an API error means "run" whichever order the runs came in."""
    if not _TREE.fullmatch(tree):
        return False, "the commit's tree is not 40 hexadecimal characters"
    name = ARTIFACT + tree
    listed = _gh(f"repos/{repository}/actions/artifacts?name={name}&per_page=100")["artifacts"]
    ids = {int(a["workflow_run"]["id"]) for a in listed if a["name"] == name and a["expired"] is False}
    if not ids:
        return False, f"no pull-request run recorded tree {tree}"
    refusals = {run_id: _refusal(_gh(f"repos/{repository}/actions/runs/{run_id}"), repository)
                for run_id in sorted(ids)}
    for run_id, refusal in refusals.items():
        if not refusal:
            return True, f"Self-Test run {run_id} passed on tree {tree}"
    return False, "; ".join(f"run {run_id} recorded the tree but {why}" for run_id, why in refusals.items())


def main(argv: list[str]) -> int:
    try:
        tree = _output("git", "rev-parse", "--verify", f"{argv[1] if len(argv) > 1 else 'HEAD'}^{{tree}}").strip()
        tested, why = find_proof(tree, os.environ["GITHUB_REPOSITORY"])
    except (OSError, subprocess.SubprocessError, ValueError, LookupError, TypeError, AttributeError) as exc:
        # Any doubt runs everything: this is the answer, not a swallowed error.
        tested, why = False, f"the lookup failed ({type(exc).__name__}: {getattr(exc, 'stderr', None) or exc})"
    # One line: GitHub reads a log line that starts with `::` as a command, and
    # some of these words came from the API.
    print(f"{'Skipping' if tested else 'Running'} the full Self-Test: {' '.join(why.split())}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            out.write(f"tested={'true' if tested else 'false'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
