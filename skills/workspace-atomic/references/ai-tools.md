# Other AIs: the same rules everywhere

Picture: the rules are one sheet on the fridge; each AI is shown the sheet, nobody recopies it.
Sources and dates: [facts.md](facts.md). These tools change often: a tool behaving otherwise, read its page again.

## 1. Which ones
- `python3 scripts/audit.py --config ~/.claude` lists the AIs that already have global rules on this computer (size, secrets, lines repeated). A folder without rules proves nothing: many apps leave one behind.
- ChatGPT, Perplexity and the Gemini app leave nothing to find: believe what the person says they use.
- Set up only the AIs they use.

## 2. AIs that read files
| AI | Rules for every project | Rules of one project |
|---|---|---|
| Claude Code | `~/.claude/CLAUDE.md` | `CLAUDE.md` |
| Codex | `~/.codex/AGENTS.md` (`AGENTS.override.md` wins) | `AGENTS.md`, from the git root down; 32 KiB in all |
| Gemini: Antigravity | `~/.gemini/GEMINI.md` or `AGENTS.md` | `AGENTS.md` or `GEMINI.md` |
| Gemini CLI | `~/.gemini/GEMINI.md` | `GEMINI.md` (`AGENTS.md` only if named in `context.fileName` of `~/.gemini/settings.json`) |
| GitHub Copilot CLI | `~/.copilot/copilot-instructions.md` | `AGENTS.md`, `CLAUDE.md`, `.github/copilot-instructions.md`, all added up |
| Cursor | in the app: Customize → Rules | `AGENTS.md`, `.cursor/rules/*.mdc` |
| Devin (ex-Windsurf) | `~/.devin/global_rules.md` | `AGENTS.md` |
| Mistral Vibe | `~/.vibe/AGENTS.md` | `AGENTS.md` |

**One project, several AIs**: `AGENTS.md` holds the shared rules and "read `PROGRESS.md` first, update it as soon as a task is finished or a decision is made"; `CLAUDE.md` = `@AGENTS.md` + Claude-only lines. An existing `CLAUDE.md`: copy first (`migrate.py keep`), then move the shared lines. For Gemini CLI, a `GEMINI.md` with the single line `@AGENTS.md`.
Codex reads nothing above the git root: family rules ([memory.md](memory.md) step 4).

**Rules for every project**: one real file, the others point to it.
- Mac, Linux: a link, `ln -s ~/.claude/CLAUDE.md ~/.codex/AGENTS.md`. Only when no rules file is there yet; one exists: `migrate.py keep` it, merge its lines into the real file, one yes, then the old file to the Trash and the link.
- Windows: links need special rights. Keep a copy, with a first line "Copy of `~/.claude/CLAUDE.md`: change that one first"; the audit counts repeated lines.
- A line only one AI can follow (a Claude skill, a hook) says so: "Claude only: …".

**Guards** (checks that run by themselves): Claude Code and Codex, [hooks.md](hooks.md).

**Check**: a new conversation in each AI: "What are my rules, and where are we on this project?" You cannot open the other AI: give the person this sentence.

## 3. Apps where rules are pasted
| App | Where | Limit |
|---|---|---|
| Perplexity | Project → Instructions | 8,000 characters |
| ChatGPT, one project | Project → Project settings → Instructions | not published |
| ChatGPT, everywhere | Settings → Personalization → custom instructions | 1,500 characters (Free, Go), 5,000 (paid) |
| Gemini app | a Gem → Instructions (personal accounts: Gems become skills from November 2026) | not published |

Write a **card** from the project's notes, for them to paste:
1. What the project is, for whom, the lasting rules and decisions with their reason, how to answer them (language, tone). Under 1,500 characters: it fits everywhere. Count: `python3 -c "import sys; print(len(sys.stdin.read()))"`.
2. Where we are: one dated line only; it goes stale first. Long documents: say which files to add to the app's project instead.
3. Leave out secrets, file paths, commands, and names or details of clients: say in one line that the card goes to another company, and what you left out.
4. One code block, nothing else in it. Then where to paste it, click by click.
5. The card is not saved as a file (it would be a second copy to keep true). One line in the project's `CLAUDE.md`: "Card pasted in Perplexity on <date>: when a rule here changes, offer a new card."

These apps do not see the notes change, and nothing comes back from them: a decision made there is told to Claude ("note it: ...").
