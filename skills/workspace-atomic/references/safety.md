# Safety

## Never moved (the script refuses)
- `~/Library` (except folders inside iCloud Drive), `~/Applications`, `/Applications`, `/System`, the Trash, hidden folders.
- Libraries: `*.photoslibrary`, `Music`, `Movies` and `Pictures` roots, Mail data, `*.localized` bundles.
- Cloud roots themselves (iCloud Drive, Dropbox, Google Drive, OneDrive). Inside iCloud Drive a folder may move; inside the others nothing moves in this version.
- Folders shared with other people: macOS marks them (`kMDItemIsShared`), and folders shared on the network (File Sharing) are listed by `sharing -l`. The script refuses the shared folder, anything inside it, and any folder that contains one. Moving them breaks the share or the other person's links.
- The folder Claude is working in, or one around it: moving it breaks the conversation. Start Claude from the home folder.
- Folders an app reads at a fixed place: `Zoom`, `Microsoft User Data`, `Outlook Files`, `Adobe`, `Calibre Library`, `Zotero`, `Creative Cloud Files`, virtual machines, `miniconda3`… (list in `migrate.py`, `APP_FOLDERS`).
- Folders named like personal papers (health, identity, passport, bank, taxes, payslips, divorce, passwords; French, English, Spanish words): left alone and listed with the reason, even if asked to "tidy everything". The person can move them later by hand.

## Moved only after a yes for that folder (`confirmed` in plan.json)
- A folder that contains private-looking files or subfolders (a client folder with an RIB, an `Admin` folder with tax papers inside). Name the items, ask.
- A folder with the name of an installed app (`Figma`, `Notion`…): the app may use it.

## What a move changes (told to the person before the yes)
- Leaving iCloud Drive: the folder is no longer on the iPhone or other Macs.
- Files only in iCloud ("Optimize Mac Storage"): the move downloads them first. Needs internet and space; the script refuses when space is short.
- Things that remember a full path break: Python virtual environments and conda environments (rebuild after), an Obsidian vault (open it again from the new place), git worktrees (`git worktree repair` after). Symbolic links (also inside Claude's config folder) and Claude's history are moved by the script.
- Files that name an old place are listed, never edited by the script: shell startup files (`.zshrc`…), `.gitconfig`, login items (`~/Library/LaunchAgents`), Claude's `settings.json` and global `CLAUDE.md`. Update each after a yes.
- Claude's per-folder settings (`.claude.json`: trust, allowed tools, MCP servers added for that folder only) are not moved: Claude writes that file all the time, even during the tidy. Trust is asked again; such MCP servers must be added again.

## Reading
- Scan reads names, sizes and dates. Open a file only to understand what a folder is (README, first lines of a document), never a file that looks private.
- Never print secrets (`.env`, keys, passwords) even if seen.

## macOS permission prompts
Reading Desktop, Documents, Downloads or iCloud Drive from a terminal can make macOS ask: "<app> would like to access files in your Documents folder". Tell the person before the scan: click **Allow** (or **OK**). If they clicked "Don't Allow": System Settings → Privacy & Security → Files & Folders → the terminal or app running Claude → switch on the folder.
Sources: Apple, "Allow apps to use your Documents folder" (support.apple.com/guide/mac-help/mchl1ffddf58); Apple Developer Forums thread 126430. Read 14/12/2026.

## Undo
Every `apply` writes a journal (JSON) before the first move and after each step, including links and Claude history. `migrate.py undo <journal>` puts everything back in reverse order, refuses when the original place is taken again, and handles a move interrupted halfway (state `moving`). `apply` stops at the first failed move; links and history follow only the moves that happened. Links are repointed in one step (never a moment without the link).
`keep <files>` copies notes before they change (tidy journal, else `~/.workspace-atomic/journal-kept-<date>.json`); undo puts them back and sends the version changed since to the Trash.
`wikilinks --yes` copies every note it changes to `<folder>/.context-ladder/wikilinks-<date>/` and writes a journal; undo restores them, except a note edited since (left as is, original kept).
