#!/usr/bin/env python3
"""Opt-in guard for the advice types (PreToolUse, matcher Agent|Task).

`ccharness:consultant` and `ccharness:claim-refuter` run on a costlier model than the other leaf types, so they
are off until the user turns each one on in the plugin's options (`userConfig` in plugin.json). Claude Code has
no way to load an agent file on a condition, so an unset option cannot hide the type: its description stays in
the agent listing, and this hook denies the launch.

Claude Code hands each option the user has set to a hook as `CLAUDE_PLUGIN_OPTION_<KEY>`, a boolean as `true` or
`false`. An option the user never set is not handed over, not even as its `default` (seen in 2.1.358). Only `true`
(any case) and `1` turn a type on. Anything else, a missing variable included, is off. Every other type gets no
decision.

There is no environment off switch: turning the option on is the switch.

On failure: input that cannot be read names no type, so it gets no decision. When the hook cannot start at all (no
python3, a timeout), the launch goes ahead; `onFailure: "block"` is not used, because it would stop every launch.
"""
from __future__ import annotations

import json
import os
import sys

SWITCHES = {
    "ccharness:consultant": "enable_consultant",
    "ccharness:claim-refuter": "enable_claim_refuter",
}


def is_on(key: str) -> bool:
    return os.environ.get("CLAUDE_PLUGIN_OPTION_" + key.upper(), "").strip().lower() in ("true", "1")


def deny_reason(payload: dict) -> str | None:
    """Why the launch is denied, or None to give no decision."""
    if payload.get("tool_name") not in ("Agent", "Task") or not isinstance(payload.get("tool_input"), dict):
        return None
    target = payload["tool_input"].get("subagent_type")
    key = SWITCHES.get(target) if isinstance(target, str) else None
    if key is None or is_on(key):
        return None
    return (f"ccharness: '{target}' is opt-in and is off. Go on without it, and do not launch another type in its "
            f"place. If its advice would matter here, tell the user that the plugin option '{key}' turns it on "
            "(/plugin configure ccharness@<marketplace>, or /config). Do not change the setting yourself.")


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        reason = deny_reason(payload) if isinstance(payload, dict) else None
    except ValueError:
        return 0
    if reason:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                 "permissionDecision": "deny",
                                                 "permissionDecisionReason": reason}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
