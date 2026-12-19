# Hooks: two alarms that work alone

A hook is a small program Claude Code runs by itself at a given moment, like a smoke detector: nobody has to think of it.
No hook ships with this skill: Claude writes it on the person's computer, tests it, shows the line it will add, then waits for the yes.

## When to offer it
- After an audit or a restructure, once: "Want an alarm so this file doesn't grow back unnoticed?"
- When they ask: "warn me when...", "remind me...", "every time...".
- Not offered: Claude without hooks (claude.ai, Cowork, mobile): say "run the audit now and then" instead. Already have hooks of their own: read them first, add ours next to them, never replace one.

## The two hooks
**1. Size alarm**: after Claude writes a file it reads at start, say so if the file went over its alarm.
- Event `PostToolUse`, matcher `Write|Edit`. Input on stdin: JSON, path in `tool_input.file_path`.
- Watched: `.md` files named `CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md`, `PROGRESS.md`, `SKILL.md`, `INDEX.md`, or inside `ref/`, `references/`, `.claude/rules/`, `.claude/agents/`, `.claude/commands/`. Never a path containing `/plugins/` (third party, overwritten on update).
- Size in bytes, HTML comments `<!-- -->` removed. Alarm from [zones.md](zones.md): the global file (`$CLAUDE_CONFIG_DIR/CLAUDE.md`, else `~/.claude/CLAUDE.md`) has its own, the rest 6000. The person's own alarm wins if they set one.
- Over: one message to Claude, with the path, the size and the alarm, and "restructure it (workspace-atomic, Restructure branch) before adding more". Output as JSON so Claude reads it: `{"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "..."}}`.

**2. Old notes**: at the start of a conversation, say if `PROGRESS.md` hasn't changed for a long time.
- Event `SessionStart`, matcher `startup`. Input: JSON, folder in `cwd`.
- Look for `PROGRESS.md` in `cwd`, then each parent folder, stop at the home folder; first one found only.
- Older than 14 days (file date): one line with the path and the number of days, "check with the person that it is still true before relying on it". Plain stdout is enough here.

**Both**: silent and exit 0 when there is nothing to say or the input is broken (a hook must never block work); under 2 seconds; message under 1000 bytes (read by Claude each time it fires, [zones.md](zones.md)).

## Steps
Asking for the alarm is the yes for writing and testing the hook files: they do nothing until plugged in. `settings.json` needs its own yes (step 5). Claude Code asks permission before writing in `~/.claude`: normal, say so in one line.
1. Language: `python3 --version` works → Python. Otherwise bash on a Mac or Linux, PowerShell on Windows (`"shell": "powershell"` in the hook entry). Same behavior whatever the language.
2. Write each hook in `~/.claude/hooks/` (`size-alarm.py`, `old-notes.py`), alarms as named numbers at the top so the person can change them.
3. Test, before anything is plugged in:
   `python3 <skill>/scripts/hook_check.py size -- python3 ~/.claude/hooks/size-alarm.py`
   `python3 <skill>/scripts/hook_check.py stale -- python3 ~/.claude/hooks/old-notes.py`
   (bash: `-- bash <file>`; a different global alarm: `--global-alarm 6000`; a different age: `--days 30`). It runs in a temp folder, never on their files. Every case must pass.
4. Break a copy once on purpose (alarm ×10) in the temp folder, run the test on it: it must fail. Trash the copy. A test never seen failing proves nothing.
5. Paste the exact lines for `~/.claude/settings.json` in the reply (not just a file path), in plain words first ("each time I write one of your memory files, a small program checks its size"):
   ```json
   {"hooks": {
     "PostToolUse": [{"matcher": "Write|Edit", "hooks": [{"type": "command", "command": "python3 \"$HOME/.claude/hooks/size-alarm.py\"", "timeout": 10}]}],
     "SessionStart": [{"matcher": "startup", "hooks": [{"type": "command", "command": "python3 \"$HOME/.claude/hooks/old-notes.py\"", "timeout": 10}]}]
   }}
   ```
   Wait for the yes. Then copy `settings.json` to `settings.json.bak`, add the entries next to what is there (never overwrite other keys or hooks), check it is still valid JSON.
6. Live check: new conversation (hooks load at start), write a test file over its alarm in a scratch folder, see the alarm come back; move the test file to the Trash.
7. Tell them how to stop it: remove the two entries from `settings.json` (or restore the `.bak`); the hook files can stay.

## Windows (written, not yet tested on a PC)
Same spec. PowerShell: `$in = [Console]::In.ReadToEnd() | ConvertFrom-Json`, size with `[Text.Encoding]::UTF8.GetByteCount(...)`, home `$env:USERPROFILE`. Test with `hook_check.py` if Python is there, otherwise by hand with the same cases. Say plainly it has not been tried on a PC yet.
