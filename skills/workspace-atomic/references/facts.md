# Dated facts (check again when they matter)

Source pages show no date: the date is when they were read.

| Fact | Source | Read |
|---|---|---|
| Aim for CLAUDE.md under 200 lines; longer = more context, followed less. This skill counts bytes instead, by how often a file is read ([zones.md](zones.md)). | code.claude.com/docs/en/memory | 13/12/2026 |
| `@imports` in CLAUDE.md still load the imported content (no saving). | code.claude.com/docs/en/memory | 13/12/2026 |
| HTML block comments in CLAUDE.md are removed before Claude sees them (0 tokens). | code.claude.com/docs/en/memory | 13/12/2026 |
| `.claude/rules/*.md` with `paths:` load only when Claude reads or writes a matching file. | code.claude.com/docs/en/memory | 13/12/2026 |
| A CLAUDE.md in a parent folder is loaded even outside the git repository. | local test, Claude Code 2.1.332 | 13/12/2026 |
| Edit/Write refuse to write through a symbolic link. | local test | 13/12/2026 |
| Hooks: `PostToolUse` speaks to Claude via JSON `hookSpecificOutput.additionalContext` (or exit 2 + stderr); `SessionStart` plain stdout enters the context; output capped at 10,000 characters; `"shell": "powershell"` runs a hook in PowerShell. | code.claude.com/docs/en/hooks | 24/12/2026 |
| `PreToolUse` refuses a write with `permissionDecision: "deny"`, its reason is shown to Claude; `Stop` sends Claude back to work with `decision: "block"` + `reason` (input `stop_hook_active` tells a second pass, at most 8 in a row); `SessionEnd` cannot speak to Claude: the "save" guard uses `Stop`. | code.claude.com/docs/en/hooks | 24/12/2026 |
| A plugin's folder (`CLAUDE_PLUGIN_ROOT`) changes when the plugin updates: the guards are copied to `~/.claude/hooks/`. | code.claude.com/docs/en/plugins-reference | 24/12/2026 |
| Claude Code asks before every write in a `.claude/` folder, even with an allow rule; `claude -p` cannot ask, so the write is refused. | local test, Claude Code 2.1.332 | 19/12/2026 |
| AGENTS.md is read only when no `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` exists in the working folder or above it (setting "Project instructions" can change this); otherwise import it with `@AGENTS.md`. | code.claude.com/docs/en/memory | 14/12/2026 |
| A project CLAUDE.md can be `./CLAUDE.md` or `./.claude/CLAUDE.md`. | code.claude.com/docs/en/memory | 14/12/2026 |
| `~/.claude.json` (or `$CLAUDE_CONFIG_DIR/.claude.json`) holds per-project state (trust, MCP servers), written by Claude itself; keyed by folder path (`projects`). | code.claude.com/docs/en/settings; key layout: local file | 14/12/2026 |
| `sharing -l` lists the folders shared on the network, one `path:` line each. | local test, macOS (Darwin 27.2) | 14/12/2026 |
| Auto memory: `~/.claude/projects/<project>/memory/MEMORY.md`, first 200 lines / 25 KB at start, local to the machine. Setting `autoMemoryEnabled`. | code.claude.com/docs/en/memory | 13/12/2026 |
| Auto memory is on by default in local sessions; one folder per git repository (subfolders and worktrees share it), else per project folder. Off: `autoMemoryEnabled: false` or `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`; `/memory` toggles it and lists memory files. Topic files beside MEMORY.md are read on demand. | code.claude.com/docs/en/memory | 14/12/2026 |
| A `CLAUDE.local.md` in a subfolder loads only when Claude reads or edits a file there; a git-ignored one exists only in its worktree. | code.claude.com/docs/en/memory | 14/12/2026 |
| Skill body under 500 lines; references one level deep. | agentskills.io/specification | 13/12/2026 |
| iCloud "Optimize Mac Storage" can evict files (no local data) even with free space. Keep `.git` out of iCloud. | eclecticlight.co, 09/12/2026 | 13/12/2026 |
| Claude Code files each conversation under `projects/<path>`, every character except A-Z a-z 0-9 replaced by `-`, real path (`/tmp` → `/private/tmp`). Moving the folder hides past conversations; moving that history folder too brings them back (`--continue` works). | local test, Claude Code 2.1.332 | 14/12/2026 |
| Above 200 characters the history folder name is cut at 200 and gets `-` + a hash of the real path (32-bit `h*31+c` over UTF-16 units, absolute value, base 36). A moved long folder keeps its conversations (`--continue` checked after apply and after undo). | local test, Claude Code 2.1.332 | 14/12/2026 |
| Moving an iCloud-only (dataless) file out of iCloud Drive with `rename` downloads it; content identical. | local test, macOS (Darwin 27.2) | 14/12/2026 |
| A folder shared in iCloud Drive carries the attribute `com.apple.metadata:kMDItemIsShared` (its subfolders do not). | local test, macOS (Darwin 27.2) | 14/12/2026 |
| A Python virtual environment writes its full path in its scripts (`bin/activate`, shebangs): a moved venv breaks. | local file `Human Design/code/.venv` | 14/12/2026 |
| Claude Code sets `CLAUDE_CODE_SESSION_ID` in its shell; the conversation's history is `projects/<folder>/<id>.jsonl`, whose lines carry `cwd`. Not documented: if missing, the check falls back to the shell's folder. | local test, Claude Code 2.1.332 | 14/12/2026 |
| `CLAUDE.local.md` at the project root: personal project notes, read after `CLAUDE.md`; not ignored by git on its own ("add it to your .gitignore"). | code.claude.com/docs/en/memory | 14/12/2026 |
| `.git/info/exclude` hides a file from git in this copy only (never committed). | local test, git | 14/12/2026 |
| Skill name + description are loaded at startup in every conversation (~100 tokens per skill); description max 1,024 characters; SKILL.md body under 5k tokens. | platform.claude.com/docs/en/agents-and-tools/agent-skills/overview | 14/12/2026 |
| Skills in claude.ai and the Claude apps (chat) run in an isolated sandbox: no access to the person's own folders. This skill needs Claude Code (or another surface with local files). | support.claude.com/en/articles/12512180, 12111783 | 14/12/2026 |
| macOS ships no working Python 3: `/usr/bin/python3` asks to install the Command Line Tools first. | developer.apple.com/forums/thread/703091; docs.python.org/3/using/mac.html | 14/12/2026 |
| Codex: `~/.codex/AGENTS.override.md`, else `AGENTS.md` (`CODEX_HOME` moves the folder); project files from the git root to the current folder; 32 KiB in all (`project_doc_max_bytes`). | learn.chatgpt.com/docs/agent-configuration/agents-md | 24/12/2026 |
| Google Antigravity: `~/.gemini/GEMINI.md`, `~/.gemini/AGENTS.md`, the same two in `~/.gemini/config/`, `config/rules/*.md`, all combined; project `AGENTS.md` or `GEMINI.md`. | antigravity.google/docs/rules | 24/12/2026 |
| Gemini CLI: replaced by Antigravity CLI on 18/06/2026 for the unpaid tier and Google One; reads `GEMINI.md`, other names through `context.fileName`; `@file` imports. | geminicli.com/docs/cli/gemini-md | 24/12/2026 |
| Copilot CLI: `~/.copilot/copilot-instructions.md`, `~/.copilot/instructions/**/*.instructions.md` (`COPILOT_HOME`); project `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.github/copilot-instructions.md`. | docs.github.com (Copilot CLI, custom instructions) | 24/12/2026 |
| Cursor: User Rules in the app (Customize → Rules); project `.cursor/rules/*.mdc` and `AGENTS.md`. Its docs now sit on docs.grok.com. | docs.grok.com/build/agents-window/rules | 24/12/2026 |
| Windsurf's docs lead to Devin Local: `~/.devin/global_rules.md`, `~/.devin/rules/*.md`; project `AGENTS.md`, `.devin/rules/*.md`. | docs.devin.ai/desktop/devin-local/customizations | 24/12/2026 |
| Mistral Vibe: `~/.vibe/AGENTS.md` (`VIBE_HOME`), every `AGENTS.md` up to the trusted folder. | docs.mistral.ai/vibe/code/cli/agents | 24/12/2026 |
| Perplexity: Project instructions up to 8,000 characters. | perplexity.ai/help-center, "What are Projects" | 24/12/2026 |
| ChatGPT: custom instructions 1,500 characters (Free, Go), 5,000 (Plus, Pro, Business, Enterprise, Edu); a project's instructions override them. | help.openai.com, articles 8096356 and 10169521 | 24/12/2026 |
| Gemini app: Gems become skills from November 2026 on personal Google accounts. | support.google.com/gemini/answer/15146780 | 24/12/2026 |
| Codex hooks: `~/.codex/hooks.json` (or `[hooks]` in `config.toml`: both are loaded, with a warning), `timeout` in seconds, on by default; same `hookSpecificOutput` and `decision: "block"` answers as Claude Code. A new or changed hook is skipped until trusted: `/hooks` in the CLI, **Settings > Hooks** in the app. | learn.chatgpt.com/docs/hooks | 25/12/2026 |
| Codex sends a file change as `tool_name: "apply_patch"`, the patch text in `tool_input.command`, paths relative to `cwd`, several files at once; the matcher `Write\|Edit` catches it. Guards seen working in a real conversation (all but `monthly`), hook lines given on the command line, trust screen not tried. | local test, Codex 0.177.4 | 25/12/2026 |
| Hooks of other AIs, own formats: Gemini CLI `~/.gemini/settings.json` (`BeforeTool`, milliseconds), Antigravity `~/.gemini/config/hooks.json`, Copilot CLI `~/.copilot/hooks/*.json` (`preToolUse`), Cursor `~/.cursor/hooks.json`. | geminicli.com/docs/hooks, antigravity.google/docs/hooks, docs.github.com (hooks configuration), docs.grok.com/build/agents-window/hooks | 25/12/2026 |
| Windows, Claude Code hooks: a `command` alone goes through Git Bash, or PowerShell when Git Bash is missing; with `args` too, the program starts directly and must be a real `.exe`. Git for Windows is optional. | code.claude.com/docs/en/hooks | 25/12/2026 |
| Windows, Codex hooks: the line goes through `cmd /C` or PowerShell, so it must be valid in both. | openai/codex source, rust-v0.180.0 | 25/12/2026 |
| Windows, Python: the "Python install manager" gives `python` and `py`; `python3` there only helps Mac and Linux habits and is not recommended. | docs.python.org/3/using/windows.html | 25/12/2026 |
| A hook whose Python program is missing exits with 2, read as a refusal: Claude Code could no longer write, Codex never stopped (1.5.0 guards, folder deleted). The start line now checks that the program is there. | local test, Claude Code 2.1.355, Codex 0.177.4 | 25/12/2026 |
