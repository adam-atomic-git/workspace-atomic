# Guards: checks that run by themselves

A guard is a small program Claude Code or Codex runs at a given moment (a "hook"), like a smoke detector: nobody has to think of it.
They ship with this skill in `scripts/guards.py`, tested, **all off**. Never write one by hand when a guard below does it.

| Guard | When | What it does |
|---|---|---|
| `size` | after a write | a file the AI reads is over its alarm ([zones.md](zones.md)): restructure before adding |
| `secret` | before a write | refuses, once, a new line that looks like a password or a key in a `.md` file |
| `rewrite` | before a write | refuses, once, a write that would erase a good part of a `CLAUDE.md`, `PROGRESS.md`, `INDEX.md`, `AGENTS.md` (their `.local` and `.override` versions too) or `GEMINI.md` |
| `old-notes` | conversation starts | the project's notes have not changed for 14 days: check they are still true |
| `save` | the AI finishes | 5 files changed since the notes were updated: update them |
| `monthly` | conversation starts | about once a month, offer the audit; nothing runs in the background |

## When to offer them
- They ask: "warn me when...", "remind me...", "every time...": the guard that matches, the others in one line.
- After an audit or a restructure, once: "Want a guard so this file doesn't grow back unnoticed?" A secret found in a note: `secret`.
- They use Codex on their projects too: the same guards there, § Codex.
- Not offered: an AI in § Other AIs, Claude without hooks (claude.ai, mobile): "ask me for an audit now and then" instead. Hooks of their own that already do it: say so, don't double them.

## Turn on
1. `python3 scripts/guards.py on <guards>` (`--config $CLAUDE_CONFIG_DIR` if they have one): changes nothing, prints the lines for `settings.json`.
2. In the reply: each guard in plain words first ("each time I write one of your memory files, a small program checks its size"), then the lines, then where they go. Wait for the yes, even if they asked for the guard: this is their settings file.
3. After the yes: same command with `--yes`. It copies the program to `~/.claude/hooks/workspace-atomic/`, keeps a dated copy of `settings.json`, adds its lines next to what is there. Refused by Claude Code's permissions: give them the command to run themselves, don't go around it.
4. Say how to stop it: "tell me to turn it off". It works from the next conversation.

Their own numbers, with `on`: `--global-alarm 6000`, `--file-alarm 8000`, `--days 30`, `--every 60`.
Doubt that it works on their computer: `python3 scripts/hook_check.py` tests every guard in a temp folder, never on their files.

## Codex
Same guards, same steps, with `--ai codex` on every command (`on`, `off`, `status`). Each AI is turned on by itself: a yes for Claude is not a yes for Codex. What changes:
- The lines go to `~/.codex/hooks.json` (`$CODEX_HOME` if set), the program to `~/.codex/hooks/workspace-atomic/`; `config.toml` is never touched.
- **Codex skips a new hook until the person approves it.** After the yes, tell them: open Codex, type `/hooks` (in the app: **Settings > Hooks**), read the lines, trust them. Never do it for them, never use `--dangerously-bypass-hook-trust`. Turning another guard on may ask again.
- You are Codex: its sandbox may refuse to write in `~/.codex`; ask for the approval, or give them the command to run.
- One Codex patch can hold several files: one bad line in a note holds back the whole patch, and the message names the note. A note moved with its content is not a loss.
- `rewrite`: the copy (`migrate.py keep`) is written outside the project, so Codex asks the person first.
- Test: `python3 scripts/hook_check.py --ai codex`.

## Other AIs
Gemini CLI, Antigravity, GitHub Copilot CLI and Cursor have hooks too, each in its own format: these guards do not speak it yet, so never paste their lines there. Offer instead: the audit now and then, from Claude or Codex; it reads the same notes whoever wrote them.

## Turn off, refresh
- Off: `guards.py off <guards>` (none = all), shown, yes, `--yes`. The program stays in its folder, asleep.
- `guards.py status`: what is on. "older than this skill": run the exact line it prints (same guards, so no new yes).
- "an earlier alarm": a hook written by an older version of this skill; offer to take its lines out of `settings.json`.

## When a guard speaks to you
- `secret`: put "in the password manager" in the note, tell the person without repeating the value. Try the same write again only when you know it is not a secret; in doubt, ask.
- `rewrite`: read the note again; a rewrite they asked for: copy first (`migrate.py keep`), then the same write passes.
- `save`: a few lines, or nothing if nothing changed for the next conversation.

## Limits, said plainly if they ask
- They see what the AI writes with its file tools, not a terminal command (`echo ... >> notes.md`), nor what the person types. The audit sees everything.
- Claude Code and Codex, on a Mac and on Windows ([windows.md](windows.md): read it before turning one on there).
