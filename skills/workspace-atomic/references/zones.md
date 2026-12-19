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

## Codex
- Global `~/.codex/AGENTS.override.md`, else `AGENTS.md`.
- Every `AGENTS.md` from the git root down to the current folder, read at start, closest wins; 32 KiB in total by default.
- Claude reads `AGENTS.md` only without a `CLAUDE.md`; a shared project: `CLAUDE.md` = `@AGENTS.md` + Claude-only lines, in the same folder.
- A family `AGENTS.md` above the git root is not read by Codex; an `@import` from outside the started folder may be skipped by Claude: family rules = plain text in the parent `CLAUDE.md`, copied into each `AGENTS.md` for Codex.

## The ladder
Climb only when the need is real.
1. `CLAUDE.md` + `PROGRESS.md` per project (or `CLAUDE.local.md`). Enough for most people.
2. `INDEX.md`, `ref/` for long documents, a `CLAUDE.md` per kind of work (`Clients/CLAUDE.md`), `.claude/rules/` with `paths:` for some files only.
3. Hooks for rules that must never break, regular `audit.py`, `AGENTS.md` for other AI tools.
