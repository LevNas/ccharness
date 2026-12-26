#!/usr/bin/env python3
"""Tests for hooks/write_path_guard.py, run as a script against real repositories and linked worktrees.
Run: python3 -m unittest tests.test_write_path_guard"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(ROOT, "hooks", "write_path_guard.py")
GIT_ENV = dict(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
WORKER = "ccharness:worktree-worker"
KB = "ccharness:kb-worker"
ENTRY = ".claude/knowledge/entries/2026/12/a.md"


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def git(cwd, *args):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, env=dict(os.environ, **GIT_ENV))
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def put(root, rel, text="x\n"):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = os.path.realpath(tmp.name)
        self.main = os.path.join(self.tmp, "main")
        os.makedirs(self.main)
        git(self.main, "init", "-q", "-b", "main")
        put(self.main, "src/a.py")
        put(self.main, ENTRY)
        put(self.main, ".claude/rules/r.md", "".join(f"rule {n}\n" for n in range(9)))
        git(self.main, "add", "src", ".claude")
        git(self.main, "commit", "-qm", "init")
        # Where Claude Code puts a worker's worktree: itself under a `.claude/` directory.
        self.wt = os.path.join(self.main, ".claude", "worktrees", "agent-1")
        git(self.main, "worktree", "add", "-q", "-b", "worktree-agent-1", self.wt)

    def run_hook(self, payload, **extra_env):
        env = {k: v for k, v in os.environ.items() if k != "CCHARNESS_WRITE_GUARD"}
        env.update(GIT_CEILING_DIRECTORIES=os.path.dirname(self.tmp), **extra_env)
        raw = payload if isinstance(payload, str) else json.dumps(payload)
        out = subprocess.run([sys.executable, HOOK], input=raw, capture_output=True, text=True, env=env)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)["hookSpecificOutput"] if out.stdout.strip() else None


class BeforeWrite(Base):
    def edit(self, agent_type, path, tool="Write", **extra_env):
        key = "notebook_path" if tool == "NotebookEdit" else "file_path"
        payload = {"hook_event_name": "PreToolUse", "tool_name": tool, "cwd": self.wt, "tool_input": {key: path}}
        if agent_type is not None:
            payload.update(agent_type=agent_type, agent_id="a1")
        return self.run_hook(payload, **extra_env)

    def assertDenied(self, out, *words):
        self.assertIsNotNone(out)
        self.assertEqual(out["hookEventName"], "PreToolUse")
        self.assertEqual(out["permissionDecision"], "deny")
        for word in words:
            self.assertIn(word, out["permissionDecisionReason"])

    def test_worktree_worker_is_denied_under_dot_claude(self):
        for rel in (".claude/tasks/x.md", ".claude/rules/r.md", ENTRY, "src/../.claude/x"):
            with self.subTest(rel):
                self.assertDenied(self.edit(WORKER, os.path.join(self.wt, rel)), "worktree-worker", "deviations")

    def test_kb_worker_is_denied_outside_entries(self):
        for rel in ("src/a.py", ".claude/rules/r.md", ".claude/knowledge/CLAUDE.md",
                    ".claude/knowledge/entries-other/x.md", ".claude/knowledge/entries/../CLAUDE.md"):
            with self.subTest(rel):
                self.assertDenied(self.edit(KB, os.path.join(self.wt, rel)),
                                  "kb-worker", ".claude/knowledge/entries/", "deviations")

    def test_every_edit_tool_is_judged(self):
        for tool in ("Edit", "Write", "NotebookEdit"):
            with self.subTest(tool):
                self.assertDenied(self.edit(KB, os.path.join(self.wt, "src/a.ipynb"), tool=tool))

    def test_symlink_inside_entries_is_judged_by_its_target(self):
        link = os.path.join(self.wt, ".claude/knowledge/entries/link")
        os.symlink("../../rules", link)
        self.assertDenied(self.edit(KB, os.path.join(link, "r.md")), ".claude/rules/r.md")

    def test_dot_claude_that_is_a_link_is_judged_by_its_name_too(self):
        """Dotfiles setups link `~/.claude`; a project may link a directory under its `.claude/`."""
        home = os.path.join(self.tmp, "home")
        os.makedirs(os.path.join(home, "dotfiles", "claude"))
        os.symlink("dotfiles/claude", os.path.join(home, ".claude"))
        os.makedirs(os.path.join(self.wt, "docs", "rules"))
        os.symlink("../docs/rules", os.path.join(self.wt, ".claude", "linked"))
        for path in (os.path.join(home, ".claude/settings.json"), os.path.join(self.wt, ".claude/linked/r.md")):
            with self.subTest(path):
                self.assertDenied(self.edit(WORKER, path), ".claude/")
        self.assertIsNone(self.edit(WORKER, os.path.join(self.wt, "docs/rules/r.md")))

    def test_dot_dot_after_a_link_starts_from_the_target(self):
        os.symlink("../.claude/rules", os.path.join(self.wt, "src", "link"))
        self.assertDenied(self.edit(WORKER, os.path.join(self.wt, "src/link/../settings.json")),
                          "'.claude/settings.json'")

    def test_link_to_an_allowed_place_is_allowed(self):
        os.symlink("src", os.path.join(self.wt, "lib"))
        self.assertIsNone(self.edit(WORKER, os.path.join(self.wt, "lib/a.py")))
        repo = os.path.join(self.tmp, "by-link")
        os.symlink(self.wt, repo)
        self.assertIsNone(self.edit(KB, os.path.join(repo, ENTRY)))

    def test_worktree_of_a_repository_under_dot_claude(self):
        """Such as `~/.claude` kept in git: its worker's own worktree is still a root."""
        wt = os.path.join(self.tmp, "home", ".claude", ".claude", "worktrees", "agent-1")
        put(wt, ".git", "gitdir: elsewhere\n")
        os.makedirs(os.path.join(self.tmp, "home", ".claude", ".git"))
        self.assertIsNone(self.edit(WORKER, os.path.join(wt, "agents/x.md")))
        self.assertIsNone(self.edit(KB, os.path.join(wt, ENTRY)))
        self.assertDenied(self.edit(WORKER, os.path.join(wt, ".claude/rules/r.md")))
        self.assertDenied(self.edit(KB, os.path.join(wt, "agents/x.md")))
        self.assertDenied(self.edit(WORKER, os.path.join(self.tmp, "home", ".claude", "agents/x.md")))

    def test_main_checkout_is_judged_too(self):
        self.assertDenied(self.edit(WORKER, os.path.join(self.main, ".claude/tasks/x.md")))
        self.assertDenied(self.edit(KB, os.path.join(self.main, "src/a.py")))

    def test_relative_path_is_read_from_cwd(self):
        self.assertDenied(self.edit(KB, "src/a.py"))
        self.assertIsNone(self.edit(KB, ENTRY))

    def test_allowed_places(self):
        for agent_type, rel in ((WORKER, "src/a.py"), (WORKER, "new/dir/b.py"), (WORKER, ".claude-plugin/p.json"),
                                (KB, ENTRY), (KB, ".claude/knowledge/entries/2027/01/new.md"),
                                (KB, ".claude/knowledge/entries/2026/12/日本語 名.md")):
            with self.subTest(rel):
                self.assertIsNone(self.edit(agent_type, os.path.join(self.wt, rel)))

    def test_scratch_file_outside_any_repository_is_not_judged(self):
        for agent_type in (WORKER, KB):
            self.assertIsNone(self.edit(agent_type, os.path.join(self.tmp, "scratch", "run.sh")))

    def test_dot_claude_outside_any_repository_is_denied(self):
        """The user's own `~/.claude/` is usually in no repository, or is one itself."""
        home = os.path.join(self.tmp, "home")
        for agent_type in (WORKER, KB):
            for rel in (".claude/settings.json", ".claude/knowledge/entries/x.md", ".Claude/settings.json"):
                with self.subTest((agent_type, rel)):
                    self.assertDenied(self.edit(agent_type, os.path.join(home, rel)), "deviations")
        os.makedirs(os.path.join(home, ".claude", ".git"))
        self.assertDenied(self.edit(WORKER, os.path.join(home, ".claude/settings.json")))

    def test_repository_nested_under_dot_claude_does_not_restart_the_path(self):
        put(self.wt, ".claude/skills/x/.git", "gitdir: elsewhere\n")
        os.makedirs(os.path.join(self.wt, ".claude/knowledge/.git"))
        self.assertDenied(self.edit(WORKER, os.path.join(self.wt, ".claude/skills/x/SKILL.md")),
                          "'.claude/skills/x/SKILL.md'")
        self.assertIsNone(self.edit(KB, os.path.join(self.wt, ENTRY)))
        self.assertIsNone(self.edit(WORKER, os.path.join(self.wt, "src/a.py")))

    def test_letter_case_does_not_get_past(self):
        """On a case-insensitive file system `.Claude/` is `.claude/`."""
        self.assertDenied(self.edit(WORKER, os.path.join(self.wt, ".Claude/rules/r.md")))

    def test_other_callers_are_not_judged(self):
        for agent_type in (None, "", "general-purpose", "kb-worker", "otherplug:kb-worker", "ccharness:knowledge-recorder"):
            with self.subTest(agent_type):
                self.assertIsNone(self.edit(agent_type, os.path.join(self.wt, ".claude/rules/r.md")))
                self.assertIsNone(self.edit(agent_type, os.path.join(self.wt, "src/a.py")))

    def test_failure_denies_only_the_guarded_types(self):
        for bad in (None, 5, ["x"]):
            with self.subTest(bad):
                self.assertDenied(self.edit(KB, bad), "could not")
                self.assertDenied(self.edit(WORKER, bad), "could not")
                self.assertIsNone(self.edit("general-purpose", bad))
                self.assertIsNone(self.edit(None, bad))
        self.assertIsNone(self.run_hook("not json"))
        self.assertIsNone(self.run_hook("[]"))

    def test_off_switch(self):
        self.assertIsNone(self.edit(KB, os.path.join(self.wt, "src/a.py"), CCHARNESS_WRITE_GUARD="off"))


class AfterBash(Base):
    def bash(self, agent_type, cwd=None, **extra_env):
        return self.run_hook({"hook_event_name": "PostToolUse", "tool_name": "Bash", "cwd": cwd or self.wt,
                              "agent_type": agent_type, "agent_id": "a1", "tool_input": {"command": "true"},
                              "tool_response": {}}, **extra_env)

    def assertTold(self, out, *paths):
        self.assertIsNotNone(out)
        self.assertEqual(out["hookEventName"], "PostToolUse")
        for word in (*paths, "deviations"):
            self.assertIn(word, out["additionalContext"])

    def commit(self, cwd, *paths):
        git(cwd, "add", *paths)
        git(cwd, "commit", "-qm", "c")

    def test_staged_file(self):
        put(self.wt, ".claude/tasks/x.md")
        git(self.wt, "add", ".claude/tasks/x.md")
        self.assertTold(self.bash(WORKER), ".claude/tasks/x.md")

    def test_committed_file(self):
        put(self.wt, "src/b.py")
        self.commit(self.wt, "src/b.py")
        self.assertIsNone(self.bash(WORKER))
        self.assertTold(self.bash(KB), "src/b.py")

    def test_move_into_entries_names_the_source(self):
        git(self.wt, "mv", ".claude/rules/r.md", ".claude/knowledge/entries/r.md")
        self.assertTold(self.bash(KB), ".claude/rules/r.md")
        git(self.wt, "commit", "-qm", "move")
        self.assertTold(self.bash(KB), ".claude/rules/r.md")

    def test_file_name_is_not_quoted(self):
        put(self.wt, ".claude/tasks/日本語.md")
        git(self.wt, "add", ".claude/tasks/日本語.md")
        self.assertTold(self.bash(WORKER), ".claude/tasks/日本語.md")

    def test_a_later_commit_that_takes_it_back_clears_it(self):
        put(self.wt, ".claude/tasks/x.md")
        self.commit(self.wt, ".claude/tasks/x.md")
        self.assertTold(self.bash(WORKER), ".claude/tasks/x.md")
        git(self.wt, "rm", "-q", ".claude/tasks/x.md")
        git(self.wt, "commit", "-qm", "back")
        self.assertIsNone(self.bash(WORKER))

    def test_allowed_work_is_silent(self):
        put(self.wt, ENTRY, "changed\n")
        self.commit(self.wt, ENTRY)
        self.assertIsNone(self.bash(KB))

    def test_untracked_and_unstaged_files_are_silent(self):
        """Another plugin's hook may write into the worktree; that is not the worker's doing."""
        put(self.wt, ".claude/tasks/context-1.md")
        put(self.wt, ".claude/rules/r.md", "changed\n")
        self.assertIsNone(self.bash(WORKER))

    def test_commits_from_before_the_worker_are_not_its_own(self):
        """The base may be a commit that only a detached main checkout holds."""
        git(self.main, "checkout", "-q", "--detach")
        put(self.main, "src/base.py")
        self.commit(self.main, "src/base.py")
        wt = os.path.join(self.main, ".claude", "worktrees", "agent-2")
        git(self.main, "worktree", "add", "-q", "-b", "worktree-agent-2", wt)
        self.assertIsNone(self.bash(KB, cwd=wt))
        put(wt, "src/own.py")
        self.commit(wt, "src/own.py")
        out = self.bash(KB, cwd=wt)
        self.assertTold(out, "src/own.py")
        self.assertNotIn("src/base.py", out["additionalContext"])

    def test_git_without_worktree_list_z(self):
        """`git worktree list -z` came with git 2.36."""
        shim = put(self.tmp, "bin/git", f"""#!/bin/sh
case "$*" in *"worktree list"*" -z"*) echo "error: unknown switch z" >&2; exit 129;; esac
exec {shutil.which("git")} "$@"
""")
        os.chmod(shim, 0o755)
        put(self.wt, "src/b.py")
        self.commit(self.wt, "src/b.py")
        path = os.path.dirname(shim) + os.pathsep + os.environ["PATH"]
        self.assertTold(self.bash(KB, PATH=path), "src/b.py")

    def test_main_checkout_is_silent(self):
        """A worker without isolation shares the main checkout's index with everyone else."""
        put(self.main, "src/c.py")
        git(self.main, "add", "src/c.py")
        self.assertIsNone(self.bash(KB, cwd=self.main))

    def test_other_callers_failures_and_off_switch_are_silent(self):
        put(self.wt, "src/b.py")
        git(self.wt, "add", "src/b.py")
        self.assertTold(self.bash(KB), "src/b.py")
        self.assertIsNone(self.bash("general-purpose"))
        self.assertIsNone(self.bash(""))
        self.assertIsNone(self.bash(KB, CCHARNESS_WRITE_GUARD="off"))
        self.assertIsNone(self.bash(KB, PATH=self.tmp))
        self.assertIsNone(self.bash(KB, cwd=os.path.join(self.tmp, "gone")))


class Declared(unittest.TestCase):
    """The hook, the skill's routing table, the agent files and hooks.json say the same."""

    def test_rules_match_the_skill_table(self):
        sys.path.insert(0, os.path.join(ROOT, "hooks"))
        import write_path_guard
        rows = dict(re.findall(r"\| `ccharness:([\w-]+)` \| (only files [^|]+?) \|",
                               read("skills", "parallel-worktree", "SKILL.md")))
        self.assertEqual(rows, {name: rule[0] for name, rule in write_path_guard.RULES.items()})
        self.assertEqual(sorted(rows), ["kb-worker", "worktree-worker"])

    def test_agents_are_told_not_to_work_around_a_denial(self):
        for name in ("worktree-worker", "kb-worker"):
            body = re.sub(r"\s+", " ", read("agents", name + ".md"))
            self.assertIn("If a hook denies a write, do not write the file another way", body, name)

    def test_registered(self):
        hooks = json.loads(read("hooks", "hooks.json"))["hooks"]
        found = {(event, entry.get("matcher")) for event, entries in hooks.items() for entry in entries
                 for h in entry["hooks"] if "write_path_guard.py" in h["command"]}
        self.assertEqual(found, {("PreToolUse", "Edit|Write|NotebookEdit"), ("PostToolUse", "Bash")})


if __name__ == "__main__":
    unittest.main()
