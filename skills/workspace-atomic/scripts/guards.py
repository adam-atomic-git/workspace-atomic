#!/usr/bin/env python3
"""workspace-atomic guards: small checks Claude Code runs by itself. All off until the person says yes.

  guards.py list                          the guards, in plain words
  guards.py status                        which are on, and whether the installed copy is up to date
  guards.py on  [GUARD...] [--yes]        turn on (no name: all). Without --yes: only shows what would change
  guards.py off [GUARD...] [--yes]        turn off (no name: all). Same rule
  guards.py run                           what Claude Code calls (event as JSON on stdin)

Options: --config DIR (default $CLAUDE_CONFIG_DIR or ~/.claude), --global-alarm BYTES, --file-alarm BYTES,
--days N (notes called old after), --every N (days between two checks offered).
"on" copies the program to <config>/hooks/workspace-atomic/ (a plugin's own folder changes at each update),
then adds its lines to settings.json next to what is there, after a dated backup.
A guard never stops the work for good: on any error it stays silent, and what it refuses passes when tried again.
Standard library only.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.realpath(__file__))
FILES = ("guards.py", "audit.py", "migrate.py")  # audit.py: what a secret looks like; migrate.py: copy before a rewrite
MARK = "/hooks/workspace-atomic/guards.py"  # how our lines are recognised in settings.json
GUARDS = {
    "size": "says when a file Claude reads grows too long",
    "secret": "stops a password or a key from being written in a note",
    "rewrite": "stops a rewrite that would erase a good part of a note, once, so it is checked first",
    "old-notes": "says at the start when a project's notes have not changed for a long time",
    "save": "reminds Claude to update the project's notes after real work",
    "monthly": "offers a check-up of the notes about once a month, at the start of a conversation",
}
EVENTS = {  # event: (matcher, guards it serves)
    "PreToolUse": ("Write|Edit", ("secret", "rewrite")),
    "PostToolUse": ("Write|Edit", ("size", "save")),
    "SessionStart": ("startup", ("old-notes", "monthly")),
    "Stop": (None, ("save",)),
}
NOTES = {"CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "GEMINI.md", "PROGRESS.md", "INDEX.md"}
WATCHED = NOTES | {"SKILL.md"}
WATCHED_DIRS = ("/ref/", "/references/", "/.claude/rules/", "/.claude/agents/", "/.claude/commands/")
SAVED_IN = ("PROGRESS.md", "CLAUDE.local.md")  # where a project says where it stands
SAVE_AFTER = 5      # different files changed since the last update of the notes
RETRY = 15 * 60     # seconds during which a refused write may be tried again
DEFAULTS = {"on": [], "days": 14, "every": 30}  # alarms: audit.py, unless the person set their own


# ---------- what Claude Code calls ----------

def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save(path, data, like=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    if like:  # settings may hold private values: same access rights as before
        shutil.copymode(like, tmp)
    os.replace(tmp, path)


def state_file(session):
    return os.path.join(HERE, "state", re.sub(r"[^\w-]", "_", session or "none")[:80] + ".json")


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def slashes(path):
    return path.replace("\\", "/")


def watched(path):
    p = slashes(path)
    return p.endswith(".md") and "/plugins/" not in p and (
        os.path.basename(p) in WATCHED or any(d in p for d in WATCHED_DIRS))


def note_of(folder):
    """The note that says where the project of this folder stands: here or above, never above the home folder."""
    d, home = os.path.realpath(folder), os.path.realpath(os.path.expanduser("~"))
    while True:
        for name in SAVED_IN:
            if os.path.isfile(os.path.join(d, name)):
                return os.path.join(d, name)
        if d == home or os.path.dirname(d) == d:
            return None
        d = os.path.dirname(d)


def after_write(tool, given, before):
    if tool == "Write":
        return given.get("content") or ""
    old, new = given.get("old_string") or "", given.get("new_string") or ""
    if not old:
        return before + new
    return before.replace(old, new) if given.get("replace_all") else before.replace(old, new, 1)


def lines(text):
    return [x.strip() for x in text.splitlines() if x.strip()]


def erased(before, after):
    """Why this write loses too much, or None. Finished tasks may always go."""
    task, title = r"[-*+] \[[ xX]\]\s*", r"#{1,6}\s"
    had = [x for x in lines(before) if not re.match(r"[-*+] \[[xX]\]", x)]
    has = lines(after)
    ticked = [x for x in has if re.match(r"[-*+] \[[xX]\]", x)]
    kept, old = set(has), set(had)
    lost = [x for x in had if x not in kept
            and not (re.match(task, x) and any(re.sub(task, "", x) in t for t in ticked))]  # a task just ticked is not lost
    new = [x for x in has if x not in old and x not in ticked]
    titles = [x for x in lost if re.match(title, x)]
    fewer = len(titles) > sum(1 for x in new if re.match(title, x))  # a heading reworded is not a heading removed
    size = sum(map(len, had))
    shrunk = sum(map(len, lost)) - sum(map(len, new))  # long paragraphs: few lines, much text
    if lost and (not has or len(lost) >= 12 or (len(lost) >= 5 and len(lost) * 2 >= len(had))
                 or (titles and len(lost) >= 3 and (fewer or len(lost) - len(new) >= 3))
                 or (shrunk >= 300 and shrunk * 2 >= size)):
        return f"{len(lost)} of its {len(had)} lines would be gone or reworded" + (
            f", with {len(titles)} heading(s)" if titles else "")
    return None


def may_pass(session, path, secrets, rewrite):
    """True when this write was refused a moment ago for the same reasons: the second try goes through, once.
    A clean write in between closes the door again. Kept on disk: counts only, nothing drawn from a secret."""
    f = state_file(session)
    st = load(f, {})
    asked = st.setdefault("refused", {})
    was = asked.pop(path, None)
    clean = not secrets and not rewrite
    again = bool(was) and time.time() - was[0] < RETRY and secrets <= was[1] and (was[2] or not rewrite)
    if not clean and not again:
        asked[path] = [time.time(), secrets, bool(rewrite)]
    if was or not clean:
        save(f, st)
    return clean or again


def before_write(ev, conf):
    given = ev.get("tool_input") or {}
    path = given.get("file_path") or ""
    if not path.endswith(".md") or "/plugins/" in slashes(path):
        return None
    before = read(path)
    after = after_write(ev.get("tool_name"), given, before)
    name, found, why = os.path.basename(path), [], None
    if "secret" in conf["on"]:
        from audit import has_secret
        old = set(lines(before))
        found = [i for i, x in enumerate(after.splitlines(), 1) if x.strip() not in old and has_secret(x)]
    if "rewrite" in conf["on"] and name in NOTES and before.strip():
        why = erased(before, after)
    if may_pass(ev.get("session_id"), path, len(found), why):
        return None
    out = []
    if found:
        out.append(f"{name}, line {', '.join(map(str, found[:5]))}: looks like a password or a key, and notes get copied and "
                   "synced. Write where it is kept instead (\"in the password manager\") and tell the person in one line, "
                   "without repeating it. Not a secret at all (a file path, an ordinary word)? Try again, it will pass.")
    if why:
        out.append(f"{name}: {why}. Another conversation may have written them. Read the note again, then change only your "
                   f"own lines. If the person asked for this rewrite: keep a copy (python3 \"{HERE}/migrate.py\" keep "
                   "<the note>), then try again, it will pass.")
    return "\n".join(out)


def updated_since(note, when):
    """The note changed by another way than Claude's file tools (terminal, the person, another conversation)."""
    try:
        st = os.stat(note)
        return max(st.st_mtime, st.st_ctime) > when  # ctime: an older draft moved in its place
    except OSError:
        return False


def after_tool(ev, conf):
    path = (ev.get("tool_input") or {}).get("file_path") or ""
    if not path:
        return None
    if "save" in conf["on"]:
        note = note_of(os.path.dirname(path))
        if note:
            f = state_file(ev.get("session_id"))
            st = load(f, {})
            work = st.setdefault("work", {})
            if os.path.basename(path) in SAVED_IN:
                changed = work.pop(note, None) is not None
            else:
                if note in work and updated_since(note, work[note]["last"]):
                    del work[note]
                seen = work.setdefault(note, {"files": [], "last": 0})
                h = hashlib.sha1(path.encode("utf-8", "replace")).hexdigest()[:12]
                changed, seen["last"] = True, time.time()
                if h not in seen["files"]:
                    seen["files"].append(h)
            if changed:
                save(f, st)
    if "size" in conf["on"] and watched(path):
        from audit import ALARM, strip_comments
        config = os.path.dirname(os.path.dirname(HERE))
        is_global = os.path.realpath(path) == os.path.realpath(os.path.join(config, "CLAUDE.md"))
        alarm = conf.get("global_alarm", ALARM["global"]) if is_global else conf.get("file_alarm", ALARM["project"])
        size = len(strip_comments(read(path)).encode("utf-8"))
        if size > alarm:
            return (f"{path} is now {size} bytes, over its alarm of {alarm}. Before adding more, restructure it "
                    "(workspace-atomic, Restructure): remove, merge, move down a rung; shorten last.")
    return None


def at_start(ev, conf):
    out = []
    if "old-notes" in conf["on"]:
        note = note_of(ev.get("cwd") or os.getcwd())
        age = int((time.time() - os.path.getmtime(note)) // 86400) if note else 0
        if age > conf["days"]:
            out.append(f"{note} was last changed {age} days ago: check with the person that it is still true "
                       "before relying on it.")
    if "monthly" in conf["on"]:
        f = os.path.join(HERE, "state", "monthly.json")
        last = load(f, {}).get("offered")
        if last is None or time.time() - last > conf["every"] * 86400:
            save(f, {"offered": time.time()})
            if last is not None:
                out.append("Monthly check-up of the notes: answer the person first, then offer it in one line "
                           "(workspace-atomic, Audit: too long, repeated, out of date). Only if they say yes.")
    folder = os.path.join(HERE, "state")
    for name in os.listdir(folder) if os.path.isdir(folder) else ():  # conversations over a month old
        p = os.path.join(folder, name)
        if name != "monthly.json" and time.time() - os.path.getmtime(p) > 30 * 86400:
            os.remove(p)
    return "\n".join(out) or None


def at_stop(ev, conf):
    if "save" not in conf["on"] or ev.get("stop_hook_active"):
        return None
    f = state_file(ev.get("session_id"))
    st = load(f, {})
    work = st.get("work", {})
    due = [note for note, seen in work.items() if len(seen["files"]) >= SAVE_AFTER
           and os.path.isfile(note) and not updated_since(note, seen["last"])]
    if not due:
        return None
    for note in due:  # asked once, then the count starts again
        del work[note]
    save(f, st)
    return (f"Files changed since {', '.join(due[:3])} was last updated. If something there is now done, decided or next, "
            "update it in a few short lines (finished tasks go); if nothing changes for the next conversation, leave it. "
            "Then end with at most one line about it, without repeating your answer.")


def run():
    ev = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    conf = {**DEFAULTS, **load(os.path.join(HERE, "guards.json"), {})}
    name = ev.get("hook_event_name")
    out = None
    if name == "PreToolUse":
        why = before_write(ev, conf)
        out = why and {"hookSpecificOutput": {"hookEventName": name, "permissionDecision": "deny",
                                              "permissionDecisionReason": why}}
    elif name in ("PostToolUse", "SessionStart"):
        text = (after_tool if name == "PostToolUse" else at_start)(ev, conf)
        out = text and {"hookSpecificOutput": {"hookEventName": name, "additionalContext": text}}
    elif name == "Stop":
        why = at_stop(ev, conf)
        out = why and {"decision": "block", "reason": why}
    if out:
        print(json.dumps(out))  # ASCII only: safe whatever the terminal's encoding


# ---------- on, off, status ----------

def ours(entry):
    return MARK in slashes(str(entry.get("command", "")))


def merged(settings, on, program):
    """The settings with our lines for these guards; every other key and hook as it was."""
    new = json.loads(json.dumps(settings))
    hooks = new.setdefault("hooks", {})
    for event in list(hooks):
        groups = []
        for g in hooks[event]:
            rest = [e for e in g.get("hooks", []) if not ours(e)]
            if len(rest) == len(g.get("hooks", [])):
                groups.append(g)
            elif rest:
                groups.append({**g, "hooks": rest})
        if groups or not hooks[event]:
            hooks[event] = groups
        else:
            del hooks[event]
    python = "python3" if os.name != "nt" else f'"{slashes(sys.executable)}"'
    for event, (matcher, served) in EVENTS.items():
        if set(served) & set(on):
            entry = {"hooks": [{"type": "command", "command": f'{python} "{slashes(program)}" run', "timeout": 10}]}
            hooks.setdefault(event, []).append({"matcher": matcher, **entry} if matcher else entry)
    if not hooks and "hooks" not in settings:
        del new["hooks"]
    return new


def same(a, b):
    try:
        with open(a, "rb") as x, open(b, "rb") as y:
            return x.read() == y.read()
    except OSError:
        return False


def strict(text):
    """The settings, or ValueError when writing them back would change or lose something."""
    def pairs(items):
        if len({k for k, _ in items}) < len(items):
            raise ValueError("same key twice")
        return dict(items)
    settings = json.loads(text, object_pairs_hook=pairs) if text.strip() else {}
    json.dumps(settings, ensure_ascii=False, allow_nan=False).encode("utf-8")
    return settings


def plugged(settings):
    return any(ours(e) for groups in settings.get("hooks", {}).values() for g in groups for e in g.get("hooks", []))


def outdated(config):
    """The command that refreshes the guards on, when their installed copy is not the one of this skill; else None."""
    place = os.path.join(config, "hooks", "workspace-atomic")
    if HERE == os.path.realpath(place) or all(same(os.path.join(HERE, f), os.path.join(place, f)) for f in FILES):
        return None
    try:
        on = load(os.path.join(place, "guards.json"), {}).get("on", [])
        if not on or not plugged(load(os.path.join(config, "settings.json"), {})):
            return None  # lines taken out by hand: turning on again needs a new yes
    except (AttributeError, TypeError):
        return None
    return f'guards.py on {" ".join(on)} --yes --config "{config}"'


def main(argv):
    if argv[:1] == ["run"]:
        try:
            run()
        except Exception:  # a guard must never block the work
            pass
        return 0
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("list", "status", "on", "off"))
    ap.add_argument("guards", nargs="*", metavar="GUARD")
    ap.add_argument("--config", default=os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude")
    ap.add_argument("--yes", action="store_true")
    for opt in ("--global-alarm", "--file-alarm", "--days", "--every"):
        ap.add_argument(opt, type=int)
    a = ap.parse_intermixed_args(argv)
    unknown = [g for g in a.guards if g not in GUARDS]
    if unknown:
        ap.error(f"unknown guard: {', '.join(unknown)} (known: {', '.join(GUARDS)})")
    config = os.path.realpath(os.path.expanduser(a.config))
    if a.action != "list" and not os.path.isdir(config):
        ap.error(f"no such folder: {config}")
    place = os.path.join(config, "hooks", "workspace-atomic")
    conf_file, set_file = os.path.join(place, "guards.json"), os.path.realpath(os.path.join(config, "settings.json"))
    conf = load(conf_file, {})
    on = [g for g in GUARDS if g in conf.get("on", [])]

    if a.action == "list":
        for g, what in GUARDS.items():
            print(f"{g}: {what}")
        return 0

    try:
        text = ""
        if os.path.lexists(os.path.join(config, "settings.json")):
            with open(set_file, encoding="utf-8") as f:  # strict: a file read badly must not be written back
                text = f.read()
        settings = strict(text)
        hooks = settings.get("hooks", {})
        assert all(isinstance(g, dict) and isinstance(g.get("hooks", []), list) and all(isinstance(e, dict) for e in g.get("hooks", []))
                   for groups in hooks.values() for g in groups)
    except (OSError, ValueError, AttributeError, TypeError, AssertionError):
        print(f"{set_file} cannot be read and written back safely (broken, or the same key twice): nothing changed. Repair it first.")
        return 1
    live = plugged(settings)
    if settings.get("disableAllHooks"):
        print("careful: settings.json has disableAllHooks, so no guard can run until it is removed")
    for old in ("size-alarm", "old-notes."):
        if any(old in str(e.get("command", "")) for groups in hooks.values() for g in groups for e in g.get("hooks", [])):
            print(f"careful: an earlier alarm ({old.rstrip('.')}) is still in settings.json and would say the same thing twice; "
                  "offer to remove it")

    if a.action == "status":
        for g, what in GUARDS.items():
            print(f"{'on ' if g in on and live else 'off'} {g}: {what}")
        if on and not live:
            print("installed but not in settings.json: after the person's yes, run \"on\" again")
        old = outdated(config)
        if old:
            print(f"the installed copy is older than this skill; to refresh it: {old}")
        return 0

    names = a.guards or list(GUARDS)
    want = [g for g in GUARDS if (g in on or g in names if a.action == "on" else g in on and g not in names)]
    new = merged(settings, want, os.path.join(place, "guards.py"))
    for g in want if a.action == "on" else [g for g in on if g not in want]:
        print(f"{a.action}: {g}, {GUARDS[g]}")
    if not a.yes:
        added = {e: [g for g in groups if any(ours(x) for x in g.get("hooks", []))] for e, groups in new.get("hooks", {}).items()}
        print(f"\nIn {set_file}, " + ("these lines are added, the rest stays:" if want else "our lines are removed, the rest stays."))
        if want:
            print(json.dumps({"hooks": {e: g for e, g in added.items() if g}}, indent=2, ensure_ascii=False))
        print("\nNothing changed yet. After the person's yes: same command with --yes")
        return 0

    if want:
        os.makedirs(place, exist_ok=True)
        if HERE != os.path.realpath(place):
            for f in FILES:
                shutil.copyfile(os.path.join(HERE, f), os.path.join(place, f))
        month = os.path.join(place, "state", "monthly.json")
        if "monthly" in want and "monthly" not in on:
            save(month, {"offered": time.time()})  # first offer in a month, not tomorrow
    if want or os.path.isdir(place):
        for key in ("global_alarm", "file_alarm", "days", "every"):
            if getattr(a, key) is not None:
                conf[key] = getattr(a, key)
        save(conf_file, {**conf, "on": want})
    if new != settings:
        if text:
            backup, n = f"{set_file}.{time.strftime('%Y-%m-%d-%H%M%S')}.bak", 1
            while os.path.exists(backup):
                n += 1
                backup = f"{set_file}.{time.strftime('%Y-%m-%d-%H%M%S')}-{n}.bak"
            shutil.copy2(set_file, backup)
            print(f"backup: {backup}")
        save(set_file, new, like=set_file if text else None)
    print(f"done: {len(want)} guard(s) on. They work from the next conversation; \"off\" removes them.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
