#!/usr/bin/env python3
"""Write-path guard for the worktree workers (PreToolUse Edit|Write|NotebookEdit, PostToolUse Bash).

`worktree-worker` and `kb-worker` may write only in their own places (RULES below). As prose in the agent
files that rule loses to the caller's spec: in one trial 12 of 13 `worktree-worker` runs wrote under
`.claude/` because the task pointed there. Only `ccharness:<type>` callers named in RULES are judged, by the
`agent_type` that Claude Code puts in the hook input inside a subagent; the main session and every other
agent get no decision.

  * PreToolUse on Edit / Write / NotebookEdit: denies a path outside the type's places. The path is judged
    as written and again with its symbolic links resolved, and both must be allowed. It is read relative to the
    root of the work tree that holds it, because a worker's worktree itself lies under
    `<main>/.claude/worktrees/`. A repository nested elsewhere under a `.claude/` is
    part of that `.claude/`, not a root of its own. In no work tree, only a path through a `.claude/` (such as
    the user's own `~/.claude/`) is denied; any other file there (a scratch file) is not judged.
  * PostToolUse on Bash: a command's text does not show reliably what it writes (`sed -i`, a redirect, a
    script), so the result is read instead. When the index of the worker's linked worktree, compared with the
    commit the worker started from, holds a path outside the type's places, the worker is told. This adds
    context and undoes nothing. The start is the parent of the oldest commit that no other branch, tag,
    remote branch or worktree HEAD reaches.

Limits: where `.claude/knowledge` is a link out of the worktree, `kb-worker` is denied every entry; what it wrote
there could not be in its commit anyway. A file Bash wrote but did not stage is not reported, since another plugin's hook may have written it.
The ownership list of the task is not known here; only the type's places are. The `.claude/` check before
integration in the `parallel-worktree` skill stays the last check.

Off switch: environment `CCHARNESS_WRITE_GUARD=off`.

On failure: PreToolUse denies for the types in RULES and stays silent for everyone else. `onFailure: "block"`
in hooks.json is not used, because it cannot be limited to an agent type: a broken hook would stop every edit
in every session. So when the hook cannot start at all (no python3, a timeout), the write goes ahead.
PostToolUse stays silent on failure.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

PREFIX = "ccharness:"
KB = ".claude/knowledge/entries/"
WORKTREE = re.compile(r"/\.claude/worktrees/[^/]+$")  # where Claude Code puts a worker's worktree


def in_dot_claude(path: str) -> bool:
    """`path`, from a root, is under its `.claude/`. Any letter case: some file systems do not tell them apart."""
    return (path + "/").casefold().startswith(".claude/")


# type -> (the words of the "may write" table in skills/parallel-worktree/SKILL.md, test on a path from the root)
RULES = {
    "worktree-worker": ("only files outside `.claude/`", lambda path: not in_dot_claude(path)),
    "kb-worker": (f"only files under `{KB}`", lambda path: path.startswith(KB)),
}
EDIT_TOOLS = {"Edit": "file_path", "Write": "file_path", "NotebookEdit": "notebook_path"}
MAX_LISTED = 10


def guarded_type(payload: dict) -> str | None:
    agent_type = payload.get("agent_type")
    if not isinstance(agent_type, str) or not agent_type.startswith(PREFIX):
        return None
    name = agent_type[len(PREFIX):]
    return name if name in RULES else None


def path_from_root(path: str) -> str | None:
    """`path` relative to the root of its work tree, None when there is none.

    The nearest directory with a `.git` that is a worker's worktree or is not inside a `.claude/`: a repository
    nested under a `.claude/` is part of it.
    """
    root = os.path.dirname(path)
    while not is_root(root):
        parent = os.path.dirname(root)
        if parent == root:
            return None
        root = parent
    return os.path.relpath(path, root).replace(os.sep, "/")


def is_root(path: str) -> bool:
    if not os.path.lexists(os.path.join(path, ".git")):
        return False
    return bool(WORKTREE.search(path.replace(os.sep, "/"))) or not passes_dot_claude(path)


def passes_dot_claude(path: str) -> bool:
    """The absolute `path` is a `.claude/` or goes through one."""
    return "/.claude/" in (path.replace(os.sep, "/") + "/").casefold()


def misplaced(name: str, path: str) -> str | None:
    """The absolute `path` as the denial names it when the type may not write there, None when it may."""
    relative = path_from_root(path)
    if relative is None:
        return path if passes_dot_claude(path) else None
    return None if RULES[name][1](relative) else relative


def deny_reason(name: str, payload: dict) -> str | None:
    """Why the edit is denied, or None to give no decision."""
    words = RULES[name][0]
    try:
        target = payload["tool_input"][EDIT_TOOLS[payload["tool_name"]]]
        written = os.path.join(payload.get("cwd") or "", target)
        # realpath takes the path as written: after a link, `..` starts from the link's target.
        denied = misplaced(name, os.path.abspath(written)) or misplaced(name, os.path.realpath(written))
        if denied is None:
            return None
    except Exception as error:  # fail-closed, for the guarded types only
        return (f"ccharness write guard: could not check this write ({type(error).__name__}), so it is denied for "
                f"'{name}'. Do not write the file another way; report it under `deviations:`.")
    return (f"ccharness write guard: '{name}' may write {words}, and this is '{denied}'. The task's spec does not "
            f"override that. Do not write the file another way (Bash, a script, a move); leave it out and report "
            f"it under `deviations:`.")


def git(cwd: str, *args: str) -> str:
    # No optional locks: a refresh of the index here must not collide with the worker's next git command.
    out = subprocess.run(["git", "--no-optional-locks", "-C", cwd, *args], capture_output=True, timeout=4, check=True)
    return out.stdout.decode("utf-8", "surrogateescape")


def start_commit(root: str) -> str:
    """The commit the worker started from; HEAD while it has no commit of its own."""
    others, here = [], False
    for line in git(root, "worktree", "list", "--porcelain").split("\n"):  # `-z` needs git 2.36
        key, _, value = line.partition(" ")
        if key == "worktree":
            here = os.path.realpath(value) == os.path.realpath(root)
        elif key == "HEAD" and not here and value.strip("0"):  # all zeros: a branch without commits
            others.append(value)
    # Full names do not match here: `--exclude` before `--branches` takes the name without `refs/heads/`.
    branch = git(root, "rev-parse", "--symbolic-full-name", "HEAD").strip().removeprefix("refs/heads/")
    own = git(root, "rev-list", "--first-parent", "--reverse", "HEAD", "--not", f"--exclude={branch}", "--branches",
              "--remotes", "--tags", *others).split()
    return own[0] + "^" if own else "HEAD"


def staged_or_committed(cwd: str) -> list[str]:
    """Paths the worker staged or committed in its linked worktree; none in a main checkout."""
    root, git_dir, common = git(cwd, "rev-parse", "--path-format=absolute", "--show-toplevel", "--git-dir",
                                "--git-common-dir").splitlines()
    if os.path.realpath(git_dir) == os.path.realpath(common):
        return []  # a shared index: what is staged there may be someone else's
    # --no-renames: otherwise a moved file is listed under its new path only.
    return [p for p in git(root, "diff", "--cached", "--no-renames", "--name-only", "-z", start_commit(root),
                           "--").split("\0") if p]


def bash_note(name: str, payload: dict) -> str | None:
    words, allowed = RULES[name]
    try:
        outside = [p for p in staged_or_committed(payload["cwd"]) if not allowed(p)]
    except Exception:  # only a note is lost; the check before integration still stands
        return None
    if not outside:
        return None
    listed = ", ".join(f"'{p}'" for p in outside[:MAX_LISTED])
    more = f" and {len(outside) - MAX_LISTED} more" if len(outside) > MAX_LISTED else ""
    return (f"ccharness write guard: '{name}' may write {words}, but this worktree has staged or committed changes "
            f"to {listed}{more}. The task's spec does not override that, and a branch with them is refused at "
            f"integration. Take these paths out of the index and out of your commit, and report them under "
            f"`deviations:`.")


def output(payload: dict) -> dict | None:
    name = guarded_type(payload)
    if name is None:
        return None
    event, tool = payload.get("hook_event_name"), payload.get("tool_name")
    if event == "PreToolUse" and tool in EDIT_TOOLS:
        reason = deny_reason(name, payload)
        return reason and {"hookEventName": event, "permissionDecision": "deny", "permissionDecisionReason": reason}
    if event == "PostToolUse" and tool == "Bash":
        note = bash_note(name, payload)
        return note and {"hookEventName": event, "additionalContext": note}
    return None


def main() -> int:
    try:
        if os.environ.get("CCHARNESS_WRITE_GUARD", "on").strip().lower() == "off":
            return 0
        payload = json.load(sys.stdin)
        result = output(payload) if isinstance(payload, dict) else None
        if result:
            print(json.dumps({"hookSpecificOutput": result}))
    except Exception:  # input that cannot be read names no guarded type
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
