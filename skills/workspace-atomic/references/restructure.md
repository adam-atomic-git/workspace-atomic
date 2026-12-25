# Restructure: a file over its alarm

A file over its alarm ([zones.md](zones.md)) is a cupboard that no longer closes: first take out what has nothing to do there, then put things in the right drawer. Squeezing harder (shorter words) comes last.
Works for anything Claude reads: global or project `CLAUDE.md`, `PROGRESS.md`, `SKILL.md`, `references/`, agents, rules.
The alarm is a ceiling, not a goal: a file well under it is never "filled up".

## Before: measure and protect
1. Audit projects and config together: `python3 scripts/audit.py <projects folder> --config ~/.claude` (or `$CLAUDE_CONFIG_DIR`). Find every place projects live yourself, even when only the config or one folder was named: `ls ~ ~/Desktop ~/Documents`, iCloud Drive (`~/Library/Mobile Documents/com~apple~CloudDocs`), then `find <place> -maxdepth 4 -name CLAUDE.md -o -name PROGRESS.md -o -name AGENTS.md`; one audit per place. The global `CLAUDE.md` is read in every conversation: in the plan first when Claude is slow. Note sizes and the estimated tokens at every start: that is "before".
2. Who reads this file? `grep -rl "<file name>"` in hooks, scripts, `settings.json`, other notes. A hook may inject one of its sections, another tool may read it through a link (Codex reads `AGENTS.md`, often a link to `CLAUDE.md`): those lines stay, or the reader changes in the same step.
3. Copy every file you will touch, outside git (files in git: git keeps them): `python3 scripts/migrate.py keep <files>`. Inside a tidied folder the copy joins that tidy's journal; elsewhere (global `CLAUDE.md`) `~/.workspace-atomic/journal-kept-<date>.json`. `migrate.py undo <journal>` puts the notes back (the version changed since goes to the Trash). A secret in a copy (key, password): replace its value with `[removed]` in the copy it printed and say so; otherwise the backup keeps what you took out.

## The 5 steps, in this order
Stop as soon as the file is under its alarm; finish the step you are in.
1. **Remove**: what Claude guesses by reading the files; finished tasks; outdated decisions (replaced, project closed); examples that say nothing the rule does not; a line repeated word for word from a skill or hook that is always loaded (check step 2 of "Before" first). "Already elsewhere" only if the other place says all of it; otherwise Merge carries the missing details there.
2. **Merge**: the same idea in two lines or two files becomes one; elsewhere a one-line link. Two skills doing the same job: one skill.
3. **Move down a rung**, from read often to read on demand:
   - procedure in several steps → a skill (its description is the only cost at start);
   - list that keeps growing (invoices, applications, posts) → `ref/<List>.md`, one dated line per entry, never `PROGRESS.md` ([place.md](place.md) row 9);
   - long and read now and then → `ref/<name>.md` or `references/`, plus one line saying when to read it;
   - only for some files → `.claude/rules/<name>.md` with `paths:`;
   - must happen every time, no exception → a hook (the rule can then shrink to one line);
   - detail inside `SKILL.md` → its `references/`.
4. **Split by level**: each line to the level it is true for; projects found in step 1, never ask where they are. Global `CLAUDE.md`: only what is true for every project, personal ones too (client rules are not: a personal app has no client). One project → its `CLAUDE.md`. A whole kind of work (all clients) → that folder's `CLAUDE.md`, as plain text: never `@AGENTS.md` there, never a family `AGENTS.md` (Codex reads none above the git root; Claude may skip an import from above the folder it started in). When they use Codex: copy the family rules into the `AGENTS.md` of every project of that family, created if missing, also in projects that never had one (the audit lists them) ([memory.md](memory.md) step 4). Where we are → `PROGRESS.md`. Use the questions of [place.md](place.md). A list moved to `ref/`: `INDEX.md` names it, and the global `CLAUDE.md` gets the line on lists of [memory.md](memory.md) step 4 (without it, a new conversation elsewhere skips the entry).
5. **Shorten last**: same meaning, fewer words. Never drop a reason ("because…") or a number to save bytes.

## Skills
- A task seen twice: offer a skill. Two skills overlapping: merge. A skill never used: offer to remove it (one list).
- Description: what it does and when to use it, under its alarm; everything else in the body.
- `SKILL.md` over its alarm: one file per branch or topic in `references/`, `SKILL.md` keeps the routing table.

## Guardrails
- **Third-party skills and plugins are never edited**: an update overwrites them. `audit.py --config` lists them. Too heavy or unused: offer to disable or uninstall, nothing else.
- `settings.json` (guards, permissions): only after a yes, lines shown first. Guards: offered once at the end ([hooks.md](hooks.md)), not an extra item in the plan.
- One plan, one yes: start tokens before, then a table "file → size before → what goes where". Deletions: one list, to the Trash.
- Re-read each file right before writing it; change only your lines (another conversation may be writing).
- One file at a time; audit again after each.

## After: prove nothing was lost
- **Removed list**: every line not kept anywhere, shown to the person with the reason ("Claude finds it in package.json"). Nothing disappears silently.
- For each moved fact: `grep -rn "<key words>"` finds it in its new place.
- A rule moved to a file Claude loads later: check it is still read when needed (new conversation in that folder, ask about the rule; or `claude -p "what does your memory say about X?"` from there).
- Audit again: sizes and tokens "after"; every "to fix" line fixed (a project without `AGENTS.md` copy: create it); "for info" lines may stay. In Claude Code, `/context` in a new conversation shows what fills the context, before and after.
- [Walk test](walk-test.md) on the projects touched (3 at most): small notes can still lose a newcomer.
- Report: one table per file (size before → after, where each block went), then the removed list.
