---
name: arc-handoff
description: Use at the boundary between two arcs of work inside one long session. Writes the state to the issue, task file or knowledge base, then hands the user a /compact line that names the next arc and a separate line that starts it. To end the session, use session-wrap instead.
license: MIT
allowed-tools: Bash, Read, Edit, Write
---

# arc-handoff — switching arcs inside one session

Run this at the boundary between two arcs (units of work) when one session is used for a long time. Only what is in files survives compaction, so move the conversational state into files first, then `/compact`. `/compact` is a command the user types: this skill does not run it. It shows two lines to type: the `/compact` line, and the line that starts the next arc.

## Steps (in order)

1. **Confirm the boundary**: state in one line whether the current arc met its done criteria (tests, build, review) or is being paused without them.
2. **Write the state down**. Two rules hold for everything written in this step, commit messages included:
   - Point, don't copy: what a spec, issue, PR, commit or diff already holds is referenced by path or URL, not restated.
   - Redact before writing: no secrets, credentials or personal data, nor anything the repository's secrets policy names (if it has one; look in CLAUDE.md and `.claude/rules/`). Use a placeholder such as `<token>`.

   Then write:
   - Progress: in the task file (`.claude/tasks/` or similar) or an issue comment — what is done, what remains, the next step, and the skills the next arc should call. Name them, such as `/session-wrap`, or write "none". The skill listing does not come back after compaction, so the next arc does not see a skill that no file names.
   - Decisions: what the user decided in conversation that is not in a file yet. Decision records go to the knowledge base (`/record-knowledge` when ccmemo is installed).
   - Changes: commit uncommitted work. Push only when asked.
3. **Show the `/compact` line**: one or two sentences on the next arc's focus. The text only tells the summary what to keep; it is not a request. After a manual `/compact`, no work starts until the user's next message (seen on Claude Code 2.1.358).
   Example: `/compact Next: implement <next issue>. <current issue> is merged in <PR>; the remaining items are in the issue.`
4. **Show the start line, separately**: an ordinary message the user types once compaction is done. Put in the files or issue to read first, the first step, and the skills named in step 2, so that this one line starts the next arc.
   Example: `Read <next issue> and start the implementation. Use /dev-shipper.`

## Choosing

- Moving to unrelated work: suggest `/rename`, then `/clear` — not `/compact`.
- Ending the session: use session-wrap.
- Nowhere to write to (no issue, no task file): ask the user whether to create one.

## Background

- CLAUDE.md and rules without `paths:` are re-read after compaction; only the first 5,000 tokens of recently used skills come back; instructions given only in conversation are lost.
- The skill listing (descriptions) does not come back after compaction. Name this skill in CLAUDE.md, or invoke it as `/arc-handoff`.
- The `Compact Instructions` section of CLAUDE.md tells the summary what to keep. This skill writes the state to files first so the session does not depend on the summary.
