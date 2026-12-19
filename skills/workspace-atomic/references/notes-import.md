# Import notes from Obsidian or Notion

When the person kept notes about their projects in Obsidian, Notion or another notes app, bring them next to the work, so Claude reads them from the project folder.

- **Obsidian (Markdown files)**: a second plan, moves only, same rules as a tidy ([tidy.md](tidy.md), macOS). A note file can replace a symbolic link that points to it; undo puts the link back), then convert links: `python3 scripts/migrate.py wikilinks <folder>` (dry run), then the same with `--yes` (originals kept, journal given).
- **Notion**: the person exports the pages as Markdown with Notion's own export, then the files are placed like any other note. Nothing in Notion is changed or deleted.
- **Other apps** (Apple Notes, Word, Google Docs): copy only the lines Claude needs (decisions, open tasks) into `CLAUDE.md` and `PROGRESS.md`; the originals stay.
- After an import: one note = one place. If the person keeps using the notes app, say which side is the truth.
- `wikilinks` works on any system (it only rewrites links, originals backed up).
