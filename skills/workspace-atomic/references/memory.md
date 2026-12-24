# Memory: a note card per project

## Memory in place (default)
Asking for memory ("make it remember", "set it up") is already the yes: write the files, then report; no "OK?" first.
1. Find each project folder: from the look in `SKILL.md`, or `find ~ -maxdepth 3 -type d -iname "*name*"` (Glob sees files only).
2. `python3 scripts/migrate.py init <folder>`: `CLAUDE.md` + `PROGRESS.md` from the templates; never overwrites; imports an existing `AGENTS.md`.
3. Fill them in their language, headings included (an existing note keeps its own; copy it first: `python3 scripts/migrate.py keep <file>`), with what Claude cannot guess: purpose, status, decisions and why. Drop an empty section. About the person, only what they said; name them "the person" or by their name, never he/she unless they said it. Little to go on (new project, beginner): write what you see now, then at most one question; never a questionnaire before writing.
   Their language and register (tu/vous) in one line of the global `CLAUDE.md`: a new conversation keeps it.
4. Several projects in one folder: an `INDEX.md` there, one line each. Client with sub-projects: one `CLAUDE.md` for the client, one per sub-project; each fact in one only.
   `INDEX.md` also names the growing lists (`Perso/ref/Applications.md`). Then one line in the global `CLAUDE.md`, in their language: "Lists (applications, invoices…): see `<root>/INDEX.md`; log every entry there, personal ones too." Claude often answers "remember…" without opening this skill: this line alone gets the entry logged from any project.
   Same rule in several projects of one kind (all clients): one `CLAUDE.md` in the family folder (`Clients/CLAUDE.md`), copies removed. No family file without a real rule.
   The family rules are plain text in that `CLAUDE.md`, never an `@import` of a file above the project: Claude may skip an import from outside the folder it was started in. Codex reads `AGENTS.md` only from the git root down: when they use Codex, the family rules are copied into the `AGENTS.md` of every project of that family, created if missing (without one, Codex sees no family rule). This is the one allowed copy: the family `CLAUDE.md` says so in one line, so a change or a new project updates every copy.
5. Work only in the cloud or in apps: one new folder per project, a line saying where the work lives.
6. Several AI tools on the same project: `AGENTS.md` holds the shared rules, `CLAUDE.md` = `@AGENTS.md` + Claude-only lines, both in the project folder ([ai-tools.md](ai-tools.md), also for ChatGPT and Perplexity).
7. **Auto memory** (Claude's own `MEMORY.md`, on by default, one per git repository): `audit.py` shows it. Offer to move what is stable into `CLAUDE.md` or `PROGRESS.md` (one list, one yes), each line then removed from `MEMORY.md`: one place; leave the setting as it is unless they ask.
8. End with 4 habits, 5 lines max: **start Claude inside the project folder** (terminal: `cd` then `claude`; app: choose that folder), or memory is never read; Claude updates `PROGRESS.md` by itself as the work goes, **"save"** makes sure before leaving; ask **"where do I put this?"**; a finished task is removed.

## Team memory
Signs: other authors in `git log`, a committed `CLAUDE.md`, a company remote.
`python3 scripts/migrate.py init --private <folder>`: one `CLAUDE.local.md` (their rules, where we are, open tasks), kept out of git by `.git/info/exclude`, which is never shared. A rule for the whole team: write the line for them to propose.

## Save
Never wait for the word: a task finished or a decision made is written at once. That habit lives in the card ("Read also: `PROGRESS.md`…; update it as soon as…, without being asked"): an older card without it gets it the next time you write in it (alone, not a team's file).
End of session ("save", "we stop here"): in `PROGRESS.md` (or `CLAUDE.local.md`) the "where we are" line replaced (one line, not a log), finished tasks removed, new ones added; today's decisions go to `CLAUDE.md` with their reason, never repeated in `PROGRESS.md`. Then 3 lines on what changed.

## Writing memory files
- **Re-read the file right before writing** and change only your own lines, never a whole section: another conversation may have written meanwhile.
- `CLAUDE.md`: only what Claude cannot guess: decisions and why, traps, exact commands. Most important first. Size: under its alarm ([zones.md](zones.md)).
- **What changes with each release** (version online, state in the store, published date): `PROGRESS.md` only (`CLAUDE.local.md` in a team project), one line replaced at each release. `CLAUDE.md` says "version online: see `PROGRESS.md`", never the number: written twice, one of the two goes stale and the next conversation may believe it.
- `PROGRESS.md`: where we are, then open tasks only. Finished = removed, not ticked. A list that grows (applications, invoices, finished tasks for a monthly report): `ref/<List>.md`, one dated line per entry, never read at start.
- `ref/`: long documents, each with one line in `CLAUDE.md` saying when to read it.
- One piece of information, one place; elsewhere a one-line link.
- Style: short bullets, one idea per line, no paragraphs; the shortest wording that keeps the meaning; no history (git or a `ref/` list keeps it); a rule comes with its reason in a few words; an example only if it says what the rule does not.
- Before adding: read the whole file; merge repeated lines and remove what is outdated in the same write (asking to note is the yes), then say so in one line. Never just offer it: the next conversation would offer it again.
- A file under its alarm: no other restructure offered (the alarm is a ceiling, not a goal).
- Dated facts about tools: [facts.md](facts.md).
