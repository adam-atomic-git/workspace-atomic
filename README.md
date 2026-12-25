# workspace-atomic

A Claude Code plugin (one skill) that gives Claude a clear, short memory for each of your projects, wherever they live, and shares it with your other AIs. On a Mac, it can also tidy scattered work folders into one folder of projects.

**English** · [Français](#français)

![Asked "Where are we?", Claude can't tell without notes. With project notes it lists what is done and what is still open.](.github/before-after.png)

*Excerpts from real replies by Claude Sonnet 5.6 about a small demo project, with and without `CLAUDE.md` and `PROGRESS.md`.*

## Start here

[Install it](#install), then tell Claude:

> Help me get started with workspace-atomic

Claude looks at your projects and at its own folder without changing anything, tells you what it found, and offers to set up one project. You answer yes or no. Next time you open that project, ask "where are we?" and it knows.

## What it does

It looks at your folders first (read only), then makes one proposal you answer with yes or no: for example, a memory card in each of your 12 client folders, nothing moved.

- **Memory in place**: each project gets a `CLAUDE.md` (lasting rules) and a `PROGRESS.md` (what's open). Nothing moves.
  Claude updates `PROGRESS.md` as the work goes, without being asked.
- **The AI's own folder**: checks the global rules Claude reads in every project, and those of your other AIs (too long, repeated, a password left in them).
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

## Your other AIs

The skill runs in Claude Code and prepares the others from the same notes, so you write your rules once.

| AI | How it gets your rules |
|---|---|
| Codex, Gemini (Antigravity, Gemini CLI), GitHub Copilot CLI, Devin (formerly Windsurf), Mistral Vibe | They read a file: one shared `AGENTS.md` per project, and one set of global rules |
| Cursor | Reads the project's `AGENTS.md`; global rules are typed in the app |
| Perplexity, ChatGPT, Gemini app | Claude writes a short card within the app's limit and tells you where to paste it |

Ask: "I also use Codex and Perplexity on this project". The pasted card does not update itself: Claude notes where you pasted it and offers a new one when a rule changes.

## Install

As a Claude Code plugin:

```
/plugin marketplace add adam-atomic-git/workspace-atomic
/plugin install workspace-atomic@workspace-atomic-marketplace
```

Or copy the `skills/workspace-atomic` folder into `~/.claude/skills/`.

Then ask Claude: "help me get started with workspace-atomic".

## Commands

| Ask | What happens |
|---|---|
| help me get started | a look at your projects and your AI's folder, then a first project set up |
| I also use Codex, Gemini, Perplexity... | the same rules in each AI, from one source |
| remember, save | a `CLAUDE.md` and a `PROGRESS.md` per project, written right away |
| where does this go? | the cheapest place for a rule or a note, then writes it there |
| audit | checks sizes, duplicates, dead links, paths that no longer exist, projects never filled or named almost the same, and secrets, in your projects, in Claude's own config and in the global rules of your other AIs |
| restructure | brings a file over its size alarm back under it, without losing anything |
| walk test | sends an agent with no memory into a project: can it find where things stand in 3 notes? |
| warn me | turns on [guards](#guards) that watch your notes by themselves, after your yes |
| tidy | the tidy flow above (macOS) |
| undo | puts every moved folder back |

## Guards

Six small checks Claude Code or Codex can run by itself. They come with the skill, all off; you choose which ones to turn on, and Claude shows you the exact lines before adding them to its settings.

| Guard | What it does |
|---|---|
| `size` | tells Claude when a file it reads at every start grows too long |
| `secret` | stops a password or a key about to be written in a Markdown note (`.md`) |
| `rewrite` | stops a rewrite that would erase a good part of a note, so it is checked first |
| `old-notes` | says at the start when a project's notes have not changed for two weeks |
| `save` | reminds Claude to update the project's notes after real work |
| `monthly` | offers a check-up of your notes about once a month |

Ask: "turn on the guards". "Turn them off" takes the lines out again. They run on your computer and send nothing anywhere. They watch what Claude writes with its file tools, not what a terminal command writes. In Codex, say "turn on the guards in Codex", then approve them once in Codex (`/hooks`). Other AIs: not yet. Same guards on a Mac and on Windows.

## Requirements

Claude Code (or a Claude app with access to your folders). Python 3, standard library only (on a Mac without it, macOS offers to install it: click Install). Tidy and undo need macOS. Memory, audit and guards also work on Windows, with or without Git for Windows: every change is tested on an online Windows with the real Claude Code and Codex, not yet on someone's own PC. Without Python on Windows, install the "Python install manager" from the Microsoft Store or python.org. On Linux, only the scripts are tested. On macOS, the first scan may ask for access to Desktop, Documents or Downloads: click Allow.

## Tests

`python3 skills/workspace-atomic/tests/test_scripts.py` runs every script on a fake home folder in a temporary directory.

---

## Français

Un skill Claude Code qui donne à Claude une mémoire courte et claire pour chacun de tes projets, où qu'ils soient, et la partage avec tes autres IA. Sur Mac, il peut aussi ranger les dossiers de travail éparpillés dans un seul dossier de projets.

### Par où commencer

[Installe-le](#installer), puis dis à Claude :

> Aide-moi à démarrer avec workspace-atomic

Claude regarde tes projets et son propre dossier sans rien modifier, te dit ce qu'il a trouvé et te propose de préparer un projet. Tu réponds oui ou non. La prochaine fois que tu ouvres ce projet, demande « où on en est ? » : il le sait.

### Ce qu'il fait

Il regarde d'abord tes dossiers (sans rien toucher), puis te fait une seule proposition, à laquelle tu réponds oui ou non : par exemple, une fiche mémoire dans chacun de tes 12 dossiers clients, sans rien déplacer.

- **Mémoire sur place** : chaque projet reçoit un `CLAUDE.md` (règles durables) et un `PROGRESS.md` (ce qui reste à faire). Rien ne bouge.
  Claude met `PROGRESS.md` à jour au fil du travail, sans qu'on le lui demande.
- **Le dossier de l'IA** : il vérifie les règles générales que Claude lit dans tous tes projets, et celles de tes autres IA (trop longues, répétées, un mot de passe oublié dedans).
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

### Tes autres IA

Le skill tourne dans Claude Code et prépare les autres à partir des mêmes notes : tu écris tes règles une seule fois.

| IA | Comment elle reçoit tes règles |
|---|---|
| Codex, Gemini (Antigravity, Gemini CLI), GitHub Copilot CLI, Devin (ex-Windsurf), Mistral Vibe | Elles lisent un fichier : un `AGENTS.md` commun par projet, et une seule série de règles générales |
| Cursor | Lit l'`AGENTS.md` du projet ; les règles générales se tapent dans l'app |
| Perplexity, ChatGPT, app Gemini | Claude écrit une fiche courte, dans la limite de l'app, et te dit où la coller |

Demande : « j'utilise aussi Codex et Perplexity sur ce projet ». La fiche collée ne se met pas à jour toute seule : Claude note où tu l'as collée et t'en propose une nouvelle quand une règle change.

### Les gardiens

Six petits contrôles que Claude Code ou Codex peut lancer tout seul. Ils sont livrés avec le skill, tous éteints : tu choisis lesquels allumer, et Claude te montre les lignes exactes avant de les ajouter à ses réglages.

| Gardien | Ce qu'il fait |
|---|---|
| `size` | prévient Claude quand un fichier lu à chaque démarrage devient trop long |
| `secret` | arrête un mot de passe ou une clé sur le point d'être écrit dans une note Markdown (`.md`) |
| `rewrite` | arrête une réécriture qui effacerait une bonne partie d'une note, pour vérifier d'abord |
| `old-notes` | dit au démarrage quand les notes d'un projet n'ont pas bougé depuis deux semaines |
| `save` | rappelle à Claude de mettre à jour les notes du projet après un vrai travail |
| `monthly` | propose un contrôle de tes notes environ une fois par mois |

Demande : « allume les gardiens ». « Éteins-les » retire les lignes. Ils tournent sur ton ordinateur et n'envoient rien nulle part. Ils surveillent ce que Claude écrit avec ses outils de fichiers, pas ce qu'écrit une commande du terminal. Dans Codex : « allume les gardiens dans Codex », puis approuve-les une fois dans Codex (`/hooks`). Les autres IA : pas encore. Les mêmes gardiens sur Mac et sur Windows.

### Installer

En plugin Claude Code :

```
/plugin marketplace add adam-atomic-git/workspace-atomic
/plugin install workspace-atomic@workspace-atomic-marketplace
```

Ou copier le dossier `skills/workspace-atomic` dans `~/.claude/skills/`.

Puis dire à Claude : « aide-moi à démarrer avec workspace-atomic ».

Il faut Python 3 (sur un Mac qui ne l'a pas, macOS propose de l'installer : clique sur Installer). Le rangement et son annulation demandent un Mac. La mémoire, le contrôle et les gardiens marchent aussi sur Windows, avec ou sans Git pour Windows : chaque changement est testé sur un Windows en ligne, avec les vrais Claude Code et Codex, pas encore sur le PC de quelqu'un. Si ton PC n'a pas Python, installe « Python install manager » depuis le Microsoft Store ou python.org. Sur Linux, seuls les scripts sont testés.

### Tests

`python3 skills/workspace-atomic/tests/test_scripts.py` fait tourner chaque script sur un faux dossier personnel, dans un dossier temporaire.

## Contributing

Bug reports and first pull requests are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) explains how to run the scripts and the tests, and the [`good first issue`](https://github.com/adam-atomic-git/workspace-atomic/labels/good%20first%20issue) label lists small tasks to start with.

## License

MIT, see [LICENSE](LICENSE).
