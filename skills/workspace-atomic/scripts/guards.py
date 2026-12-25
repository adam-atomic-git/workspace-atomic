#!/usr/bin/env python3
"""workspace-atomic guards: small checks Claude Code or Codex runs by itself. All off until the person says yes.

  guards.py list                          the guards, in plain words
  guards.py status                        which are on, and whether the installed copy is up to date
  guards.py on  [GUARD...] [--yes]        turn on (no name: all). Without --yes: only shows what would change
  guards.py off [GUARD...] [--yes]        turn off (no name: all). Same rule
  guards.py run                           what Claude Code or Codex calls (event as JSON on stdin)

Options: --ai claude|codex (default claude; each one is turned on by itself), --config DIR (default
$CLAUDE_CONFIG_DIR or ~/.claude; Codex: $CODEX_HOME or ~/.codex), --global-alarm BYTES, --file-alarm BYTES,
--days N (notes called old after), --every N (days between two checks offered).
"on" copies the program to <config>/hooks/workspace-atomic/ (a plugin's own folder changes at each update),
then adds its lines to settings.json (Codex: hooks.json) next to what is there, after a dated backup.
Codex runs a hook only once the person has approved it, by typing /hooks in Codex.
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
AIS = {  # (variable that moves the settings folder, usual folder, file with the hooks, files there read in every project)
    "claude": ("CLAUDE_CONFIG_DIR", "~/.claude", "settings.json", ("CLAUDE.md",)),
    "codex": ("CODEX_HOME", "~/.codex", "hooks.json", ("AGENTS.md", "AGENTS.override.md")),
}
MARK = "/hooks/workspace-atomic/guards.py"  # how our lines are recognised in the settings
GUARDS = {
    "size": "says when a file the AI reads grows too long",
    "secret": "stops a password or a key from being written in a note",
    "rewrite": "stops a rewrite that would erase a good part of a note, once, so it is checked first",
    "old-notes": "says at the start when a project's notes have not changed for a long time",
    "save": "reminds the AI to update the project's notes after real work",
    "monthly": "offers a check-up of the notes about once a month, at the start of a conversation",
}
EVENTS = {  # event: (matcher, guards it serves); Codex answers to Write|Edit too, for its apply_patch
    "PreToolUse": ("Write|Edit", ("secret", "rewrite")),
    "PostToolUse": ("Write|Edit", ("size", "save")),
    "SessionStart": ("startup", ("old-notes", "monthly")),
    "Stop": (None, ("save",)),
}
NOTES = {"CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "AGENTS.override.md", "GEMINI.md", "PROGRESS.md", "INDEX.md"}
WATCHED = NOTES | {"SKILL.md"}
WATCHED_DIRS = ("/ref/", "/references/", "/.claude/rules/", "/.claude/agents/", "/.claude/commands/")
SAVED_IN = ("PROGRESS.md", "CLAUDE.local.md")  # where a project says where it stands
SAVE_AFTER = 5      # different files changed since the last update of the notes
# Windows, Claude Code: Python answers 2 for a missing program, which Claude Code reads as a refusal, so look first
START = ("import os,runpy,sys; p=sys.argv[1]; sys.argv=sys.argv[1:]; sys.path.insert(0,os.path.dirname(p)); "
         "os.path.isfile(p) and runpy.run_path(p,run_name='__main__')")
RETRY = 15 * 60     # seconds during which a refused write may be tried again
DEFAULTS = {"on": [], "days": 14, "every": 30}  # alarms: audit.py, unless the person set their own


# ---------- what the AI calls ----------

def load(path, default):
    try:
        with open(path, encoding="utf-8-sig") as f:  # Windows: some programs add an invisible mark at the start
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
    try:
        os.replace(tmp, path)
    except OSError:  # Windows: read-only, or open in another program
        os.chmod(tmp, 0o600)
        os.remove(tmp)
        raise


def state_file(session):
    return os.path.join(HERE, "state", re.sub(r"[^\w-]", "_", session or "none")[:80] + ".json")


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def python_typed():
    """Python, as typed in a terminal here."""
    if os.name != "nt":
        return "python3"
    found = shutil.which("python")  # may be a shortcut to the Microsoft Store, or another one
    if found and os.path.realpath(found) == os.path.realpath(sys.executable):
        return "python"
    path = slashes(sys.executable)
    return path if re.fullmatch(r"[\w:/.-]+", path) else f'"{path}"'


def slashes(path):
    return path.replace("\\", "/")


PLAIN = str.maketrans({**dict.fromkeys("\u2018\u2019\u201a\u201b", "'"), **dict.fromkeys("\u201c\u201d\u201e\u201f", '"'),
                       **dict.fromkeys("\u2010\u2011\u2012\u2013\u2014\u2015\u2212", "-"),
                       **dict.fromkeys("\u00a0\u2002\u2003\u2007\u2009\u200a\u202f\u3000", " ")})


def plain(line):
    """Codex finds a line even when its quotes, dashes or spaces are typed another way."""
    return line.translate(PLAIN).strip()


def is_note(path):
    """A .md file, except in the plugins of the AI itself (~/.claude/plugins); a project may have its own plugins folder."""
    p = slashes(path)
    return p.endswith(".md") and not re.search(r"/\.[^/]+/plugins/", p) and not p.startswith(
        slashes(os.path.dirname(os.path.dirname(HERE))) + "/plugins/")


def watched(path):
    p = slashes(path)
    return is_note(p) and (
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


def patched(before, hunks):
    """The text after an "Update File" of a Codex patch. A hunk that fits nowhere still counts: its lines go in and out."""
    text, at = before.splitlines(), 0
    for anchor, body in hunks:
        old = [x[1:] for x in body if x[:1] != "+"]
        new = [x[1:] for x in body if x[:1] != "-"]
        if anchor:
            at = next((i + 1 for i in range(at, len(text)) if plain(text[i]) == plain(anchor)), at)
        if not old:
            at = at if anchor else len(text)
            text[at:at] = new
            at += len(new)
            continue
        spot = next((i for start in (at, 0) for clean in (str, str.rstrip, str.strip, plain) for i in range(start, len(text) - len(old) + 1)
                     if clean(text[i]) == clean(old[0]) and [clean(x) for x in text[i:i + len(old)]] == [clean(x) for x in old]), None)
        if spot is not None:
            text[spot:spot + len(old)] = new
            at = spot + len(new)
        else:
            for x in body:
                if x[:1] == "-" and x[1:] in text:
                    text.remove(x[1:])
            text += [x[1:] for x in body if x[:1] == "+"]
    return "\n".join(text)


def sections(patch, cwd):
    """The files of a Codex patch, in order: [(Add, Update or Delete, path, new path when moved, hunks)]."""
    out = []
    for line in patch.splitlines():
        head = re.match(r"\*\*\* (Add|Update|Delete) File: (.+)", line)
        if head:
            out.append([head[1], os.path.normpath(os.path.join(cwd, head[2].strip())), None, []])
        elif not out:
            continue
        elif line.startswith("*** Move to: "):
            out[-1][2] = os.path.normpath(os.path.join(cwd, line[13:].strip()))
        elif line.startswith("@@"):
            out[-1][3].append((line[2:].strip(), []))
        elif not line.startswith("*** "):
            if not out[-1][3]:
                out[-1][3].append(("", []))
            out[-1][3][-1][1].append(line or " ")
    return out


def patch_notes(patch, cwd):
    """What a Codex patch does to the notes: [(path, before, after, path it is moved from or None)]."""
    done, moved = {}, set()

    def had(p):
        return done[p][0] if p in done else "" if p in moved else read(p)

    def now(p):
        return done[p][1] if p in done else had(p)

    for kind, path, target, hunks in sections(patch, cwd):
        if not is_note(path) and not is_note(target or path):
            continue
        if kind == "Update":
            after = patched(now(path), hunks)
        else:  # Delete: empty
            after = "\n".join(x[1:] for _, body in hunks for x in body if x[:1] == "+") if kind == "Add" else ""
        if target and target != path:  # its lines go with it: only what is missing there is lost
            before, origin = had(path) if is_note(path) else "", done[path][2] if path in done else None
            done.pop(path, None)
            done[target] = ("\n".join(x for x in (had(target), before) if x), after, origin or path)
            moved.add(path)
        else:
            done[path] = (had(path), after, done[path][2] if path in done else None)
    return [(p, *x) for p, x in done.items()]


def written(ev):
    """The notes this event is about to write: [(path, before, after, path it is moved from or None)]."""
    given = ev.get("tool_input") or {}
    if ev.get("tool_name") == "apply_patch":
        return patch_notes(given.get("command") or "", ev.get("cwd") or os.getcwd())
    path = given.get("file_path") or ""
    if not is_note(path):
        return []
    before = read(path)
    return [(path, before, after_write(ev.get("tool_name"), given, before), None)]


def paths(ev):
    """The files this event wrote, notes last: a patch that updates them too leaves them up to date."""
    given = ev.get("tool_input") or {}
    if ev.get("tool_name") == "apply_patch":
        found = [target or path for _, path, target, _ in sections(given.get("command") or "", ev.get("cwd") or os.getcwd())]
    else:
        found = [given["file_path"]] if given.get("file_path") else []
    return sorted(dict.fromkeys(found), key=lambda p: os.path.basename(p) in SAVED_IN)


def lines(text):
    return [x for x in map(plain, text.splitlines()) if x]


def erased(before, after, elsewhere=()):
    """Why this write loses too much, or None. Finished tasks may always go, and lines the same write puts in another note."""
    task, title = r"[-*+] \[[ xX]\]\s*", r"#{1,6}\s"
    had = [x for x in lines(before) if not re.match(r"[-*+] \[[xX]\]", x)]
    has = lines(after)
    ticked = [x for x in (*has, *elsewhere) if re.match(r"[-*+] \[[xX]\]", x)]
    kept, old = {*has, *elsewhere}, set(had)
    lost = [x for x in had if x not in kept
            and not (re.match(task, x) and any(re.sub(task, "", x) in t for t in ticked))]  # a task just ticked is not lost
    new = [x for x in has if x not in old and x not in ticked]
    titles = [x for x in lost if re.match(title, x)]
    fewer = len(titles) > sum(1 for x in new if re.match(title, x))  # a heading reworded is not a heading removed
    size = sum(map(len, had))
    shrunk = sum(map(len, lost)) - sum(map(len, new))  # long paragraphs: few lines, much text
    if lost and ((not has and (len(lost) > 2 or len(lost) == len(had))) or len(lost) >= 12 or (len(lost) >= 5 and len(lost) * 2 >= len(had))
                 or (titles and len(lost) >= 3 and (fewer or len(lost) - len(new) >= 3))
                 or (shrunk >= 300 and shrunk * 2 >= size)):
        return f"{len(lost)} of its {len(had)} lines would be gone or reworded" + (
            f", with {len(titles)} heading(s)" if titles else "")
    return None


def may_pass(session, found):
    """True when this write was refused a moment ago for the same reasons: the second try goes through, once.
    found: {path: (number of secrets, rewrite or not)}, every note of the write; one refusal holds the whole write.
    A clean write in between closes the door again. Kept on disk: counts only, nothing drawn from a secret."""
    f = state_file(session)
    st = load(f, {})
    asked = st.setdefault("refused", {})
    was = {path: asked.pop(path, None) for path in found}
    bad = {path: x for path, x in found.items() if any(x)}

    def again(path):
        w, (secrets, rewrite) = was[path], bad[path]
        return bool(w) and time.time() - w[0] < RETRY and secrets <= w[1] and (w[2] or not rewrite)

    ok = all(again(path) for path in bad)
    if not ok:
        for path, (secrets, rewrite) in bad.items():
            asked[path] = [time.time(), secrets, rewrite]
    if bad or any(was.values()):
        save(f, st)
    return ok


def before_write(ev, conf):
    found, out = {}, []
    notes = written(ev)
    had, has = {n[0]: set(lines(n[1])) for n in notes}, {n[0]: set(lines(n[2])) for n in notes}
    for path, before, after, origin in notes:
        others = [p for p in had if p != path]
        name, secrets, why = os.path.basename(path), [], None
        if "secret" in conf["on"]:
            from audit import has_secret
            old = had[path].union(*(had[p] - has[p] for p in others))  # come from another note: not new
            secrets = [i for i, x in enumerate(after.splitlines(), 1) if plain(x) not in old and has_secret(x)]
        if "rewrite" in conf["on"] and before.strip():
            named = [os.path.basename(p) for p in (origin, path) if p and os.path.basename(p) in NOTES]
            why = erased(before, after, set().union(*(has[p] - had[p] for p in others))) if named else None
        found[path] = (len(secrets), bool(why))
        if secrets:
            out.append(f"{name}, line {', '.join(map(str, secrets[:5]))}: looks like a password or a key, and notes get copied "
                       "and synced. Write where it is kept instead (\"in the password manager\") and tell the person in one "
                       "line, without repeating it. Not a secret at all (a file path, an ordinary word)? Try again, it will pass.")
        if why:
            out.append(f"{named[0]}: {why}. Another conversation may have written them. Read the note again, then change only your "
                       f"own lines. If the person asked for this rewrite: keep a copy ({python_typed()} \"{slashes(HERE)}/migrate.py\" keep "
                       f"<the note>{', in PowerShell with & in front' if python_typed()[0] == chr(34) else ''}), then try again, it will pass.")
    if not found or may_pass(ev.get("session_id"), found):
        return None
    return "\n".join(out)


def updated_since(note, when):
    """The note changed by another way than the AI's file tools (terminal, the person, another conversation)."""
    try:
        st = os.stat(note)
        return max(st.st_mtime, st.st_ctime) > when  # ctime: an older draft moved in its place
    except OSError:
        return False


def after_tool(ev, conf):
    return "\n".join(x for x in (after_file(path, ev, conf) for path in paths(ev)) if x) or None


def after_file(path, ev, conf):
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
        is_global = any(os.path.realpath(path) == os.path.realpath(os.path.join(config, x)) for x in AIS[conf.get("ai", "claude")][3])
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
    return any(MARK in slashes(str(x)) for x in (entry.get("command", ""), *(entry.get("args") or ())))


def call(program, ai):
    """The part of a hook line that starts the guards. Windows has no sh: Claude Code starts Python itself, without a
    terminal ("args"); Codex goes through cmd or PowerShell, and "cmd /d /c ..." is read the same way by both.
    The program gone (folder deleted, settings copied to another computer): nothing runs, nothing is refused."""
    if os.name != "nt":
        return {"command": f'[ ! -f "{slashes(program)}" ] || python3 "{slashes(program)}" run'}
    python = sys.executable  # "python3" there may be a shortcut to the Microsoft Store
    if ai == "claude":
        return {"command": python, "args": ["-I", "-c", START, program, "run"]}
    return {"command": f'cmd /d /c if exist "{program}" call "{python}" "{program}" run'}


def missing(settings):
    """The first program our lines start that is not on this computer (removed, or settings from another one); else None."""
    for groups in settings.get("hooks", {}).values():
        for e in (e for g in groups for e in g.get("hooks", []) if ours(e)):
            line = str(e.get("command", ""))
            if e.get("args"):  # Claude Code on Windows
                python, words = [line], [str(x) for x in e["args"]]
            else:
                python, words = re.findall(r'call "([^"]+)"', line), re.findall(r'"([^"]+)"', line)
            for x in python + [w for w in words if MARK in slashes(w)]:
                if not os.path.exists(os.path.expandvars(x)):  # $HOME, written by hand
                    return x
    return None


def merged(settings, on, program, ai):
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
    for event, (matcher, served) in EVENTS.items():
        if set(served) & set(on):
            entry = {"hooks": [{"type": "command", **call(program, ai), "timeout": 10}]}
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


def outdated(config, ai="claude"):
    """The command that repairs the guards on, when their copy is not the one of this skill or what they start is gone; else None."""
    place = os.path.join(config, "hooks", "workspace-atomic")
    current = HERE == os.path.realpath(place) or all(same(os.path.join(HERE, f), os.path.join(place, f)) for f in FILES)
    try:
        on, settings = load(os.path.join(place, "guards.json"), {}).get("on", []), load(os.path.join(config, AIS[ai][2]), {})
        lost = missing(settings)
        if not plugged(settings) or not lost and (current or not on):
            return None  # lines taken out by hand: turning on again needs a new yes
    except (AttributeError, TypeError):
        return None
    return f'guards.py on {" ".join(on) or "<the guards they want>"} --yes{"" if ai == "claude" else f" --ai {ai}"} --config "{config}"'


def hooks_off(toml):
    """Codex: [features] hooks = false, however it is written."""
    table = ""
    for line in re.sub("[\"']", "", toml).splitlines():
        head = re.match(r"\s*\[+\s*([^\]]+?)\s*\]", line)
        if head:
            table = head[1]
        elif re.match({"features": r"\s*hooks\s*=\s*false", "": r"\s*features\s*(\.\s*hooks\s*=\s*false|=\s*\{.*\bhooks\s*=\s*false)"}
                      .get(table, "$^"), line):
            return True
    return False


def main(argv):
    if argv[:1] == ["run"]:
        try:
            run()
        except Exception:  # a guard must never block the work
            pass
        return 0
    for out in (sys.stdout, sys.stderr):  # Windows: names and text with accents or symbols
        if hasattr(out, "reconfigure"):
            out.reconfigure(encoding="utf-8", errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("list", "status", "on", "off"))
    ap.add_argument("guards", nargs="*", metavar="GUARD")
    ap.add_argument("--ai", choices=tuple(AIS), default="claude")
    ap.add_argument("--config")
    ap.add_argument("--yes", action="store_true")
    for opt in ("--global-alarm", "--file-alarm", "--days", "--every"):
        ap.add_argument(opt, type=int)
    a = ap.parse_intermixed_args(argv)
    unknown = [g for g in a.guards if g not in GUARDS]
    if unknown:
        ap.error(f"unknown guard: {', '.join(unknown)} (known: {', '.join(GUARDS)})")
    variable, usual, filename, _ = AIS[a.ai]
    config = os.path.realpath(os.path.expanduser(a.config or os.environ.get(variable) or usual))
    if a.action != "list" and not os.path.isdir(config):
        ap.error(f"no such folder: {config}")
    toml = read(os.path.join(config, "config.toml")) if a.ai == "codex" else ""
    theirs = [os.path.realpath(os.path.expanduser(x)) for x in ("~/.codex", os.environ.get("CODEX_HOME")) if x]
    if a.action != "list" and a.ai == "claude" and (os.path.basename(config) == ".codex" or config in theirs):
        ap.error(f"{config} belongs to Codex: add --ai codex")
    place = os.path.join(config, "hooks", "workspace-atomic")
    conf_file, set_file = os.path.join(place, "guards.json"), os.path.realpath(os.path.join(config, filename))
    conf = load(conf_file, {})
    on = [g for g in GUARDS if g in conf.get("on", [])]

    if a.action == "list":
        for g, what in GUARDS.items():
            print(f"{g}: {what}")
        return 0

    try:
        text = ""
        if os.path.lexists(os.path.join(config, filename)):
            with open(set_file, encoding="utf-8-sig") as f:  # strict: a file read badly must not be written back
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
    if hooks_off(toml):
        print("careful: config.toml has hooks = false, so no guard can run until it is removed")
    if re.search(r"^\s*(\[\[?hooks\.(?!state)|hooks\.(?!state)\w+\s*=)", toml, re.M):
        print("for info: config.toml holds hooks too; Codex runs both, with a warning when it starts")
    for old in ("size-alarm", "old-notes."):
        if any(old in str(e.get("command", "")) for groups in hooks.values() for g in groups for e in g.get("hooks", [])):
            print(f"careful: an earlier alarm ({old.rstrip('.')}) is still in {filename} and would say the same thing twice; "
                  "offer to remove it")

    if a.action == "status":
        for g, what in GUARDS.items():
            print(f"{'on ' if g in on and live else 'off'} {g}: {what}")
        if on and not live:
            print(f"installed but not in {filename}: after the person's yes, run \"on\" again")
        if a.ai == "codex" and on and live:
            print("Codex runs them only once approved: typing /hooks in Codex (app: Settings > Hooks) shows it")
        gone = missing(settings)
        if gone:
            print(f"careful: the guards cannot start, {gone} is not on this computer; to repair them: {outdated(config, a.ai)}")
        old = not gone and outdated(config, a.ai)
        if old:
            print(f"the installed copy is older than this skill; to refresh it: {old}")
        return 0

    if a.action == "on" and a.ai == "codex" and os.name == "nt" and re.search("[&^%]", place + sys.executable):
        print("careful: a folder name holds &, ^ or %, and Windows may then not start the guards; "
              "hook_check.py cannot see it: try one in Codex")
    names = a.guards or list(GUARDS)
    want = [g for g in GUARDS if (g in on or g in names if a.action == "on" else g in on and g not in names)]
    new = merged(settings, want, os.path.join(place, "guards.py"), a.ai)
    for g in want if a.action == "on" else [g for g in on if g not in want]:
        print(f"{a.action}: {g}, {GUARDS[g]}")
    if not a.yes:
        added = {e: [g for g in groups if any(ours(x) for x in g.get("hooks", []))] for e, groups in new.get("hooks", {}).items()}
        print(f"\nIn {set_file}, " + ("these lines are added, the rest stays:" if want else "our lines are removed, the rest stays."))
        if want:
            print(json.dumps({"hooks": {e: g for e, g in added.items() if g}}, indent=2, ensure_ascii=False))
        print("\nNothing changed yet. After the person's yes: same command with --yes")
        return 0

    if text and os.name == "nt" and not os.access(set_file, os.W_OK):  # Windows cannot replace such a file
        print(f"{set_file} is read-only: nothing changed.")
        return 1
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
        save(conf_file, {**conf, "ai": a.ai, "on": want})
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
    if a.ai == "codex" and want and new != settings:
        print("Codex skips them until the person approves them: in Codex type /hooks (app: Settings > Hooks), read them, trust them.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
