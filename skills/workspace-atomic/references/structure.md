# Folder structure and plan format

## Layout
Names in the person's language. Example in French, root chosen by the person:
```
~/Projets/
  INDEX.md            one line per project: name, status, one-line purpose
  LISEZ-MOI.md        the guide written for the person
  Clients/            CLAUDE.md here (optional) = rules for every client
  Clients/<Client>/
  Produits/<Projet>/  own products (apps, sites, courses)
  Perso/<Projet>/     side projects
  _Archive/           finished or paused, kept as is
```
Only create the subfolders the person needs. One client or one project only: no subfolder at all.

Inside a project:
```
<Project>/
  CLAUDE.md     rules and decisions (short)
  PROGRESS.md   where we are + open tasks
  ref/          long documents, read on demand
  …the work itself, untouched (code/, documents, images)
```
Do not reorganize the inside of a project during a tidy: move whole folders only. Inside layout is a later, separate proposal.

## Naming
- Keep the person's own names for clients and projects. Fix only what breaks tools: slashes, leading/trailing spaces.
- `_Archive` starts with `_` so it sorts last.

## plan.json
```json
{
  "root": "/Users/marie/Projets",
  "moves": [
    {"from": "/Users/marie/Documents/site boulangerie", "to": "/Users/marie/Projets/Clients/Boulangerie Martin"},
    {"from": "/Users/marie/Desktop/mon appli", "to": "/Users/marie/Projets/Produits/Mon appli"}
  ],
  "confirmed": ["/Users/marie/Documents/Admin site"],
  "left_alone": [
    {"path": "/Users/marie/Documents/Impots 2025", "reason": "personal papers"}
  ]
}
```
- `confirmed`: folders the person said yes to after a question (private-looking items inside, or an app's name). Only add a path after that yes.
- A move can be a file. Special case for notes: a file may replace a symbolic link that points to it (`CLAUDE.md` link in a code folder → the real note); undo puts the link back.

Rules checked by `migrate.py check`: absolute paths; source exists and is not a link; nothing protected or shared; destination inside `root`, free, not inside another destination; names compared like macOS does (case and accents); no source inside another; no destination inside a folder that moves; Claude not working inside a source; same disk (a move across disks would copy then delete: refused); enough space for iCloud downloads. Notes are printed for the person (see safety.md).
