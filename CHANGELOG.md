# Changelog

## 0.17.0

Two leaf types that give advice, for the moments before a decision is made or a claim is relied on. Both are off until the user turns them on.

- `agents/consultant.md` (new; opus, high; Read, Grep, Glob): a second opinion on an open design choice or a stuck problem. Returns one recommendation, what the caller missed and what would change it.
- `agents/claim-refuter.md` (new; opus, high; Read, Grep, Glob; `omitClaudeMd`): tries to refute claims against local files and returns a verdict per claim. It is given the claims and the evidence and not the caller's reasoning. `web-refuter` stays the type for evidence on the web.
- `.claude-plugin/plugin.json`: the first `userConfig` options of this plugin, `enable_consultant` and `enable_claim_refuter`, both `false` by default.
- `hooks/opt_in_guard.py` (new; PreToolUse on Agent): denies each of the two types unless its option is on. Claude Code cannot load an agent file on a condition, so the two descriptions stay in the agent listing while the types are off. How options reach a hook was checked with a real session (2.1.358): a set boolean arrives as `true` or `false`, an option never set does not arrive at all.
- The tier guard is unchanged: the types are pinned to `opus`, so a single launch may ask for `fable`.
- Tests: `tests/test_opt_in_guard.py`; the catalog count in `tests/test_agent_tier_guard.py` is twelve.

## 0.16.1

`arc-handoff` showed a `/compact <focus of the next arc>` line and the entry point of the next arc, but did not say that the entry point has to be typed after compaction, so the `/compact` line read as if it would start the next arc. It does not: the text after `/compact` is focus instructions for the summary (Claude Code docs, "Commands"). The docs do not say what happens after a manual `/compact`; in the two found in past transcripts (Claude Code 2.1.358), no work started until the user typed again.

- `templates/skills/{ja,en}/arc-handoff`: step 3 says what the text after `/compact` does, and step 4 gives the start line separately, as an ordinary message to type once compaction is done, with an example. The description names both lines; the English one is a little longer in the always-on listing, the Japanese one is not.
- A copy already scaffolded is not changed; compare it with the template and take the difference.
- Tests: `tests/test_scaffold.sh` checks both points in both languages.

## 0.16.0

A batch can be too large for the main session's context to split and follow. `task-manager` does the splitting and launching, as an option; the main session launching the workers itself stays the default, because checking and merging the branches stays there in either case. For #16.

- `agents/task-manager.md` (new; sonnet, medium; Agent, Read, Grep, Glob): one closed task per worker, the worker type picked from the "type → may write" table, at most 3 workers at a time as in `parallel-worktree`, and one report table. A task that no type covers is not launched and is reported. Tried as a private agent file in three rounds of 5, 8 and 8 workers (Claude Code 2.1.302), launching up to 5 at a time.
- `hooks/spawn_guard.py` (new; PreToolUse on Agent): denies the manager every type except the ones `write_path_guard.py` holds to their write paths. It reads that list instead of keeping its own. Claude Code ignores a type list in a subagent's `tools`, so the agent file cannot say this. Only the manager's own launches are judged, and only they are denied when the check fails. Off: `CCHARNESS_SPAWN_GUARD=off`. This was proposal 2 of #15.
- `skills/parallel-worktree`: a section on going through a manager (when, the spawn depth it needs, what stays with the main session). The default of `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS` it names is now 64, or 32 with 4 GB of memory or less.
- The description of `task-manager` adds to the always-on listing.
- Tests: `tests/test_spawn_guard.py`; `tests/test_task_manager_agent.py` checks that the worker table is the same in the agent file, the skill and the hook; the catalog count in `tests/test_agent_tier_guard.py` is ten.

## 0.15.0

Where a worker may write was a rule in prose, and it lost to the caller's spec: 12 of 13 `worktree-worker` runs wrote under `.claude/` because the task pointed there. A hook now holds the two worktree workers to their places, and the ledger records which subagent launched an agent (#15).

- `hooks/write_path_guard.py` (new), only for `ccharness:worktree-worker` and `ccharness:kb-worker`, told apart by the `agent_type` in the hook input:
  - PreToolUse on Edit, Write and NotebookEdit denies a path outside the type's places and names the type, the places and the path. The path is judged as written and with its links resolved, so a `.claude` that is a link does not get past. It is read from the root of its own work tree, since a worker's worktree lies under `.claude/worktrees/` itself; a repository nested elsewhere under `.claude/` does not count as a root. A path under `.claude/` is recognised in any letter case when denying; the directory `kb-worker` may write to must be spelled exactly. In no work tree, only a path through a `.claude/` (such as the user's own `~/.claude/`) is denied.
  - PostToolUse on Bash tells the worker when its branch has such a path staged or committed. It reads the result, not the command's text, and stops nothing; the Phase 3 check of `parallel-worktree` stays the last check. Unstaged and untracked files are left out, because another plugin's hook may have written them.
  - When the check itself fails, the edit is denied for these two types only. `onFailure: "block"` is not used: it cannot be limited to an agent type, so a broken hook would stop every edit in every session.
  - Off: `CCHARNESS_WRITE_GUARD=off`.
- `hooks/agent_ledger.py`: `launch` records have `parent_agent_id` and `parent_agent_type`, `null` for a launch from the main session. The schema name is unchanged, since fields are only added.
- `agents/worktree-worker.md`, `agents/kb-worker.md`: after a denial, do not write the file another way; report it.
- Not in this version: limiting which types a subagent may launch (proposal 2 of #15). The manager type it would apply to does not exist yet, so it moves to #16.
- Tests: `tests/test_write_path_guard.py` runs the hook against real linked worktrees and checks that its rules, the skill's table and `hooks.json` agree; `tests/test_agent_ledger.py` covers the launching agent.

## 0.14.0

`worktree-worker` may not write under `.claude/`, so parallel edits of knowledge-base entries had no worker type, and `parallel-worktree` would have aborted their branches. In a trial of 13 `worktree-worker` runs whose task pointed under `.claude/`, 12 wrote there despite the rule; with a separate type and a "type → may write" table, all 8 knowledge-base tasks went to the new type and stayed inside its directory (Claude Code 2.1.302). First part of #16; the `task-manager` type stays open there.

- `agents/kb-worker.md` (new; sonnet, low, `isolation: worktree`): one closed edit of files under `.claude/knowledge/entries/`, one commit. It changes nothing when an owned path is outside that directory, and leaves out and reports a change needed elsewhere, such as a tag registry. The final message has the same fields as `worktree-worker`'s, so the orchestrator reads both alike. The main session launches it directly; nested spawning is not needed.
- `skills/parallel-worktree`:
  - Phase 1 picks the worker type by the ownership list from a table; a task no type covers is split or done in the main session.
  - The Phase 3 check still aborts a branch that touches `.claude/`, except a `kb-worker` branch whose files are all under `.claude/knowledge/entries/`.
  - That check, and the same command in Phase 0, use `git diff --no-renames --name-only`. Without `--no-renames`, git lists only the new path of a moved file, so a branch that moved `.claude/rules/foo.md` into `entries/` would pass and the merge would remove the rule.
- Different from the proposal in #16: the rule "one git command per Bash call, since chains are refused" is not taken in, because 0.9.2 measured that chains of plain commands almost always pass; the rule names loops, variables, `$(...)` and heredocs instead.
- These are rules in prose, not enforcement. A hook that checks write paths per agent type is #15.
- The descriptions of `kb-worker` (new) and `parallel-worktree` (longer) add to the always-on listing.
- README rows.
- Tests: `tests/test_kb_worker_agent.py` checks the frontmatter, that the type cannot spawn agents, its write limits, the shared report fields, the routing table and the Phase 3 exception, and runs the skill's diff command on a moved file in a temporary repository; the catalog count in `tests/test_agent_tier_guard.py` is nine.

## 0.13.0

Claude Code reads `AGENTS.md` only when no `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` exists (memory documentation, section "AGENTS.md"). Step 5 of the scaffold said only "append the snippet to CLAUDE.md", so in a repository with only `AGENTS.md` it would create a `CLAUDE.md` and hide `AGENTS.md`; and nothing stopped a second run from appending the snippet twice. The `setup-matt-pocock-skills` skill of mattpocock/skills (`skills/engineering/setup-matt-pocock-skills/SKILL.md`, commit `4ae2317`, MIT) answers both: write to the instruction file that exists, and update a block in place instead of appending a duplicate. Only that part is taken in, rewritten rather than copied.

- `scripts/scaffold.sh` prints a `claude-md:` line and adds `claude_md=<action>` to the `done:` line. It still writes no instruction file.
  - It looks for the snippet's own marker (its first line, `<!-- ccharness template v<version> (<lang>): ...`) in `CLAUDE.md`, `.claude/CLAUDE.md` and `AGENTS.md`; `AGENTS.md` only while Claude Code reads it (no `CLAUDE.md`, or a `CLAUDE.md` that imports it with an `@AGENTS.md` line), since a marker in a hidden file is not in effect. Only the marker counts, not headings, since another tool's `CLAUDE.md` can share a heading such as `## Workflow Rules`.
  - Actions: `current` (the marker's version is the template's), `review` (another version; compare with the user, never append a second copy), `append` (to `CLAUDE.md`, else `.claude/CLAUDE.md`), `create-import` (only `AGENTS.md`: create `CLAUDE.md` with `@AGENTS.md` on its first line, then the snippet), `ask` (neither file exists). A `CLAUDE.local.md` is noted and never the target.
  - Comparing versions is left to the script; comparing the snippet's text is not, because a repository's own edits are mixed into it.
- `skills/scaffold` step 5 follows the `claude-md:` line, one instruction per action.
  - After a `review`, step 5 sets the marker line's version to the template's once the user has settled each difference; otherwise every later run reports `review` again.
- Different from upstream: upstream writes into `AGENTS.md` when only that file exists. Here a new `CLAUDE.md` imports it instead, so Claude-only lines (skill names such as `ccharness:diagnosing-bugs`) stay out of a file other agents read, and the import also works where Claude Code cannot read `AGENTS.md` directly.
- Left out of upstream: the `docs/agents/` files (issue tracker, triage labels, domain docs) and the `## Agent skills` index, since no skill here reads them; asking one question per section; checking that the tracker's repository is reachable.
- The snippet and its marker are unchanged (v0.3.2). A repository that took the v0.3.2 snippet reports `current`; one that took an earlier snippet reports `review`, even if its text was later edited by hand to match.
- No description changes.
- README rows.
- Tests: `tests/test_scaffold.sh` case 12 covers the five actions, `.claude/CLAUDE.md`, a marker in `AGENTS.md` that is hidden, imported or alone, and a real run that leaves `AGENTS.md` untouched and creates no `CLAUDE.md`.

## 0.12.1

A plan's acceptance criteria can pass before any work is done, and then they grade nothing. This is the failure `diagnosing-bugs` already guards against for tests: trusting a check never seen failing. From the `to-tickets` skill of mattpocock/skills (its docs, `docs/engineering/to-tickets.md`, commit `5beb35b`, MIT), only that rule is taken in, rewritten rather than copied.

- `diagnosing-bugs/tests.md`, new section "Acceptance criteria": for each criterion, name the observation that would show it false, and confirm it is false at the commit the work starts from; three shapes grade nothing (already true at the start, satisfiable only by work outside the task, a restatement of the request). The opening line now names acceptance criteria.
- Left out of `to-tickets`: vertical slicing, blocking edges between tickets, prefactoring first, expand–contract for wide refactors, and publishing to a tracker's native sub-issues and blocking links. Nothing is taken from `wayfinder`, `implement` or `implement-spec`.
- No description changes: `dev-shipper` and step 5 of the skill already point at `tests.md`, so the always-on listing does not grow.
- README row.
- Tests: `tests/test_diagnosing_bugs_skill.py` checks the section, its two rules and its source.

## 0.12.0

Given a bug report, a model reads code and guesses; given a check, it trusts a green it never saw red. The `diagnosing-bugs` and `tdd` skills of mattpocock/skills (`skills/engineering/diagnosing-bugs/`, `skills/engineering/tdd/` with `tests.md` and `mocking.md`, their docs and two changesets, commit `5beb35b`, MIT) share one core: trust only a check you have seen fail. They are taken in as one skill, rewritten rather than copied.

- New skill `diagnosing-bugs`:
  - Taken in: the gate (one command that shows the user's symptom, run once and shown before any hypothesis; repeatable, fast, unattended); ways to build it; stop and ask when none can be built; check that the failure is the user's, not a nearby one; 3-5 ranked falsifiable hypotheses shown to the user before testing; one change at a time, debugger before logs, a unique debug-log prefix removed by one grep, baseline then bisect for performance; a regression test only at a correct seam, and a missing seam written down as a finding; a forced red proven with a diff against an untouched copy; redaction of secrets in what is shown; the done list.
  - Added: an environment problem (a service, a device, a network path, a configuration) counts a read-only command that shows the symptom as the check; the fix waits for whatever agreement the repository's instructions require (the snippet asks for it on bug reports); "an ok over zero items, or an exit code alone" named as non-evidence.
  - `tests.md`, disclosed behind a pointer and read before writing any test: red first, reading the runner's count line (zero collected is not a pass), seams at public interfaces agreed together with a plan's Verification and each given what it catches and misses, the three anti-patterns (implementation-coupled, tautological, horizontal slicing), mocks only at system boundaries, one slice at a time.
  - Left out:
    - the human-in-the-loop template script (it would ship an executable);
    - shrinking the case as a gate (it is recommended instead);
    - the TypeScript examples (one short Python example instead), the `codebase-design` vocabulary and the refactoring discussion;
    - a separate `tdd` skill (one more always-loaded description).
  - Model-invoked, so the snippet's bug-report line and `dev-shipper` can reach it. The description names two cases (a bug that resists a first look, and before writing a regression or behaviour test) and rules out questions one answer settles, since the upstream skill fired on plain questions. The always-on listing grows by its description (263 characters).
- Templates:
  - `dev-shipper` (ja/en): the test step points at the test rules of `ccharness:diagnosing-bugs`.
  - CLAUDE.md snippet (ja/en): the bug-report line names `ccharness:diagnosing-bugs`; the prove-before-done line now asks for tests or logs seen able to fail (an ok over zero items, or an exit code alone, proves nothing). Snippet marker v0.3.2.
- README row.
- Tests: `tests/test_diagnosing_bugs_skill.py` checks the name, that the model can invoke the skill, a description of at most 300 characters with its exclusion, the sections, the key rules and the pointer, and the rules in `tests.md`. `tests/test_scaffold.sh` checks the `dev-shipper` pointer and the two snippet lines in both languages.

## 0.11.1

### Fixed

- `measure_always_on.py` (the `harness-budget` measurement) counted the wrong version of a plugin. It sorted the version folders in the cache as strings and took the last, so `0.9.5` won over `0.10.0` and `0.11.0`, and the plugin's skill descriptions and the skill listing estimate came from an old version. It now takes the installed version from `installPath` in `~/.claude/plugins/installed_plugins.json`, and falls back to the most recently modified version folder when that file or the entry is missing (version names may be hashes, so the fallback does not go by name).
- Tests: `tests/test_measure.py` checks that the installed version is counted when an older version sorts after it as a string, and the fallback by modification time.

## 0.11.0

Asked to write instructions for another model, a model explains what its reader already knows, and the always-loaded side grows with lines that change nothing. The `writing-for-agents` skill of mattpocock/skills (`skills/productivity/writing-for-agents/SKILL.md`, `SKILL-MECHANICS.md` and its docs, commit `5beb35b`, MIT) gives the levers for writing what an agent reads, with deletion as the default fix. It is taken in, rewritten rather than copied.

- New skill `writing-for-agents`:
  - Taken in: context pointers (a description or a `CLAUDE.md` line; its wording decides reach; one trigger per branch); the two loads (context and cognitive); the information hierarchy (in-file step, in-file reference, disclosed reference), progressive disclosure tested by branching, co-location and sprawl; completion criteria (clarity against premature completion, demand and legwork); when to split; leading words, and positive targets instead of bans; pruning (single source of truth, the environment as a source of truth and a document as its cache, relevance and sediment, the no-op test).
  - Added: what is always loaded in Claude Code (`CLAUDE.md` and its imports, rules without `paths:`, skill and agent descriptions), with `harness-budget` to measure it.
  - `skill-mechanics.md`, disclosed behind a pointer because only the skill branch needs it: model- or user-invoked (`disable-model-invocation: true`) and splitting by invocation.
  - Left out:
    - router skills;
    - the docs' questions and answers, which are written for the human;
    - "there is no automated eval": the skill says only that a no-op is settled by running the document;
    - the `AGENTS.md` name (read as `CLAUDE.md`).
  - Model-invoked, so Claude opens it when it writes or trims a skill, `CLAUDE.md`, a rule or a prompt. The always-on listing grows by its description (237 characters).
- `harness-budget`, step 4 (instructions nobody uses): three points on the no-op test (a sentence is a no-op when the model already behaves that way, so the answer depends on the model; settle it by running the document with and without the sentence; delete a failing sentence whole), and a pointer to `writing-for-agents` for writing and pruning the text itself. No script: whether a sentence is a no-op is not the same for every model.
- README rows.
- Tests: `tests/test_writing_for_agents_skill.py` checks the name, that the model can invoke the skill, a description of at most 300 characters, the seven sections, the key rules, the disclosed `skill-mechanics.md`, and the no-op points in `harness-budget` step 4.

## 0.10.0

Asking one question at a time takes as many turns as there are questions. Asking everything at once loses the questions that earlier answers would have raised. The `grilling` skill of mattpocock/skills (`skills/productivity/grilling/SKILL.md`, its docs and the `grill-me` docs, commit `5beb35b`, MIT) asks in rounds, and each round holds only the questions whose prerequisites are settled. It is taken in under a plainer name, rewritten rather than copied.

- New skill `settle-decisions`:
  - Taken in: the design tree and the frontier; one round per frontier; the `❓ **Q<n>**` / `➡️` format, worded so "yes" accepts the recommendation; facts looked up (files, read-only commands, a subagent) and decisions left to the user; no action until the user confirms a shared understanding; a throwaway prototype for questions that talking cannot settle; splitting a scope that keeps growing.
  - Added:
    - each round starts with the list of decisions settled so far, written to read without the questions, so an answer such as "all yes" keeps its meaning after a compaction;
    - numbering runs through the session, and a reopened decision is asked as `Q<n> (revisits Q<m>)`, never changed silently;
    - the `AskUserQuestion` tool only for a round of at most four choice questions;
    - questions in the language of the conversation;
    - after the confirmation, a pointer to record the decisions in an ADR or the knowledge base (ccmemo's `/record-knowledge` if installed). The skill writes no files.
  - Left out:
    - the front-door skills `grill-me` and `grill-with-docs` (a skill that names another skill does not reliably load it);
    - the `GLOSSARY.md` and ADR writing of `grill-with-docs`;
    - a question cap (upstream leaves it out too).
  - Model-invoked, so other skills can call it. The always-on listing grows by its description (about 260 characters).
- README row.
- Tests: `tests/test_settle_decisions_skill.py` checks the name, that the model can invoke the skill, a description of at most 300 characters, the round format and the rules.

## 0.9.5

A PR body is a summary, and a summary is shorter than the record it stands on, so it tends to claim more than the record shows: a version that was not checked, a case that was not run. The Evidence section of the `pr` skill of mattpocock/skills (`skills/engineering/pr/SKILL.md`, commit `0f5e033`, MIT; it credits HumanLayer's `show-me`, also MIT) is taken in, rewritten rather than copied, with one addition: a part for what the evidence does not cover.

- `ship`: a "PR body" section after the numbered steps, which step 4 points to. A template (`## Summary`, `## Evidence`, `### Not tested`) and these rules:
  - every claim in Summary has an Evidence line (the "why" cites its source instead);
  - Evidence is what was run or done in this work and the result as printed; a change with nothing to run gives the check that was done, or moves the claim to Not tested; `check`'s `READY` is not evidence;
  - do not widen what was seen: the versions and environments checked, and "all" only for what was counted;
  - Not tested is never empty, and "none" is not an entry;
  - headings may follow the repository's language or the names its review or PR template requires.
- Left out of `pr`: the visual forms for Summary (call trees, diagrams, diff sketches), the screenshot tiers, and the "Merge Danger" section.
- The skill description is unchanged, so the always-on listing does not grow.
- README row.
- Tests: the ship skill keeps the three headings and four rule phrases (the claim rule, not widening, Not tested never empty, "none" is not an entry).

## 0.9.4

A failure that keeps coming back is not stopped by writing it down: a recorded pitfall can recur in the next session. ccevolve's PostToolUseFailure hook already adds a note when the same tool call fails again in a session (`[ccevolve] 同じ失敗が...`, from the second time, with the failure's key), and its `promote-to-computation` skill reports the whole ledger and proposes turning recurring judgments into checks, but nothing in the session's wrap-up led from the note to the skill.

- `session-wrap` (ja/en): a new step 4, before the commit, only with ccevolve installed.
  - How to recognise the note: its prefix and the key in backticks.
  - If the session got notes, call `/promote-to-computation` naming their keys and ask for proposals for those keys only; its report counts from the third time, so a key may be missing from it.
  - Proposals go in the wrap report; none is applied, the user decides, and deferred ones go to the progress file. If the skill is not available, the keys are listed instead.
  - With no note, or without ccevolve, the step is skipped and reported as skipped, so a wrap does not list the whole ledger every time; reviewing the whole ledger stays a periodic task. The notes live only in the conversation, so failures from before a compaction are not picked up here (the ledger keeps them).
  - ccevolve is named only as installed or not; its scripts are not called.
- The skill description is unchanged on purpose, so the always-on listing does not grow; it still names the main steps.
- Templates are copied into a repository once and then belong to it, so repositories scaffolded earlier keep their copy; compare it with the template to take the change.
- Tests: both languages' `session-wrap` must name `/promote-to-computation` and the note's prefix.

## 0.9.3

`arc-handoff` writes the state down before `/compact`, but did not say how. Three points are taken from the `handoff` skill of mattpocock/skills (`skills/productivity/handoff/SKILL.md`, commit `0f5e033`, MIT, rewritten rather than copied): a handoff points to what other artifacts already hold instead of restating it, removes sensitive data before writing, and names the skills the next agent should call. The last one matters more here than in `handoff`: the skill listing does not come back after compaction, so a skill the next arc needs is one that has to be named. The rest of `handoff` (user-only invocation, an argument for the next focus, writing to the OS temporary directory) is left out; `arc-handoff` still writes to the issue, task file or knowledge base.

- `arc-handoff` (ja/en):
  - step 2 opens with two rules for everything it writes, commit messages included: "point, don't copy" (reference a spec, issue, PR, commit or diff by path or URL) and "redact before writing" (no secrets, credentials or personal data, nor anything the repository's secrets policy names, if it has one);
  - the progress note in step 2 names the skills the next arc should call, or says "none", so the names are in a file and survive compaction;
  - step 4 shows those skills with the entry point. In the ja template, the step 2 bullets now all end in the same polite form.
- Templates are copied into a repository once and then belong to it, so repositories scaffolded earlier keep their copy; compare it with the template to take the change.
- Tests: both languages' `arc-handoff` must carry the three points (checked by phrase per language, so editing one language alone fails).

## 0.9.2

0.9.1's entry hint said that chains (`&&`, `;`, `|`), heredocs, `python3 -c`, variables and loops are refused. A live check after the release showed that a chain with a heredoc and a variable assignment with a `github.com` path both passed. 0.9.1 was built from refused commands only; this release compares them with the commands that passed. Over the 4,319 Bash commands run after EnterWorktree in one user's transcripts (measured 2026-10-06), the share refused was 55% with a loop, 32% with a variable or `$(...)`, 21% with a heredoc, 15% with `python3 -c` or `python3 -`, 0.6% for chains of plain commands with literal values (0.7% for those that name git), and 0.1% for single plain commands. A script file run by absolute path was never refused (`python3 /abs/x.py` 209 times, `bash /abs/x.sh` 34 times). The check is Claude Code's own and changes between releases, so the rates are a guide, not a rule.

- `hooks/worktree_isolation_hint.py`:
  - the entry hint gives these forms as the ones the check most often refused in past sessions, with rough rates and a note that the check changes between Claude Code releases, and says a single plain command or a chain of plain commands with literal paths almost always passed, with or without git;
  - after a refusal, the general split rewrite and the no-git note say that this command was refused even if it looks plain, so it should not be retried as another chain, and give one command per call or a script file as the retry. The split rewrite names loops, variables, `$(...)` and inline scripts as the usual causes instead of calling every chain refused; the no-git note no longer says "make it one plain command" as a rule;
  - the script-file rewrites also name `bash /abs/x.sh`;
  - the docstring gives the measurement, its date and how commands were counted.
- README row.
- Tests: the entry hint no longer calls chains refused and says its rates may change; the refusal-time rewrites tell the model not to retry the refused form as another chain, and name `bash /abs/x.sh`; no module-level hint text runs two sentences together; every joined text piece ends with a space.

## 0.9.1

The worktree isolation hint described the check as narrower than it is. Replaying every isolation refusal in one user's session transcripts (150 refused Bash commands) showed that 83 of them ran no git at all: the check refuses chains, heredocs, `python3 -c`, variables and loops whether or not git is involved, and it counts `git` inside another word (a `github.com` path) once the command is not a single plain one. The hook still answered most of those with "one git command per call" (74 of the 83). Refusals fell from 4–25 a day to 2–3 a day after 0.5.0 added the hook; this targets the rest.

- `hooks/worktree_isolation_hint.py`: on a refusal, the rewrite is now also chosen from the refused command (`tool_input.command`, which the PostToolUseFailure input carries; at most the first 8,000 characters are scanned, so a huge command cannot stall the hook):
  - a heredoc (not `<<<`), `python3 -c` / `python3 -`, `node`/`perl`/`ruby -e` or `bash -c`, outside quoted text → the script-file rewrite;
  - `$(...)`, `${...}`, `$NAME`, `$?`, `$1`, a leading `NAME=` or a `for`/`while`/`until` … `do` loop → the literal-values rewrite (`$NF` inside single quotes, as in awk, and `-f title=x` arguments do not count);
  - quoted text naming git passed to `gh` or `tmux` → the file rewrite;
  - nothing in the text that may run git → a note that the check refuses such commands too (saying when the command contains `github.com`), in place of the general split rewrite, which speaks of git. "May run git" is searched over the whole command, not only the scanned part, and also with quotes and backslashes removed (`gi''t`, `g\it`): `git` alone or as a path (`/usr/bin/git`), `git…` words such as `git-lfs` and `gitk`, `lazygit`, `tig`, `glab`, and `gh pr checkout` / `gh repo clone|sync|fork`; not `.git`, `.gitignore`, `legit`, `digit` or `github`. The test errs towards "git": a false "git" only drops the note. The note speaks of the command's text only; a script it runs may still call git.

  Without a usable `tool_input`, the refusal's words alone choose, as before.
- The general rewrite no longer says "one git command per call": it says to split into plain commands, one per call, and to put several steps in a script file. A refusal worded "runs tmux with the text" now gets the file rewrite instead of the general one.
- The entry hint says the check refuses forms whether or not they run git, and that a `github.com` path counts.
- On the replayed refusals, the new hook gives the no-git note for 83 commands. Checked independently of the hook's own test: 74 of them contain no `git` outside `github`; the other 9 were read by hand (`digit`, `.gitignore`, `.git` paths, a file name with `git-` in it) and none runs git. 0.9.0 told 74 of those 83 "one git command per call"; this release tells none, and never gives the no-git note together with the git split advice.
- Tests: refusals and commands from real sessions (paths replaced), git by path, helper, front end and odd spelling, git past the scan cap, words that contain `git`, single-quoted `$`, here-strings, quoted prose, huge one-line commands, and payloads without `tool_input` or with a non-string one. 14 of the file's 30 tests fail on 0.9.0.

## 0.9.0

The leaf agent catalog, the parallel worktree skill, the tier guard and the agent ledger move here from ccorch (0.4.0). The two plugins are re-split by axis: ccharness is how work is distributed INSIDE one session (who does a step: script, least-privilege subagent or main session; at what cost: model and effort pinned per leaf type; cleanup). ccorch keeps only the splitting of work into SEPARATE sessions (`/ccor` panes). A second reason: ccorch's `/ccor-parallel` cleaned up with `git worktree remove --force` and `git branch -D`, which contradicts `worktree-sweep` (no `--force`; `-D` only with proof). With the skill here, one cleanup path wins.

- `agents/` (new): `web-research`, `web-refuter`, `log-distiller`, `kb-integrator`, `knowledge-recorder`, `pbr-reviewer`, `worktree-worker`, `impl-verifier`, copied from ccorch with their model, effort and tools frontmatter unchanged (types are `ccharness:<name>`). `web-research`'s description now says to fetch a single page directly with WebFetch.
  - `url-extract` is retired and not carried over. WebFetch's tool description states that it answers through a small fast model, so a haiku wrapper around it would summarize twice and add the cost of a spawn.
- `skills/parallel-worktree` (new, rebuilt from `/ccor-parallel`): origin pinning, waves, capture preservation, `--no-ff` integration worktree, as before, with these changes:
  - the parallel limit is the official `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS` (the plugin adds no cap);
  - Phase 2 also lists ignored files, since `worktree-sweep` classes a worktree that holds them as review;
  - Phase 4 is replaced: the integration branch is pushed from inside its worktree (`ship push` pushes the current branch, and the orchestrator sits on the base branch in the main checkout), opened as a PR and merged through the repository's merge flow (review, then merge on the user's word, with a merge commit). Worker worktrees and branches are removed only through `worktree-sweep`'s delete-class commands, on the user's word. Every `--force` and `git branch -D` instruction is gone: worker branches merged with `--no-ff` into an integration branch that is merged into the base become ancestors of the base, so the sweep classifies them as delete, with git's own refusal as the last check;
  - a "Later" note: Phase 0 and the Phase 3 checks give the same answer every time and are candidates for a script, as `ship` is.
- `hooks/agent_tier_guard.py` (new), PreToolUse on `Agent|Task`: for a `ccharness:<type>` of the catalog, denies a `model` override more than one tier above the pinned tier (haiku 1, sonnet 2, opus 3, fable and mythos 4; an unknown model name is denied; `inherit` and empty are allowed). The pinned tier is read from the `model:` line of `agents/<type>.md` on every call, so it cannot drift from the frontmatter; a type is a catalog type when that file exists. An unreadable file or a file without a `model:` line allows. Off switch: `CCHARNESS_TIER_GUARD=off`.
- `hooks/agent_ledger.py` (new), PostToolUse on `Agent|Task` and SubagentStop: one JSON line per launch and stop (schema `ccharness.ledger/1`) in `<main checkout>/.claude/ccharness/ledger.jsonl`. The main checkout is resolved from `git rev-parse --git-common-dir`, because a ledger written inside a linked worktree is an ignored file there, and `worktree-sweep` classes a worktree with ignored files as review, so every worktree that spawned an agent would stop being delete-class. Prompt bodies are never recorded. See `docs/ledger.md`; add `.claude/ccharness/` to the `.gitignore` of every repository that uses it (this repository does).
- Ledger details: the main checkout is the parent of the git common dir only when that dir is named `.git` (otherwise `git rev-parse --show-toplevel`, then `CLAUDE_PROJECT_DIR`), only an existing directory is ever used (a removed worker worktree is not recreated; with no existing candidate nothing is written), `agent_id` is the last `agentId:` match in the response, `background` is `run_in_background` as given (null when absent), and `stop_reason` is kept but null when the SubagentStop input has none.
- `parallel-worktree`: BASE is the commit hash recorded in Phase 0 (the base branch may move during a wave), and a wave has at most 3 workers whatever the settings say, fewer when `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS` is lower.
- While ccorch 0.4.0 is still installed alongside, each spawn is recorded in both ledgers (harmless), and ccorch's `/ccor-parallel` (which still uses `--force` and `branch -D`) and its tier guard overlap with this release. ccorch 0.5.0 removes them; until then use `parallel-worktree`.
- Tests: `tests/test_agent_tier_guard.py`, `tests/test_agent_ledger.py`.

## 0.8.0

The steps after implementation (stage, commit, push, check the PR) give the same answer every time, yet hand-written versions kept failing: `git add -A` refused by a commit-scope rule, compound git commands refused by the worktree isolation check, several calls strung together per PR. They are now a script.

- `scripts/ship.py` (new; Python 3 stdlib only, every git/gh call an argument list, no shell):
  - `commit --files F [F ...] --message-file M [--scan-patterns P]`: refuses on the default branch (`origin/HEAD`, falling back to main/master) and during a merge or rebase; stages each listed path by name (a deleted path as a removal; never `git add -A` or `.`); the staged set must equal the listed set, otherwise it prints both and stops without unstaging; scans the added lines of the staged diff for private key headers, common token prefixes and quoted `password|secret|token` values, plus extra regexes from `--scan-patterns` (one per line, `#` comments). A hit prints file, line and pattern name only, never the matched text, and nothing is committed. Then `git commit -F M` and the new short SHA.
  - `push`: refuses on the default branch; `git push -u origin <branch>`; never `--force`, never `--no-verify`, so a pre-push hook keeps running.
  - `check [--pr N] [--expect-files F ...] [--wait SECONDS]`: read-only `gh pr view`; polls while `mergeable` is UNKNOWN (default 30 s); one summary line; exit 0 only for OPEN, MERGEABLE, CLEAN (a draft also accepts DRAFT; BLOCKED is never ready, it also means failing or pending checks), head equal to local HEAD and, when given, files equal to the expected files. GitHub only; GitLab is not covered yet.
  - Hardening: the scan reads one `git --literal-pathspecs diff --cached ... -- <path>` per path from the `-z` staged list and takes only hunk headers and `+` lines, crediting its own path (no path is parsed from diff text, so quoted names, `diff.noprefix`, `diff.mnemonicPrefix` and added lines beginning `++ ` cannot hide a file); output is decoded with `errors="replace"`. The default branch is the union of the `origin/HEAD` target, main and master. `push` uses `refs/heads/<b>:refs/heads/<b>`. Paths are literal pathspecs, resolved with `realpath` and checked by components. `check` has a timeout on every `gh` call, rejects non-finite `--wait` and keeps polling while the PR head differs from local HEAD.
  - It does not create or post the PR: a `gh pr create` inside a script would hide its title and body from PreToolUse guards that check what gh posts.
- `skills/ship` (new): when to use it and the order commit → push → plain `gh pr create --body-file` → check, the exit codes, and that merging stays with the user.
- Tests: `tests/test_ship.py` (temporary repositories with a local bare remote; `gh` replaced by a stub on PATH).

## 0.7.0

Parallel work is split into stacked worktrees: worktree 1 from main, worktree 2 from worktree 1, and worktree 2's PR is merged into worktree 1's branch with `gh pr merge`. After that merge the parent branch has to be brought up to date where it is checked out, and the child branch is not an ancestor of the default branch, so the sweep only ever called it "review". `worktree-sweep` knew only the default branch.

- `scripts/worktree_sweep.py`:
  - After the base sync, every linked worktree whose branch has an upstream that exists after the fetch is fast-forwarded in that worktree when it is behind, has no commits of its own and no tracked changes, and is not locked by a live process (note: `<branch> fast-forwarded N commit(s) in <path>`). Locked by a live process: nothing runs, the note carries `git -C <path> merge --ff-only <upstream>` (or `git pull --ff-only` from inside it). Ahead and behind, tracked changes, a failed fast-forward: a note. No upstream: skipped. `--no-pull` turns all of it into notes.
  - `gh` is asked for `baseRefName` too. A branch that is not merged into `origin/<base>` but whose PR is MERGED into another branch, with `origin/<that branch>` existing and containing it, is **delete**, with `merged: ancestor of origin/<parent> (PR #N base)` and `git branch -D <branch>  # ancestor of origin/<parent>; -d compares with HEAD or a gone upstream and refuses`. If `origin/<parent>` is gone the existing comparison with `origin/<base>` applies; nothing is guessed.
- `hooks/post_merge_cleanup_hint.py`: the hint gives two cases, since the hook cannot tell which applies: in the merged branch's worktree (check files, ExitWorktree keep, `worktree-sweep` from the main checkout); in the PR's base branch's worktree (`git pull --ff-only` there). It says that `worktree-sweep` also fast-forwards the PR's base branch, or prints the command when that worktree is in use. "Session captures" is replaced by a generic phrase.
- `templates/skills/{ja,en}/session-wrap`: also triggered by a merge-time review returning pass or fail. On fail: record the verdict, the blocking findings, the next step and the number of fix rounds on a separate branch and PR into the default branch, not on the feature branch. A session-wrap's own branch or PR is never wrapped again.
- Tests: `tests/test_worktree_sweep_stacked.py` (temporary repositories: bare origin, clones, worktrees; `gh` replaced by a stub of `open_pr`), and the hint tests.

## 0.6.0

The tidy-up after a merge (leave the worktree, update the base, remove what is left) is computed by `worktree-sweep`, whose description says "after a merge", yet in real sessions it was never called: five merges in a row were cleaned up by hand, and the skill listing does not come back after compaction. Prose cannot create the moment to call it, so a hook does.

- `hooks/post_merge_cleanup_hint.py` (new), PostToolUse on Bash, context only: when one simple command of the Bash command (`shlex`, split at `;`, `&&`, `||`, `|`, `&`, newline) is `gh` [options] `pr` [options] `merge`, it returns the cleanup steps: check the worktree for uncommitted or untracked files, leave it with ExitWorktree (action keep), run `worktree-sweep` from the main checkout, run its delete-class commands only when the user says so and never with `--force`.
  - `--auto` and `--disable-auto` in that command give no hint (nothing was merged). Success is not checked: PostToolUse fires only on exit 0. The tool result is not read, since its field name differs between sources.
  - It does not run `worktree_sweep.py`: the session is usually in a linked worktree, which the script refuses, and the script fetches and fast-forwards, side effects a hook should not have. It deletes nothing. Fail-open.
- `worktree-sweep` description: says that the post-merge hint calls it.
- Tests: `tests/test_post_merge_cleanup_hint.py`.

## 0.5.0

After `EnterWorktree`, Claude Code checks each Bash command's literal text and refuses git it cannot show stays inside the worktree: a heredoc or `python3 -c` whose text names git, a variable where an option may stand, a loop, a long chain. Sessions kept hitting the check two or three times in a row with variations of the same form, although the rewrite is the same every time.

- `hooks/worktree_isolation_hint.py` (new), context only:
  - PostToolUse on `EnterWorktree`: once, the forms that are refused and the forms that pass.
  - PostToolUseFailure on Bash: when the error is the isolation refusal ("This session is isolated in the worktree"), the rewrite for that kind of refusal, plus "do not retry a variation of the same form". The kinds come from refusals worded by Claude Code in real sessions: a heredoc or `-c` script (write a file), a value computed at runtime, including `-C` and `cd` targets (spell it out), sed (use Edit), `git -C` to the shared checkout (run git in the worktree, or leave it first), gh with inline text (`--body-file`), and a command too complex to verify (one git command per call).
  - It does not predict the refusal in PreToolUse: the check is Claude Code's own and changes with it, so a guess would block good commands or miss. Fail-open.
- Tests: `tests/test_worktree_isolation_hint.py` (13 checks) with refusal texts worded as in real sessions; no advice suggests `git -C` to another checkout or a shell variable in a path, both of which the check refuses.

## 0.4.0

The end-of-session tidy-up (pull the base branch, check what is left, delete) was done by hand each time and kept going wrong in the same ways: `[gone]` read as merged, a check whose grep returned a false negative, a stale local main, a forgotten branch. The decision is the same for the same input, so it is now computed.

- `scripts/worktree_sweep.py` + `skills/worktree-sweep` (new): from the main checkout, fetch with `--prune`, fast-forward the base branch when it has no local commits and no tracked changes, and classify every local branch and linked worktree:
  - **delete**: an ancestor of `origin/<base>`, or every patch already there per `git cherry` and no merge commits of its own (then `git branch -D` with that proof; git does not check `-D`). Its worktree must have no uncommitted, untracked or ignored files, a working `git status`, and no live lock. Otherwise the commands are `git worktree remove` without `--force` and `git branch -d`, which git refuses if the report is wrong. Names in the commands are shell-quoted.
  - **review**: commits not on the base (with subjects and dates), an open PR (`gh`, optional), files left in the worktree (ignored ones too, since `git worktree remove` deletes those without asking), a lock whose pid is not running.
  - **in-use**: locked by a running process, or checked out in the main checkout.
  - Report only: nothing is deleted. Refuses to run from a linked worktree (exit 2), so a session isolated in a worktree does not read other worktrees around its isolation.
- `session-end-cleanup` template (ja/en): calls `ccharness:worktree-sweep`. The manual fallback no longer treats an upstream marked `[gone]` as safe to delete; it decides by `--is-ancestor`, then `git cherry`, and checks ignored files.
- Tests: `tests/test_worktree_sweep.py` (31 checks) builds a bare remote, a main checkout that has fallen behind and worktrees for each case (including a branch with its own merge commit, a worktree whose `git status` fails, a detached worktree, a path with a space, a tag named like a branch, and a `master` base with no remote), and checks each classification, the fast-forward, and that no branch or worktree disappears.

## 0.3.1

The skill listing does not come back after compaction (https://code.claude.com/docs/en/context-window, "What survives compaction"): only the bodies of invoked skills are re-injected. A skill that has not been used yet in the session is then out of Claude's sight unless something re-injected names it.

- CLAUDE.md snippet (ja/en): the `Compact Instructions` section names `arc-handoff` (arc boundary) and `session-wrap` (end of session), so both stay usable after compaction. Snippet marker v0.3.1.
- `rules-and-skills-layering` (ja/en): the mid-session note says the listing does not come back and that skills needed after compaction are named in CLAUDE.md or rules.
- `arc-handoff` (ja/en): the background notes the same and that `/arc-handoff` works by name.

## 0.3.0

Long-session support (#3): prose and skills only, no new hook. Restoring state after compaction belongs to the plugin that owns the state (ccmemo 1.29).

- CLAUDE.md snippet (ja/en): a `Compact Instructions` section — keep modified files and uncommitted state, the unfinished checklist and issue / PR numbers, test and build commands with the latest result, and decisions made only in conversation. Snippet marker now v0.3.0.
- `arc-handoff` skill template (ja/en): at the boundary between two arcs of one session, write the state to the issue, task file or knowledge base, then hand the user a `/compact` line naming the next arc; `/rename` + `/clear` for unrelated work, `session-wrap` to end the session. Key steps sit at the top because only the first 5,000 tokens of a skill come back after compaction.
- `rules-and-skills-layering` (ja/en): a "mid-session edits" section — editing CLAUDE.md or rules keeps the cache but applies only at the next `/compact`, `/clear` or restart; only what is in files survives compaction.
- harness-budget: the skill listing estimated against its official budget (1% of the context window in characters; `skillListingBudgetFraction`, `SLASH_COMMAND_TOOL_CHAR_BUDGET`; `--window`, else 1M for a `[1m]` model, else 200k), with advice when over; points to `/doctor prompt-audit`.
- Tests: `tests/test_measure.py` (new); `tests/test_scaffold.sh` checks the new skill and snippet section in both languages.

## 0.2.2

- local-workspace-files (rule and skill templates, ja/en): carry gitignored files into worktrees with the official `.worktreeinclude` instead of copying by hand; document the skills read-through from the main checkout and `worktree.baseRef`; add `.claude/worktrees/` to the suggested `.gitignore`.
- harness-budget: CLAUDE.md line counts against the official 200-line guideline; a review step for unused instructions using `/context` and `/usage` attribution.

## 0.2.1

- SKILL.md frontmatter: `license` and `allowed-tools` on the plugin skills and on every scaffold skill template, as the levnas-plugins marketplace lint requires.

## 0.2.0

- Scaffold: behaviour skills as repository-owned copies under `.claude/skills/` (`session-wrap`, `session-end-cleanup`, `dev-shipper`, `pre-work-verification`, `local-workspace-files` detail; ja/en). Never overwritten; marker inserted after the frontmatter; `--no-skills` to skip. The plugin itself still ships only `scaffold` and `harness-budget`.
- Repository hygiene: `.gitignore` for `__pycache__`; tracked `.pyc` files removed.

## 0.1.0

- Scaffold: `scripts/scaffold.sh` and the `scaffold` skill copy rule templates into `.claude/rules/` with a version marker and never overwrite; create `.claude/settings.json` with the standard-tier `permissions.deny` rules when absent, otherwise list the missing rules; hand the `CLAUDE.md` snippet to the user for approval.
- Templates: `tool-call-resilience`, `discussion-phase-restraint`, `rules-and-skills-layering`, `local-workspace-files` (ja/en) and `tone` (ja); `CLAUDE.md` snippet (ja/en); `settings.snippet.json` (deny rules for force push, `reset --hard`, `clean -f`, worktree-discarding checkout/restore, `chmod -R 777`).
- Hook: `pretool_bash_guard.py` (PreToolUse/Bash) is the hard-deny floor only: `rm -r` on root/home/cwd/parent/glob (also via `/bin/rm`, `sudo`, `xargs`, `timeout`, `bash -c`), fork bomb, `mkfs`, `dd`/redirect onto a block device, `shred`. No plugin-specific switch: use `disableAllHooks` or `enabledPlugins`.
- Budget: `scripts/measure_always_on.py` and the `harness-budget` skill report always-on context bytes per category, with skill descriptions capped at `skillListingMaxDescChars`.
- Tests: `tests/test_bash_guard.py` (floor, protocol, deny-rule snippet), `tests/test_scaffold.sh`.
