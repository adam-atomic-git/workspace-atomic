# Memory: a note card per project

## Memory in place (default)
Asking for memory ("make it remember", "set it up") is already the yes: write the files, then report; no "OK?" first.
1. Find each project folder: from the look in `SKILL.md`, or `find ~ -maxdepth 3 -type d -iname "*name*"` (Glob sees files only).
2. `python3 scripts/migrate.py init <folder>`: `CLAUDE.md` + `PROGRESS.md` from the templates; never overwrites; imports an existing `AGENTS.md`.
3. Fill them in their language, headings included (an existing note keeps its own), with what Claude cannot guess: purpose, status, decisions and why. Drop an empty section. About the person, only what they said; name them "the person" or by their name, never he/she unless they said it. Little to go on (new project, beginner): write what you see now, then at most one question; never a questionnaire before writing.
4. Several projects in one folder: an `INDEX.md` there, one line each. Client with sub-projects: one `CLAUDE.md` for the client, one per sub-project; each fact in one only.
   Same rule in several projects of one kind (all clients): one `CLAUDE.md` in the family folder (`Clients/CLAUDE.md`), copies removed. No family file without a real rule.
5. Work only in the cloud or in apps: one new folder per project, a line saying where the work lives.
6. Several AI tools on the same project (Codex, Cursor, Gemini…): `AGENTS.md` holds the shared rules; `CLAUDE.md` = `@AGENTS.md` + Claude-only lines.
7. **Auto memory** (Claude's own `MEMORY.md`, on by default, one per git repository): `audit.py` shows it. Offer to move what is stable into `CLAUDE.md` or `PROGRESS.md` (one list, one yes); leave the setting as it is unless they ask.
8. End with 4 habits, 5 lines max: **start Claude inside the project folder** (terminal: `cd` then `claude`; app: choose that folder), or memory is never read; say **"save"** before leaving; ask **"where do I put this?"**; a finished task is removed.

## Team memory
Signs: other authors in `git log`, a committed `CLAUDE.md`, a company remote.
`python3 scripts/migrate.py init --private <folder>`: one `CLAUDE.local.md` (their rules, where we are, open tasks), kept out of git by `.git/info/exclude`, which is never shared. A rule for the whole team: write the line for them to propose.

## Save
End of session ("save", "we stop here"): in `PROGRESS.md` (or `CLAUDE.local.md`) one dated line "where we are", finished tasks removed, new ones added; today's decisions go to `CLAUDE.md` with their reason. Then 3 lines on what changed.

## Writing memory files
- **Re-read the file right before writing** and change only your own lines, never a whole section: another conversation may have written meanwhile.
- `CLAUDE.md`: only what Claude cannot guess: decisions and why, traps, exact commands. Most important first. Size: under its alarm ([zones.md](zones.md)).
- `PROGRESS.md`: where we are, then open tasks only. Finished = removed, not ticked. A list that grows (applications, invoices, finished tasks for a monthly report): `ref/<List>.md`, one dated line per entry, never read at start.
- `ref/`: long documents, each with one line in `CLAUDE.md` saying when to read it.
- One piece of information, one place; elsewhere a one-line link.
- Style: short bullets, one idea per line, no paragraphs; the shortest wording that keeps the meaning; no history (git or a `ref/` list keeps it); a rule comes with its reason in a few words; an example only if it says what the rule does not.
- Before adding: read the whole file; merge, remove what is outdated, restructure if needed. Not just one more line at the bottom.
- Dated facts about tools: [facts.md](facts.md).
