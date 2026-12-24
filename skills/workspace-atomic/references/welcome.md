# Welcome: the first time

For someone who does not know where to start. Goal: in one conversation, one project the AI remembers, and the person knows the one thing to do next. No lesson, no list of features.

## 1. Look (read only, before any question)
- Their projects: the look of `SKILL.md`. Their AI: `python3 scripts/audit.py --config ~/.claude` (or `$CLAUDE_CONFIG_DIR`): global rules, skills, other AIs.
- Already set up (several projects with `CLAUDE.md`)? Not a beginner: run the audit on their projects, say the 3 things worth fixing first, stop there.

## 2. Say what you saw, in 6 lines at most
- The picture: "Your AI starts each conversation with an empty head. I leave it two sheets in each project folder: `CLAUDE.md`, what never changes (what it is for, your rules), and `PROGRESS.md`, where we are. It reads them before answering."
- What you found, with their own names: folders that look like projects, size of the global rules, other AIs. Never the raw output of the audit.
- An error in the audit (secret in a note): say it first, with what to do; never print the secret.

## 3. One proposal, yes or no
- **One** project, the one worked on last or the one they named: "Shall I start with your yoga site? I create two small sheets in it, I move nothing." Everything step 4 will create is said here, with its place (the general sheet, the rules of another AI): the yes covers only what was said. The others wait for step 5.
- They named the project and asked for memory: that is the yes for its two sheets, create them without asking.
- No project at all: ask what they want to do with their AI, then offer a first folder for it.
- Nothing about hooks, `ref/`, `INDEX.md`, zones or tidying today.

## 4. Do it
1. The project: [memory.md](memory.md), steps 2 and 3. Fill the card from what you read; one question at most, after.
2. The global `CLAUDE.md`, if step 3 announced it (else offer it at the end): missing or empty, 3 lines (their language and tone, how they like answers if they said it, "read `PROGRESS.md` first, update it without being asked"). One exists: change nothing, over its alarm = say it for another day.
3. They use another AI: its line of [ai-tools.md](ai-tools.md), if step 3 announced it; else offer it at the end.
4. Run the audit on that project (rule 10).

## 5. End, 5 lines at most
- What was created, with the full path, and how to open it: plain text, they may change it.
- **Try it now**: open a new conversation *in that folder* and ask "where are we?".
- Next time: just work; Claude keeps `PROGRESS.md` up to date. Leaving in the middle of something: say "save".
- One next step, the most useful only: the second project, or the global rules to lighten.
