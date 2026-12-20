# Where does a piece of information go?

Ask the questions in order. The first "yes" gives the place.

| # | Question | If yes | Why |
|---|---|---|---|
| 0 | Is it a password, key or bank detail? | Not in notes: password manager or keychain; at most "in the password manager" | Notes are read by Claude, copied, synced. |
| 1 | Can Claude guess it by reading the code or files? (language, file list, scripts in package.json) | Write nothing | It would cost tokens every time and add nothing. |
| 2 | Is it already written somewhere? (notes, `ref/`, a study or data file, auto memory `MEMORY.md`) | Edit it there; data and results stay in their file | A second copy always ends up contradicting the first. Elsewhere: a one-line link. |
| 3 | Must it happen every time, no exception? (never delete for real, no email without approval) | A hook | A script that blocks or checks: guaranteed, zero tokens. A sentence can be forgotten. |
| 4 | Is it a procedure in several steps? (publish a video, deploy a site) | A skill | Only its description is read at start; the rest when the task comes. |
| 5 | Is it true for all their projects, personal ones included, and short? ("answer in French", "never send an email without asking") | Global `~/.claude/CLAUDE.md` | Read in every conversation, everywhere: the most expensive place, keep it tiny. |
| 6 | Is it true for every project of one kind? ("every client approves before launch", "invoices through Stripe": not for a personal app) | `CLAUDE.md` of that family folder (`Clients/CLAUDE.md`); no family folder: create one only with their yes, else the global | Read only when Claude works in that family. Create it for a real rule only, never an empty one. |
| 7 | Is it true for this whole project, and short? ("this client pays in euros") | The project's `CLAUDE.md` | Read in every conversation on this project. |
| 8 | Does it concern some files only? (a rule for `.swift` files, for the `api/` folder) | `.claude/rules/<name>.md` with `paths:` | Read only when Claude touches those files. |
| 9 | Is it a list that keeps growing? (applications sent, invoices, posts published) | `ref/<List>.md`, one dated line per entry | `PROGRESS.md` is read at every start and must stay short. |
| 10 | Is it "where we are" or an open task? | `PROGRESS.md` | Open tasks only; finished = removed. |
| 11 | Is it long and read now and then? (style guide, prices, product sheet) | `ref/<name>.md` + one line in `CLAUDE.md` saying when to read it | Sleeps until needed. |

Same rule in two places (two clients, three projects): move it up one level, to the family or the global file, and remove the copies.
Then write it there right away (the person asked for it to be remembered) and say where in one sentence.
Personal is no reason to skip: these notes are theirs. Only row 0 stays out.
A list may live in another project: find it (`INDEX.md`, or `grep -rl` in the projects folder) and write there, even if Claude was started elsewhere.
None of the above: it probably does not need to be written. Ask the person.
