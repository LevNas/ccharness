"""The kb-worker agent keeps its write limits, and parallel-worktree routes to it and accepts its branches."""
import os
import re
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENTRIES = "`.claude/knowledge/entries/`"


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def flat(text):
    # Rules wrap over lines; compare them without the line breaks.
    return re.sub(r"\s+", " ", text)


def frontmatter(text):
    head, sep, _ = text[4:].partition("\n---\n")
    if not text.startswith("---\n") or not sep:
        raise AssertionError("no frontmatter")
    fields = {}
    for line in head.splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields


def contract_keys(text):
    _, sep, contract = text.partition("## Final message contract")
    if not sep:
        raise AssertionError("no final message contract")
    return re.findall(r"^- `(\w+):`", contract, re.M)


class KbWorkerAgentTest(unittest.TestCase):
    def setUp(self):
        self.text = read("agents", "kb-worker.md")
        self.fields = frontmatter(self.text)

    def test_frontmatter(self):
        self.assertEqual(self.fields.get("name"), "kb-worker")
        self.assertEqual(self.fields.get("model"), "sonnet")
        self.assertEqual(self.fields.get("effort"), "low")
        self.assertEqual(self.fields.get("isolation"), "worktree")

    def test_it_is_a_leaf(self):
        tools = [t.strip() for t in self.fields.get("tools", "").split(",")]
        self.assertIn("Edit", tools)
        self.assertNotIn("Agent", tools)
        self.assertNotIn("Task", tools)

    def test_write_limits(self):
        body = flat(self.text)
        for rule in (
            f"Every path on your ownership list must be under {ENTRIES}",
            "change nothing and report",
            "Touch ONLY files on your ownership list",
            "Never write anywhere else under `.claude/`",
            "Never `git add -A`, `git add .`, `git add -u`, or `git add -f`",
            "Never push",
        ):
            self.assertIn(rule, body, rule)

    def test_same_report_contract_as_worktree_worker(self):
        keys = contract_keys(self.text)
        self.assertEqual(keys, ["commit", "files", "verify", "deviations"])
        self.assertEqual(keys, contract_keys(read("agents", "worktree-worker.md")))


class ParallelWorktreeRoutingTest(unittest.TestCase):
    def setUp(self):
        self.text = read("skills", "parallel-worktree", "SKILL.md")

    def test_type_table(self):
        self.assertRegex(self.text, r"\| `ccharness:worktree-worker` \| only files outside `\.claude/` \|")
        self.assertRegex(self.text, r"\| `ccharness:kb-worker` \| only files under `\.claude/knowledge/entries/` \|")

    def test_task_no_type_covers_is_not_launched(self):
        self.assertIn("If no type covers the whole list, do not launch the task", self.text)

    def test_integration_check_allows_only_kb_worker_entries(self):
        check = next(l for l in self.text.splitlines() if l.startswith("1. Verify each worker's report"))
        self.assertIn("outside its ownership list", check)
        self.assertIn("touches `.claude/`", check)
        self.assertIn(f"only exception is a `ccharness:kb-worker` branch whose files are all under {ENTRIES}", check)

    def test_integration_check_lists_the_source_of_a_rename(self):
        """Run the skill's own command: a file moved into entries/ must show the path it left."""
        commands = re.findall(r"`(git diff [^`]*BASE\.\.<branch>)`", self.text)
        self.assertEqual(len(commands), 2, commands)
        source, dest = ".claude/rules/foo.md", ".claude/knowledge/entries/foo.md"
        env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        for name in ("GIT_AUTHOR", "GIT_COMMITTER"):
            env.update({f"{name}_NAME": "t", f"{name}_EMAIL": "t@example.invalid"})
        with tempfile.TemporaryDirectory() as repo:
            def git(*args):
                return subprocess.run(["git", *args], cwd=repo, env=env, check=True,
                                      capture_output=True, text=True).stdout
            git("init", "-q")
            for path in (source, dest):
                os.makedirs(os.path.join(repo, os.path.dirname(path)))
            with open(os.path.join(repo, source), "w", encoding="utf-8") as f:
                f.write("".join(f"line {n}\n" for n in range(8)))
            git("add", source)
            git("commit", "-qm", "base")
            git("mv", source, dest)
            git("commit", "-qm", "move")
            for command in commands:
                args = command.replace("BASE..<branch>", "HEAD~1..HEAD").split()[1:]
                self.assertEqual(sorted(git(*args).splitlines()), sorted([source, dest]), command)


if __name__ == "__main__":
    unittest.main()
