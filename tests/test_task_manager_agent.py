"""The task-manager agent coordinates only, and its worker table is the one the hooks and the skill use."""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROW = re.compile(r"^\s*\| `(ccharness:[\w-]+)` \| (only files [^|]+?) \|$", re.M)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def flat(text):
    return re.sub(r"\s+", " ", text)


class TaskManagerAgent(unittest.TestCase):
    def setUp(self):
        text = read("agents", "task-manager.md")
        head, _, self.body = text.removeprefix("---\n").partition("\n---\n")
        self.fields = dict(line.split(": ", 1) for line in head.splitlines())
        self.skill = read("skills", "parallel-worktree", "SKILL.md")

    def test_frontmatter(self):
        self.assertEqual((self.fields["name"], self.fields["model"], self.fields["effort"]),
                         ("task-manager", "sonnet", "medium"))
        self.assertNotIn("isolation", self.fields)

    def test_it_can_launch_and_read_only(self):
        self.assertEqual(self.fields["tools"].split(", "), ["Agent", "Read", "Grep", "Glob"])

    def test_description_says_it_is_not_the_default(self):
        self.assertIn("By default launch the workers yourself", self.fields["description"])

    def test_worker_table_is_the_same_everywhere(self):
        sys.path.insert(0, os.path.join(ROOT, "hooks"))
        import write_path_guard
        rules = {write_path_guard.PREFIX + name: rule[0] for name, rule in write_path_guard.RULES.items()}
        self.assertEqual(dict(ROW.findall(self.body)), rules)
        self.assertEqual(dict(ROW.findall(self.skill)), rules)

    def test_same_wave_size_as_the_skill(self):
        self.assertIn("A wave has at most 3 workers", self.skill)
        self.assertIn("at most 3 at a time", flat(self.body))

    def test_rules(self):
        body = flat(self.body)
        for rule in ("no two tasks may own the same file",
                     "If no type covers a task",
                     "Do not pass the `model` or `effort` parameters",
                     "If a hook denies a launch, do not launch another type instead and do not do the task yourself",
                     "If you have no Agent tool",
                     "Do not edit, write, merge, push or delete anything",
                     "refuses a launch because too many subagents are running, put that task in the next group",
                     "the branch from the launch result or the completion notice",
                     "never guess one"):
            self.assertIn(rule, body, rule)

    def test_skill_keeps_the_checks_in_the_main_session(self):
        _, _, section = self.skill.partition("## Through a manager")
        section = flat(section.partition("\n## ")[0])
        for words in ("CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH", "restart", "Phase 0", "Phases 2 to 4", "self-report"):
            self.assertIn(words, section, words)


if __name__ == "__main__":
    unittest.main()
