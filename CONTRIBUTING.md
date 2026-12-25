# Contributing

Thanks for taking a look. Bug reports, small fixes and new cases for the audit are all welcome, and so is a first pull request.

## Find something to do

- Issues labeled [`good first issue`](https://github.com/adam-atomic-git/workspace-atomic/labels/good%20first%20issue) are small. Each one says which file to open and how to check the result.
- Leave a comment before you start, so two people don't do the same work.
- For anything bigger, open an issue first and describe what you want to change.

## Run it

You need Python 3.9 or newer, nothing to install:

```
git clone https://github.com/adam-atomic-git/workspace-atomic
cd workspace-atomic
python3 skills/workspace-atomic/scripts/audit.py path/to/your/projects
python3 skills/workspace-atomic/tests/test_scripts.py
```

The audit only reads. The tests work on a fake home folder in a temporary directory and take a minute or two.

To try your copy of the skill in Claude Code, start it with `claude --plugin-dir .` from this folder.

## Where things are

| Folder in `skills/workspace-atomic/` | What it holds |
|---|---|
| `SKILL.md` | The entry point Claude reads first |
| `references/` | Steps Claude opens when it needs them |
| `scripts/audit.py` | Checks the notes, changes nothing |
| `scripts/migrate.py` | Prepares notes, moves folders, undoes the moves |
| `scripts/guards.py` | The small checks Claude Code or Codex can run by itself |
| `templates/` | The notes a new project starts with |
| `tests/` | Tests of the scripts, also run online on Windows, macOS and Linux |

## Rules for the scripts

- Python standard library only, and it has to run on Python 3.9.
- Nothing is ever deleted, and every move must be undoable.
- Paths work on Windows too: spaces, accents and `\` included.
- Never put real notes, names or keys in a test. Make them up.

## Send a pull request

- One change per pull request.
- Add a test to `tests/test_scripts.py` that fails without your change.
- Leave the version number alone. It changes at release time.
- Code written with an AI is fine if you ran it and can explain it.

Your contribution is published under the [MIT license](LICENSE), like the rest of the project.
