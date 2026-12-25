# What the AI reads, when, and the alarm size

Cost of a file = its size × how often it is read. A hook adding 1 KB to every message costs more than a 6 KB global file read once per session.
Alarm = the size that triggers a restructure (remove, merge, move down a rung, split by level, shorten last). A ceiling, not a goal.
Sizes in bytes, 1 KB = 1000 bytes, HTML comments not counted (Claude never sees them). Single source of these numbers: `scripts/audit.py` uses them, a test checks they match.
Sources and dates: [facts.md](facts.md).

## Claude Code
| File | Loaded | Alarm |
|---|---|---|
| `~/.claude/CLAUDE.md` (global) | every session, every project | 4 KB |
| `CLAUDE.md`, `.claude/CLAUDE.md`, `CLAUDE.local.md` in the folder and above | every session | 6 KB |
| `CLAUDE.md` of a subfolder | when Claude touches a file in it | 6 KB |
| `@import` in a `CLAUDE.md` | with the importing file (saves nothing) | counts with it |
| `.claude/rules/*.md` without `paths:` | every session | 6 KB |
| `.claude/rules/*.md` with `paths:` | when Claude reads or writes a matching file | 6 KB |
| `MEMORY.md` (auto memory) | every session, first 200 lines or 25 KB | move to notes |
| Skill description (+ `when_to_use`) | every session | 400 characters |
| `SKILL.md` body, `commands/*.md` | when the skill is used | 6 KB |
| `references/` of a skill, `ref/` of a project | on demand | 6 KB (soft) |
| `agents/*.md` | in that subagent only | 6 KB |
| `output-styles/*.md` | at start | 2 KB |
| Output of a `SessionStart` / `UserPromptSubmit` hook | in context, each time it fires | 1 KB |
| `PROGRESS.md` | when `CLAUDE.md` says to read it | 6 KB |
| `settings.json`, `.mcp.json` | at start, not in context | - |

## Other AIs
Where each one reads its rules (Codex, Gemini, Copilot, Cursor, Devin, Vibe), and the apps where they are pasted: [ai-tools.md](ai-tools.md). Same alarm for the global rules of each: 4 KB in all.

## The ladder
Climb only when the need is real.
1. `CLAUDE.md` + `PROGRESS.md` per project (or `CLAUDE.local.md`). Enough for most people.
2. `INDEX.md`, `ref/` for long documents, a `CLAUDE.md` per kind of work (`Clients/CLAUDE.md`), `.claude/rules/` with `paths:` for some files only.
3. Guards ([hooks.md](hooks.md)) for what must never be forgotten, regular `audit.py`.
