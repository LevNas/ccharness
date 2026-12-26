#!/usr/bin/env python3
"""Tests for hooks/spawn_guard.py: which types the manager type may launch.
Run: python3 -m unittest tests.test_spawn_guard"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(ROOT, "hooks", "spawn_guard.py")
MANAGER = "ccharness:task-manager"
WORKERS = ("ccharness:kb-worker", "ccharness:worktree-worker")


class SpawnGuard(unittest.TestCase):
    def run_hook(self, payload, hook=HOOK, **extra_env):
        env = {k: v for k, v in os.environ.items() if k != "CCHARNESS_SPAWN_GUARD"}
        raw = payload if isinstance(payload, str) else json.dumps(payload)
        out = subprocess.run([sys.executable, "-B", hook], input=raw, capture_output=True, text=True,
                             env={**env, **extra_env})
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)["hookSpecificOutput"] if out.stdout.strip() else None

    def launch(self, caller, target, tool="Agent", hook=HOOK, **extra_env):
        payload = {"hook_event_name": "PreToolUse", "tool_name": tool,
                   "tool_input": {"description": "d", "prompt": "p"}}
        if target is not None:
            payload["tool_input"]["subagent_type"] = target
        if caller is not None:
            payload.update(agent_type=caller, agent_id="m1")
        return self.run_hook(payload, hook, **extra_env)

    def assertDenied(self, out, *words):
        self.assertIsNotNone(out)
        self.assertEqual(out["hookEventName"], "PreToolUse")
        self.assertEqual(out["permissionDecision"], "deny")
        for word in (*words, "not launched"):
            self.assertIn(word, out["permissionDecisionReason"])

    def test_manager_may_launch_the_workers(self):
        for target in WORKERS:
            for tool in ("Agent", "Task"):
                with self.subTest((target, tool)):
                    self.assertIsNone(self.launch(MANAGER, target, tool))

    def test_manager_may_launch_nothing_else(self):
        for target in ("general-purpose", "claude", "Explore", "fork", "", None, MANAGER, "ccharness:impl-verifier",
                       "kb-worker", "worktree-worker", "otherplug:kb-worker", "ccharness:kb-worker ", 7):
            with self.subTest(target):
                self.assertDenied(self.launch(MANAGER, target), *WORKERS)
        self.assertDenied(self.launch(MANAGER, "general-purpose", tool="Task"), *WORKERS)

    def test_other_callers_are_not_judged(self):
        for caller in (None, "", "general-purpose", "task-manager", "otherplug:task-manager",
                       "ccharness:task-manager2", "ccharness:worktree-worker"):
            with self.subTest(caller):
                self.assertIsNone(self.launch(caller, "general-purpose"))

    def test_other_tools_are_not_judged(self):
        self.assertIsNone(self.launch(MANAGER, "general-purpose", tool="Read"))

    def test_failure_denies_only_the_manager(self):
        for bad in (None, "x", [1]):
            payload = {"hook_event_name": "PreToolUse", "tool_name": "Agent", "tool_input": bad}
            with self.subTest(bad):
                self.assertDenied(self.run_hook({**payload, "agent_type": MANAGER}))
                self.assertIsNone(self.run_hook(payload))
        for raw in ("not json", "[]", ""):
            self.assertIsNone(self.run_hook(raw))

    def test_missing_list_of_workers_denies_only_the_manager(self):
        """The list lives in write_path_guard.py; without that file nothing is known to be a worker."""
        with tempfile.TemporaryDirectory() as tmp:
            alone = shutil.copy(HOOK, tmp)
            self.assertDenied(self.launch(MANAGER, WORKERS[0], hook=alone))
            self.assertIsNone(self.launch("general-purpose", "Explore", hook=alone))

    def test_off_switch(self):
        self.assertIsNone(self.launch(MANAGER, "general-purpose", CCHARNESS_SPAWN_GUARD="off"))

    def test_registered(self):
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as fh:
            hooks = json.load(fh)["hooks"]
        found = [(event, entry.get("matcher")) for event, entries in hooks.items() for entry in entries
                 for h in entry["hooks"] if "spawn_guard.py" in h["command"]]
        self.assertEqual(found, [("PreToolUse", "Agent|Task")])


if __name__ == "__main__":
    unittest.main()
