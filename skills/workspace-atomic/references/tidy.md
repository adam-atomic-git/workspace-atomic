# Tidy: move scattered work folders into one root (macOS only)

Only when the person wants folders moved; memory alone needs none of this. Not on other systems (the script refuses) nor on a company computer.

## Steps
Copy this checklist and tick it as you go:
```
- [ ] 1. Ask: root folder name and where it lives
- [ ] 2. Scan (read only)
- [ ] 3. plan.json, check OK, then show the plan, one approval
- [ ] 4. Move (journal kept)
- [ ] 5. Memory files per project + INDEX.md
- [ ] 6. Explain the structure
- [ ] 7. Audit
```

**1. Ask.** One short message, in their language:
- Name of the root folder. Suggest the word for "Projects" in their language (`Projets`, `Proyectos`…). Accept anything short without slashes.
- It goes in the home folder (`~/<Name>`), not in Documents, Desktop or a cloud folder: often synced, and code or big files there cause sync conflicts (say why).
- Which kinds of work they have (clients, own products, side projects…). This sets the subfolders, see [structure.md](structure.md).
Never ask where Claude was started: the check finds it; if it refuses (Claude inside a folder that moves), the person restarts Claude from the home folder (`cd ~` then `claude`), then resume.

**2. Scan.** `python3 scripts/migrate.py scan --json` (prints the new folder it wrote into; put `plan.json` there, never in a shared place like `/tmp`).
Read only. It lists candidate folders in Desktop, Documents, Downloads, iCloud Drive and the home folder, with signals (code, git, office files, recent activity, sensitive words, protected). On macOS the system may ask for permission to read Desktop, Documents or Downloads: tell the person before, and which button to click (see [safety.md](safety.md)). Then look inside the unclear candidates yourself (file names, a README) before deciding. Never read file contents that look private. Loose notes for an AI (`notes pour claude.txt`): read them, their lines go into memory at step 5.

**3. Plan.** Questions about unclear folders first. Then write `plan.json` (format in [structure.md](structure.md)), run `python3 scripts/migrate.py check plan.json` and fix every error. Never show a plan the check has not passed (the yes would cover refused moves). Then show one simple table: current place → new place, plus a "left alone" list with reasons. Group by kind (Clients, Products…). When unsure whether something is work, ask instead of guessing.
Turn every `note:` of the check into one plain sentence under the table, so the yes is informed: what each note means for the person is in [safety.md](safety.md) § What a move changes (iPhone, download first, environments, Obsidian, worktrees, files naming the old place, trust asked again). Links and Claude history follow: one line, no detail.
An error "private-looking items" or "name of an installed app": ask about that folder alone; if the person says it is work, add its path to `confirmed` and check again.

**4. Move.** Before: ask the person to save and close apps with these files open (Word, Obsidian, VS Code…) and other Claude conversations working there. After the yes: `python3 scripts/migrate.py apply plan.json --yes`. The script stops at the first move that fails; links and history follow only the moves that really happened. Explain in plain words, then offer: undo all, or fix the cause and run a new plan with the remaining moves (new yes). Never retry by hand with `mv`. Give the journal path ("to undo everything: ask me to undo the tidy"). Lines "to do by hand" are for step 5.

**5. Memory.** First the "to do by hand" lines of step 4: rebuild environments, `git worktree repair`, update the files that name an old place (each one after a yes, the person's own settings). Then for each project: `python3 scripts/migrate.py init <project folder>` creates `CLAUDE.md` and `PROGRESS.md` from the templates (never overwrites, keeps `.claude/CLAUDE.md`, imports `AGENTS.md`). Fill them in the person's language: purpose, status, decisions, only what Claude cannot guess. Then write `<root>/INDEX.md`: one line per project, plus the global line on lists (memory.md step 4). Each note written by hand (`INDEX.md`, family `CLAUDE.md`, step 6 guide): `python3 scripts/migrate.py created <files>`, so undo removes it too.
Notes kept in Obsidian or Notion for these projects: [notes-import.md](notes-import.md).
Rules shared by a whole kind (all clients bill in euros): one short `CLAUDE.md` in that subfolder (`Clients/CLAUDE.md`), as in [memory.md](memory.md) step 4.
Then audit the person's own `~/.claude/CLAUDE.md` (`audit.py --config`) and restructure it if over its alarm ([restructure.md](restructure.md)).

**6. Explain.** Write a short guide at the root, in their language (e.g. `<root>/LISEZ-MOI.md` / `READ-ME.md`): the folders and what goes where, what CLAUDE.md and PROGRESS.md are (analogy: a drawer per client, with an index card on top that Claude reads first), the 4 habits of SKILL.md (memory in place, step 6), plus "new client = new folder in Clients".
Most important line: **start Claude inside the project folder**, or it never reads that project's memory; show how with their tool (terminal: `cd` then `claude`; an app: choose the folder at start). Sum it up in the chat in 5 lines.

**7. Audit.** `python3 scripts/audit.py <root>`; fix what it reports, then tell the person it is done and what changed.

## Undo
`python3 scripts/migrate.py undo <journal>` (moves: latest journal in `<root>/.context-ladder/`; notes: `<notes folder>/.context-ladder/journal-wikilinks-*.json`): dry run first, then `--yes` only after a yes. Asking to undo is not that yes: first tell what goes back where and what stays, in plain words, and wait. Puts every moved folder, link, Claude history, note copied by `keep` or rewritten note back; a note edited since is left as is and named. Notes the tidy created go to the Trash, empty folders it created are removed, and the root goes to the Trash with its journal when nothing else is in it: as before.
