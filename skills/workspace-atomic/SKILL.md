---
name: workspace-atomic
description: Keeps what your AI reads short and in its place - memory per project, save, audit, files grown too big, same rules in Codex, Gemini, Copilot, ChatGPT or Perplexity; tidies work folders on a Mac. Use to get started with Claude, note, log or remember anything ("note it": an application sent, a decision), when Claude forgets or reads too much, to place a rule, or leave Obsidian or Notion.
---

# workspace-atomic

Each piece of information on the cheapest rung: Claude climbs only the rungs it needs.
For the person: a drawer per project, with an index card on top that Claude reads first.

## Rules that never bend
1. **Language and register** (tu/vous, du/Sie) of their last message for all they read, folder names included. File names stay: `CLAUDE.md`, `PROGRESS.md`, `CLAUDE.local.md`, `INDEX.md`, `ref/`.
2. **Plain words**, an analogy first, unless they are technical.
3. **One plan, one yes** before creating, changing or moving anything; asking to remember or save is already the yes. Removals go to the Trash.
4. **Folders move only on macOS, only through `scripts/migrate.py`** (journal, undo), never shared folders, libraries, app folders, cloud roots or personal papers ([references/safety.md](references/safety.md)).
5. **A team's files are not theirs alone**: in a shared project, personal notes go to `CLAUDE.local.md`; the team's `CLAUDE.md` and `.gitignore` stay untouched unless the team agreed.
6. **No secrets in notes** (keys, passwords, bank details): say where they belong instead (password manager, keychain) and write at most "Wi-Fi password: in the password manager".
7. **Lost or tired person** ("I don't get it", "forget it"): stop, say in one line what changed (often nothing), offer the smallest step (one project) or leave it.
8. **Writing a note**: in that file, merge repeated lines and remove what is outdated in the same write (asking to note is the yes), then say so in one line. **Version online, store state, release date: `PROGRESS.md` only** (team project: `CLAUDE.local.md`); a number found in `CLAUDE.md` is replaced by "see `PROGRESS.md`", never updated there.
9. **Copy first**: before rewriting, cleaning or moving lines out of a note that already exists (global `CLAUDE.md` included, outside git), `python3 scripts/migrate.py keep <files>`; give the journal it prints (`migrate.py undo <journal>` puts them back). Adding one line needs no copy.
10. **Audit last**: when the work is done, run the audit again; fix every "to fix" line (none left = done); "for info" lines may stay, one short sentence for all of them.

## First: look, then propose
- Unless the request says it, look before asking (read only): folders they name or `ls ~ ~/Desktop ~/Documents`, iCloud Drive (`~/Library/Mobile Documents/com~apple~CloudDocs`), OneDrive or Google Drive, `git log --format=%an | sort -u` in code, an `AGENTS.md`.
- Loose notes written for an AI (`notes pour claude.txt`, `prompts.md`, `ai.txt`): read them; their lines go into the memory files (the original stays; say so).
- Then one yes/no proposal: "I see your 12 client folders on the Desktop and one team project. I suggest a memory card in each, nothing moves. OK?" Open question only if looking showed nothing.
- Company computer (OneDrive, IT rules): never tidy. Not a Mac and they ask to tidy: say in one line that moving folders works only on a Mac for now, offer memory in place (works everywhere); never move folders by hand.
- Notes in a synced folder (OneDrive, Google Drive, iCloud) sync too, on a company computer to the company: say so before the yes.
- No access to their folders (chat without files): write the memory files in the reply for them to save.
- **Python 3** runs the scripts (`python3 --version` once). Windows: read [references/windows.md](references/windows.md) first. Missing on a Mac: it offers the "command line developer tools", the person clicks **Install**; declined: memory files by hand from `templates/`, no audit.

## Branches
Read only the branch the request needs.

| Request | Branch |
|---|---|
| "Where do I start?", "help me get started", skill called with no request | **Welcome**: [references/welcome.md](references/welcome.md) |
| Another AI too (Codex, Gemini, Copilot, Cursor, ChatGPT, Perplexity...) | **Other AIs**: [references/ai-tools.md](references/ai-tools.md) |
| Remember, forgets, set up memory, files stay where they are (default, any system) | **Memory**: [references/memory.md](references/memory.md) |
| Project shared with a team (git with other authors) | Memory, § Team memory |
| "save", "we stop here" | Memory, § Save |
| "Where do I put this?", a rule to remember, an entry to log ("note it": an application, an invoice) | **Place**: [references/place.md](references/place.md); find the project yourself (`INDEX.md` or `find`), write the line there |
| "Check my notes", or the AI's own folder; Claude slow | **Audit**: `python3 scripts/audit.py <folder> --config ~/.claude`, once per place projects live (found by the look above), in plain words; slow: the global `CLAUDE.md` first, it is read everywhere; sizes against [references/zones.md](references/zones.md) |
| "Do my notes work?", Claude lost in a project, after a restructure | **Walk test**: [references/walk-test.md](references/walk-test.md), a newcomer with no memory must find its way |
| A file over its alarm, "make it lighter", clean up after an audit | **Restructure**: [references/restructure.md](references/restructure.md) |
| Mac, they ask to tidy, sort or regroup folders ("range", "organize"), even only 2; undo a tidy | **Tidy**: [references/tidy.md](references/tidy.md) |
| "Warn me when a file gets too long", "remind me...", "check by yourself", turn a guard on or off | **Guards**: [references/hooks.md](references/hooks.md), ready to use, off until their yes |
| Obsidian, Notion | **Import notes**: [references/notes-import.md](references/notes-import.md) |
