#!/usr/bin/env python3
"""Reference size-alarm hook (PostToolUse, Write|Edit), used only by the tests of hook_check.py."""
import json, os, re, sys

GLOBAL_ALARM, ALARM = 4000, 6000
NAMES = {"CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "PROGRESS.md", "SKILL.md", "INDEX.md"}
FOLDERS = ("/ref/", "/references/", "/.claude/rules/", "/.claude/agents/", "/.claude/commands/")

try:
    path = json.load(sys.stdin)["tool_input"]["file_path"]
    cdir = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    p = path.replace(os.sep, "/")
    if "/plugins/" in p or not p.endswith(".md"):
        sys.exit(0)
    if os.path.basename(p) not in NAMES and not any(f in p for f in FOLDERS):
        sys.exit(0)
    text = open(path, encoding="utf-8", errors="replace").read()
    size = len(re.sub(r"<!--.*?-->", "", text, flags=re.S).encode())
    alarm = GLOBAL_ALARM if os.path.realpath(path) == os.path.realpath(os.path.join(cdir, "CLAUDE.md")) else ALARM
    if size > alarm:
        msg = (f"{path} is now {size} bytes, over its alarm of {alarm}. Before adding more, restructure it "
               "(workspace-atomic, Restructure branch): remove, merge, move down a rung; shorten last.")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": msg}}))
except Exception:
    pass
sys.exit(0)
