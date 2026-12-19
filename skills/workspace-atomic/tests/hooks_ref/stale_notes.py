#!/usr/bin/env python3
"""Reference stale-notes hook (SessionStart, startup), used only by the tests of hook_check.py."""
import json, os, sys, time

DAYS = 14
try:
    d = os.path.realpath(json.load(sys.stdin)["cwd"])
    home = os.path.realpath(os.path.expanduser("~"))
    while True:
        p = os.path.join(d, "PROGRESS.md")
        if os.path.isfile(p):
            age = int((time.time() - os.path.getmtime(p)) // 86400)
            if age > DAYS:
                print(f"{p} was last changed {age} days ago: check with the person that it is still true before relying on it.")
            break
        if d == home or os.path.dirname(d) == d:
            break
        d = os.path.dirname(d)
except Exception:
    pass
sys.exit(0)
