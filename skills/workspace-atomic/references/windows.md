# On a Windows PC

- **Commands**: type `python` where this skill says `python3` (or `py`). On Windows `python3` may only open the Microsoft Store.
- **No Python**: with their yes, `winget install 9NQ7512CXL7T -e --accept-package-agreements --disable-interactivity` (the official Python install manager), or they install "Python install manager" from the Microsoft Store or python.org. New terminal, then `python --version`. Still the Store: Start menu, "Manage app execution aliases", turn on the Python lines of the install manager.
- **Declined, or not allowed on a company PC**: memory files by hand from `templates/`, no audit, no guards.
- **Works**: memory, audit, copies and undo of notes, notes from Obsidian or Notion, guards (Claude Code and Codex, with or without Git for Windows).
- **Mac only**: moving folders. `migrate.py` refuses it on a PC; never do it by hand. A note the undo takes away goes to `~/.workspace-atomic/replaced`, not to the Recycle Bin.
- **Guards**: they start the Python that turned them on, by its full path. Python moved, or their folder deleted: they stay silent and never block; `guards.py status` says so and prints the line that repairs them (deleted folder: ask which guards they want back). A read-only `settings.json`: nothing is changed, the person unticks "Read-only" in its properties.
- **Same rules for another AI**: a copy of the file, not a link ([ai-tools.md](ai-tools.md)).
- **How far it was tried**: real Claude Code and Codex on an online Windows, not yet on someone's own PC. Before turning guards on, `python scripts/hook_check.py` (`--ai codex`) tries them on this one.
