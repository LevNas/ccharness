#!/usr/bin/env python3
"""Tests for hooks/opt_in_guard.py and the two agent types it keeps off by default.
Run: python3 -m unittest tests.test_opt_in_guard"""
import json
import os
import re
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(ROOT, "hooks", "opt_in_guard.py")
PREFIX = "CLAUDE_PLUGIN_OPTION_"
TYPES = {"consultant": "enable_consultant", "claim-refuter": "enable_claim_refuter"}


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def frontmatter(text):
    head, sep, _ = text[4:].partition("\n---\n")
    if not text.startswith("---\n") or not sep:
        raise AssertionError("no frontmatter")
    return {k.strip(): v.strip() for k, _, v in (line.partition(":") for line in head.splitlines())}


class OptInGuard(unittest.TestCase):
    def run_hook(self, payload, options=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith(PREFIX)}
        env.update({PREFIX + key.upper(): value for key, value in (options or {}).items()})
        raw = payload if isinstance(payload, str) else json.dumps(payload)
        out = subprocess.run([sys.executable, "-B", HOOK], input=raw, capture_output=True, text=True, env=env)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)["hookSpecificOutput"] if out.stdout.strip() else None

    def launch(self, target, options=None, tool="Agent", **extra):
        return self.run_hook({"hook_event_name": "PreToolUse", "tool_name": tool,
                              "tool_input": {"description": "d", "prompt": "p", "subagent_type": target}, **extra},
                             options)

    def assertDenied(self, out, name):
        self.assertIsNotNone(out)
        self.assertEqual(out["hookEventName"], "PreToolUse")
        self.assertEqual(out["permissionDecision"], "deny")
        for word in ("ccharness:" + name, TYPES[name]):
            self.assertIn(word, out["permissionDecisionReason"])

    def test_off_when_nothing_is_set(self):
        for name in TYPES:
            for tool in ("Agent", "Task"):
                with self.subTest((name, tool)):
                    self.assertDenied(self.launch("ccharness:" + name, tool=tool), name)

    def test_only_an_explicit_true_turns_a_type_on(self):
        for name, key in TYPES.items():
            for value in ("true", "True", " true ", "1"):
                with self.subTest((name, value)):
                    self.assertIsNone(self.launch("ccharness:" + name, {key: value}))
            for value in ("", "false", "0", "no", "off", "null", "undefined", "truee", "${user_config.x}"):
                with self.subTest((name, value)):
                    self.assertDenied(self.launch("ccharness:" + name, {key: value}), name)

    def test_each_switch_turns_on_its_own_type_only(self):
        self.assertDenied(self.launch("ccharness:claim-refuter", {"enable_consultant": "true"}), "claim-refuter")
        self.assertDenied(self.launch("ccharness:consultant", {"enable_claim_refuter": "true"}), "consultant")

    def test_a_launch_from_a_subagent_is_judged_too(self):
        self.assertDenied(self.launch("ccharness:consultant", agent_type="general-purpose", agent_id="a1"),
                          "consultant")

    def test_other_launches_are_not_judged(self):
        for target in ("ccharness:web-refuter", "general-purpose", "consultant", "claim-refuter", "other:consultant",
                       "ccharness:consultant2", "", None, 7, ["ccharness:consultant"]):
            with self.subTest(target):
                self.assertIsNone(self.launch(target))
        self.assertIsNone(self.launch("ccharness:consultant", tool="Read"))

    def test_unreadable_input_is_silent(self):
        for raw in ("{not json", "[1, 2]", "", {"tool_name": "Agent"}, {"tool_name": "Agent", "tool_input": "x"}):
            with self.subTest(raw):
                self.assertIsNone(self.run_hook(raw))

    def test_registered(self):
        hooks = json.loads(read("hooks", "hooks.json"))["hooks"]
        found = [(event, entry.get("matcher")) for event, entries in hooks.items() for entry in entries
                 for h in entry["hooks"] if "opt_in_guard.py" in h["command"]]
        self.assertEqual(found, [("PreToolUse", "Agent|Task")])


class OptInTypes(unittest.TestCase):
    def test_manifest_and_hook_name_the_same_switches(self):
        """A key renamed in one place only would leave a type that can never be turned on."""
        sys.path.insert(0, os.path.join(ROOT, "hooks"))
        import opt_in_guard
        self.assertEqual(opt_in_guard.SWITCHES, {"ccharness:" + name: key for name, key in TYPES.items()})
        options = json.loads(read(".claude-plugin", "plugin.json"))["userConfig"]
        self.assertEqual(sorted(options), sorted(TYPES.values()))
        for name, key in TYPES.items():
            self.assertEqual(options[key]["type"], "boolean")
            self.assertIs(options[key]["default"], False)
            self.assertIn(name, options[key]["description"])

    def test_agents_are_read_only_leaves_that_say_they_are_opt_in(self):
        for name in TYPES:
            with self.subTest(name):
                fields = frontmatter(read("agents", name + ".md"))
                self.assertEqual(fields["name"], name)
                self.assertEqual(fields["model"], "opus")
                self.assertEqual(fields["effort"], "high")
                self.assertEqual(fields["tools"], "Read, Grep, Glob")
                self.assertTrue(fields["description"].startswith("Opt-in, off by default."))
                # It stays in the always-on listing even while the type is off.
                self.assertLessEqual(len(fields["description"]), 300)

    def test_only_the_refuter_starts_without_claude_md(self):
        self.assertEqual(frontmatter(read("agents", "claim-refuter.md")).get("omitClaudeMd"), "true")
        self.assertNotIn("omitClaudeMd", frontmatter(read("agents", "consultant.md")))

    def test_neither_takes_the_decision(self):
        for name in TYPES:
            self.assertIn("The caller decides.", re.sub(r"\s+", " ", read("agents", name + ".md")))


if __name__ == "__main__":
    unittest.main()
