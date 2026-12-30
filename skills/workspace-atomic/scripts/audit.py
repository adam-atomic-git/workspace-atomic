#!/usr/bin/env python3
"""workspace-atomic audit: measure and check the memory files of a projects folder.

Usage: audit.py [ROOT] [--config DIR] [--json]   (at least one of ROOT, --config)
Reports: memory files over their alarm size (bytes, by how often Claude reads them: references/zones.md), duplicated lines across memory files,
dead relative links, leftover [[wikilinks]], finished tasks still in PROGRESS.md, projects without
PROGRESS.md, missing INDEX.md, AGENTS.md hidden by a CLAUDE.md, symbolic links (Claude's Edit/Write refuse them), git inside iCloud,
lines that look like secrets (keys, passwords, IBAN), CLAUDE.local.md that git would commit, template placeholders
never filled ({{...}}), a path in backticks that does not exist, a project card never filled, projects with almost
the same name, PROGRESS.md older than the project's work (not updated at the end of sessions), auto memory
(MEMORY.md written by Claude itself) to review.
A link to a note is the same file, not a copy: read once, under its real name. Templates of a skill are skipped.
Option: --claude-dir DIR (default $CLAUDE_CONFIG_DIR or ~/.claude), where Claude keeps auto memory.
Option: --home DIR (default ~): with ROOT, memory files elsewhere in the home folder, Desktop, Documents and
iCloud Drive are listed (projects often live in several places): audit them too.
Option: --config DIR (e.g. ~/.claude): also audit Claude's config files (global CLAUDE.md, rules, skills and their
references, agents, commands, output styles): size against alarm, skill descriptions over 400 characters, duplicated
lines, third-party skills (listed, never to edit: an update overwrites them), estimated tokens loaded at every start;
and the global rules of the other AIs of this computer (Codex, Gemini, Copilot, Devin, Mistral Vibe).
Output: "to fix" (warnings) and "for info" (notes: fine to leave, e.g. a project with nothing open, a long list
read on demand). Exit code: 0 = no error (warnings possible), 1 = errors (dead links, secrets), 2 = bad usage.
Tokens are estimated (about 4 characters per token), not measured.
"""
import glob
import json
import os
import re
import sys
import unicodedata
import urllib.parse

MEMORY = {"CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "GEMINI.md", "PROGRESS.md", "INDEX.md"}
SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", ".build", "build", "dist", "DerivedData", "Pods",
        ".context-ladder"}
LINK = re.compile(r"(?<!!)\[[^\]]*\]\((?:<([^>]+)>|([^)\s]+))\)")
# a link shown as an example: in a block fenced with ``` (closed or not), or between single backticks
SHOWN_AS_CODE = re.compile(r"^[ \t]*```[^`\n]*$.*?(?:^[ \t]*```[ \t]*$|\Z)|(?<!`)`[^`\n]+`(?!`)", re.M | re.S)
PLACEHOLDER = re.compile(r"\{\{[^}]+\}\}")
WIKI = re.compile(r"\[\[[^\]]+\]\]")
DONE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\[[xX]\]")
KEY = re.compile(r"(?<![A-Za-z0-9])(sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|(ghp|gho|ghu|ghs|ghr|github_pat)_[A-Za-z0-9_]{20,}|"
                 r"glpat-[\w-]{16,}|[sr]k_(live|test)_[A-Za-z0-9]{16,}|AIza[\w-]{30,}|xox[abprs]-[\w-]{16,}|"
                 r"[a-z][a-z0-9+]{2,}://[^\s:/@]+:(?![$<{\[%*])[^\s/@]{6,}@\w)|-----BEGIN [A-Z ]*PRIVATE KEY-----", re.I)
# "password: value", "**Password:** value", "api_key": "value"; a value in backticks is taken whole.
# The value is only looked at, not consumed: "password: ask password: x" is read twice.
VALUE = r"(?=(`[^`]+`|\"[^\"]+\"|\S+))"
LABEL = re.compile(r"(?:api[ _-]?key|cl\u00e9 api|access[_-]?key|secret(?:[_-]?key)?|password|passphrase|\bpasswd|\bpwd|\bmdp|mot de passe|token)"
                   r"[\"'*_]*\s*([:=])[*_]*\s*(?:Bearer\s+)?" + VALUE, re.I)
# "Password (Wi-Fi): x", "mot de passe wifi : x", "| password | x |", "the password is x": believed only with letters and digits
LOOSE = re.compile(r"(?:password|\bmdp|mot de passe)[*_]*(?:(?: \([^)]*\)| [\w-]+)[*_]*\s*[:=]|\s*\||\s+(?:is|est))[*_]*\s*" + VALUE, re.I)
# What stands in place of a secret, narrow on purpose (a missed secret costs more than a false alert):
# a file path, the name of a variable, a placeholder, a masked value
NOT_A_SECRET = re.compile(
    r"(~|\.{1,2})[\\/]|[A-Za-z]:\\|/(Users|home|root|etc|opt|var|usr|tmp|private|mnt|srv|run|Volumes|Library)/|"
    r"[\w.-]+(/[\w.-]+)*/[\w-]*\.[A-Za-z]{2,5}$|"
    r"\$([({]|env:|[A-Z][A-Z0-9_]*$|[a-z]+(_[a-z]+)+$)|%[A-Z][A-Z0-9_]*%$|[A-Z]+(_[A-Z]+)+$|"
    r"<[^>]*>?$|\[[A-Za-z]+\]?$|\{\{|[*•.…xX_-]+$|(process\.env|os\.environ|import\.meta\.env)\b")
# "password: ask ...", "mot de passe : demander ...": words that start a sentence, never a value (8 letters or more)
SENTENCE = re.compile(
    r"(demande[rz]|demandé|changer|conserv(er|é)|enregistr(er|é)|obligatoire|nécessaire|identique|différente?|inconnue?|manquante?|"
    r"plusieurs|toujours|seulement|uniquement|directement|bitwarden|1password|keepass(xc)?|lastpass|dashlane|trousseau|keychain|"
    r"required|optional|forgotten|generated|provided|available|somewhere|expired|disabled|encrypted|unchanged|"
    r"[a-z\u00e0-\u00ff]*[\u00e0-\u00ff][a-z\u00e0-\u00ff]*)", re.I)  # last: a plain word with an accent
# a command that fetches the secret: known reader, or any command with an option
READER = re.compile(r"(gh|op|bw|vault|aws|gcloud|az|doppler|security|printenv|kubectl|heroku|biblo-key) |pass show |cat \S*[/.~]|[a-z][\w.-]* (.* )?--?[A-Za-z]")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\b")
# Alarm sizes in bytes (1 KB = 1000 bytes), by how often Claude reads the file.
# Same numbers as the tables in references/zones.md (tests/test_scripts.py checks they match).
ALARM = {"global": 4000, "project": 6000, "skill": 6000, "reference": 6000, "agent": 6000, "command": 6000,
         "output_style": 2000, "description": 400}
STALE_DAYS = 14
CODE = re.compile(r"`([^`\n]+)`")
NOT_A_PATH = re.compile(r"[*?<>{}$|…]|\.\.\.|\bN\b")  # pattern, placeholder or command, not one file
# "**Purpose**: to be completed" or left empty (colon inside or outside the bold); other fields may stay empty
UNFILLED = re.compile(r"\*\*[ \t]*(?:purpose|goal|but|objectif|objetivo|prop\u00f3sito|zweck|ziel|scopo)[ \t]*(?::[ \t]*\*\*|\*\*[ \t]*:)"
                      r"[ \t]*(?:(?:\u00e0 compl\u00e9ter|a completer|\u00e0 remplir|to be completed|to complete|to fill in|tbd|todo|"
                      r"por completar|da completare|zu erg\u00e4nzen|a completar)[ \t.\u2026!]*$|(?=\n[ \t]*\n|\n[-*#]|\s*\Z))", re.I | re.M)
# end of a folder name that makes it a second version of another one: "Shop 2", "shop_v2", "Shop (copy)"
VERSION_TAIL = re.compile(r"[\s_(-]*(?<![^\W_])(v?\d{1,2}(\.\d+)*|copy|copie|old|new|bis)\)?$")
COMMON_NAMES = {"code", "site", "website", "web", "app", "apps", "src", "docs", "api", "server", "client", "plugin",
                "skill", "notes", "admin", "assets"}  # same name in several projects: normal
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from migrate import encode_project  # noqa: E402  (one encoding rule, kept in migrate.py)


def is_iban(text):
    """Real IBAN (ISO 13616 check digits), so random codes are not flagged."""
    for m in IBAN.finditer(text):
        s = m.group(0).replace(" ", "")
        if not 15 <= len(s) <= 34:
            continue
        n = "".join(str(int(c, 36)) for c in s[4:] + s[:4])
        if int(n) % 97 == 1:
            return True
    return False


def has_secret(line):
    """True when the line holds a secret itself, not a sentence, a path or a command that talks about one.
    In doubt it says yes: an unknown word after "password:" is reported."""
    if KEY.search(line) or is_iban(line):
        return True
    found = [(value, sign == ":", False) for sign, value in LABEL.findall(line)]
    found += [(value, False, True) for value in LOOSE.findall(line)]
    for value, may_be_sentence, loose in found:
        literal = len(value) > 1 and value.startswith("`") and value.endswith("`")
        value = value.strip("`\"',;")
        if len(value) < 8 or NOT_A_SECRET.match(value):
            continue
        if (loose or (" " in value and not literal)) and not (re.search(r"\d", value) and re.search(r"[A-Za-z]", value)):
            continue
        if literal and READER.match(value) and not typed_in(value):
            continue
        if may_be_sentence and not literal and SENTENCE.fullmatch(value.rstrip(".!?")):
            continue
        return True
    return False


def typed_in(command):
    """True when a command holds the secret itself (-pSecret, -u name:secret, a long word with digits)."""
    if re.search(r"\s-p(?=\S*\d)(?=\S*[A-Za-z])[^\s$]{6,}|\s(-u|--user)\s+[\"']?[^\s:$]+:[^\s$]{6,}", command):
        return True
    words = (w.strip("\"',;") for w in command.split()[1:])
    return any(len(w) >= 8 and re.search(r"\d", w) and re.search(r"[A-Za-z]", w) and not re.search(r"[/\\$]", w) for w in words)


def newest_work(d):
    """Newest change time of the project's own files (not memory files, not other projects), 3 levels deep."""
    newest, base = 0, d.count(os.sep)
    for cur, dirs, files in os.walk(d):
        dirs[:] = [x for x in dirs if x not in SKIP and not x.startswith(".")
                   and not os.path.exists(os.path.join(cur, x, "CLAUDE.md"))]
        if cur.count(os.sep) - base >= 3:
            dirs[:] = []
        for f in files:
            if f in MEMORY or f.startswith(".") or (cur != d and os.path.basename(cur) == "ref"):
                continue
            try:
                newest = max(newest, os.stat(os.path.join(cur, f)).st_mtime)
            except OSError:
                pass
    return newest


def find_memory(root):
    found, projects = [], set()
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x not in SKIP and not x.startswith(".")
                         and not (x == "templates" and "SKILL.md" in files))
        for f in files:
            if f in MEMORY or (f.endswith(".md") and os.path.basename(d) == "ref"):
                found.append(os.path.join(d, f))
            if f in ("CLAUDE.md", "CLAUDE.local.md"):
                projects.add(d)
        if os.path.isfile(os.path.join(d, ".claude", "CLAUDE.md")):
            found.append(os.path.join(d, ".claude", "CLAUDE.md"))
            projects.add(d)
        if os.path.isfile(os.path.join(d, ".github", "copilot-instructions.md")):
            found.append(os.path.join(d, ".github", "copilot-instructions.md"))
        if os.path.isdir(os.path.join(d, ".claude", "rules")):
            for f in os.listdir(os.path.join(d, ".claude", "rules")):
                if f.endswith(".md"):
                    found.append(os.path.join(d, ".claude", "rules", f))
    return sorted(found), sorted(projects)


def short(path, base):
    """The path seen from base, written with / on every system."""
    return os.path.relpath(path, base).replace(os.sep, "/")


def same_file(a, b):
    return os.path.realpath(a) == os.path.realpath(b)


def missing_path(shown, note_path):
    """True when `shown` (text in backticks) names a file of this computer that is not there.
    Only what is surely a path: under the home folder, or in the project's ref/."""
    shown = shown.strip()
    if NOT_A_PATH.search(shown):
        return False
    home = os.path.expanduser("~")
    path = os.path.expanduser(shown) if shown.startswith("~/") else shown
    if os.path.normcase(path).startswith(os.path.normcase(home) + os.sep):  # Windows: / or \, any case
        bases = [""]
    elif re.match(r"ref/.", shown, re.I):
        d = os.path.dirname(note_path)
        bases = [d, os.path.dirname(d), os.path.dirname(os.path.realpath(note_path))]
    else:
        return False
    # "file:12", "file#part", "script.sh --fast; next": the path is the start of the text
    path = path.replace("\\ ", " ")
    starts = [path] + [path[:m.start()] for m in re.finditer(r"[ :#;&,)]", path)]
    return not any(os.path.exists(os.path.join(b, s)) for b in bases for s in starts if s)


def never_filled(text):
    body = [x for x in text.splitlines() if x.strip() and not x.lstrip().startswith("#")]
    return not body or bool(UNFILLED.search(text))


def name_key(d):
    """(folder name without case, accents or version tail, True when it had such a tail): "Shop v2" -> ("shop", True)."""
    n = unicodedata.normalize("NFKD", os.path.basename(d)).casefold().strip()
    n = "".join(c for c in n if not unicodedata.combining(c))
    short = n
    for _ in range(3):  # "shop copy 2"
        short = VERSION_TAIL.sub("", short)
    return "".join(c for c in short if c.isalnum() or c in "+#"), short != n


def memory_key(d):
    """Folder whose auto memory applies: the git repository root (shared by its subfolders), else the folder."""
    import subprocess
    try:
        top = subprocess.run(["git", "-C", d, "rev-parse", "--show-toplevel"], capture_output=True,
                             encoding="utf-8", errors="replace", timeout=20).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        top = ""
    return os.path.realpath(top or d)


def name_local(d):
    return os.path.isfile(os.path.join(d, "CLAUDE.local.md"))


def git_shares(d):
    """True when d is in a git repository that would commit CLAUDE.local.md."""
    import subprocess
    try:
        inside = subprocess.run(["git", "-C", d, "rev-parse", "--is-inside-work-tree"],
                                capture_output=True, text=True, timeout=20).stdout.strip() == "true"
        if not inside:
            return False
        r = subprocess.run(["git", "-C", d, "check-ignore", "-q", "CLAUDE.local.md"], capture_output=True, timeout=20)
        return r.returncode == 1
    except (OSError, subprocess.SubprocessError):
        return False


def over(warn, rel, size, alarm, extra="", what=""):
    if size > alarm:
        warn(f"{rel}: {size / 1000:.1f} KB{what}, over its {alarm / 1000:g} KB alarm{extra}; restructure it "
             "(references/restructure.md)")


def frontmatter(text):
    """description + when_to_use of a SKILL.md (what Claude reads at every start), folded lines joined."""
    m = re.match(r"---\n(.*?)\n---", text, re.S)
    if not m:
        return ""
    out, key = [], None
    for line in m.group(1).splitlines():
        k = re.match(r"([A-Za-z_-]+):\s*(.*)", line)
        if k:
            key = k.group(1)
            if key in ("description", "when_to_use") and k.group(2).strip() not in (">", "|", ">-", "|-"):
                out.append(k.group(2).strip().strip("'\""))
        elif key in ("description", "when_to_use") and line.startswith((" ", "\t")):
            out.append(line.strip())
    return " ".join(out)


def third_party(skill_dir, cdir):
    """Skill installed from someone else: inside plugins/, installed by `npx skills` (~/.agents/skills),
    or shipped with its own licence. An update would overwrite any edit."""
    real = os.path.realpath(skill_dir)
    if os.path.join(cdir, "plugins") + os.sep in real + os.sep or os.sep + "plugins" + os.sep in real:
        return True
    if os.sep + os.path.join(".agents", "skills") + os.sep in real + os.sep:
        return True
    return any(os.path.isfile(os.path.join(real, f)) for f in ("LICENSE", "LICENSE.txt", "LICENSE.md"))


def config_files(cdir):
    """(path, zone, third_party) for every file of Claude's config that ends up in its context."""
    out = []
    g = os.path.join(cdir, "CLAUDE.md")
    if os.path.isfile(g):
        out.append((g, "global", False))
    for sub, zone in (("rules", "project"), ("agents", "agent"), ("commands", "command"),
                      ("output-styles", "output_style")):
        d = os.path.join(cdir, sub)
        if os.path.isdir(d):
            for cur, dirs, files in os.walk(d, followlinks=True):
                out += [(os.path.join(cur, f), zone, False) for f in sorted(files) if f.endswith(".md")]
    skill_dirs = []
    d = os.path.join(cdir, "skills")
    if os.path.isdir(d):
        skill_dirs += [os.path.join(d, x) for x in sorted(os.listdir(d))]
    plug = os.path.join(cdir, "plugins")
    if os.path.isdir(plug):
        for cur, dirs, files in os.walk(plug):
            dirs[:] = [x for x in dirs if x not in SKIP]
            if "SKILL.md" in files:
                skill_dirs.append(cur)
                dirs[:] = []
    for sd in skill_dirs:
        sk = os.path.join(sd, "SKILL.md")
        if not os.path.isfile(sk):
            continue
        tp = third_party(sd, cdir)
        out.append((sk, "skill", tp))
        for cur, dirs, files in os.walk(sd, followlinks=True):
            dirs[:] = [x for x in dirs if x not in SKIP and not x.startswith(".")]
            out += [(os.path.join(cur, f), "reference", tp) for f in sorted(files)
                    if f.endswith(".md") and os.path.join(cur, f) != sk]
    return out


def audit_config(cdir, rep):
    """Claude's own config folder: sizes by zone, descriptions, duplicates, third-party skills, start cost."""
    cdir = os.path.abspath(os.path.expanduser(cdir))
    warn = rep["warnings"].append
    rep.setdefault("notes", [])
    rep["config"] = {"dir": cdir, "files": [], "third_party": [], "startup_tokens_est": 0}
    seen = {}
    for p, zone, tp in config_files(cdir):
        rel = "config/" + short(p, cdir)
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                raw = f.read()
        except OSError as e:
            rep["errors"].append(f"{rel}: unreadable ({e})")
            continue
        text = strip_comments(raw)
        size = len(text.encode("utf-8"))
        rep["config"]["files"].append({"file": rel, "zone": zone, "bytes": size, "third_party": tp})
        if tp:  # never edited (an update would overwrite it), so not checked either
            name = os.path.basename(os.path.dirname(p))
            if zone == "skill" and name not in rep["config"]["third_party"]:
                rep["config"]["third_party"].append(name)
            continue
        for i, line in enumerate(raw.splitlines(), 1):
            if has_secret(line):
                rep["errors"].append(f"{rel}:{i}: looks like a secret; remove it")
        if zone == "skill":
            desc = frontmatter(raw)
            rep["config"]["startup_tokens_est"] += len(desc) // 4
            if len(desc) > ALARM["description"]:
                warn(f"{rel}: description {len(desc)} characters, over its {ALARM['description']} alarm "
                     "(read at every start): keep what it does and when to use it")
        if zone == "global" or (zone == "project" and "paths:" not in raw.split("\n---", 1)[0]):
            rep["config"]["startup_tokens_est"] += size // 4
        if zone == "reference":  # read on demand: soft alarm, one summary line
            if size > ALARM["reference"]:
                rep["config"].setdefault("long_references", []).append(f"{rel} ({size / 1000:.1f} KB)")
        else:
            over(warn, rel, size, ALARM[zone])
        for line in text.splitlines():
            norm = re.sub(r"\s+", " ", line.strip(" -*#>|\t")).lower()
            if len(norm) >= 40 and not norm.startswith(("```", "---")):
                seen.setdefault(norm, set()).add(rel)
    longs = rep["config"].get("long_references", [])
    if longs:
        rep["notes"].append(f"{len(longs)} reference file(s) over {ALARM['reference'] / 1000:g} KB (read on demand, soft alarm; "
             f"split or shorten when one is read often): {', '.join(longs[:5])}" + (" ..." if len(longs) > 5 else ""))
    from guards import outdated  # here, not at the top: the guards import this file
    old = outdated(os.path.realpath(cdir))
    if old:
        rep["notes"].append(f"the guards turned on here are an older copy, or can no longer start; to refresh them: {old}")
    for norm, where in seen.items():
        if len(where) > 1:
            warn(f"same line in {len(where)} config files ({', '.join(sorted(where))}): \"{norm[:70]}\"")
    return rep


# Global rules of the other AIs: (name, variable that moves its folder, folder in the home, files read, first only).
# Sources: references/ai-tools.md. Cursor, ChatGPT and Perplexity keep them in the app, not in a file.
AI_TOOLS = (
    ("Codex", "CODEX_HOME", ".codex", ("AGENTS.override.md", "AGENTS.md"), True),
    ("Gemini", None, ".gemini", ("GEMINI.md", "AGENTS.md", "config/GEMINI.md", "config/AGENTS.md", "config/rules/*.md"), False),
    ("Copilot", "COPILOT_HOME", ".copilot", ("copilot-instructions.md", "instructions/**/*.instructions.md"), False),
    ("Devin (ex-Windsurf)", None, ".devin", ("global_rules.md", "rules/*.md"), False),
    ("Mistral Vibe", "VIBE_HOME", ".vibe", ("AGENTS.md",), False),
)


def note_lines(text):
    """Lines long enough to be a rule, compared without bullets, spaces or case."""
    out = (re.sub(r"\s+", " ", x.strip(" -*#>|\t")).lower() for x in strip_comments(text).splitlines())
    return {x for x in out if len(x) >= 40}


def audit_ai_tools(cdir, home, rep):
    """Global rules of the other AIs of this computer. home=None: the real home folder and its variables."""
    base = os.path.abspath(home or os.path.expanduser("~"))
    claude = os.path.join(os.path.abspath(os.path.expanduser(cdir)), "CLAUDE.md")
    ours = set()
    if os.path.isfile(claude):
        with open(claude, encoding="utf-8", errors="replace") as f:
            ours = note_lines(f.read())
    rep["ai_tools"], idle = [], []
    for name, var, folder, patterns, first_only in AI_TOOLS:
        d = (not home and var and os.environ.get(var)) or os.path.join(base, folder)
        if not os.path.isdir(d):
            continue
        if name == "Codex":
            from guards import outdated
            old = outdated(os.path.realpath(d), "codex")
            if old:
                rep["notes"].append(f"Codex: the guards turned on there are an older copy, or can no longer start; to refresh them: {old}")
        files, size, repeated, same, broken, read = [], 0, set(), False, False, set()
        for p in (p for pat in patterns for p in sorted(glob.glob(os.path.join(glob.escape(d), pat), recursive=True))):
            if os.path.islink(p) and not os.path.exists(p):
                rep["errors"].append(f"{name}: {p} is a link to a missing file ({os.readlink(p)}): it reads no rules")
                broken = True
                continue
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    raw = f.read()
            except OSError as e:
                broken = True
                rep["errors"].append(f"{name}: {p} unreadable ({e})")
                continue
            if not raw.strip() or os.path.realpath(p) in read:  # empty, or the same file under two names
                continue
            read.add(os.path.realpath(p))
            files.append(p)
            size += len(raw.encode("utf-8"))
            if same_file(p, claude):  # already checked as Claude's own
                same = True
            else:
                repeated |= note_lines(raw) & ours
                rep["errors"] += [f"{name}: {p}:{i}: looks like a secret; remove it"
                                  for i, line in enumerate(raw.splitlines(), 1) if has_secret(line)]
            if first_only:
                break
        if not files:
            if not broken:  # already reported above
                idle.append(name)
            continue
        rep["ai_tools"].append({"name": name, "files": files, "bytes": size, "same_as_claude": same})
        if not (same and len(files) == 1):
            over(rep["warnings"].append, name, size, ALARM["global"], " (read in every project)", " of global rules")
        if repeated:
            rep["notes"].append(f"{name} repeats {len(repeated)} line(s) of Claude's global CLAUDE.md: a change must be made "
                                "in both, or keep one file (references/ai-tools.md)")
    if idle:
        rep["notes"].append(f"AI folders without global rules (fine if not used): {', '.join(idle)}")


def strip_comments(text):
    return re.sub(r"<!--.*?-->", "", text, flags=re.S)


def audit(root, cdir=None, not_projects=()):
    root = os.path.abspath(root)
    cdir = os.path.realpath(os.path.expanduser(cdir or os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude"))
    rep = {"root": root, "errors": [], "warnings": [], "notes": [], "files": []}
    err, warn, note = rep["errors"].append, rep["warnings"].append, rep["notes"].append
    files, projects = find_memory(root)
    skip = {cdir} | {os.path.realpath(os.path.expanduser(x)) for x in not_projects if x}
    projects = {d for d in projects if os.path.realpath(d) not in skip}  # config folders are not projects
    seen, read_as, names = {}, {}, {}
    for p in files:  # every name a file is read under: a link gives it the checks of its own name
        names.setdefault(os.path.realpath(p), []).append(short(p, root))
    for p in sorted(files, key=lambda f: (os.path.islink(f), os.path.basename(f) != "CLAUDE.md")):  # real files first
        rel = short(p, root)
        if os.path.islink(p):
            note(f"{rel}: symbolic link (Claude's Edit/Write refuse to write through it)")
        real = os.path.realpath(p)
        if real in read_as:  # same file under another name: already checked, only its start cost counts here
            rep["files"].append({**read_as[real], "file": rel})
            continue
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                raw = f.read()
        except OSError as e:
            err(f"{rel}: unreadable ({e})")
            continue
        text = strip_comments(raw)
        lines = text.splitlines()
        size = len(text.encode("utf-8"))
        info = {"file": rel, "lines": len(lines), "bytes": size, "tokens_est": len(text) // 4}
        rep["files"].append(info)
        read_as[real] = info
        known_as = {os.path.basename(x) for x in names[real]}
        # a list in ref/ is read on demand: soft alarm, like a skill reference
        if all("/ref/" in "/" + x for x in names[real]):
            if size > ALARM["project"]:
                note(f"{rel}: {size / 1000:.1f} KB, over {ALARM['project'] / 1000:g} KB but read on demand "
                     "(split only if it is read often)")
        else:
            over(warn, rel, size, ALARM["project"])
        if PLACEHOLDER.search(text):
            warn(f"{rel}: template placeholder left ({PLACEHOLDER.search(text).group(0)}); fill it or remove the line")
        for i, line in enumerate(raw.splitlines(), 1):
            if has_secret(line):
                err(f"{rel}:{i}: looks like a secret; remove it from the notes")
            if known_as & {"PROGRESS.md", "CLAUDE.local.md"} and DONE.search(line):
                warn(f"{rel}:{i}: finished task still listed (remove it)")
        # comments blanked, line numbers kept: Claude never sees them
        for i, line in enumerate(re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), raw,
                                        flags=re.S).splitlines(), 1):
            for shown in CODE.findall(line):
                if missing_path(shown, p):
                    # a ref/ path may be an example or another project's: to check, not surely wrong
                    (note if re.match("ref/", shown.strip(), re.I) else warn)(
                        f"{rel}:{i}: path that does not exist -> {shown}")
        for m in LINK.finditer(SHOWN_AS_CODE.sub("", text)):
            shown = m.group(1) or m.group(2)
            target = shown.split("#")[0]
            if not target or re.match(r"^[a-z]+:", target, re.I):
                continue
            path = os.path.normpath(os.path.join(os.path.dirname(p), urllib.parse.unquote(target)))
            if not os.path.exists(path):
                err(f"{rel}: dead link -> {shown}")
        if "CLAUDE.md" in known_as and never_filled(text):
            warn(f"{rel}: purpose never filled (write it; if the folder was never used, ask the person whether to keep it)")
        if WIKI.search(text):
            warn(f"{rel}: [[wikilinks]] left (run migrate.py wikilinks)")
        for line in lines:
            norm = re.sub(r"\s+", " ", line.strip(" -*#>\t")).lower()
            # the template's pointer to PROGRESS.md is meant to be in every project
            if len(norm) >= 40 and "progress.md" not in norm:
                seen.setdefault(norm, set()).add(rel)
    for norm, where in seen.items():
        # family rules copied into each AGENTS.md for Codex: the one allowed copy, also next to the
        # family CLAUDE.md they come from (a folder above every copy)
        agents = [w for w in where if os.path.basename(w) == "AGENTS.md"]
        source = [w for w in where if w not in agents]
        family = len(source) == 1 and os.path.basename(source[0]) == "CLAUDE.md" and agents and all(
            (os.path.dirname(a) + "/").startswith(os.path.dirname(source[0]) + "/")
            and os.path.dirname(a) != os.path.dirname(source[0]) for a in agents)
        if len(where) > 1 and not family and len(agents) != len(where):
            warn(f"same line in {len(where)} files ({', '.join(sorted(where))}): \"{norm[:70]}\"")
    for d in sorted(projects):
        if name_local(d) and git_shares(d):
            err(f"{short(d, root) or '.'}/CLAUDE.local.md: not ignored by git, your private notes "
                "would be shared (run migrate.py init --private on this folder)")
        rel = short(d, root)
        prog = os.path.join(d, "PROGRESS.md")
        if d != root and not os.path.exists(prog) and not name_local(d):
            note(f"{rel}: CLAUDE.md without PROGRESS.md (fine if nothing is open)")
        if os.path.exists(prog) and newest_work(d) > os.stat(prog).st_mtime + STALE_DAYS * 86400:
            warn(f"{rel}/PROGRESS.md: older than the work in this folder by over {STALE_DAYS} days "
                 "(update it now; Claude does it by itself when CLAUDE.md asks for it)")
        mem = os.path.join(cdir, "projects", encode_project(memory_key(d)), "memory", "MEMORY.md")
        if os.path.isfile(mem) and mem not in rep.setdefault("auto_memory", []):
            rep["auto_memory"].append(mem)
            with open(mem, encoding="utf-8", errors="replace") as fh:
                n = len([x for x in fh.read().splitlines() if x.strip()])
            if n:
                warn(f"{rel}: auto memory has {n} lines ({mem}); review it: move what is stable "
                     "into CLAUDE.md or PROGRESS.md, then remove it there")
    subs = [d for d in projects if d != root]
    twins = {}
    for d in sorted(subs):
        card = os.path.join(d, "CLAUDE.md")
        key, tail = name_key(d)
        elsewhere = os.path.islink(card) and os.path.dirname(os.path.realpath(card)) != os.path.realpath(d)
        if key and key not in COMMON_NAMES and not elsewhere:
            twins.setdefault(key, []).append((d, tail))
    for group in twins.values():
        if all(tail for _, tail in group):  # "Lesson 1", "Lesson 2": a series, not a second version
            continue
        same = [d for d, _ in group]
        # a folder inside the other is part of the same project
        same = [d for d in same if not any(d != o and d.startswith(o + os.sep) for o in same)]
        if len(same) > 1:
            note(f"projects with almost the same name: {', '.join(short(d, root) for d in same)} "
                 "(two projects: names that differ; one: a single folder)")
    if len(subs) > 1:
        # the projects folder may sit below the audited root (audit run on the home folder)
        cur, has_index = os.path.commonpath(subs), False
        while True:
            has_index = has_index or os.path.exists(os.path.join(cur, "INDEX.md"))
            if cur == root or not cur.startswith(root):
                break
            cur = os.path.dirname(cur)
        for d in subs:  # projects in several places (Desktop and Documents): one index above any of them is enough
            cur = os.path.dirname(d)
            while not has_index and cur.startswith(root) and cur != root:
                has_index = os.path.exists(os.path.join(cur, "INDEX.md"))
                cur = os.path.dirname(cur)
        if not has_index:
            warn("INDEX.md missing in the projects folder (one line per project)")
    icloud = os.path.join(os.path.expanduser("~"), "Library", "Mobile Documents")
    if root.startswith(icloud):
        for d, dirs, _ in os.walk(root):
            if ".git" in dirs:
                note(f"{short(d, root)}: git repository inside iCloud (risk of corruption)")
            dirs[:] = [x for x in dirs if x not in SKIP]
    # Claude reads AGENTS.md only when no CLAUDE.md exists in the folder or above it.
    for p in files:
        if os.path.basename(p) != "AGENTS.md":
            continue
        d, own, chain = os.path.dirname(p), "", []
        cur = d
        while True:
            for c in (os.path.join(cur, "CLAUDE.md"), os.path.join(cur, ".claude", "CLAUDE.md")):
                if os.path.isfile(c):
                    chain.append(c)
                    if cur == d:
                        with open(c, encoding="utf-8", errors="replace") as fh:
                            own += fh.read()
            if cur == root or not cur.startswith(root):
                break
            cur = os.path.dirname(cur)
        # a link to a CLAUDE.md Claude already reads hides nothing
        if chain and "@AGENTS.md" not in own and not any(same_file(p, c) for c in chain):
            warn(f"{short(p, root)}: ignored by Claude (a CLAUDE.md exists here or above); "
                 "add the line @AGENTS.md to this folder's CLAUDE.md")
    # Codex reads no AGENTS.md above the git root: a family keeps a copy in each project.
    families = {}
    for d in subs:
        families.setdefault(os.path.dirname(d), []).append(d)
    for parent, kids in families.items():
        has = [k for k in kids if os.path.isfile(os.path.join(k, "AGENTS.md"))]
        lack = [short(k, root) for k in kids if k not in has]
        if has and lack:
            warn(f"projects without AGENTS.md next to projects with one ({short(parent, root)}): "
                 f"{', '.join(sorted(lack))}; Codex sees no family rule there, copy them in")
    rep["projects"] = len(projects)
    # Claude loads the CLAUDE.md of the folder AND of every parent folder: count the whole chain inside root.
    tokens = {f["file"]: f["tokens_est"] for f in rep["files"]}
    rep["startup_tokens_est"] = {}
    for d in sorted(projects):
        total, cur = 0, d
        while True:
            for c in ("CLAUDE.md", "CLAUDE.local.md", os.path.join(".claude", "CLAUDE.md")):
                total += tokens.get(short(os.path.join(cur, c), root), 0)
            if cur == root or not cur.startswith(root):
                break
            cur = os.path.dirname(cur)
        rep["startup_tokens_est"][short(d, root)] = total
    return rep


def notes_elsewhere(home, root, skip=(), max_dirs=20000):
    """Folders holding memory files outside root: home (3 levels) and iCloud Drive (4 levels)."""
    home = os.path.realpath(home)
    root = os.path.realpath(root)
    skip = [os.path.realpath(os.path.expanduser(x)) for x in skip if x]
    icloud = os.path.join(home, "Library", "Mobile Documents", "com~apple~CloudDocs")
    found, seen = [], 0
    for base, depth in ((home, 3), (icloud, 4)):
        if not os.path.isdir(base):
            continue
        for d, dirs, files in os.walk(base):
            seen += 1
            if seen > max_dirs:
                return found
            rel = os.path.relpath(d, base)
            level = 0 if rel == "." else rel.count(os.sep) + 1
            dirs[:] = [x for x in dirs if not x.startswith(".") and x not in SKIP and x != "Library"
                       and level < depth]
            rd = os.path.realpath(d)
            if rd == root or rd.startswith(root + os.sep) or any(rd == k or rd.startswith(k + os.sep) for k in skip):
                dirs[:] = []
                continue
            if rd != home and MEMORY & set(files):
                found.append(d)
    return found


def main(argv):
    for out in (sys.stdout, sys.stderr):  # Windows: names and text with accents or symbols
        if hasattr(out, "reconfigure"):
            out.reconfigure(encoding="utf-8", errors="backslashreplace")
    opts = {}
    for flag in ("--claude-dir", "--config", "--home"):
        if flag in argv:
            i = argv.index(flag)
            if i + 1 >= len(argv):
                print(__doc__)
                return 2
            opts[flag] = argv[i + 1]
            argv = argv[:i] + argv[i + 2:]
    args = [a for a in argv if not a.startswith("--")]
    conf = opts.get("--config")
    if len(args) > 1 or (args and not os.path.isdir(args[0])) or (not args and not conf) \
            or (conf and not os.path.isdir(os.path.expanduser(conf))):
        print(__doc__)
        return 2
    if args:
        rep = audit(args[0], opts.get("--claude-dir") or conf, not_projects=(conf,))
    else:
        rep = {"root": None, "errors": [], "warnings": [], "notes": [], "files": [], "projects": 0, "startup_tokens_est": {}}
    if conf:
        audit_config(conf, rep)
        audit_ai_tools(conf, opts.get("--home"), rep)
    if args:
        home = opts.get("--home") or os.path.expanduser("~")
        cdir = opts.get("--claude-dir") or os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(home, ".claude")
        other = notes_elsewhere(home, args[0], skip=(conf, cdir))
        rep["elsewhere"] = other
        if other:
            rep["warnings"].append(f"memory files outside {rep['root']} ({len(other)} folder(s)), audit them too: "
                                   + "; ".join(other[:10]) + (" …" if len(other) > 10 else ""))
    if "--json" in argv:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    else:
        if args:
            print(f"[workspace-atomic] {rep['projects']} project(s), {len(rep['files'])} memory file(s) in {rep['root']}")
        for k, v in sorted(rep["startup_tokens_est"].items()):
            print(f"  {k}: CLAUDE.md files ~{v} tokens at start (this folder and its parents)")
        if conf:
            c = rep["config"]
            print(f"[workspace-atomic] config {c['dir']}: {len(c['files'])} file(s), "
                  f"~{c['startup_tokens_est']} tokens at every start (global, rules, own skill descriptions; "
                  "third-party and plugins not counted: /context shows all)")
            if c["third_party"]:
                print(f"  third-party skills, never edited: {len(c['third_party'])}")
            if rep["ai_tools"]:
                print("  other AIs with global rules here: " + ", ".join(
                    t["name"] + (" (same file as Claude)" if t["same_as_claude"] else "") for t in rep["ai_tools"]))
        for e in rep["errors"]:
            print(f"error: {e}")
        for w in rep["warnings"]:
            print(f"to fix: {w}")
        for n in rep["notes"]:
            print(f"for info (may stay): {n}")
        if not rep["errors"] and not rep["warnings"]:
            print("[workspace-atomic] nothing to fix" + (" (all clean)" if not rep["notes"] else ""))
    return 1 if rep["errors"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
