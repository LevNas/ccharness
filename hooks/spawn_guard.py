#!/usr/bin/env python3
"""Spawn guard for the manager type (PreToolUse, matcher Agent|Task).

`ccharness:task-manager` splits a batch and launches one worker per task. It may launch only the types that
`write_path_guard.py` holds to their write paths (its RULES), so whatever a manager starts is guarded, and there
is one list to keep. An agent file cannot say this itself: Claude Code honours `Agent(<type>)` in `tools` only
for the main thread and ignores the list inside a subagent.

Only calls made by the manager are judged, told apart by the `agent_type` that Claude Code puts in the hook
input inside a subagent. The main session, every other agent and other plugins' nested launches get no decision.
A call without a type, and a fork, are launches of something else and are denied.

Off switch: environment `CCHARNESS_SPAWN_GUARD=off`.

On failure: denied for the manager, silent for everyone else. When the hook cannot start at all (no python3, a
timeout), the launch goes ahead; `onFailure: "block"` is not used, because it would stop every launch in every
session.
"""
from __future__ import annotations

import json
import os
import sys

MANAGER = "ccharness:task-manager"


def deny_reason(payload: dict) -> str | None:
    """Why the launch is denied, or None to give no decision."""
    if payload.get("agent_type") != MANAGER or payload.get("tool_name") not in ("Agent", "Task"):
        return None
    advice = ("Do not launch another type instead and do not do the task yourself; list the task as "
              "\"not launched\" with this reason.")
    try:
        from write_path_guard import PREFIX, RULES  # here, so that a broken import is a failure of this check
        workers = [PREFIX + name for name in RULES]
        target = payload["tool_input"].get("subagent_type")
    except Exception as error:  # fail-closed, for the manager only
        return f"ccharness spawn guard: could not check this launch ({type(error).__name__}), so it is denied. {advice}"
    if target in workers:
        return None
    asked = f"'{target}'" if target else "a launch without a type"
    return f"ccharness spawn guard: a manager may launch only {' or '.join(workers)}, not {asked}. {advice}"


def main() -> int:
    try:
        if os.environ.get("CCHARNESS_SPAWN_GUARD", "on").strip().lower() == "off":
            return 0
        payload = json.load(sys.stdin)
        reason = deny_reason(payload) if isinstance(payload, dict) else None
        if reason:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                     "permissionDecision": "deny",
                                                     "permissionDecisionReason": reason}}))
    except Exception:  # input that cannot be read names no manager
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
