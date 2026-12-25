#!/usr/bin/env python3
"""Test the guards (guards.py) end to end before they are turned on for real.

  python3 hook_check.py [--ai claude|codex] [--guards FILE] [--only CASE]
                                            FILE: another copy of guards.py to test (default: the one next to this file)

Builds a fake home in a temp folder, turns the guards on there, then runs the exact commands written in its
settings.json (Codex: hooks.json) with the JSON Claude Code or Codex would send. Exit 0 = every case passed. Standard library only.
Never touches the real home folder.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")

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
    """A fake home with the guards on, and the events the AI would send."""

    def __init__(self, home, guards, ai):
        self.home, self.ai, self.config = home, ai, f"{home}/.{ai}"
        self.rules = f"{self.config}/{'CLAUDE.md' if ai == 'claude' else 'AGENTS.md'}"
        settings = f"{self.config}/{'settings.json' if ai == 'claude' else 'hooks.json'}"
        self.shop = f"{home}/Projects/My shop"
        self.env = {**{k: v for k, v in os.environ.items() if k not in ("CLAUDE_CONFIG_DIR", "CODEX_HOME")}, "HOME": home, "USERPROFILE": home}
        self.slow, self.n, self.turn = 0, 0, False
        write(f"{self.shop}/PROGRESS.md", NOTE)
        write(settings, '{"model": "opus"}\n' if ai == "claude" else "{}")
        r = subprocess.run([sys.executable, guards, "on", "--yes", "--ai", ai, "--config", self.config],
                           capture_output=True, text=True, env=self.env)
        if r.returncode:
            sys.exit("could not turn the guards on in the fake home:\n" + r.stdout + r.stderr)
        with open(settings, encoding="utf-8") as f:
            self.hooks = json.load(f)["hooks"]

    def how(self, h):
        """Started as the AI does: Claude Code without a shell when there are "args"; Codex on Windows with cmd or PowerShell, in turn."""
        if "args" in h:
            return {"args": [h["command"], *h["args"]]}
        self.turn = not self.turn
        if os.name == "nt" and self.turn:
            return {"args": ["powershell", "-NoProfile", "-Command", h["command"]]}
        return {"args": h["command"], "shell": True}

    def send(self, event, raw=None, **fields):
        """What Claude would be told ('' = nothing). Raises on a hook that fails."""
        said = ""
        for group in self.hooks.get(event, []):
            for h in group["hooks"]:
                t = time.time()
                r = subprocess.run(**self.how(h), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20, cwd=self.home, env=self.env,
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

    def patch(self, event, *parts, **more):
        """Codex: one patch, maybe several files."""
        text = "\n".join(["*** Begin Patch", *parts, "*** End Patch"])
        return self.send(event, tool_name="apply_patch", tool_input={"command": text}, **more)

    def tool(self, event, path, content=None, old=None, new=None, **more):
        if self.ai == "codex":
            path = os.path.relpath(path, self.shop)  # as Codex writes them
            if old is None:
                return self.patch(event, f"*** Add File: {path}", *signed("+", content), **more)
            return self.patch(event, f"*** Update File: {path}", "@@", *signed("-", old), *signed("+", new), **more)
        given = {"file_path": path, "content": content} if old is None else {"file_path": path, "old_string": old, "new_string": new}
        return self.send(event, tool_name="Write" if old is None else "Edit", tool_input=given, **more)

    def new_session(self):
        self.n += 1
        return f"session-{self.n}"


def signed(sign, text):
    return [sign + x for x in (text or "").splitlines()]


def must(text, *words):
    for w in words:
        assert w.replace("\\", "/") in text.replace("\\", "/"), f"should say \"{w}\", said: {text[:160] or '(nothing)'}"


def silent(text):
    assert not text, f"should stay silent, said: {text[:160]}"


def size(f):
    line = "- a line of notes, nothing special here\n"
    for path, big, small in ((f"{f.shop}/CLAUDE.md", 6500, 5500), (f.rules, 4300, 3800),
                             (f"{f.shop}/ref/prices.md", 6500, 5500)):
        write(path, line * (big // len(line)))
        must(f.tool("PostToolUse", path), "over its alarm", path)
        write(path, "<!-- " + "never seen by Claude " * 200 + "-->\n" + line * (small // len(line)))
        silent(f.tool("PostToolUse", path))
    other = f"{f.config}/{'AGENTS.md' if f.ai == 'claude' else 'CLAUDE.md'}"  # not read by this AI in every project
    write(other, line * (5100 // len(line)))
    silent(f.tool("PostToolUse", other))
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
    must(f.tool("PreToolUse", f.rules, "# Rules\n" + SECRET, session_id=s), "password or a key")
    silent(f.tool("PreToolUse", note, old="- home page online", new="- Password: in the password manager", session_id=s))
    silent(f.tool("PreToolUse", f"{f.shop}/config.py", SECRET, session_id=s))
    must(f.tool("PreToolUse", note, old="- home page online", new="- " + SECRET, session_id=s), "password or a key")  # a clean write came between
    must(f.tool("PreToolUse", f"{f.config}/projects/x/memory/MEMORY.md", SECRET, session_id=s), "password or a key")
    must(f.tool("PreToolUse", f"{f.shop}/notes/todo.md", SECRET, session_id=s), "password or a key")
    theirs, mine = f"{f.config}/plugins/x/notes.md", f"{f.shop}/plugins/cart/notes.md"
    silent(f.tool("PreToolUse", theirs, SECRET, session_id=s))  # a plugin of the AI, not a note
    must(f.tool("PreToolUse", mine, SECRET, session_id=s), "password or a key")  # a project's own folder named plugins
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


def patches(f):
    """Codex only: several files in one patch, a note removed, moved, a hunk found by its heading."""
    note, s = f"{f.shop}/PROGRESS.md", f.new_session()
    both = ("*** Update File: PROGRESS.md", "@@ ## Where we are", " - home page online", "+- " + SECRET,
            "*** Add File: ref/box.md", "+# Box", "+" + SECRET, "*** Add File: page.html", "+" + SECRET)
    told = f.patch("PreToolUse", *both, session_id=s)
    must(told, "PROGRESS.md, line 5", "box.md, line 2")
    assert "page.html" not in told, "only notes are read"
    silent(f.patch("PreToolUse", *both, session_id=s))  # one refusal for the whole patch
    must(f.patch("PreToolUse", *both[:4], session_id=s), "line 5")
    must(f.patch("PreToolUse", *both, session_id=s), "box.md")  # a second note, not said yet
    silent(f.patch("PreToolUse", *both, session_id=s))
    s = f.new_session()
    must(f.patch("PreToolUse", "*** Delete File: PROGRESS.md", session_id=s), "would be gone")
    silent(f.patch("PreToolUse", "*** Delete File: PROGRESS.md", session_id=s))
    move = ("*** Update File: PROGRESS.md", "*** Move to: ref/shop.md", "@@")
    silent(f.patch("PreToolUse", *move, "-- home page online", "+- home page live", session_id=s))  # moved, not erased
    silent(f.patch("PreToolUse", *move, "*** Add File: PROGRESS.md", "+# Shop", "+- new page", session_id=s))
    must(f.patch("PreToolUse", *move, *signed("-", NOTE), "+# Shop", session_id=s), "PROGRESS.md: ", "would be gone")
    must(f.patch("PreToolUse", *move, "+" + SECRET, session_id=f.new_session()), "shop.md, line")
    write(f"{f.shop}/ref/old.md", SECRET + "\n- a\n")
    silent(f.patch("PreToolUse", "*** Update File: ref/old.md", "*** Move to: ref/new.md", "@@", "-- a", "+- b", session_id=s))
    write(f"{f.shop}/INDEX.md", NOTE.replace("shop", "index"))
    must(f.patch("PreToolUse", "*** Update File: ref/old.md", "*** Move to: INDEX.md", "@@", "-- a", "+- b", session_id=s), "would be gone")
    os.remove(f"{f.shop}/INDEX.md")
    gone = "*** Delete File: PROGRESS.md"  # moved by hand: written elsewhere by the same patch
    silent(f.patch("PreToolUse", "*** Add File: ref/shop.md", *signed("+", NOTE), gone, session_id=f.new_session()))
    silent(f.patch("PreToolUse", gone, "*** Add File: ref/shop.md", *signed("+", NOTE), session_id=f.new_session()))
    must(f.patch("PreToolUse", gone, "*** Add File: ref/shop.md", *signed("+", NOTE[:60]), session_id=f.new_session()), "would be gone")
    silent(f.patch("PreToolUse", "*** Delete File: ref/old.md", "*** Add File: ref/new.md", "+" + SECRET, session_id=f.new_session()))
    must(f.patch("PreToolUse", "*** Update File: ref/old.md", "@@", " - a", "*** Add File: ref/new.md", "+" + SECRET, session_id=f.new_session()), "new.md")
    write(f"{f.shop}/access.txt", SECRET + "\n- a\n")
    must(f.patch("PreToolUse", "*** Update File: access.txt", "*** Move to: access.md", "@@", "-- a", "+- b", session_id=f.new_session()), "access.md, line 1")
    curly = "".join(f"- the shop\u2019s page\u00a0{i}\n" for i in range(12))
    write(note, curly)  # Codex finds these lines even when it writes them with plain quotes and spaces
    must(f.patch("PreToolUse", "*** Update File: PROGRESS.md", "@@", *signed("-", curly.replace("\u2019", "'").replace("\u00a0", " ")), "+# Shop",
                 session_id=f.new_session()), "would be gone")
    write(note, curly + SECRET.replace(" ", "\u00a0") + "\n- a\n")  # quoted with plain ones around a small change: nothing lost, nothing new
    silent(f.patch("PreToolUse", "*** Update File: PROGRESS.md", "@@", *signed(" ", curly.replace("\u2019", "'").replace("\u00a0", " ") + SECRET),
                   "-- a", "+- b", session_id=f.new_session()))
    write(note, NOTE)
    tasks = NOTE[NOTE.index("- [ ]"):]
    silent(f.patch("PreToolUse", "*** Update File: PROGRESS.md", "@@", *signed("-", tasks), "*** Add File: ref/done.md",
                   *signed("+", tasks.replace("[ ]", "[x]")), session_id=f.new_session()))  # done and filed elsewhere
    silent(f.patch("PreToolUse", gone, "*** Add File: ref/shop.md", *signed("+", NOTE.replace("# Shop\n", "", 1)), session_id=f.new_session()))  # merged, its title gone
    s = f.new_session()
    write(note, NOTE + "\n## Later\n- home page online\n")
    must(f.patch("PreToolUse", "*** Update File: PROGRESS.md", "@@ ## Later", "+" + SECRET, session_id=s), "line 18")
    must(f.patch("PreToolUse", "*** Update File: PROGRESS.md", "@@", "-not in the note", "+" + SECRET, session_id=f.new_session()), "password")
    silent(f.patch("PreToolUse", "*** Update File: PROGRESS.md", "@@", " # Shop", "", "-## Where we are", "+## Where it is",
                   "@@", "-- [ ] task number 2 for the shop", "+- [x] task number 2 for the shop", "*** End of File", session_id=s))
    write(f"{f.shop}/ref/a.md", "- a line of notes, nothing special here\n" * 200)
    must(f.patch("PostToolUse", "*** Update File: page.html", "@@", "+x", "*** Update File: ref/a.md", "@@", "+x"), "ref/a.md is now")
    s = f.new_session()
    f.patch("PostToolUse", *(x for i in range(5) for x in (f"*** Add File: p{i}.html", "+x")), session_id=s)
    must(f.send("Stop", session_id=s, stop_hook_active=False), "PROGRESS.md")
    pages, notes = [x for i in range(5) for x in (f"*** Add File: p{i}.html", "+x")], ["*** Update File: PROGRESS.md", "@@", "+x"]
    for parts in (pages + notes, notes + pages):  # the notes are up to date wherever they stand in the patch
        f.patch("PostToolUse", *parts, session_id=s)
        silent(f.send("Stop", session_id=s, stop_hook_active=False))
    f.patch("PostToolUse", *(x for i in range(3) for x in (f"*** Update File: p{i}.html", f"*** Move to: q{i}.html")), session_id=s)
    silent(f.send("Stop", session_id=s, stop_hook_active=False))  # three files moved are three files
    write(f"{f.shop}/big.js", "".join(f"let a{i} = {i}\n" for i in range(30000)))
    f.patch("PostToolUse", "*** Update File: big.js", *(x for i in range(200) for x in ("@@", f"-gone {i}", " gone too", f"+new {i}")))


def broken_input(f):
    for event in f.hooks:
        for raw in ("not json {", "[]", "{}", json.dumps({"hook_event_name": event, "tool_input": None}),
                    json.dumps({"hook_event_name": event, "tool_name": "apply_patch", "tool_input": {"command": "*** Add"}})):
            silent(f.send(event, raw=raw))


def program_gone(f):
    """The folder deleted, or settings copied to another computer: the AI goes on working."""
    os.remove(f"{f.config}/hooks/workspace-atomic/guards.py")
    for event in f.hooks:
        silent(f.send(event, tool_name="Write", tool_input={"file_path": f"{f.shop}/a.md", "content": "x"}))


CASES = {"size": size, "secret": secret, "rewrite": rewrite, "old-notes": old_notes, "save": save, "monthly": monthly,
         "broken input never blocks the AI": broken_input, "guards deleted never block the AI": program_gone}


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ai", choices=("claude", "codex"), default="claude")
    ap.add_argument("--guards", default=os.path.join(HERE, "guards.py"))
    ap.add_argument("--only", choices=(*CASES, "patches"))
    a = ap.parse_args(argv)
    guards, fails = os.path.abspath(a.guards), 0
    cases = {**CASES, "patches": patches} if a.ai == "codex" else CASES
    if a.only:
        cases = {a.only: cases[a.only]}
    for name, case in cases.items():
        home = os.path.realpath(tempfile.mkdtemp(prefix="Zo\u00e9 Paul "))  # a name with a space and an accent
        try:
            f = Fake(home, guards, a.ai)
            case(f)
            assert f.slow < 5, f"took {f.slow:.1f} s, too close to the 10 s after which it is cut off (computer very busy? try again)"
            print(f"ok   {name}")
        except (AssertionError, KeyError, ValueError, subprocess.TimeoutExpired) as e:
            fails += 1
            print(f"FAIL {name}\n     - {e}")
        finally:
            shutil.rmtree(home, ignore_errors=True)
    print(f"\n{len(cases) - fails}/{len(cases)} guards passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
