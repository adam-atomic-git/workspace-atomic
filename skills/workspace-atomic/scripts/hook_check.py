#!/usr/bin/env python3
"""Test the guards (guards.py) end to end before they are turned on for real.

  python3 hook_check.py [--guards FILE]     FILE: another copy of guards.py to test (default: the one next to this file)

Builds a fake home in a temp folder, turns the guards on there, then runs the exact commands written in its
settings.json with the JSON Claude Code would send. Exit 0 = every case passed. Standard library only.
Never touches the real home folder.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SECRET = "Password: " + "Tr0ub4dor" + "-xk29"
NOTE = "# Shop\n\n## Where we are\n- home page online\n- contact form sent to Lea\n\n## To do\n" + "".join(
    f"- [ ] task number {i} for the shop\n" for i in range(1, 9))


def write(path, text, age_days=0):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    if age_days:
        t = time.time() - age_days * 86400
        os.utime(path, (t, t))


class Fake:
    """A fake home with the guards on, and the events Claude Code would send."""

    def __init__(self, home, guards):
        self.home, self.config = home, f"{home}/.claude"
        self.shop = f"{home}/Projects/My shop"
        self.env = {**{k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"}, "HOME": home, "USERPROFILE": home}
        self.slow, self.n = 0, 0
        write(f"{self.shop}/PROGRESS.md", NOTE)
        write(f"{self.config}/settings.json", '{"model": "opus"}\n')
        r = subprocess.run([sys.executable, guards, "on", "--yes", "--config", self.config],
                           capture_output=True, text=True, env=self.env)
        if r.returncode:
            sys.exit("could not turn the guards on in the fake home:\n" + r.stdout + r.stderr)
        with open(f"{self.config}/settings.json", encoding="utf-8") as f:
            self.hooks = json.load(f)["hooks"]

    def send(self, event, raw=None, **fields):
        """What Claude would be told ('' = nothing). Raises on a hook that fails."""
        said = ""
        for group in self.hooks.get(event, []):
            for h in group["hooks"]:
                t = time.time()
                r = subprocess.run(h["command"], shell=True, capture_output=True, text=True, timeout=20, cwd=self.home, env=self.env,
                                   input=raw or json.dumps({"hook_event_name": event, "session_id": "s1", "cwd": self.shop, **fields}))
                self.slow = max(self.slow, time.time() - t)
                assert r.returncode == 0 and not r.stderr, f"exit {r.returncode}: {r.stderr[:200]}"
                if r.stdout.strip():
                    out = json.loads(r.stdout)
                    spec = out.get("hookSpecificOutput", {})
                    if event == "PreToolUse":
                        assert spec["permissionDecision"] == "deny"
                    said += spec.get("additionalContext") or spec.get("permissionDecisionReason") or out.get("reason") or ""
        assert len(said.encode()) <= 1000, f"message of {len(said.encode())} bytes, over 1000"
        return said

    def tool(self, event, path, content=None, old=None, new=None, **more):
        given = {"file_path": path, "content": content} if old is None else {"file_path": path, "old_string": old, "new_string": new}
        return self.send(event, tool_name="Write" if old is None else "Edit", tool_input=given, **more)

    def new_session(self):
        self.n += 1
        return f"session-{self.n}"


def must(text, *words):
    for w in words:
        assert w in text, f"should say \"{w}\", said: {text[:160] or '(nothing)'}"


def silent(text):
    assert not text, f"should stay silent, said: {text[:160]}"


def size(f):
    line = "- a line of notes, nothing special here\n"
    for path, big, small in ((f"{f.shop}/CLAUDE.md", 6500, 5500), (f"{f.config}/CLAUDE.md", 4300, 3800),
                             (f"{f.shop}/ref/prices.md", 6500, 5500)):
        write(path, line * (big // len(line)))
        must(f.tool("PostToolUse", path), "over its alarm", path)
        write(path, "<!-- " + "never seen by Claude " * 200 + "-->\n" + line * (small // len(line)))
        silent(f.tool("PostToolUse", path))
    for path in (f"{f.shop}/story.md", f"{f.config}/plugins/x/skills/y/SKILL.md"):
        write(path, line * 400)
        silent(f.tool("PostToolUse", path))


def secret(f):
    note = f"{f.shop}/PROGRESS.md"
    s = f.new_session()
    told = f.tool("PreToolUse", note, old="- home page online", new="- home page online\n- " + SECRET, session_id=s)
    must(told, "password or a key", "line 5")
    assert SECRET[10:] not in told, "the secret is repeated"
    for d, _, files in os.walk(f"{f.config}/hooks"):
        for name in files:
            assert SECRET[10:] not in open(os.path.join(d, name), encoding="utf-8").read(), f"the secret is kept in {name}"
    silent(f.tool("PreToolUse", note, old="- home page online", new="- home page online\n- " + SECRET, session_id=s))
    must(f.tool("PreToolUse", f"{f.config}/CLAUDE.md", "# Rules\n" + SECRET, session_id=s), "password or a key")
    silent(f.tool("PreToolUse", note, old="- home page online", new="- Password: in the password manager", session_id=s))
    silent(f.tool("PreToolUse", f"{f.shop}/config.py", SECRET, session_id=s))
    must(f.tool("PreToolUse", note, old="- home page online", new="- " + SECRET, session_id=s), "password or a key")  # a clean write came between
    must(f.tool("PreToolUse", f"{f.config}/projects/x/memory/MEMORY.md", SECRET, session_id=s), "password or a key")
    must(f.tool("PreToolUse", f"{f.shop}/notes/todo.md", SECRET, session_id=s), "password or a key")
    write(f"{f.shop}/ref/old.md", SECRET + "\n- a\n")  # already there: not this write's doing (the audit says it)
    silent(f.tool("PreToolUse", f"{f.shop}/ref/old.md", old="- a", new="- b", session_id=s))


def rewrite(f):
    note = f"{f.shop}/PROGRESS.md"
    s = f.new_session()
    short = "# Shop\n\n## Where we are\n- all new\n"
    must(f.tool("PreToolUse", note, short, session_id=s), "would be gone", "keep")
    silent(f.tool("PreToolUse", note, short + "- said a little differently\n", session_id=s))
    must(f.tool("PreToolUse", note, short, session_id=s), "would be gone")  # let through once, not for good
    silent(f.tool("PreToolUse", note, old="- home page online", new="- home page live", session_id=s))
    must(f.tool("PreToolUse", note, "", session_id=s), "would be gone")  # a clean write closes the door
    s = f.new_session()
    both = "# Shop\n" + SECRET + "\n"
    must(f.tool("PreToolUse", note, both, session_id=s), "password or a key", "would be gone")
    silent(f.tool("PreToolUse", note, both, session_id=s))  # two reasons, one refusal
    must(f.tool("PreToolUse", note, short, session_id=s), "would be gone")
    must(f.tool("PreToolUse", note, both, session_id=s), "password or a key")  # a reason not said yet
    s = f.new_session()
    silent(f.tool("PreToolUse", note, NOTE.replace("[ ]", "[x]"), session_id=s))
    silent(f.tool("PreToolUse", note, NOTE.replace("[ ]", "[x]").replace("shop\n", "shop (25/12)\n"), session_id=s))
    plus = f"{f.shop}/CLAUDE.md"
    write(plus, NOTE.replace("- [ ]", "+ [ ]"))
    silent(f.tool("PreToolUse", plus, NOTE.replace("- [ ]", "+ [x]"), session_id=s))
    section = "\n## Decisions\n" + "".join(f"- decision {i}\n" for i in range(10))
    write(plus, NOTE * 3 + section)
    must(f.tool("PreToolUse", plus, NOTE * 3 + "\n## Next\n", session_id=s), "would be gone")  # a new heading hides nothing
    write(plus, "# Shop\n- fact one\n- fact two\n- fact three\n")
    must(f.tool("PreToolUse", plus, "# Notes\n", session_id=f.new_session()), "would be gone")
    write(plus, "\n\n".join(f"{i} " + "a long paragraph about the shop " * 6 for i in range(4)))
    must(f.tool("PreToolUse", plus, "", session_id=f.new_session()), "would be gone")
    must(f.tool("PreToolUse", plus, "Short.", session_id=f.new_session()), "would be gone")
    os.remove(plus)
    silent(f.tool("PreToolUse", note, NOTE.replace("Where we are", "Where we are (25/12)").replace("online", "live").replace("sent", "given"),
                  session_id=s))
    silent(f.tool("PreToolUse", note, NOTE + "- [ ] one more\n", session_id=s))
    silent(f.tool("PreToolUse", note, old="- [ ] task number 1 for the shop\n", new="", session_id=s))
    silent(f.tool("PreToolUse", note, old="# Shop", new="# My shop", session_id=s))
    must(f.tool("PreToolUse", note, old=NOTE[NOTE.index("## To do"):], new="", session_id=s), "heading")
    done = NOTE.replace("[ ]", "[x]")
    write(note, done)
    silent(f.tool("PreToolUse", note, done[:done.index("- [x]")], session_id=s))
    write(note, NOTE)
    silent(f.tool("PreToolUse", f"{f.home}/Projects/New/PROGRESS.md", short, session_id=s))


def old_notes(f):
    silent(f.send("SessionStart", source="startup"))
    write(f"{f.home}/Projects/Old/PROGRESS.md", NOTE, age_days=40)
    os.makedirs(f"{f.home}/Projects/Old/code/src")
    must(f.send("SessionStart", cwd=f"{f.home}/Projects/Old/code/src"), "40 days ago")
    silent(f.send("SessionStart", cwd=f"{f.home}/Projects"))


def save(f):
    s = f.new_session()
    work = [f"{f.shop}/page{i}.html" for i in range(5)]
    for p in work[:4] + work[:4]:  # the same files twice: still four
        silent(f.tool("PostToolUse", p, session_id=s))
    silent(f.send("Stop", session_id=s, stop_hook_active=False))
    f.tool("PostToolUse", work[4], session_id=s)
    silent(f.send("Stop", session_id=s, stop_hook_active=True))
    must(f.send("Stop", session_id=s, stop_hook_active=False), "PROGRESS.md")
    silent(f.send("Stop", session_id=s, stop_hook_active=False))  # asked once
    s = f.new_session()
    for p in work:
        f.tool("PostToolUse", p, session_id=s)
    f.tool("PostToolUse", f"{f.shop}/PROGRESS.md", session_id=s)
    silent(f.send("Stop", session_id=s, stop_hook_active=False))  # already updated
    for p in work:
        f.tool("PostToolUse", p, session_id=s)
    write(f"{f.shop}/draft.md", NOTE, age_days=1)
    os.replace(f"{f.shop}/draft.md", f"{f.shop}/PROGRESS.md")  # updated by a terminal command, from an older draft
    silent(f.send("Stop", session_id=s, stop_hook_active=False))
    f.tool("PostToolUse", work[0], session_id=s)
    silent(f.send("Stop", session_id=s, stop_hook_active=False))  # the count starts again
    for i in range(6):
        f.tool("PostToolUse", f"{f.home}/loose/{i}.txt", session_id=s)
    silent(f.send("Stop", session_id=s, stop_hook_active=False))  # no project there


def monthly(f):
    silent(f.send("SessionStart"))  # just turned on
    write(f"{f.config}/hooks/workspace-atomic/state/monthly.json", json.dumps({"offered": time.time() - 31 * 86400}))
    must(f.send("SessionStart"), "check-up")
    silent(f.send("SessionStart"))


def broken_input(f):
    for event in f.hooks:
        for raw in ("not json {", "[]", "{}", json.dumps({"hook_event_name": event, "tool_input": None})):
            silent(f.send(event, raw=raw))


CASES = {"size": size, "secret": secret, "rewrite": rewrite, "old-notes": old_notes, "save": save, "monthly": monthly,
         "broken input never blocks Claude": broken_input}


def main(argv):
    guards = os.path.join(HERE, "guards.py")
    if argv[:1] == ["--guards"] and len(argv) == 2:
        guards = os.path.abspath(argv[1])
    elif argv:
        sys.exit(__doc__)
    fails = 0
    for name, case in CASES.items():
        home = os.path.realpath(tempfile.mkdtemp())
        try:
            f = Fake(home, guards)
            case(f)
            assert f.slow < 2, f"took {f.slow:.1f} s, a guard must answer in under 2 s"
            print(f"ok   {name}")
        except (AssertionError, KeyError, ValueError, subprocess.TimeoutExpired) as e:
            fails += 1
            print(f"FAIL {name}\n     - {e}")
        finally:
            shutil.rmtree(home, ignore_errors=True)
    print(f"\n{len(CASES) - fails}/{len(CASES)} guards passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
