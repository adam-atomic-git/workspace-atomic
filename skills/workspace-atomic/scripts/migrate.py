#!/usr/bin/env python3
"""workspace-atomic: find, move and undo, without ever deleting.

Commands
  scan      [--json FILE]                    list candidate folders (read only)
  check     PLAN                             validate a plan.json, print errors and notes for the person
  apply     PLAN [--yes]                     move (dry run without --yes); links and Claude history follow; journal kept
  undo      JOURNAL [--yes]                  put everything back (dry run without --yes)
  init      [--private] PROJECT_DIR          create CLAUDE.md + PROGRESS.md from templates (never overwrite);
                                             --private: one CLAUDE.local.md instead, kept out of git (team projects)
  created   FILE...                          record notes written by hand after a tidy (INDEX.md, guide):
                                             undo sends them to the Trash too
  keep      FILE...                          copy notes before changing them: in a tidied folder into its journal,
                                             else into ~/.workspace-atomic/journal-kept-<date>.json; undo puts them back
  wikilinks DIR [--yes]                      convert [[wikilinks]] to relative markdown links (dry run without --yes)

Global options: --home DIR (tests), --claude-dir DIR (default: $CLAUDE_CONFIG_DIR or ~/.claude).
scan, check, apply and undo need macOS; init, keep and wikilinks work on any system.
Python 3.8+, standard library only. Exit code 0 = fine, 1 = errors found, 2 = bad usage.
"""
import argparse
import ctypes
import datetime as dt
import glob
import hashlib
import json
import os
import plistlib
import re
import tempfile
import shutil
import subprocess
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATES = os.path.join(os.path.dirname(HERE), "templates")

CODE_EXT = {".py", ".js", ".ts", ".tsx", ".jsx", ".swift", ".kt", ".java", ".go", ".rs", ".rb", ".php",
            ".html", ".css", ".scss", ".vue", ".svelte", ".sh", ".sql", ".c", ".cpp", ".h", ".m", ".ipynb"}
DOC_EXT = {".pdf", ".doc", ".docx", ".odt", ".pages", ".xls", ".xlsx", ".ods", ".numbers", ".csv",
           ".ppt", ".pptx", ".key", ".md", ".txt", ".rtf"}
DESIGN_EXT = {".psd", ".ai", ".fig", ".sketch", ".indd", ".afdesign", ".svg"}
# Personal and sensitive (FR, EN, ES). A folder NAMED like this is never moved; files inside need the person's ok.
SENSITIVE = re.compile(
    r"sant[eé]|health|salud|m[eé]dica|m[eé]dico|ordonnance|mutuelle|passeport|passport|pasaporte|"
    r"(carte|pi[eè]ce)s? d.identit|identity (card|document)|\bdni\b|carte.?vitale|"
    r"\bbanque\b|\bbank\b|\bbanco\b|\brib\b|\biban\b|imp[oô]ts?|\btax(es)?\b|impuestos|"
    r"fiches? de paie|payslip|bulletins? de salaire|n[oó]mina|"
    r"^identit[eé]s?$|^identity$|divorce|divorcio|password|mots? de passe|contrase[nñ]a", re.I)
# Folders that apps create and read at a fixed place: moving them breaks the app.
APP_FOLDERS = {"zoom", "microsoft user data", "outlook files", "adobe", "calibre library", "zotero", "garageband",
               "logic", "virtual machines", "virtual machines.localized", "parallels", "virtualbox vms", "utm",
               "miniconda3", "anaconda3", "miniforge3", "opt", "go", "bin", "steam", "roblox", "native instruments",
               "ableton", "arduino", "processing", "matlab", "blackmagic design", "fonts", "my games", "sync",
               "resilio sync", "pcloud drive", "box", "postman", "unity", "unreal projects", "eclipse-workspace"}
APP_PREFIXES = ("creative cloud files", "dropbox", "onedrive", "google drive", "icloud drive", "mega")
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".build", "build", "dist", "DerivedData", "Pods"}
HOME_STANDARD = {"Desktop", "Documents", "Downloads", "Library", "Applications", "Movies", "Music",
                 "Pictures", "Public", "Sites"}
SHARED_ATTR = "com.apple.metadata:kMDItemIsShared"
SF_DATALESS = 0x40000000  # file is in iCloud only: opening or moving it out downloads it
MARGIN = 1 << 30          # keep 1 GB free after downloads


def log(msg):
    print(f"[workspace-atomic] {msg}")


def key(p):
    """Compare paths the way macOS and Windows do: Unicode form, case and kind of slash do not matter."""
    return unicodedata.normalize("NFC", p).casefold().replace(os.sep, "/")


def inside(p, parent):
    return key(p).startswith(key(parent).rstrip("/") + "/")


def same_or_inside(p, parent):
    return key(p) == key(parent) or inside(p, parent)


def home_dir(args=None):
    return os.path.realpath(os.path.expanduser(getattr(args, "home", None) or "~"))


def claude_dir(args=None):
    d = getattr(args, "claude_dir", None) or os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude"
    return os.path.realpath(os.path.expanduser(d))


def cloud_roots(home):
    return [os.path.join(home, "Library", "Mobile Documents", "com~apple~CloudDocs"),
            os.path.join(home, "Library", "CloudStorage"),
            os.path.join(home, "Dropbox"), os.path.join(home, "Google Drive"), os.path.join(home, "OneDrive")]


def icloud_drive(home):
    return cloud_roots(home)[0]


# ---------- macOS file details (no extra package) ----------

try:
    _libc = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
    _libc.getxattr.restype = ctypes.c_ssize_t
    _libc.getxattr.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_size_t,
                               ctypes.c_uint32, ctypes.c_int]
except OSError:
    _libc = None


def is_shared(path):
    """True when this item is shared with other people: iCloud Drive sharing or a network share point."""
    if key(os.path.abspath(path)) in share_points():
        return True
    if not _libc:
        return False
    p, n = os.fsencode(path), SHARED_ATTR.encode()
    size = _libc.getxattr(p, n, None, 0, 0, 1)  # 1 = XATTR_NOFOLLOW
    if size <= 0:
        return False
    buf = ctypes.create_string_buffer(size)
    if _libc.getxattr(p, n, buf, size, 0, 1) <= 0:
        return False
    try:
        return bool(plistlib.loads(buf.raw))
    except Exception:
        return True  # attribute present but unreadable: treat as shared, the safe side


_SHARE_POINTS = None


def share_points():
    """Folders shared on the network (System Settings > Sharing > File Sharing), from `sharing -l`.
    CONTEXT_LADDER_SHARE_POINTS (one path per line) replaces the command in tests."""
    global _SHARE_POINTS
    if _SHARE_POINTS is None:
        env = os.environ.get("CONTEXT_LADDER_SHARE_POINTS")
        if env is not None:
            text = "".join(f"path:\t{p}\n" for p in env.splitlines() if p)
        else:
            try:
                text = subprocess.run(["/usr/sbin/sharing", "-l"], capture_output=True, text=True, timeout=20).stdout
            except (OSError, subprocess.SubprocessError):
                text = ""
        _SHARE_POINTS = {key(m.strip()) for m in re.findall(r"^path:\s*(.+)$", text, re.M)}
    return _SHARE_POINTS


def is_dataless(st):
    return bool(getattr(st, "st_flags", 0) & SF_DATALESS)


def app_names():
    names = set()
    for d in ("/Applications", os.path.expanduser("~/Applications")):
        for a in glob.glob(os.path.join(d, "*.app")):
            n = key(os.path.basename(a)[:-4])
            names.add(n)
            first = re.split(r"[ .\-_]", n)[0]
            if len(first) >= 4:
                names.add(first)
    return names


# ---------- what may never move ----------

def protected_reason(path, home):
    """Why a path must never be moved, or None."""
    p = os.path.abspath(path)
    name = os.path.basename(p)
    if key(p) in ("/", key(home)) or not inside(p, home):
        return "outside the home folder, or the home folder itself"
    rel = os.path.relpath(p, home).split(os.sep)
    if rel[0] in HOME_STANDARD and len(rel) == 1:
        return "standard system folder"
    if rel[0] == "Library" and not inside(p, icloud_drive(home)):
        return "Library (app data, or a cloud service other than iCloud Drive)"
    if rel[0] == ".Trash" or name.startswith("."):
        return "hidden or Trash"
    if key(p) in {key(c) for c in cloud_roots(home)}:
        return "cloud sync root"
    if name.endswith((".photoslibrary", ".musiclibrary", ".tvlibrary", ".app", ".photolibrary", ".localized")):
        return "library or app bundle"
    if rel[0] in ("Music", "Movies", "Pictures") and len(rel) == 2:
        return "media library folder"
    k = key(name)
    if k in APP_FOLDERS or k.startswith(APP_PREFIXES):
        return "folder used by an app (moving it breaks the app)"
    if SENSITIVE.search(name):
        return "looks personal and sensitive (the person can move it by hand)"
    return None


def shared_ancestor(p, home):
    """The folder (p itself or a parent) shared with other people, or None.
    Checks the path as written AND the real path: a parent may be a link into a shared iCloud folder
    (ex. ~/Obsidian/Clients/Sam Studio -> iCloud/Sam Studio), and moving p would empty the share."""
    for start in dict.fromkeys([p, os.path.join(os.path.realpath(os.path.dirname(p)), os.path.basename(p))]):
        d = start
        while inside(d, home):
            if is_shared(d):
                return d
            d = os.path.dirname(d)
    return None


def inspect(path, limit=None, depth=None):
    """Walk a folder once: work signals and every risk the move must know about."""
    s = {"files": 0, "code": 0, "docs": 0, "design": 0, "git": False, "bytes": 0, "latest": 0.0,
         "truncated": False, "dataless_files": 0, "dataless_bytes": 0, "shared_inside": [],
         "sensitive_inside": [], "path_bound": [], "links": []}
    base = path.rstrip(os.sep).count(os.sep)
    for d, dirs, files in os.walk(path):
        rel = os.path.relpath(d, path)
        if ".git" in dirs:
            s["git"] = True
        for x in dirs:  # before hidden folders are skipped: .venv is hidden
            if os.path.isfile(os.path.join(d, x, "pyvenv.cfg")):
                s["path_bound"].append(f"{os.path.join(rel, x)}: Python virtual environment (recreate it after the move)")
        if "conda-meta" in dirs:
            s["path_bound"].append(f"{rel}: conda environment (recreate it after the move)")
        if ".git" in files:  # a worktree: its .git file holds the absolute path of the main repository
            try:
                with open(os.path.join(d, ".git"), encoding="utf-8", errors="replace") as fh:
                    if re.match(r"gitdir:\s*/", fh.readline()):
                        s["path_bound"].append(f"{rel}: git worktree (run `git worktree repair` after the move)")
            except OSError:
                pass
        wt = os.path.join(d, ".git", "worktrees")
        if ".git" in dirs and os.path.isdir(wt) and os.listdir(wt):
            s["path_bound"].append(f"{rel}: git repository with worktrees elsewhere "
                                   "(run `git worktree repair` in it after the move)")
        if ".obsidian" in dirs:
            s["path_bound"].append(f"{rel}: Obsidian vault (open it again from its new place in Obsidian)")
        if d != path and is_shared(d):
            s["shared_inside"].append(rel)
        if d != path and SENSITIVE.search(os.path.basename(d)) and len(s["sensitive_inside"]) < 5:
            s["sensitive_inside"].append(rel)
        for x in dirs:
            if os.path.islink(os.path.join(d, x)):
                s["links"].append(os.path.join(d, x))
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not x.startswith(".")
                   and not os.path.islink(os.path.join(d, x))]
        if depth is not None and d.count(os.sep) - base >= depth:
            dirs[:] = []
        for f in files:
            fp = os.path.join(d, f)
            s["files"] += 1
            if limit and s["files"] > limit:
                s["truncated"] = True
                return s
            ext = os.path.splitext(f)[1].lower()
            s["code"] += ext in CODE_EXT
            s["docs"] += ext in DOC_EXT
            s["design"] += ext in DESIGN_EXT
            try:
                st = os.lstat(fp)  # lstat: never downloads an iCloud-only file
            except OSError:
                continue
            if os.path.islink(fp):
                s["links"].append(fp)
                continue
            s["bytes"] += st.st_size
            s["latest"] = max(s["latest"], st.st_mtime)
            if is_dataless(st):
                s["dataless_files"] += 1
                s["dataless_bytes"] += st.st_size
            if SENSITIVE.search(f) and len(s["sensitive_inside"]) < 5:
                s["sensitive_inside"].append(os.path.join(rel, f))
            if is_shared(fp):
                s["shared_inside"].append(os.path.join(rel, f))
    return s


def cmd_scan(args):
    home = home_dir(args)
    roots = [os.path.join(home, x) for x in ("Desktop", "Documents", "Downloads")] + [icloud_drive(home), home]
    apps = app_names()
    out = []
    for root in roots:
        if not os.path.isdir(root):
            continue
        try:
            names = sorted(os.listdir(root))
        except PermissionError:
            out.append({"path": root, "error": "permission denied (macOS privacy prompt refused?)"})
            continue
        for n in names:
            p = os.path.join(root, n)
            if n.startswith(".") or not os.path.isdir(p) or os.path.islink(p):
                continue
            if root == home and n in HOME_STANDARD:
                continue
            item = {"path": p, "protected": protected_reason(p, home)}
            if not item["protected"] and shared_ancestor(p, home):
                item["protected"] = "shared with other people"
            if not item["protected"]:
                sig = inspect(p, limit=3000, depth=4)
                if sig["shared_inside"]:
                    item["protected"] = "contains a folder shared with other people: " + sig["shared_inside"][0]
                sig["latest"] = dt.datetime.fromtimestamp(sig["latest"]).strftime("%Y-%m-%d") if sig["latest"] else None
                sig["links"] = len(sig["links"])
                item.update(sig)
                item["looks_like_work"] = bool(sig["git"] or sig["code"] >= 3 or sig["docs"] >= 3 or sig["design"] >= 1)
                if key(n) in apps:
                    item["maybe_app_folder"] = True
            out.append(item)
    data = {"home": home, "scanned": [r for r in roots if os.path.isdir(r)], "folders": out}
    text = json.dumps(data, ensure_ascii=False, indent=1)
    if args.json == "":  # a new folder each run: an old scan or plan can never be picked up by mistake
        args.json = os.path.join(tempfile.mkdtemp(prefix="context-ladder-"), "scan.json")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            f.write(text)
        log(f"{len(out)} folders, written to {args.json}")
    else:
        print(text)
    return 0


# ---------- links that point into a moved folder ----------

def link_target(link):
    """Absolute path a symbolic link points to (not resolving further links)."""
    t = os.readlink(link)
    return t if os.path.isabs(t) else os.path.normpath(os.path.join(os.path.dirname(link), t))


def map_path_i(p, moves):
    """(where p will be after the moves, index of the move that takes it) or (p, None). Real paths too."""
    pn = unicodedata.normalize("NFC", p)
    for i, m in enumerate(moves):
        for src in (m["from"], m["real"]):
            sn = unicodedata.normalize("NFC", src)
            if same_or_inside(pn, sn):
                return m["to"] + pn[len(sn):], i
    return p, None


def map_path(p, moves):
    return map_path_i(p, moves)[0]


def link_roots(home):
    out = [os.path.join(home, x) for x in os.listdir(home)
           if not x.startswith(".") and x not in ("Library", "Movies", "Music", "Pictures", "Applications")]
    out.append(icloud_drive(home))
    return [r for r in out if os.path.isdir(r) and not os.path.islink(r)]


def find_links(moves, home, cdir=None, max_entries=300000):
    """Symbolic links that would break: inside a moved folder, or elsewhere pointing into one
    (home folders, iCloud Drive, and Claude's config: skills or CLAUDE.md linked from a project)."""
    found, seen, n = [], set(), 0
    starts = [m["from"] for m in moves if os.path.isdir(m["from"])] + link_roots(home)
    if cdir and os.path.isdir(cdir):
        starts.append(cdir)
    dests = {key(m["to"]) for m in moves}  # a link replaced by its own file is handled by the move
    for start in starts:
        for d, dirs, files in os.walk(start):
            if d == cdir:
                dirs[:] = [x for x in dirs if x not in ("projects", "file-history", "shell-snapshots", "todos")]
            n += len(dirs) + len(files)
            if n > max_entries:
                return found, True
            for x in dirs + files:
                p = os.path.join(d, x)
                if os.path.islink(p) and p not in seen and key(p) not in dests:
                    seen.add(p)
                    found.append(p)
            dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not x.startswith(".")
                       and not os.path.islink(os.path.join(d, x))]
    fixes = []
    for link in found:
        old_abs = link_target(link)
        real_target = os.path.realpath(old_abs) if os.path.lexists(old_abs) else old_abs
        new_link, i_link = map_path_i(link, moves)
        new_abs, i_target = map_path_i(old_abs, moves)
        if i_target is None:
            new_abs, i_target = map_path_i(real_target, moves)
            if i_target is None:
                new_abs = old_abs
        old_text = os.readlink(link)
        new_text = new_abs if os.path.isabs(old_text) else os.path.relpath(new_abs, os.path.dirname(new_link))
        # A relative link moved together with its target needs nothing.
        if new_text != old_text:
            deps = sorted({i for i in (i_link, i_target) if i is not None})
            fixes.append({"link": link, "new_link": new_link, "old": old_text, "new": new_text,
                          "deps": deps, "state": "pending"})
    return fixes, False


# ---------- Claude Code history (sessions are filed by folder path) ----------

def encode_project(path):
    # Checked 14/12/2026, Claude Code 2.1.332 (real runs): every character other than A-Z a-z 0-9
    # becomes "-"; above 200 characters the name is cut at 200 and gets "-" + a hash of the path:
    # 32-bit "h*31 + char" over UTF-16 units, absolute value, base 36.
    name = re.sub(r"[^A-Za-z0-9]", "-", path)
    if len(name) <= 200:
        return name
    h = 0
    units = path.encode("utf-16-le")
    for i in range(0, len(units), 2):
        h = (h * 31 + int.from_bytes(units[i:i + 2], "little")) & 0xFFFFFFFF
    h = abs(h - (1 << 32) if h >= 1 << 31 else h)
    digits, out = "0123456789abcdefghijklmnopqrstuvwxyz", ""
    while True:
        h, d = divmod(h, 36)
        out = digits[d] + out
        if not h:
            break
    return name[:200] + "-" + out


def session_cwds(folder, only="*"):
    """Every working folder written in the sessions of a history folder (a session can change folder)."""
    out = set()
    for f in sorted(glob.glob(os.path.join(folder, only + ".jsonl"))):
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                for i, line in enumerate(fh):
                    if i > 300:
                        break
                    for c in re.findall(r'"cwd"\s*:\s*"((?:[^"\\]|\\.)*)"', line):
                        try:
                            out.add(json.loads('"' + c + '"'))
                        except ValueError:
                            pass
        except OSError:
            continue
    return out


def history_path(name, moves):
    """The folder a history folder belongs to: its name is that folder's path, encoded."""
    for m in moves:
        enc = encode_project(m["real"])
        if name == enc:
            return m["real"]
    return None


def find_history(moves, cdir):
    """Claude Code history folders that belong to a moved folder, and where they must go."""
    pdir = os.path.join(cdir, "projects")
    if not os.path.isdir(pdir):
        return []
    out = []
    for name in sorted(os.listdir(pdir)):
        d = os.path.join(pdir, name)
        if not os.path.isdir(d):
            continue
        cwd = history_path(name, moves)
        if not cwd:
            # A subfolder of a moved folder: the encoded name alone is ambiguous ("A B" = "A/B"),
            # so trust only a path the sessions themselves wrote down.
            cwd = next((c for c in session_cwds(d) if encode_project(c) == name), None)
        if not cwd:
            continue
        new, i = map_path_i(cwd, moves)
        if i is None:
            continue
        e = existing_parent(new)  # Claude files sessions under the real path (/tmp -> /private/tmp)
        target = os.path.join(pdir, encode_project(os.path.realpath(e) + new[len(e):]))
        out.append({"from": d, "to": target, "cwd": cwd, "entries": [], "deps": [i], "state": "pending"})
    return out


# ---------- other places that remember a full path (reported, never edited) ----------

def claude_json_files(home, cdir):
    """Claude Code's own state file: next to the config folder when CLAUDE_CONFIG_DIR is set, else ~/.claude.json."""
    out = [os.path.join(cdir, ".claude.json"), os.path.join(home, ".claude.json")]
    return [p for i, p in enumerate(out) if os.path.isfile(p) and p not in out[:i]]


def path_mentions(moves, home, cdir):
    """Files outside the moved folders that name an old place: shell startup files, git config,
    login items (LaunchAgents), Claude's settings and global CLAUDE.md, per-project Claude state."""
    files = [os.path.join(home, f) for f in (".zshrc", ".zprofile", ".zshenv", ".bashrc", ".bash_profile",
                                             ".profile", ".gitconfig", ".config/fish/config.fish")]
    files += sorted(glob.glob(os.path.join(home, "Library", "LaunchAgents", "*.plist")))
    files += [os.path.join(cdir, f) for f in ("settings.json", "settings.local.json", "CLAUDE.md")]
    olds = sorted({p for m in moves for p in (m["from"], m["real"])}, key=len, reverse=True)
    out = []
    for f in files:
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                text = unicodedata.normalize("NFC", fh.read())
        except OSError:
            continue
        hits = [o for o in olds if unicodedata.normalize("NFC", o) in text]
        if hits:
            out.append(f"{f} names {hits[0]} (update it after the move)")
    for f in claude_json_files(home, cdir):
        try:
            with open(f, encoding="utf-8") as fh:
                projects = json.load(fh).get("projects", {})
        except (OSError, ValueError, AttributeError):
            continue
        for p in sorted(projects):
            if map_path_i(p, moves)[1] is not None:
                out.append(f"Claude's settings for {p} (trust, allowed tools, MCP servers) stay under the old path: "
                           "trust is asked again, and MCP servers added for this project only must be added again")
    return out


# ---------- plan ----------

def load_plan(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def existing_parent(p):
    while not os.path.exists(p):
        p = os.path.dirname(p)
    return p


def mb(n):
    return f"{n / 1e6:.0f} MB" if n < 1e9 else f"{n / 1e9:.1f} GB"


def session_folders(cdir):
    """Folders this Claude conversation works in: the shell's folder, and the folder the conversation
    started in (read from its own history, found by CLAUDE_CODE_SESSION_ID): a `cd ~` does not hide it."""
    out = {os.getcwd(), os.environ.get("PWD") or os.getcwd()}
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if sid and cdir and re.fullmatch(r"[A-Za-z0-9-]+", sid):
        for f in glob.glob(os.path.join(cdir, "projects", "*", sid + ".jsonl")):
            out |= session_cwds(os.path.dirname(f), only=sid)
    return out


def review(plan, home, cdir=None):
    """Errors (block the plan) and notes (tell the person before the yes)."""
    errs, notes = [], []
    here = session_folders(cdir)
    root = plan.get("root")
    moves = plan.get("moves")
    confirmed = {key(os.path.abspath(p)) for p in plan.get("confirmed", [])}
    if not root or not os.path.isabs(root):
        return ["root: missing or not an absolute path"], notes, []
    root = os.path.abspath(root)
    if not isinstance(moves, list) or not moves:
        return ["moves: missing or empty"], notes, []
    r = protected_reason(root, home)
    if r and key(root) != key(home):
        errs.append(f"root {root}: {r}")
    for k in ("Documents", "Desktop", "Downloads"):
        if same_or_inside(root, os.path.join(home, k)):
            errs.append(f"root {root}: inside {k} (often synced); use the home folder")
    for c in cloud_roots(home):
        if same_or_inside(root, c):
            errs.append(f"root {root}: inside a cloud folder; use the home folder")
    apps = app_names()
    checked, dsts, need = [], [], 0
    for i, m in enumerate(moves):
        src, dst = m.get("from"), m.get("to")
        tag = f"move {i + 1}"
        if not src or not dst or not os.path.isabs(src) or not os.path.isabs(dst):
            errs.append(f"{tag}: from/to must be absolute paths")
            continue
        src, dst = os.path.abspath(src), os.path.abspath(dst)
        if not os.path.lexists(src):
            errs.append(f"{tag}: source does not exist: {src}")
            continue
        if os.path.islink(src):
            errs.append(f"{tag}: source is a symbolic link: {src}")
            continue
        r = protected_reason(src, home)
        if r:
            errs.append(f"{tag}: {src} is protected ({r})")
        sh = shared_ancestor(src, home)
        if sh:
            errs.append(f"{tag}: {src} is shared with other people ({sh}); moving it breaks the share")
        if not inside(dst, root):
            errs.append(f"{tag}: destination outside root: {dst}")
        link_swap = os.path.islink(dst) and os.path.realpath(dst) == os.path.realpath(src) and os.path.isfile(src)
        if os.path.lexists(dst) and not link_swap:
            errs.append(f"{tag}: destination already exists (no overwrite): {dst}")
        if link_swap:
            notes.append(f"{tag}: the link {dst} is replaced by the file it points to (undo puts the link back)")
        for other in dsts:
            if key(other) == key(dst):
                errs.append(f"{tag}: two moves to the same destination: {dst}")
            elif inside(dst, other) or inside(other, dst):
                errs.append(f"{tag}: {dst} and {other}: one destination inside another would mix two folders")
        dsts.append(dst)
        if same_or_inside(root, src) or inside(dst, src):
            errs.append(f"{tag}: cannot move a folder into itself: {src}")
        elif os.stat(src).st_dev != os.stat(existing_parent(dst)).st_dev:
            errs.append(f"{tag}: different disk (would copy then delete): {src}")
        for a in checked:
            if inside(src, a) or inside(a, src):
                errs.append(f"{src} and {a}: one is inside the other; move the parent only, or split the plan")
        checked.append(src)
        for h in here:
            if same_or_inside(os.path.realpath(h), os.path.realpath(src)):
                errs.append(f"{tag}: Claude is working inside {src}; moving it under Claude breaks this conversation. "
                            "Start Claude again from the home folder (cd ~ then claude), then run the plan")
                break
        if os.path.isdir(src):
            s = inspect(src)
            if s["shared_inside"]:
                errs.append(f"{tag}: {src} contains something shared with other people: {s['shared_inside'][0]}")
            ok = key(src) in confirmed
            if s["sensitive_inside"] and not ok:
                errs.append(f"{tag}: {src} contains private-looking items ({', '.join(s['sensitive_inside'][:3])}); "
                            "ask the person, then add the path to \"confirmed\"")
            if key(os.path.basename(src)) in apps and not ok:
                errs.append(f"{tag}: {src} has the name of an installed app (it may use this folder); "
                            "ask the person, then add the path to \"confirmed\"")
            for b in s["path_bound"]:
                notes.append(f"{tag}: {b}")
            if s["dataless_files"]:
                need += s["dataless_bytes"]
                notes.append(f"{tag}: {s['dataless_files']} file(s), {mb(s['dataless_bytes'])}, are only in iCloud; "
                             "moving downloads them (needs internet, can take time)")
        if inside(src, icloud_drive(home)):
            notes.append(f"{tag}: {src} leaves iCloud Drive: it will no longer be on the iPhone or other Macs")
    for i, dst in enumerate(dsts):
        for j, src in enumerate(checked):  # checked[j] and dsts[j] belong to the same move
            if i != j and inside(dst, src):
                errs.append(f"{dst}: destination inside {src}, which moves too; pick a place outside it")
    if need and need + MARGIN > shutil.disk_usage(existing_parent(root)).free:
        errs.append(f"not enough free space to download {mb(need)} from iCloud (keep 1 GB spare)")
    return errs, notes, dsts


def prepared(plan):
    return [{"from": os.path.abspath(m["from"]), "real": os.path.realpath(m["from"]),
             "to": os.path.abspath(m["to"])} for m in plan["moves"]]


def cmd_check(args):
    home = home_dir(args)
    plan = load_plan(args.plan)
    errs, notes, _ = review(plan, home, claude_dir(args))
    for e in errs:
        log(f"error: {e}")
    if not errs:
        moves = prepared(plan)
        cdir = claude_dir(args)
        fixes, truncated = find_links(moves, home, cdir)
        for f in fixes:
            notes.append(f"link follows the move: {f['link']} -> {f['new']}")
        if truncated:
            notes.append("too many files to check every link; a link elsewhere may break")
        for h in find_history(moves, cdir):
            notes.append(f"Claude history follows: {h['cwd']}" if h.get("to") else
                         f"Claude history stays behind ({h['skip']}): {h['cwd']}")
        notes += path_mentions(moves, home, cdir)
    for n in notes:
        log(f"note: {n}")
    if not errs:
        log("plan OK")
    return 1 if errs else 0


# ---------- apply / undo ----------

def relink(link, text):
    """Point a symbolic link elsewhere in one step: there is never a moment without the link."""
    tmp = link + ".context-ladder-tmp"
    if os.path.lexists(tmp):
        os.unlink(tmp)  # our own leftover from a crash, never a person's file
    os.symlink(text, tmp)
    os.replace(tmp, link)


def write_journal(path, journal):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(journal, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def move_history(h, save):
    """Move one Claude history folder; merge entry by entry when the new folder already exists.
    save() writes the journal after each step, so undo knows every entry moved even after a crash."""
    if not os.path.lexists(h["to"]):
        h["whole"] = True
        h["state"] = "moving"
        save()
        os.rename(h["from"], h["to"])
        return
    h["state"] = "moving"
    for e in sorted(os.listdir(h["from"])):
        a, b = os.path.join(h["from"], e), os.path.join(h["to"], e)
        if os.path.lexists(b):
            log(f"warning: Claude history kept in old place (same name exists): {a}")
            continue
        h["entries"].append(e)
        save()
        os.rename(a, b)


def cmd_apply(args):
    home = home_dir(args)
    plan = load_plan(args.plan)
    errs, notes, _ = review(plan, home, claude_dir(args))
    if errs:
        for e in errs:
            log(f"error: {e}")
        log("nothing moved")
        return 1
    root = os.path.abspath(plan["root"])
    moves = prepared(plan)
    cdir = claude_dir(args)
    fixes, _ = find_links(moves, home, cdir)
    history = [h for h in find_history(moves, cdir) if h.get("to")]
    if not args.yes:
        for m in moves:
            print(f"would move: {m['from']}  ->  {m['to']}")
        for f in fixes:
            print(f"would repoint link: {f['new_link']}  ->  {f['new']}")
        for h in history:
            print(f"would move Claude history of: {h['cwd']}")
        log("dry run, add --yes to move")
        return 0
    made = missing_dirs(root)  # folders the tidy creates: undo removes them again if left empty
    jdir = os.path.join(root, ".context-ladder")
    os.makedirs(jdir, exist_ok=True)
    jpath = os.path.join(jdir, "journal-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S") + ".json")
    journal = {"root": root, "created": dt.datetime.now().isoformat(timespec="seconds"),
               "moves": [{"from": m["from"], "to": m["to"], "state": "pending"} for m in moves],
               "links": fixes, "history": history, "home": home, "made_dirs": made, "created_files": []}
    write_journal(jpath, journal)
    mentions = path_mentions(moves, home, cdir)  # read before the move: old paths still exist
    for m in journal["moves"]:
        try:
            journal["made_dirs"] += [d for d in missing_dirs(os.path.dirname(m["to"])) if d not in journal["made_dirs"]]
            os.makedirs(os.path.dirname(m["to"]), exist_ok=True)
            if os.path.islink(m["to"]) and os.path.realpath(m["to"]) == os.path.realpath(m["from"]):
                m["replaced_link"] = os.readlink(m["to"])
            elif os.path.lexists(m["to"]):
                raise OSError("destination appeared meanwhile")
            m["state"] = "moving"
            write_journal(jpath, journal)
            if "replaced_link" in m:
                os.unlink(m["to"])  # only the link; the file it pointed to is what moves here
            os.rename(m["from"], m["to"])
            m["state"] = "done"
        except OSError as e:
            m["state"] = "failed"
            m["error"] = str(e)
            log(f"error: {m['from']}: {e}")
            log("stopped: the next moves were not made (undo puts back what moved)")
            write_journal(jpath, journal)
            break
        write_journal(jpath, journal)
    moved = [m for m in journal["moves"] if m["state"] == "done"]
    done = {i for i, m in enumerate(journal["moves"]) if m["state"] == "done"}

    def follows(x):  # a link or history follows only moves that really happened
        if set(x.get("deps", [])) <= done:
            return True
        x["state"] = "skipped"
        write_journal(jpath, journal)
        return False

    for f in fixes:
        if not follows(f):
            continue
        try:
            if not os.path.islink(f["new_link"]) or os.readlink(f["new_link"]) != f["old"]:
                raise OSError("link changed meanwhile")
            relink(f["new_link"], f["new"])
            f["state"] = "done"
        except OSError as e:
            f["state"] = "failed"
            f["error"] = str(e)
            log(f"warning: link not repointed: {f['new_link']}: {e}")
        write_journal(jpath, journal)
    for h in history:
        if not follows(h):
            continue
        try:
            move_history(h, lambda: write_journal(jpath, journal))
            h["state"] = "done"
        except OSError as e:
            h["state"] = "failed"
            h["error"] = str(e)
            log(f"warning: Claude history not moved: {h['from']}: {e}")
        write_journal(jpath, journal)
    log(f"{len(moved)}/{len(journal['moves'])} moved, {sum(f['state'] == 'done' for f in fixes)} link(s) repointed, "
        f"{sum(h['state'] == 'done' for h in history)} Claude history folder(s) moved.")
    if moved:
        for n in mentions:
            log(f"to do by hand: {n}")
    log(f"Journal: {jpath}")
    return 0 if len(moved) == len(journal["moves"]) else 1


def mac_only():
    log("error: moving folders works on macOS only. On this system, set up memory in place: "
        "init PROJECT_DIR (or init --private for a shared project), then audit.py.")
    return 1


def cmd_undo(args):
    with open(args.journal, encoding="utf-8") as f:
        journal = json.load(f)
    if journal.get("kind") == "wikilinks":
        return undo_wikilinks(journal, args)
    if journal.get("kind") != "kept" and sys.platform != "darwin":
        return mac_only()
    errs = 0

    def act(desc, fn):
        if not args.yes:
            print(f"would {desc}")
            return
        fn()
        write_journal(args.journal, journal)

    errs += restore_kept(journal, act)  # notes copied before a change: first, while still at their place
    if journal.get("kind") == "kept":
        log("dry run, add --yes to put the notes back" if not args.yes else f"undo finished, {errs} error(s)")
        return 1 if errs else 0

    for c in journal.get("created_files", []):  # notes the tidy wrote: first, while still at their place
        if c.get("state") == "undone" or not os.path.lexists(c["path"]):
            continue
        def drop(c=c):
            to_trash(c["path"], journal)
            c["state"] = "undone"
        act(f"send to the Trash the note the tidy created: {c['path']}", drop)
    for h in reversed(journal.get("history", [])):
        if h.get("state") not in ("done", "moving", "failed"):  # moving/failed: stopped halfway
            continue
        if h.get("whole"):
            if os.path.lexists(h["from"]) or not os.path.lexists(h["to"]):
                if h["state"] == "done":
                    log(f"error: Claude history cannot go back: {h['to']}")
                    errs += 1
                continue
            def whole(h=h):
                os.rename(h["to"], h["from"])
                h["state"] = "undone"
            act(f"move Claude history back: {h['cwd']}", whole)
        elif h.get("entries"):
            def back(h=h):
                for e in h["entries"]:
                    a, b = os.path.join(h["to"], e), os.path.join(h["from"], e)
                    if os.path.lexists(a) and not os.path.lexists(b):
                        os.rename(a, b)
                h["state"] = "undone"
            act(f"move Claude history back: {h['cwd']}", back)
    for f in reversed(journal.get("links", [])):
        if f.get("state") != "done":
            continue
        if not os.path.islink(f["new_link"]) or os.readlink(f["new_link"]) != f["new"]:
            log(f"error: link changed since, left as is: {f['new_link']}")
            errs += 1
            continue
        def restore(f=f):
            relink(f["new_link"], f["old"])
            f["state"] = "undone"
        act(f"restore link: {f['new_link']} -> {f['old']}", restore)
    for m in reversed(journal["moves"]):
        if m["state"] == "moving":  # stopped mid-move: find out where it is
            m["state"] = "done" if os.path.lexists(m["to"]) and not os.path.lexists(m["from"]) else "pending"
            if m["state"] == "pending" and "replaced_link" in m and not os.path.lexists(m["to"]):
                act(f"restore link: {m['to']} -> {m['replaced_link']}",
                    lambda m=m: os.symlink(m["replaced_link"], m["to"]))  # stopped between unlink and move
        if m["state"] != "done":
            continue
        if not os.path.lexists(m["to"]):
            log(f"error: no longer there: {m['to']}")
            errs += 1
            continue
        if os.path.lexists(m["from"]):
            log(f"error: original place is taken again: {m['from']}")
            errs += 1
            continue
        def back(m=m):
            os.makedirs(os.path.dirname(m["from"]), exist_ok=True)
            os.rename(m["to"], m["from"])
            if "replaced_link" in m:
                os.symlink(m["replaced_link"], m["to"])
            m["state"] = "undone"
        act(f"move back: {m['to']}  ->  {m['from']}", back)
    root = journal.get("root")
    # Dry run: what --yes would take away (moves that can go back, created notes), so the list matches.
    gone = set() if args.yes else would_go(journal)
    for d in reversed(journal.get("made_dirs", [])):  # deepest first; the root before the folders above it
        if not os.path.isdir(d):
            continue
        left = {os.path.join(d, n) for n in os.listdir(d)} - gone - {os.path.join(d, ".DS_Store")}
        if d == root:
            ladder = os.path.join(root, ".context-ladder")
            left.discard(ladder)
            mine = {os.path.basename(args.journal), journal.get("kept_dir")}
            others = set(os.listdir(ladder)) - mine if os.path.isdir(ladder) else set()
            if others:  # other journals or backups (wikilinks): never hidden in the Trash
                log(f"kept: {root} (its .context-ladder holds other journals or backups)")
                continue
            if left:
                continue
            gone.add(d)
            if not args.yes:
                print(f"would send to the Trash the folder the tidy created, with this journal: {root}")
            else:
                journal["root_trashed"] = True
                write_journal(args.journal, journal)
                to_trash(root, journal)
                log(f"the folder {root} went to the Trash, with the journal")
            continue
        if left:
            continue
        gone.add(d)
        def rm(d=d):
            junk = os.path.join(d, ".DS_Store")
            if os.path.isfile(junk):
                os.remove(junk)
            os.rmdir(d)
        if not args.yes:
            print(f"would remove the empty folder the tidy created: {d}")
        elif d.startswith(root + os.sep) or not journal.get("root_trashed"):
            act(f"remove the empty folder the tidy created: {d}", rm)
        else:
            rm()  # above the trashed root: the journal is gone with it, nothing left to update
    if not args.yes:
        log("dry run, add --yes to put everything back")
    else:
        log(f"undo finished, {errs} error(s)")
    return 1 if errs else 0


def missing_dirs(path):
    """Folders that do not exist yet on the way to path, top first."""
    out = []
    path = os.path.abspath(path)
    while not os.path.lexists(path) and os.path.dirname(path) != path:
        out.append(path)
        path = os.path.dirname(path)
    return out[::-1]


def would_go(journal):
    """Dry run: paths undo will really take away (moves that can go back, created notes still there)."""
    gone = {m["to"] for m in journal.get("moves", []) if m.get("state") == "done"
            and os.path.lexists(m["to"]) and not os.path.lexists(m["from"])}
    gone |= {c["path"] for c in journal.get("created_files", [])
             if c.get("state") != "undone" and os.path.lexists(c["path"])}
    return gone


# not a Mac: a folder of ours, the system's own bin has no simple command
TRASH, TRASH_NAME = (((".Trash",), "the Trash") if sys.platform == "darwin" else
                     ((".workspace-atomic", "replaced"), "~/.workspace-atomic/replaced"))


def to_trash(path, journal):
    """Trash, never delete: macOS `trash` for the real home, else the home's .Trash folder (tests)."""
    home = journal.get("home") or os.path.expanduser("~")
    if sys.platform == "darwin" and os.path.realpath(home) == os.path.realpath(os.path.expanduser("~")) and shutil.which("trash"):
        if subprocess.run(["trash", path], capture_output=True).returncode == 0:
            return
    bin_ = os.path.join(home, *TRASH)
    os.makedirs(bin_, exist_ok=True)
    dst = os.path.join(bin_, os.path.basename(path))
    if os.path.lexists(dst):
        dst += " " + dt.datetime.now().strftime("%H%M%S%f")
    shutil.move(path, dst)  # maybe on another disk


def tidy_journal(path):
    """Latest tidy journal of a root holding path, or None."""
    cur = os.path.dirname(os.path.abspath(path))
    while True:
        found = sorted(glob.glob(os.path.join(cur, ".context-ladder", "journal-*.json")), reverse=True)
        for j in found:
            try:
                with open(j, encoding="utf-8") as f:
                    if json.load(f).get("kind") != "wikilinks":
                        return j
            except (OSError, ValueError):
                continue
        if os.path.dirname(cur) == cur:
            return None
        cur = os.path.dirname(cur)


def record_created(path):
    """Record a note written after the tidy. Returns True, False (no journal) or a refusal reason."""
    path = os.path.abspath(path)
    j = tidy_journal(path)
    if not j:
        return False
    with open(j, encoding="utf-8") as f:
        journal = json.load(f)
    if any(same_or_inside(path, m["to"]) for m in journal.get("moves", []) if m.get("state") == "done") \
            and os.path.basename(path) not in ("CLAUDE.md", "PROGRESS.md", "CLAUDE.local.md"):
        return "inside a moved folder: it belongs to the person"
    born = getattr(os.stat(path), "st_birthtime", None)
    since = dt.datetime.fromisoformat(journal["created"]).timestamp() if journal.get("created") else None
    if born is not None and since is not None and born < since - 1:
        return "older than the tidy: it was already there"
    files = journal.setdefault("created_files", [])
    if not any(c["path"] == path for c in files):
        files.append({"path": path, "state": "created"})
        write_journal(j, journal)
    return True


def cmd_created(args):
    errs = 0
    for p in args.files:
        if not os.path.isfile(p):
            log(f"error: not a file: {p}")
            errs += 1
        elif isinstance(r := record_created(p), str):
            log(f"error: not recorded, {r}: {p}")
            errs += 1
        elif r:
            print(f"recorded for undo: {os.path.abspath(p)}")
        else:
            print(f"no tidy journal above {p}: nothing to record")
    return 1 if errs else 0


def restore_kept(journal, act):
    """Put back notes copied by `keep`; the version changed since goes to the Trash, never lost."""
    errs = 0
    for k in journal.get("kept_files", []):
        if k.get("state") != "kept":
            continue
        if not os.path.isfile(k["backup"]):
            log(f"error: the copy is gone, note left as is: {k['path']} (copy was {k['backup']})")
            errs += 1
            continue
        if not os.path.isfile(k["path"]):  # moved or removed on purpose since: never brought back silently
            log(f"error: note no longer at its place, left as is (original kept in {k['backup']}): {k['path']}")
            errs += 1
            continue
        with open(k["path"], "rb") as fh, open(k["backup"], "rb") as fb:
            if sha(fh.read()) == sha(fb.read()):
                continue  # never changed, or already back
        def back(k=k):
            to_trash(k["path"], journal)
            shutil.copy2(k["backup"], k["path"])
            k["state"] = "undone"
        act(f"restore the note as it was before: {k['path']} (the version changed since goes to {TRASH_NAME})", back)
    return errs


def below(path):
    """Full path turned into one that can sit under a backup folder: "/a/b" -> "a/b", "C:\\a\\b" -> "C\\a\\b"."""
    return re.sub(r"^([A-Za-z]):", r"\1", path).lstrip("\\/")


def cmd_keep(args):
    """Copy notes before changing them, so undo can put them back exactly."""
    errs, stamp = 0, dt.datetime.now().strftime("%Y%m%d")
    for p in args.files:
        path = os.path.realpath(p)  # a link: keep the note it points to, the link stays a link
        if not os.path.isfile(path):
            log(f"error: not a file: {p}")
            errs += 1
            continue
        j = tidy_journal(path) if sys.platform == "darwin" else None  # tidied on a Mac, then synced: only a Mac can undo that journal
        if j:
            with open(j, encoding="utf-8") as f:
                journal = json.load(f)
            if any(c["path"] == path for c in journal.get("created_files", [])):
                print(f"no copy needed, created by the tidy (undo removes it): {path}")
                continue
            journal.setdefault("kept_dir", "kept-" + os.path.basename(j)[len("journal-"):-len(".json")])
            bdir = os.path.join(os.path.dirname(j), journal["kept_dir"])
            root = journal.get("root") or os.path.dirname(os.path.dirname(j))
            rel = os.path.relpath(path, root) if inside(path, root) else below(path)
        else:
            base = os.path.join(home_dir(args), ".workspace-atomic")
            j = os.path.join(base, f"journal-kept-{stamp}.json")
            if os.path.isfile(j):
                with open(j, encoding="utf-8") as f:
                    journal = json.load(f)
            else:
                journal = {"kind": "kept", "home": home_dir(args), "kept_files": []}
            bdir = os.path.join(base, f"kept-{stamp}")
            rel = below(path)
            for other in sorted(glob.glob(os.path.join(base, "journal-kept-*.json"))):  # kept another day
                with open(other, encoding="utf-8") as f:
                    if any(k["path"] == path and k.get("state") == "kept" for k in json.load(f).get("kept_files", [])):
                        j = other
                        with open(j, encoding="utf-8") as f2:
                            journal = json.load(f2)
                        break
        files = journal.setdefault("kept_files", [])
        old = next((k for k in files if k["path"] == path and k.get("state") == "kept"), None)
        if old:
            print(f"already kept (first copy stays the original): {old['backup']}")
        else:
            b = os.path.join(bdir, rel)
            if os.path.lexists(b):
                b += "." + dt.datetime.now().strftime("%H%M%S%f")
            os.makedirs(os.path.dirname(b), exist_ok=True)
            shutil.copy2(path, b)
            files.append({"path": path, "backup": b, "state": "kept"})
            os.makedirs(os.path.dirname(j), exist_ok=True)
            write_journal(j, journal)
            print(f"kept: {path}  ->  {b}")
        print(f"Journal: {j}")
    return 1 if errs else 0


# ---------- memory files ----------

def cmd_init(args):
    proj = os.path.abspath(args.project)
    if not os.path.isdir(proj):
        log(f"error: not a folder: {proj}")
        return 1
    name = os.path.basename(proj)
    if args.private:
        return init_private(proj, name)
    for t in ("CLAUDE.md", "PROGRESS.md"):
        dst = os.path.join(proj, t)
        alt = os.path.join(proj, ".claude", "CLAUDE.md")
        if os.path.lexists(dst) or (t == "CLAUDE.md" and os.path.lexists(alt)):
            print(f"kept (already there): {dst if os.path.lexists(dst) else alt}")
            continue
        with open(os.path.join(TEMPLATES, t), encoding="utf-8") as f:
            text = f.read().replace("{{name}}", name)
        if t == "CLAUDE.md" and os.path.isfile(os.path.join(proj, "AGENTS.md")):
            # Claude stops reading AGENTS.md once a CLAUDE.md exists here or above: import it.
            text = text.replace("- **Read also**:", "- **Rules shared with other AI tools**: @AGENTS.md\n- **Read also**:", 1)
        with open(dst, "x", encoding="utf-8") as f:
            f.write(text)
        print(f"created: {dst}")
        record_created(dst)  # inside a tidied root: undo removes it too
    return 0


def init_private(proj, name):
    """Personal notes in a shared project: CLAUDE.local.md (read after CLAUDE.md), never committed."""
    dst = os.path.join(proj, "CLAUDE.local.md")
    if os.path.lexists(dst):
        print(f"kept (already there): {dst}")
    else:
        with open(os.path.join(TEMPLATES, "CLAUDE.local.md"), encoding="utf-8") as f:
            text = f.read().replace("{{name}}", name)
        with open(dst, "x", encoding="utf-8") as f:
            f.write(text)
        print(f"created: {dst}")
        record_created(dst)
    gitdir = os.path.join(proj, ".git")
    if not os.path.isdir(gitdir):
        print("note: no git repository here (or a worktree): if this folder is shared, keep CLAUDE.local.md out of it")
        return 0
    # .git/info/exclude is this copy's own ignore list: the team's .gitignore stays untouched.
    excl = os.path.join(gitdir, "info", "exclude")
    os.makedirs(os.path.dirname(excl), exist_ok=True)
    lines = open(excl, encoding="utf-8").read().splitlines() if os.path.exists(excl) else []
    if "CLAUDE.local.md" not in lines and "/CLAUDE.local.md" not in lines:
        with open(excl, "a", encoding="utf-8") as f:
            f.write(("\n" if lines and lines[-1] != "" else "") + "CLAUDE.local.md\n")
        print(f"kept out of git: {excl}")
    return 0


WIKI = re.compile(r"(!?)\[\[([^\]|#]+)(#[^\]|]*)?(?:\|([^\]]*))?\]\]")
CODE = re.compile(r"(```.*?```|~~~.*?~~~|`[^`\n]*`)", re.S)


def md_target(rel):
    return f"<{rel}>" if re.search(r"[\s()<>]", rel) else rel


def cmd_wikilinks(args):
    base = os.path.abspath(args.dir)
    index = {}
    for d, dirs, files in os.walk(base):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not x.startswith(".")]
        for f in files:
            index.setdefault(key(f), []).append(os.path.join(d, f))
            if f.lower().endswith(".md"):
                index.setdefault(key(f[:-3]), []).append(os.path.join(d, f))
    changed, unresolved, todo = 0, [], []
    md_files = sorted({p for ps in index.values() for p in ps if p.lower().endswith(".md")})
    for p in md_files:
        with open(p, encoding="utf-8", errors="surrogateescape", newline="") as f:  # line endings kept as they are
            text = f.read()

        def repl(m):
            bang, target, anchor, alias = m.group(1), m.group(2).strip(), m.group(3) or "", m.group(4)
            hits = index.get(key(os.path.basename(target)), [])
            if len(hits) != 1:
                unresolved.append(f"{p}: [[{target}]] ({'not found' if not hits else 'ambiguous'})")
                return m.group(0)
            rel = os.path.relpath(hits[0], os.path.dirname(p)).replace(os.sep, "/")
            label = alias or (target + anchor.replace("#", " > ") if anchor else target)
            frag = ""
            if anchor and not anchor.startswith("#^"):
                frag = "#" + re.sub(r"[^\w\- ]", "", anchor[1:]).strip().lower().replace(" ", "-")
            return f"{bang}[{'' if bang else label}]({md_target(rel)}{frag})"

        # Code blocks and inline code are kept exactly as they are.
        parts = CODE.split(text)
        new = "".join(x if i % 2 else WIKI.sub(repl, x) for i, x in enumerate(parts))
        if new != text:
            changed += 1
            todo.append((p, new))
            if not args.yes:
                print(f"would update: {p}")
    if args.yes and todo:
        # Keep every original first: undo puts the notes back exactly as they were.
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        jdir = os.path.join(base, ".context-ladder")
        bdir = os.path.join(jdir, "wikilinks-" + stamp)
        jpath = os.path.join(jdir, f"journal-wikilinks-{stamp}.json")
        journal = {"kind": "wikilinks", "dir": base, "files": []}
        for p, new in todo:
            b = os.path.join(bdir, os.path.relpath(p, base))
            os.makedirs(os.path.dirname(b), exist_ok=True)
            shutil.copy2(p, b)
            journal["files"].append({"path": p, "backup": b, "sha_new": sha(new.encode("utf-8", "surrogateescape")),
                                     "state": "pending"})
        write_journal(jpath, journal)
        for f, (p, new) in zip(journal["files"], todo):
            with open(p, "w", encoding="utf-8", errors="surrogateescape", newline="") as fh:
                fh.write(new)
            f["state"] = "done"
        write_journal(jpath, journal)
        log(f"Journal: {jpath}")
    for u in unresolved:
        log(f"left as is: {u}")
    log(f"{changed} file(s) {'updated' if args.yes else 'to update (dry run, add --yes)'}")
    return 0


def sha(data):
    return hashlib.sha256(data).hexdigest()


def undo_wikilinks(journal, args):
    errs = 0
    for f in journal["files"]:
        if f["state"] == "undone":
            continue
        try:
            with open(f["path"], "rb") as fh:
                now = sha(fh.read())
        except OSError:
            now = None
        with open(f["backup"], "rb") as fh:
            old = sha(fh.read())
        if now == old:
            f["state"] = "undone"  # never changed (stopped before this file) or already back
            continue
        if now != f["sha_new"]:
            log(f"error: note edited since, left as is (original kept in {f['backup']}): {f['path']}")
            errs += 1
            continue
        if not args.yes:
            print(f"would restore: {f['path']}")
            continue
        shutil.copy2(f["backup"], f["path"])
        f["state"] = "undone"
        write_journal(args.journal, journal)
    log("dry run, add --yes to put the notes back" if not args.yes else f"undo finished, {errs} error(s)")
    return 1 if errs else 0


def main(argv=None):
    for out in (sys.stdout, sys.stderr):  # Windows: names and text with accents or symbols
        if hasattr(out, "reconfigure"):
            out.reconfigure(encoding="utf-8", errors="backslashreplace")
    ap = argparse.ArgumentParser(prog="migrate.py", description=__doc__.split("\n")[0])
    ap.add_argument("--home", help="home folder (tests); default: ~")
    ap.add_argument("--claude-dir", help="Claude Code config folder; default: $CLAUDE_CONFIG_DIR or ~/.claude")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan"); s.add_argument("--json", nargs="?", const=""); s.set_defaults(f=cmd_scan)
    s = sub.add_parser("check"); s.add_argument("plan"); s.set_defaults(f=cmd_check)
    s = sub.add_parser("apply"); s.add_argument("plan"); s.add_argument("--yes", action="store_true"); s.set_defaults(f=cmd_apply)
    s = sub.add_parser("undo", description="Without --yes: dry run, prints what goes back where and what stays. Show that to the person in plain words and wait. Add --yes only after their explicit yes to that list: a request to undo is not that yes."); s.add_argument("journal"); s.add_argument("--yes", action="store_true", help="only after the person said yes to the dry run"); s.set_defaults(f=cmd_undo)
    s = sub.add_parser("init"); s.add_argument("--private", action="store_true"); s.add_argument("project"); s.set_defaults(f=cmd_init)
    s = sub.add_parser("created"); s.add_argument("files", nargs="+"); s.set_defaults(f=cmd_created)
    s = sub.add_parser("keep"); s.add_argument("files", nargs="+"); s.set_defaults(f=cmd_keep)
    s = sub.add_parser("wikilinks"); s.add_argument("dir"); s.add_argument("--yes", action="store_true"); s.set_defaults(f=cmd_wikilinks)
    args = ap.parse_args(argv)
    if args.cmd in ("scan", "check", "apply") and sys.platform != "darwin":
        return mac_only()
    return args.f(args)


if __name__ == "__main__":
    sys.exit(main())
