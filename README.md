# workspace-atomic

A Claude Code plugin (one skill) that gives Claude a clear, short memory for each of your projects, wherever they live. On a Mac, it can also tidy scattered work folders into one folder of projects.

**English** · [Français](#français)

## What it does

It looks at your folders first (read only), then makes one proposal you answer with yes or no: for example, a memory card in each of your 12 client folders, nothing moved.

- **Memory in place** (any system): each project gets a `CLAUDE.md` (lasting rules) and a `PROGRESS.md` (what's open). Nothing moves.
- **Team project**: your own notes go to `CLAUDE.local.md`, kept out of git; the team's files stay untouched.
- **Tidy** (macOS only), described below.

### Tidy

1. Looks through Desktop, Documents, Downloads and iCloud Drive for folders that look like work.
2. Asks what to call your projects folder (default: `~/Projects`, or the word in your language).
3. Shows you one plan: what moves where, and what it leaves alone. Nothing happens before you say yes.
4. Moves the folders. Nothing is ever deleted, and every move is written to a journal, so you can undo it. Shortcuts (symbolic links) pointing into a moved folder and Claude's past conversations follow the folder. Settings that still name the old place (shell aliases, login items, Claude settings) are listed for you.
5. Gives each project a `CLAUDE.md` (lasting rules) and a `PROGRESS.md` (what's open), plus an `INDEX.md` at the root.
6. Explains the new layout in your language and checks everything with `audit.py`.

It never touches shared folders (found automatically), photo, music or mail libraries, folders apps rely on (Zoom, Adobe, Calibre…), `Library`, or anything that looks personal (health, ID papers, bank, taxes). A folder with personal papers inside moves only after you say yes for it. Before moving, it tells you what changes: a folder leaving iCloud Drive is no longer on your iPhone, and files kept only in iCloud get downloaded first.

## Install

As a Claude Code plugin:

```
/plugin marketplace add adam-atomic-git/workspace-atomic
/plugin install workspace-atomic@workspace-atomic-marketplace
```

Or copy the `skills/workspace-atomic` folder into `~/.claude/skills/`.

Then ask Claude: "remember this project" or "tidy my work folders".

## Commands

| Ask | What happens |
|---|---|
| remember, save | a `CLAUDE.md` and a `PROGRESS.md` per project, written right away |
| where does this go? | the cheapest place for a rule or a note, then writes it there |
| audit | checks sizes, duplicates, dead links, paths that no longer exist, projects never filled or named almost the same, and secrets, in your projects and in Claude's own config |
| restructure | brings a file over its size alarm back under it, without losing anything |
| walk test | sends an agent with no memory into a project: can it find where things stand in 3 notes? |
| warn me | Claude writes a small hook for your computer, tests it, and asks before turning it on |
| tidy | the tidy flow above (macOS) |
| undo | puts every moved folder back |

## Requirements

Claude Code (or a Claude app with access to your folders). Python 3, standard library only (on a Mac without it, macOS offers to install it: click Install). Tidy and undo need macOS; memory and audit work everywhere. On macOS, the first scan may ask for access to Desktop, Documents or Downloads: click Allow.

## Tests

`python3 skills/workspace-atomic/tests/test_scripts.py` runs every script on a fake home folder in a temporary directory.

---

## Français

Un skill Claude qui donne à Claude une mémoire courte et claire pour chacun de tes projets, où qu'ils soient. Sur Mac, il peut aussi ranger les dossiers de travail éparpillés dans un seul dossier de projets.

### Ce qu'il fait

Il regarde d'abord tes dossiers (sans rien toucher), puis te fait une seule proposition, à laquelle tu réponds oui ou non : par exemple, une fiche mémoire dans chacun de tes 12 dossiers clients, sans rien déplacer.

- **Mémoire sur place** (tout système) : chaque projet reçoit un `CLAUDE.md` (règles durables) et un `PROGRESS.md` (ce qui reste à faire). Rien ne bouge.
- **Projet d'équipe** : tes notes à toi vont dans `CLAUDE.local.md`, gardé hors de git ; les fichiers de l'équipe ne sont pas touchés.
- **Rangement** (Mac seulement), décrit ci-dessous.

#### Rangement

1. Cherche dans le Bureau, Documents, Téléchargements et iCloud Drive les dossiers qui ressemblent à du travail.
2. Te demande comment appeler le dossier des projets (par défaut `~/Projets`).
3. Te montre un seul plan : ce qui va où, et ce qu'il laisse en place. Rien ne bouge avant ton oui.
4. Déplace les dossiers. Rien n'est jamais supprimé, chaque déplacement est noté dans un journal pour pouvoir tout annuler. Les raccourcis (liens symboliques) vers un dossier déplacé et les anciennes conversations de Claude suivent le dossier. Les réglages qui nomment encore l'ancienne place (alias du terminal, éléments d'ouverture, réglages de Claude) te sont listés.
5. Donne à chaque projet un `CLAUDE.md` (règles durables) et un `PROGRESS.md` (ce qui reste à faire), plus un `INDEX.md` à la racine.
6. T'explique la nouvelle organisation dans ta langue et vérifie tout avec `audit.py`.

Il ne touche jamais aux dossiers partagés (repérés tout seul), aux bibliothèques photo, musique ou mail, aux dossiers dont une app a besoin (Zoom, Adobe, Calibre…), à `Library`, ni à ce qui a l'air personnel (santé, papiers d'identité, banque, impôts). Un dossier qui contient des papiers perso ne bouge qu'après ton oui pour lui. Avant de déplacer, il te dit ce qui change : un dossier qui sort d'iCloud Drive n'est plus sur ton iPhone, et les fichiers gardés seulement dans iCloud sont téléchargés d'abord.

### Installer

En plugin Claude Code :

```
/plugin marketplace add adam-atomic-git/workspace-atomic
/plugin install workspace-atomic@workspace-atomic-marketplace
```

Ou copier le dossier `skills/workspace-atomic` dans `~/.claude/skills/`.

Puis demander à Claude : « souviens-toi de ce projet » ou « range mes dossiers de travail ».

### Tests

`python3 skills/workspace-atomic/tests/test_scripts.py` fait tourner chaque script sur un faux dossier personnel, dans un dossier temporaire.

## License

MIT, see [LICENSE](LICENSE).
