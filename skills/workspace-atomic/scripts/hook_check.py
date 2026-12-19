#!/usr/bin/env python3
"""Test a hook written from references/hooks.md, whatever its language, before it is plugged in.

  python3 hook_check.py size  [--global-alarm 4000] -- <command that runs the hook>
  python3 hook_check.py stale [--days 14]           -- <command that runs the hook>

Each case builds a fake home in a temp folder, sends the hook the JSON Claude Code would send on stdin
(HOME points to the fake home), and checks what comes back. Exit 0 = every case passed.
Standard library only. Never touches the real home folder.
"""
import json
import os
import subprocess
import sys
import tempfile
import time

ALARM = 6000  # every watched file but the global one (references/zones.md)


def write(path, size=0, text=None, age_days=0):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text if text is not None else "- a line of notes, nothing special here.\n" * (size // 41 + 1))
    if text is None:
        with open(path, "r+", encoding="utf-8") as f:
            f.truncate(size)
    if age_days:
        t = time.time() - age_days * 86400
        os.utime(path, (t, t))


def call(cmd, home, stdin):
    t = time.time()
    try:
        r = subprocess.run(cmd, input=stdin, capture_output=True, text=True, timeout=20, cwd=home,
                           env={**{k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"}, "HOME": home, "USERPROFILE": home})
    except subprocess.TimeoutExpired:
        return 124, "", "timeout", 20.0
    return r.returncode, r.stdout, r.stderr, time.time() - t


def said(out, err):
    """What Claude would see: plain stdout, additionalContext, a block reason, or stderr on exit 2."""
    text = out.strip()
    try:
        j = json.loads(text)
        text = " ".join(str(v) for v in ((j.get("hookSpecificOutput") or {}).get("additionalContext"),
                                          j.get("reason"), j.get("systemMessage")) if v)
    except (ValueError, AttributeError):
        pass
    return (text + " " + err.strip()).strip()


def size_cases(h, global_alarm):
    big = ALARM + 500
    c = []
    p = f"{h}/Projects/Shop/CLAUDE.md"
    c.append(("project CLAUDE.md over its alarm", lambda: write(p, big), p, str(big)))
    p2 = f"{h}/Projects/Blog/CLAUDE.md"
    c.append(("project CLAUDE.md under its alarm", lambda: write(p2, ALARM - 500), p2, None))
    g = f"{h}/.claude/CLAUDE.md"
    c.append(("global CLAUDE.md over the global alarm", lambda: write(g, global_alarm + 300), g, str(global_alarm + 300)))
    c.append(("global CLAUDE.md just under the global alarm", lambda: write(g, global_alarm - 200), g, None))
    n = f"{h}/Projects/Shop/notes.md"
    c.append(("a .md Claude does not load", lambda: write(n, big * 2), n, None))
    k = f"{h}/Projects/Blog/PROGRESS.md"
    hidden = "<!-- " + "old comment Claude never sees. " * 60 + "-->\n"
    c.append(("HTML comments not counted", lambda: write(k, text=hidden + "- task\n" * ((ALARM - 1500) // 7)), k, None))
    r = f"{h}/Projects/Shop/ref/pricing.md"
    c.append(("ref/ file over its alarm", lambda: write(r, big), r, str(big)))
    s = f"{h}/.claude/skills/my-skill/SKILL.md"
    c.append(("SKILL.md over its alarm", lambda: write(s, big), s, str(big)))
    t = f"{h}/.claude/plugins/cache/someone/skills/x/SKILL.md"
    c.append(("third-party plugin left alone", lambda: write(t, big), t, None))
    return [(name, prep, json.dumps({"hook_event_name": "PostToolUse", "tool_name": "Write", "cwd": h,
                                     "tool_input": {"file_path": path, "content": "..."}}), want)
            for name, prep, path, want in c]


def stale_cases(h, days):
    c = []
    a = f"{h}/Projects/Old"
    c.append(("PROGRESS.md older than the limit", lambda: write(f"{a}/PROGRESS.md", 200, age_days=days + 16), a, str(days + 16)))
    b = f"{h}/Projects/Fresh"
    c.append(("fresh PROGRESS.md", lambda: write(f"{b}/PROGRESS.md", 200, age_days=1), b, None))
    d = f"{h}/Projects/Deep"
    c.append(("old PROGRESS.md in a parent folder",
              lambda: (write(f"{d}/PROGRESS.md", 200, age_days=days + 30), os.makedirs(f"{d}/code/src", exist_ok=True)),
              f"{d}/code/src", str(days + 30)))
    e = f"{h}/Projects/Empty"
    c.append(("no PROGRESS.md anywhere", lambda: os.makedirs(e, exist_ok=True), e, None))
    return [(name, prep, json.dumps({"hook_event_name": "SessionStart", "source": "startup", "cwd": cwd,
                                     "session_id": "test"}), want)
            for name, prep, cwd, want in c]


def main(argv):
    if "--" not in argv or not argv or argv[0] not in ("size", "stale"):
        sys.exit(__doc__)
    kind, opts, cmd = argv[0], argv[1:argv.index("--")], argv[argv.index("--") + 1:]
    cmd = [os.path.abspath(a) if os.path.exists(a) else a for a in cmd]  # the hook runs from the fake home
    global_alarm = int(opts[opts.index("--global-alarm") + 1]) if "--global-alarm" in opts else 4000
    days = int(opts[opts.index("--days") + 1]) if "--days" in opts else 14
    fails = 0
    with tempfile.TemporaryDirectory() as h:
        h = os.path.realpath(h)
        cases = size_cases(h, global_alarm) if kind == "size" else stale_cases(h, days)
        cases.append(("broken input never blocks Claude", lambda: None, "not json {", None))
        for name, prep, stdin, want in cases:
            prep()
            code, out, err, secs = call(cmd, h, stdin)
            text = said(out, err)
            problems = []
            if want is None:
                if code != 0:
                    problems.append(f"exit {code}, expected 0")
                if text:
                    problems.append(f"expected silence, got: {text[:120]}")
            else:
                if code not in (0, 2):
                    problems.append(f"exit {code}, expected 0 (or 2 with stderr)")
                if want not in text:
                    problems.append(f"message should contain {want}, got: {text[:120] or '(nothing)'}")
                if len(text.encode()) > 1000:
                    problems.append(f"message {len(text.encode())} bytes, over 1000 (read by Claude each time)")
            if secs > 2:
                problems.append(f"took {secs:.1f} s, a hook must answer in under 2 s")
            fails += bool(problems)
            print(("FAIL " if problems else "ok   ") + name + ("".join("\n     - " + p for p in problems)))
    print(f"\n{len(cases) - fails}/{len(cases)} cases passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
