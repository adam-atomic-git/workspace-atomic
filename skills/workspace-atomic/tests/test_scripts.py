#!/usr/bin/env python3
"""Tests of scripts/migrate.py and scripts/audit.py on a fake messy home folder.
Run: python3 tests/test_scripts.py   (exit 0 = all pass). Standard library only.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIGRATE = os.path.join(ROOT, "scripts", "migrate.py")
AUDIT = os.path.join(ROOT, "scripts", "audit.py")


# variables of the real session that would lead a script out of the fake home
REAL_MAC = {"CLAUDE_CODE_SESSION_ID", "CODEX_HOME", "COPILOT_HOME", "VIBE_HOME"}


mac = unittest.skipUnless(sys.platform == "darwin", "moving folders is for macOS only")


def set_shared(path):
    """Mark a folder the way macOS marks an iCloud folder shared with other people."""
    import ctypes, plistlib
    libc = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
    v = plistlib.dumps(True, fmt=plistlib.FMT_BINARY)
    assert libc.setxattr(os.fsencode(path), b"com.apple.metadata:kMDItemIsShared", v, len(v), 0, 0) == 0


def run(script, *args, cwd=None, env=None):
    if script == AUDIT and "--home" not in args:  # never scan the real home folder
        env = {"HOME": tempfile.gettempdir() + "/no-such-home", **(env or {})}
    if env and "HOME" in env:
        env = {**env, "USERPROFILE": env["HOME"]}  # its name on Windows
    r = subprocess.run([sys.executable, script, *args], capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=cwd,
                       env={**{k: v for k, v in os.environ.items() if k not in REAL_MAC}, **(env or {})})
    return r.returncode, r.stdout + r.stderr


def write(path, text="x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def snapshot(base):
    """Every file under base: content hash -> count (moves keep it identical)."""
    out = {}
    for d, _, files in os.walk(base):
        for f in files:
            if ".context-ladder" in d:
                continue
            with open(os.path.join(d, f), "rb") as fh:
                h = hashlib.sha1(fh.read() + f.encode()).hexdigest()
            out[h] = out.get(h, 0) + 1
    return out


class FakeHome(unittest.TestCase):
    def test_finished_numbered_and_plus_tasks(self):
        r = self.root
        write(f"{r}/shop/CLAUDE.md", "# Shop\n**Purpose**: sell bread\n")
        write(f"{r}/shop/PROGRESS.md", "1. [x] Order flour\n1) [X] Order yeast\n+ [x] Buy salt\n2. [ ] Paint sign\n- [ ] Open shop\n")
        _, out = run(AUDIT, r, "--home", r)
        for line in (1, 2, 3):
            self.assertIn(f"PROGRESS.md:{line}: finished task still listed", out)
        self.assertNotIn("PROGRESS.md:4: finished", out)
        self.assertNotIn("PROGRESS.md:5: finished", out)

    def setUp(self):
        self.home = os.path.realpath(tempfile.mkdtemp(prefix="cl-home-"))
        h = self.home
        write(f"{h}/Documents/site boulangerie/index.html", "<h1>Boulangerie</h1>")
        write(f"{h}/Documents/site boulangerie/style.css", "h1{}")
        write(f"{h}/Documents/site boulangerie/app.js", "1")
        write(f"{h}/Documents/site boulangerie/.git/HEAD", "ref")
        write(f"{h}/Desktop/mon appli/main.swift", "print(1)")
        write(f"{h}/Desktop/mon appli/notes.md", "voir [[Idees]]")
        write(f"{h}/Desktop/Impots 2025/avis.pdf", "pdf")
        write(f"{h}/Downloads/devis client/devis.pdf", "pdf")
        write(f"{h}/Downloads/devis client/devis2.pdf", "pdf")
        write(f"{h}/Downloads/devis client/devis3.docx", "doc")
        write(f"{h}/Library/Preferences/x.plist", "p")
        write(f"{h}/Pictures/Photos Library.photoslibrary/db", "p")
        self.root = f"{h}/Projets"

    def tearDown(self):
        shutil.rmtree(self.home, ignore_errors=True)

    def plan(self, moves, root=None, confirmed=()):
        p = os.path.join(self.home, "plan.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"root": root or self.root, "moves": [{"from": a, "to": b} for a, b in moves],
                       "confirmed": list(confirmed)}, f)
        return p

    def m(self, *args):
        return run(MIGRATE, "--home", self.home, "--claude-dir", f"{self.home}/.claude", *args)

    def good_plan(self):
        h, r = self.home, self.root
        return self.plan([(f"{h}/Documents/site boulangerie", f"{r}/Clients/Boulangerie"),
                          (f"{h}/Desktop/mon appli", f"{r}/Produits/Mon appli"),
                          (f"{h}/Downloads/devis client", f"{r}/Clients/Devis")])

    # scan
    @mac
    def test_scan_signals(self):
        out = os.path.join(self.home, "scan.json")
        code, _ = run(MIGRATE, "--home", self.home, "scan", "--json", out)
        self.assertEqual(code, 0)
        data = {os.path.relpath(x["path"], self.home): x for x in json.loads(read(out))["folders"]}
        self.assertTrue(data["Documents/site boulangerie"]["git"])
        self.assertTrue(data["Documents/site boulangerie"]["looks_like_work"])
        self.assertTrue(data["Downloads/devis client"]["looks_like_work"])
        self.assertIn("sensitive", data["Desktop/Impots 2025"]["protected"])
        self.assertNotIn("Library", data)
        self.assertNotIn("Pictures", data)

    # check
    @mac
    def test_check_ok(self):
        code, out = run(MIGRATE, "--home", self.home, "check", self.good_plan())
        self.assertEqual(code, 0, out)

    @mac
    def test_check_refuses(self):
        h, r = self.home, self.root
        os.makedirs(f"{r}/Clients/Deja", exist_ok=True)
        cases = {
            "protected": [(f"{h}/Library/Preferences", f"{r}/Prefs")],
            "already exists": [(f"{h}/Desktop/mon appli", f"{r}/Clients/Deja")],
            "outside root": [(f"{h}/Desktop/mon appli", f"{h}/Ailleurs/x")],
            "does not exist": [(f"{h}/Desktop/rien", f"{r}/x")],
            "inside": [(f"{h}/Desktop/mon appli", f"{r}/a"), (f"{h}/Desktop/mon appli/sub", f"{r}/b")],
            "same destination": [(f"{h}/Desktop/mon appli", f"{r}/a"), (f"{h}/Downloads/devis client", f"{r}/a")],
            "library": [(f"{h}/Pictures/Photos Library.photoslibrary", f"{r}/p")],
        }
        os.makedirs(f"{h}/Desktop/mon appli/sub", exist_ok=True)
        for want, moves in cases.items():
            code, out = run(MIGRATE, "--home", h, "check", self.plan(moves))
            self.assertEqual(code, 1, f"{want}: {out}")
            self.assertIn(want, out)
        code, out = run(MIGRATE, "--home", h, "check",
                        self.plan([(f"{h}/Desktop/mon appli", f"{h}/Documents/P/x")], root=f"{h}/Documents/P"))
        self.assertIn("inside Documents", out)

    # apply / undo: nothing ever lost
    @mac
    def test_apply_undo_roundtrip(self):
        plan = self.good_plan()
        before = snapshot(self.home)
        code, out = run(MIGRATE, "--home", self.home, "apply", plan)
        self.assertIn("dry run", out)
        self.assertTrue(os.path.isdir(f"{self.home}/Desktop/mon appli"))
        code, out = run(MIGRATE, "--home", self.home, "apply", plan, "--yes")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(f"{self.root}/Produits/Mon appli/main.swift"))
        self.assertFalse(os.path.exists(f"{self.home}/Desktop/mon appli"))
        self.assertEqual(snapshot(self.home), before)
        journal = out.strip().split("Journal: ")[1]
        code, out = run(MIGRATE, "undo", journal, "--yes")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(f"{self.home}/Desktop/mon appli/main.swift"))
        self.assertEqual(snapshot(self.home), before)

    @mac
    def test_undo_removes_what_the_tidy_created(self):
        plan = self.good_plan()
        before = snapshot(self.home)
        code, out = run(MIGRATE, "--home", self.home, "apply", plan, "--yes")
        self.assertEqual(code, 0, out)
        journal = out.strip().split("Journal: ")[1]
        proj = f"{self.root}/Produits/Mon appli"
        code, out = run(MIGRATE, "init", proj)
        self.assertIn("created", out)
        write(f"{self.root}/INDEX.md", "- Mon appli")
        code, out = run(MIGRATE, "created", f"{self.root}/INDEX.md")
        self.assertIn("recorded for undo", out)
        code, out = run(MIGRATE, "undo", journal)
        self.assertIn("INDEX.md", out)
        self.assertIn(f"{proj}/CLAUDE.md", out)
        self.assertIn(f"would send to the Trash the folder the tidy created", out)
        self.assertTrue(os.path.isfile(f"{proj}/CLAUDE.md"))  # dry run changes nothing
        code, out = run(MIGRATE, "undo", journal, "--yes")
        self.assertEqual(code, 0, out)
        self.assertFalse(os.path.exists(self.root))
        self.assertFalse(os.path.exists(f"{self.home}/Desktop/mon appli/CLAUDE.md"))
        trash = f"{self.home}/.Trash"
        self.assertTrue(os.path.isdir(f"{trash}/{os.path.basename(self.root)}/.context-ladder"))
        self.assertIn("CLAUDE.md", os.listdir(trash))
        after = snapshot(self.home)
        for d, _, files in os.walk(trash):
            for f in files:
                if ".context-ladder" in d:
                    continue
                with open(os.path.join(d, f), "rb") as fh:
                    after[hashlib.sha1(fh.read() + f.encode()).hexdigest()] -= 1
        self.assertEqual({k: v for k, v in after.items() if v}, before)

    @mac
    def test_undo_keeps_root_with_other_files(self):
        os.makedirs(self.root, exist_ok=True)
        write(f"{self.root}/mine.txt", "mine")
        code, out = run(MIGRATE, "--home", self.home, "apply", self.good_plan(), "--yes")
        journal = out.strip().split("Journal: ")[1]
        code, out = run(MIGRATE, "undo", journal, "--yes")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(f"{self.root}/mine.txt"))
        self.assertEqual(sorted(os.listdir(self.root)), [".context-ladder", "mine.txt"])
        self.assertFalse(os.path.exists(f"{self.root}/Produits"))

    @mac
    def test_created_refuses_what_was_there(self):
        os.makedirs(self.root, exist_ok=True)
        write(f"{self.root}/INDEX.md", "mine")
        os.utime(f"{self.root}/INDEX.md", (1, 1))
        code, out = run(MIGRATE, "--home", self.home, "apply", self.good_plan(), "--yes")
        journal = out.strip().split("Journal: ")[1]
        code, out = run(MIGRATE, "created", f"{self.root}/Clients/Devis/devis.pdf", f"{self.root}/INDEX.md")
        self.assertEqual(code, 1, out)
        self.assertIn("inside a moved folder", out)
        self.assertNotIn("recorded for undo", out)
        code, out = run(MIGRATE, "undo", journal, "--yes")
        self.assertTrue(os.path.isfile(f"{self.home}/Downloads/devis client/devis.pdf"))
        self.assertEqual(read(f"{self.root}/INDEX.md"), "mine")

    @mac
    def test_undo_dry_run_matches(self):
        root = f"{self.home}/Work/Projets"
        plan = self.plan([(f"{self.home}/Desktop/mon appli", f"{root}/Produits/Mon appli")], root=root)
        code, out = run(MIGRATE, "--home", self.home, "apply", plan, "--yes")
        journal = out.strip().split("Journal: ")[1]
        write(f"{root}/Produits/new.txt", "new")
        code, out = run(MIGRATE, "undo", journal)
        self.assertNotIn("would send to the Trash the folder", out)
        self.assertNotIn("would remove", out)
        os.remove(f"{root}/Produits/new.txt")
        code, out = run(MIGRATE, "undo", journal)
        self.assertIn("would send to the Trash the folder", out)
        self.assertIn(f"would remove the empty folder the tidy created: {self.home}/Work\n", out)
        code, out = run(MIGRATE, "undo", journal, "--yes")
        self.assertEqual(code, 0, out)
        self.assertFalse(os.path.exists(f"{self.home}/Work"))

    @mac
    def test_undo_keeps_root_with_wikilinks_backups(self):
        code, out = run(MIGRATE, "--home", self.home, "apply", self.good_plan(), "--yes")
        journal = out.strip().split("Journal: ")[1]
        write(f"{self.root}/Produits/Mon appli/Idees.md", "idees")
        code, out = run(MIGRATE, "wikilinks", self.root, "--yes")
        self.assertIn("journal-wikilinks", out)
        code, out = run(MIGRATE, "undo", journal, "--yes")
        self.assertTrue(os.path.isdir(f"{self.root}/.context-ladder"))
        self.assertIn("kept:", out)

    # keep: a copy before changing a note that already exists
    def test_keep_outside_tidy(self):
        g = f"{self.home}/.claude/CLAUDE.md"
        write(g, "original rules")
        code, out = self.m("keep", g)
        self.assertEqual(code, 0, out)
        journal = out.split("Journal: ")[1].split("\n")[0]
        self.assertEqual(os.path.dirname(journal), os.path.join(self.home, ".workspace-atomic"))
        write(g, "cleaned once")
        code, out = self.m("keep", g)  # a second copy never replaces the original
        write(g, "cleaned twice")
        code, out = self.m("undo", journal)
        self.assertIn("would restore", out)
        self.assertEqual(read(g), "cleaned twice")  # dry run changes nothing
        code, out = self.m("undo", journal, "--yes")
        self.assertEqual(code, 0, out)
        self.assertEqual(read(g), "original rules")
        bin_ = os.path.join(self.home, *((".Trash",) if sys.platform == "darwin" else (".workspace-atomic", "replaced")))
        trashed = [read(os.path.join(bin_, f)) for f in os.listdir(bin_)]
        self.assertIn("cleaned twice", trashed)  # the changed version is not lost

    @mac
    def test_keep_inside_tidy(self):
        write(f"{self.home}/Desktop/mon appli/CLAUDE.md", "old card")
        code, out = run(MIGRATE, "--home", self.home, "apply", self.good_plan(), "--yes")
        journal = out.strip().split("Journal: ")[1]
        note = f"{self.root}/Produits/Mon appli/CLAUDE.md"
        code, out = self.m("keep", note)
        self.assertEqual(code, 0, out)
        self.assertIn(journal, out)
        write(note, "new card")
        code, out = run(MIGRATE, "undo", journal, "--yes")
        self.assertEqual(code, 0, out)
        self.assertEqual(read(f"{self.home}/Desktop/mon appli/CLAUDE.md"), "old card")
        self.assertFalse(os.path.exists(self.root))  # the copy does not keep the tidy folder alive

    def test_keep_through_link_missing_note_missing_copy(self):
        h = self.home
        write(f"{h}/notes/target.md", "orig")
        os.symlink(f"{h}/notes/target.md", f"{h}/notes/link.md")
        code, out = self.m("keep", f"{h}/notes/link.md")
        journal = out.split("Journal: ")[1].split("\n")[0]
        write(f"{h}/notes/target.md", "edited")
        write(f"{h}/notes/gone.md", "gone")
        self.m("keep", f"{h}/notes/gone.md")
        os.remove(f"{h}/notes/gone.md")  # moved or removed on purpose since: never brought back silently
        code, out = self.m("undo", journal, "--yes")
        self.assertTrue(os.path.islink(f"{h}/notes/link.md"))
        self.assertEqual(read(f"{h}/notes/target.md"), "orig")
        self.assertFalse(os.path.exists(f"{h}/notes/gone.md"))
        self.assertEqual(code, 1, out)
        self.assertIn("no longer", out)
        write(f"{h}/notes/x.md", "x")
        code, out = self.m("keep", f"{h}/notes/x.md")
        j2 = json.loads(read(journal))
        b = [k["backup"] for k in j2["kept_files"] if k["path"].endswith("x.md")][0]
        os.remove(b)
        write(f"{h}/notes/x.md", "y")
        code, out = self.m("undo", journal, "--yes")  # a lost copy is said, never a crash
        self.assertEqual(code, 1, out)
        self.assertNotIn("Traceback", out)

    @mac
    def test_keep_note_created_by_tidy(self):
        code, out = run(MIGRATE, "--home", self.home, "apply", self.good_plan(), "--yes")
        write(f"{self.root}/INDEX.md", "index")
        self.m("created", f"{self.root}/INDEX.md")
        code, out = self.m("keep", f"{self.root}/INDEX.md")
        self.assertEqual(code, 0, out)
        self.assertIn("created by the tidy", out)

    def test_audit_config_is_not_a_project(self):
        h = self.home
        write(f"{h}/cfg/CLAUDE.md", "# global")
        write(f"{h}/Desktop/etsy/CLAUDE.md", "# a")
        write(f"{h}/Desktop/etsy/PROGRESS.md", "# a")
        write(f"{h}/Documents/bank/CLAUDE.md", "# b")
        write(f"{h}/Documents/bank/PROGRESS.md", "# b")
        write(f"{h}/Documents/INDEX.md", "- bank\n- etsy")
        code, out = run(AUDIT, h, "--home", h, "--config", f"{h}/cfg")
        self.assertNotIn("cfg: CLAUDE.md without PROGRESS.md", out)
        self.assertNotIn("INDEX.md missing", out)  # one index for the projects is enough

    def test_audit_to_fix_vs_for_info(self):
        """Lot 13: what may stay (nothing open, a long list read on demand, the config folder) is for info;
        a skill over its alarm stays to fix."""
        h = self.home
        write(f"{h}/cfg/CLAUDE.md", "# global")
        write(f"{h}/cfg/skills/mine/SKILL.md", "---\nname: mine\ndescription: x\n---\n" + "m" * 8000)
        write(f"{h}/Work/INDEX.md", "- a")
        write(f"{h}/Work/a/CLAUDE.md", "# a")
        write(f"{h}/Work/job/CLAUDE.md", "# job")
        write(f"{h}/Work/job/PROGRESS.md", "- [ ] open")
        write(f"{h}/Work/job/ref/Applications.md", "- 2026-12-01 Acme\n" * 400)
        code, out = run(AUDIT, h, "--home", h, "--config", f"{h}/cfg", "--claude-dir", f"{h}/.claude", "--json")
        rep = json.loads(out)
        w, n = "\n".join(rep["warnings"]), "\n".join(rep["notes"])
        self.assertIn("skills/mine/SKILL.md", w)
        self.assertIn("Work/a: CLAUDE.md without PROGRESS.md", n)
        self.assertIn("Applications.md", n)
        self.assertNotIn("Applications.md", w)
        self.assertNotIn("without PROGRESS", w)
        self.assertNotIn("cfg: CLAUDE.md", w + n)  # config folder given with --claude-dir too: still not a project
        code, out = run(AUDIT, h, "--home", h, "--config", f"{h}/cfg", "--claude-dir", f"{h}/.claude")
        self.assertIn("to fix: ", out)
        self.assertIn("for info (may stay): ", out)

    def test_audit_family_rule_with_codex_copies(self):
        """Lot 13: a family rule in Work/CLAUDE.md, copied into each AGENTS.md below it, is not a duplicate;
        the same line in the global or a sibling project still is."""
        r = self.root
        rule = "- Clients: invoices through Stripe, 30% deposit before work starts.\n"
        write(f"{r}/INDEX.md", "- a\n- b")
        write(f"{r}/Work/CLAUDE.md", "# Clients\n" + rule)
        write(f"{r}/Work/PROGRESS.md", "- [ ] x")
        for p in ("a", "b"):
            write(f"{r}/Work/{p}/AGENTS.md", f"# {p}\n" + rule)
            write(f"{r}/Work/{p}/PROGRESS.md", "- [ ] x")
        code, out = run(AUDIT, r)
        self.assertNotIn("same line", out)
        write(f"{r}/Work/a/CLAUDE.md", "# a\n" + rule)  # a project copy for Claude: a real duplicate
        code, out = run(AUDIT, r)
        self.assertIn("to fix: same line in 4 files", out)

    def test_audit_lists_notes_elsewhere(self):
        h = self.home
        write(f"{h}/Work/a/CLAUDE.md", "# a")
        write(f"{h}/Library/Mobile Documents/com~apple~CloudDocs/Projects/Job hunt/PROGRESS.md", "# jobs")
        write(f"{h}/Desktop/b/CLAUDE.md", "# b")
        write(f"{h}/Library/Preferences/CLAUDE.md", "no")
        code, out = run(AUDIT, f"{h}/Work", "--home", h, "--claude-dir", f"{h}/.claude")
        self.assertIn("outside", out)
        self.assertIn("Job hunt", out)
        self.assertIn(os.path.join("Desktop", "b"), out)
        self.assertNotIn("Preferences", out)
        self.assertNotIn("Work/a", out.split("outside")[1])

    def test_audit_flags_project_without_agents_copy(self):
        h = self.home
        for n in ("a", "b", "c"):
            write(f"{h}/Work/{n}/CLAUDE.md", f"# {n}")
        write(f"{h}/Work/a/AGENTS.md", "client rules")
        write(f"{h}/Work/b/AGENTS.md", "client rules")
        code, out = run(AUDIT, f"{h}/Work", "--home", h, "--claude-dir", f"{h}/.claude")
        self.assertIn("without AGENTS.md", out)
        self.assertIn("c", out.split("without AGENTS.md")[1].split("\n")[0])
        write(f"{h}/Work/c/AGENTS.md", "client rules")
        code, out = run(AUDIT, f"{h}/Work", "--home", h, "--claude-dir", f"{h}/.claude")
        self.assertNotIn("without AGENTS.md", out)

    def test_audit_link_is_not_a_copy(self):
        """1.2.0: a link shows the same file: counted once, and never told to import itself."""
        r = self.root
        rule = "- Never send a quote without the signed contract attached first\n"
        write(f"{r}/a/CLAUDE.md", "# a\n" + rule + "- [gone](ref/Gone.md)\n" + "m" * 7000)
        write(f"{r}/a/PROGRESS.md", "- [ ] x")
        os.makedirs(f"{r}/a/code")
        os.symlink("../CLAUDE.md", f"{r}/a/code/CLAUDE.md")
        os.symlink("CLAUDE.md", f"{r}/a/AGENTS.md")
        os.symlink("CLAUDE.md", f"{r}/a/code/AGENTS.md")
        code, out = run(AUDIT, r)
        self.assertNotIn("same line", out)
        self.assertNotIn("ignored by Claude", out)
        self.assertEqual(out.count("over its 6 KB alarm"), 1, out)
        self.assertEqual(out.count("dead link"), 1, out)
        self.assertIn("a/CLAUDE.md: 7", out)  # reported under the real file, not under a link
        self.assertIn("symbolic link", out)
        os.remove(f"{r}/a/AGENTS.md")
        write(f"{r}/a/AGENTS.md", "# a\n" + rule)  # a real copy: still reported
        code, out = run(AUDIT, r)
        self.assertIn("same line in 2 files", out)
        self.assertIn("ignored by Claude", out)

    def test_audit_encoded_link_targets(self):
        r = self.root
        write(f"{r}/shop/été.md", "# Été\n")
        write(f"{r}/shop/my notes.md", "# Notes\n")
        write(f"{r}/shop/CLAUDE.md", "# Shop\n**Purpose**: sell bread\n"
                   "See [summer](%C3%A9t%C3%A9.md), [notes](my%20notes.md) and [gone](caf%C3%A9.md).\n")
        code, out = run(AUDIT, r)
        self.assertEqual(out.count("dead link"), 1, out)
        self.assertIn("dead link -> caf%C3%A9.md", out)

    def test_audit_link_to_a_note_outside(self):
        """The real file is out of the audited folder: read through the link, once."""
        h, r = self.home, self.root
        write(f"{h}/shared/rules.md", "- Never send a quote without the signed contract attached first\n" + "m" * 7000)
        for p in ("a", "b"):
            os.makedirs(f"{r}/{p}")
            os.symlink(f"{h}/shared/rules.md", f"{r}/{p}/CLAUDE.md")
        code, out = run(AUDIT, r)
        self.assertEqual(out.count("over its 6 KB alarm"), 1, out)
        self.assertNotIn("same line", out)

    def test_audit_link_gives_the_checks_of_its_name(self):
        """A note in ref/ read at start through a link is weighed and checked as a start file."""
        r = self.root
        write(f"{r}/a/ref/Rules.md", "m" * 7000)
        write(f"{r}/a/ref/Tasks.md", "- [x] sent")
        os.symlink("ref/Rules.md", f"{r}/a/CLAUDE.md")
        os.symlink("ref/Tasks.md", f"{r}/a/PROGRESS.md")
        write(f"{r}/b/AGENTS.md", "- **Purpose**: to be completed")
        os.symlink("AGENTS.md", f"{r}/b/CLAUDE.md")
        code, out = run(AUDIT, r)
        self.assertIn("over its 6 KB alarm", out)
        self.assertIn("finished task still listed", out)
        self.assertIn("purpose never filled", out)

    def test_audit_skips_a_skill_s_templates(self):
        r = self.root
        write(f"{r}/my-skill/SKILL.md", "x")
        write(f"{r}/my-skill/templates/CLAUDE.md", "# {{name}}")
        write(f"{r}/shop/templates/CLAUDE.md", "# {{name}}")  # not a skill: a real project folder
        code, out = run(AUDIT, r)
        self.assertNotIn("my-skill/templates", out)
        self.assertIn("shop/templates/CLAUDE.md: template placeholder", out)

    def test_audit_ignores_links_shown_as_code(self):
        note = f"{self.root}/Shop/CLAUDE.md"
        write(note, "# Shop\nWrite links like `[menu](menu.md)`.\n```\n[menu](menu.md)\n```\n"
                    "  ```markdown\n  [menu](menu.md)\n  ```\n")
        code, out = run(AUDIT, self.root)
        self.assertEqual(code, 0, out)
        self.assertNotIn("dead link", out)
        write(note, "# Shop\n`code` [menu](menu.md) `code`\n```\nx\n```\n[`bar`](bar.md)\n")
        code, out = run(AUDIT, self.root)
        self.assertEqual(code, 1, out)
        self.assertIn("dead link -> menu.md", out)
        self.assertIn("dead link -> bar.md", out)

    def test_audit_path_that_does_not_exist(self):
        h, r = self.home, self.root
        write(f"{h}/tools/run me.sh", "x")
        write(f"{h}/tools/go.sh", "x")
        write(f"{r}/a/ref/Notes.md", "see `ref/Tone.md`")
        write(f"{r}/a/ref/Tone.md", "x")
        write(f"{r}/a/PROGRESS.md", "- [ ] x")
        write(f"{r}/a/CLAUDE.md", "\n".join((
            "- `ref/Tone.md`, `ref/Tone.md:12`, `ref/`, `~/tools/run me.sh`, `~/tools/go.sh --fast now`, `~/tools/go.sh:4`",
            r"- `~/tools/go.sh:12:5`, `~/tools/go.sh#L3`, `~/tools/go.sh; echo x`, `~/tools/run\ me.sh`, `ref/Tone.md#part`",
            "<!-- `~/tools/gone.md` -->",
            f"- `{h}/tools/`, `~/tools/*.sh`, `~/tools/<name>.sh`, `~/tools/{{a,b}}.sh`, `ref/<List>.md`, `~/tools/…`, `~/tools/copy-N`",
            "- `/Users/someone-else/x.md`, `/etc/nothing-here`, `src/nothing.ts`, `npm run build`")))
        code, out = run(AUDIT, r, env={"HOME": h})
        self.assertNotIn("does not exist", out)
        write(f"{r}/a/CLAUDE.md", f"- `ref/Gone.md`\n- `~/tools/gone.sh --fast`\n- `{h}/old place/x.md`")
        code, out = run(AUDIT, r, env={"HOME": h})
        self.assertEqual(out.count("does not exist"), 3, out)
        self.assertIn("for info (may stay): a/CLAUDE.md:1: path that does not exist -> ref/Gone.md", out)
        self.assertIn("to fix: a/CLAUDE.md:2: path that does not exist -> ~/tools/gone.sh --fast", out)

    def test_audit_project_never_filled(self):
        r = self.root
        write(f"{r}/a/CLAUDE.md", "# a\n- **But** : \u00e0 compl\u00e9ter\n- **Lire aussi** : `PROGRESS.md`")
        write(f"{r}/b/CLAUDE.md", "# b\n\n## Rules\n")
        write(f"{r}/c/CLAUDE.md", "# c\n- **Purpose**: a shop; the price list is still to be completed by Ana")
        write(f"{r}/e/CLAUDE.md", "- **Purpose:** to be completed")
        write(f"{r}/f/CLAUDE.md", "- **Purpose**:\n- **Status**: active")
        write(f"{r}/g/CLAUDE.md", "- **Purpose**: a shop selling tea\n- **Phone**: TBD")
        write(f"{r}/h/CLAUDE.md", "- **Purpose**:\n  a shop selling tea")
        write(f"{r}/d/CLAUDE.md", "@AGENTS.md")
        write(f"{r}/d/AGENTS.md", "- **Purpose**: a shop")
        code, out = run(AUDIT, r)
        self.assertIn("a/CLAUDE.md: purpose never filled", out)
        self.assertIn("b/CLAUDE.md: purpose never filled", out)
        self.assertNotIn("c/CLAUDE.md: purpose never filled", out)
        for p in "ef":
            self.assertIn(f"{p}/CLAUDE.md: purpose never filled", out)
        for p in "dgh":
            self.assertNotIn(f"{p}/CLAUDE.md: purpose never filled", out)

    def test_audit_projects_with_almost_the_same_name(self):
        r = self.root
        for p in ("Apps/Tempo", "Tempo 2", "Clients/Ana/Site", "Clients/Bob/Site", "Shop", "Shoes", "2024", "2025"):
            write(f"{r}/{p}/CLAUDE.md", f"- **Purpose**: {p}")
        os.makedirs(f"{r}/Shop v2")
        os.symlink("../Shop/CLAUDE.md", f"{r}/Shop v2/CLAUDE.md")  # the same project seen through a link
        code, out = run(AUDIT, r)
        lines = [x for x in out.splitlines() if "almost the same name" in x]
        self.assertEqual(len(lines), 1, out)
        self.assertIn("Apps/Tempo, Tempo 2", lines[0])
        self.assertTrue(lines[0].startswith("for info"))
        for a, b, same in (("Pots", "Pots_v2", 1), ("Mug", "Mug (copy)", 1), ("Cafe", "Caf\u00e9 copy 2", 1),
                           ("\u5e97\u94fa", "\u5e97\u94fa 2", 1), ("Lesson 1", "Lesson 2", 0), ("C", "C++", 0),
                           ("\u041f\u0440\u043e\u0435\u043a\u0442 A", "\u0421\u0430\u0439\u0442 A", 0)):
            with self.subTest(a=a, b=b), tempfile.TemporaryDirectory() as t:
                for p in (a, b):
                    write(f"{t}/{p}/CLAUDE.md", "- **Purpose**: x")
                self.assertEqual("almost the same name" in run(AUDIT, t)[1], bool(same))

    @mac
    def test_undo_refuses_when_taken(self):
        code, out = run(MIGRATE, "--home", self.home, "apply", self.good_plan(), "--yes")
        journal = out.strip().split("Journal: ")[1]
        write(f"{self.home}/Desktop/mon appli/nouveau.txt", "new")
        code, out = run(MIGRATE, "undo", journal, "--yes")
        self.assertEqual(code, 1)
        self.assertIn("taken again", out)
        self.assertTrue(os.path.isfile(f"{self.root}/Produits/Mon appli/main.swift"))
        self.assertTrue(os.path.isfile(f"{self.home}/Desktop/mon appli/nouveau.txt"))

    # init
    def test_init_never_overwrites(self):
        p = f"{self.home}/Desktop/mon appli"
        write(f"{p}/CLAUDE.md", "mine")
        code, out = run(MIGRATE, "init", p)
        self.assertEqual(code, 0)
        self.assertEqual(read(f"{p}/CLAUDE.md"), "mine")
        self.assertIn("# Progress: mon appli", read(f"{p}/PROGRESS.md"))

    # wikilinks
    def test_wikilinks(self):
        d = f"{self.home}/notes"
        write(f"{d}/Projet/Idees.md", "# Idées")
        write(f"{d}/Projet/sub/Plan.md", "voir [[Idees]] et [[Idees|mes idées]] et [[Inconnu]] ![[logo.png]]")
        write(f"{d}/Projet/logo.png", "png")
        run(MIGRATE, "wikilinks", d)
        self.assertIn("[[Idees]]", read(f"{d}/Projet/sub/Plan.md"))
        code, out = run(MIGRATE, "wikilinks", d, "--yes")
        text = read(f"{d}/Projet/sub/Plan.md")
        self.assertIn("[Idees](../Idees.md)", text)
        self.assertIn("[mes idées](../Idees.md)", text)
        self.assertIn("[[Inconnu]]", text)
        self.assertIn("![](../logo.png)", text)
        self.assertIn("not found", out)

    # audit
    def test_audit(self):
        r = self.root
        write(f"{r}/INDEX.md", "| [A](Clients/A/CLAUDE.md) |")
        write(f"{r}/Clients/A/CLAUDE.md", "# A\n- See [prices](ref/prices.md)\n")
        write(f"{r}/Clients/A/ref/prices.md", "10")
        write(f"{r}/Clients/A/PROGRESS.md", "- [ ] open\n")
        code, out = run(AUDIT, r)
        self.assertEqual(code, 0, out)
        self.assertIn("all clean", out)
        write(f"{r}/Clients/A/PROGRESS.md", "- [x] done task\n")
        write(f"{r}/Clients/B/CLAUDE.md", "- [dead](ref/none.md)\napi_key = abcdefghijklmnop\n" + "line\n" * 1250)
        code, out = run(AUDIT, r)
        self.assertEqual(code, 1, out)
        for want in ("dead link", "looks like a secret", "finished task", "without PROGRESS.md", "over its 6 KB alarm"):
            self.assertIn(want, out)


    # v0.2: everything that must not break or move
    def test_audit_index_below_root(self):
        # audit run on the home folder: INDEX.md sits in the projects folder, not at the root
        r = self.root
        for n in ("A", "B"):
            write(f"{r}/Projets/{n}/CLAUDE.md", f"# {n}\n")
            write(f"{r}/Projets/{n}/PROGRESS.md", "- [ ] open\n")
        code, out = run(AUDIT, r)
        self.assertIn("INDEX.md missing", out)
        write(f"{r}/Projets/INDEX.md", "| [A](A/CLAUDE.md) | [B](B/CLAUDE.md) |")
        code, out = run(AUDIT, r)
        self.assertNotIn("INDEX.md missing", out)

    @mac
    def test_app_and_sensitive_folders(self):
        h, r = self.home, self.root
        write(f"{h}/Documents/Zoom/rec.mp4", "v")
        write(f"{h}/Documents/Admin/Impots/avis.pdf", "pdf")
        write(f"{h}/Documents/Admin/factures.pdf", "pdf")
        write(f"{h}/Documents/identite visuelle Acme/logo.svg", "svg")
        code, out = self.m("check", self.plan([(f"{h}/Documents/Zoom", f"{r}/Zoom")]))
        self.assertEqual(code, 1)
        self.assertIn("used by an app", out)
        plan = self.plan([(f"{h}/Documents/Admin", f"{r}/Admin")])
        code, out = self.m("check", plan)
        self.assertEqual(code, 1)
        self.assertIn("private-looking", out)
        code, out = self.m("check", self.plan([(f"{h}/Documents/Admin", f"{r}/Admin")],
                                              confirmed=[f"{h}/Documents/Admin"]))
        self.assertEqual(code, 0, out)
        code, out = self.m("check", self.plan([(f"{h}/Documents/identite visuelle Acme", f"{r}/Clients/Acme")]))
        self.assertEqual(code, 0, out)

    @mac
    def test_shared_folders(self):
        h, r = self.home, self.root
        write(f"{h}/Documents/Avec Sam/doc.md", "x")
        write(f"{h}/Documents/Travail/Partage/doc.md", "x")
        write(f"{h}/Documents/Travail/a.md", "x")
        set_shared(f"{h}/Documents/Avec Sam")
        set_shared(f"{h}/Documents/Travail/Partage")
        out_json = os.path.join(h, "scan.json")
        self.m("scan", "--json", out_json)
        data = {os.path.relpath(x["path"], h): x for x in json.loads(read(out_json))["folders"]}
        self.assertIn("shared", data["Documents/Avec Sam"]["protected"])
        self.assertIn("shared", data["Documents/Travail"]["protected"])
        for src in ("Documents/Avec Sam", "Documents/Travail", "Documents/Avec Sam/doc.md"):
            code, out = self.m("check", self.plan([(f"{h}/{src}", f"{r}/X")]))
            self.assertEqual(code, 1, src)
            self.assertIn("shared", out)

    @mac
    def test_shared_folder_reached_through_a_link(self):
        """Bug 14/12: a parent folder that is a LINK to a shared iCloud folder let its notes move out."""
        h, r = self.home, self.root
        write(f"{h}/iCloud/Sam Studio/Projet/CLAUDE.md", "x")
        set_shared(f"{h}/iCloud/Sam Studio")
        os.makedirs(f"{h}/Obsidian/Clients")
        os.symlink(f"{h}/iCloud/Sam Studio", f"{h}/Obsidian/Clients/Sam Studio")
        for src in ("Obsidian/Clients/Sam Studio/Projet", "Obsidian/Clients/Sam Studio/Projet/CLAUDE.md"):
            code, out = self.m("check", self.plan([(f"{h}/{src}", f"{r}/X")]))
            self.assertEqual(code, 1, src)
            self.assertIn("shared", out)
        self.assertTrue(os.path.isfile(f"{h}/iCloud/Sam Studio/Projet/CLAUDE.md"))

    @mac
    def test_notes_for_the_person(self):
        h, r = self.home, self.root
        write(f"{h}/Desktop/mon appli/.venv/pyvenv.cfg", "home = /x")
        write(f"{h}/Library/Mobile Documents/com~apple~CloudDocs/Cours/a.md", "x")
        code, out = self.m("check", self.plan([
            (f"{h}/Desktop/mon appli", f"{r}/Produits/Mon appli"),
            (f"{h}/Library/Mobile Documents/com~apple~CloudDocs/Cours", f"{r}/Perso/Cours")]))
        self.assertEqual(code, 0, out)
        self.assertIn("virtual environment", out)
        self.assertIn("leaves iCloud Drive", out)

    @mac
    def test_destinations_clash(self):
        h, r = self.home, self.root
        for moves, want in (
            ([(f"{h}/Desktop/mon appli", f"{r}/Acme"), (f"{h}/Downloads/devis client", f"{r}/acme")], "same destination"),
            ([(f"{h}/Desktop/mon appli", f"{r}/Acme"), (f"{h}/Downloads/devis client", f"{r}/Acme/devis")], "mix two")):
            code, out = self.m("check", self.plan(moves))
            self.assertEqual(code, 1, out)
            self.assertIn(want, out)

    @mac
    def test_links_follow_and_come_back(self):
        h, r = self.home, self.root
        app = f"{h}/Desktop/mon appli"
        os.makedirs(f"{h}/Work")
        os.symlink(f"{app}/notes.md", f"{h}/Work/notes-link")                        # outside, absolute
        os.symlink(f"{app}/main.swift", f"{app}/abs-link")                           # inside, absolute
        os.symlink("../../Downloads/devis client/devis.pdf", f"{app}/rel-out")       # inside, relative, out
        os.symlink("main.swift", f"{app}/rel-in")                                   # inside, relative, in
        texts = {p: os.readlink(p) for p in (f"{h}/Work/notes-link", f"{app}/abs-link", f"{app}/rel-out", f"{app}/rel-in")}
        plan = self.plan([(app, f"{r}/Produits/Mon appli")])
        code, out = self.m("check", plan)
        self.assertIn("link follows", out)
        code, out = self.m("apply", plan, "--yes")
        self.assertEqual(code, 0, out)
        new = f"{r}/Produits/Mon appli"
        self.assertEqual(read(f"{h}/Work/notes-link"), "voir [[Idees]]")
        self.assertEqual(read(f"{new}/abs-link"), "print(1)")
        self.assertEqual(read(f"{new}/rel-out"), "pdf")
        self.assertEqual(os.readlink(f"{new}/rel-in"), "main.swift")
        journal = out.strip().split("Journal: ")[1]
        code, out = self.m("undo", journal, "--yes")
        self.assertEqual(code, 0, out)
        for p, t in texts.items():
            self.assertEqual(os.readlink(p), t, p)

    @mac
    def test_claude_history_follows(self):
        h, r = self.home, self.root
        app = f"{h}/Desktop/mon appli"
        enc = lambda p: "".join(c if c.isascii() and c.isalnum() else "-" for c in p)
        for cwd, sid in ((app, "s1"), (f"{app}/code", "s2"), (f"{h}/Desktop/autre", "s3")):
            write(f"{h}/.claude/projects/{enc(cwd)}/{sid}.jsonl", json.dumps({"type": "user", "cwd": cwd}) + "\n")
        write(f"{h}/.claude/projects/{enc(r + '/Produits/Mon appli')}/s4.jsonl", "{}\n")  # already there: merge
        code, out = self.m("apply", self.plan([(app, f"{r}/Produits/Mon appli")]), "--yes")
        self.assertEqual(code, 0, out)
        P = f"{h}/.claude/projects"
        self.assertTrue(os.path.isfile(f"{P}/{enc(r + '/Produits/Mon appli')}/s1.jsonl"))
        self.assertTrue(os.path.isfile(f"{P}/{enc(r + '/Produits/Mon appli')}/s4.jsonl"))
        self.assertTrue(os.path.isfile(f"{P}/{enc(r + '/Produits/Mon appli/code')}/s2.jsonl"))
        self.assertTrue(os.path.isfile(f"{P}/{enc(h + '/Desktop/autre')}/s3.jsonl"))
        journal = out.strip().split("Journal: ")[1]
        code, out = self.m("undo", journal, "--yes")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(f"{P}/{enc(app)}/s1.jsonl"))
        self.assertTrue(os.path.isfile(f"{P}/{enc(app + '/code')}/s2.jsonl"))
        self.assertTrue(os.path.isfile(f"{P}/{enc(r + '/Produits/Mon appli')}/s4.jsonl"))

    @mac
    def test_link_replaced_by_its_note(self):
        h = self.home
        note = f"{h}/Obsidian/Mon appli/CLAUDE.md"
        write(note, "# vraie note")
        os.makedirs(f"{h}/Work/Mon appli")
        link = f"{h}/Work/Mon appli/CLAUDE.md"
        os.symlink(note, link)
        plan = self.plan([(note, link)], root=f"{h}/Work")
        code, out = self.m("check", plan)
        self.assertEqual(code, 0, out)
        self.assertIn("replaced by the file", out)
        code, out = self.m("apply", plan, "--yes")
        self.assertEqual(code, 0, out)
        self.assertFalse(os.path.islink(link))
        self.assertEqual(read(link), "# vraie note")
        self.assertFalse(os.path.exists(note))
        code, out = self.m("undo", out.strip().split("Journal: ")[1], "--yes")
        self.assertEqual(code, 0, out)
        self.assertEqual(os.readlink(link), note)
        self.assertEqual(read(note), "# vraie note")

    @mac
    def test_undo_after_crash_mid_move(self):
        h, r = self.home, self.root
        src, dst = f"{h}/Desktop/mon appli", f"{r}/Produits/Mon appli"
        os.makedirs(os.path.dirname(dst))
        os.rename(src, dst)  # the move happened, then the program stopped before writing "done"
        j = f"{h}/journal.json"
        with open(j, "w") as f:
            json.dump({"root": r, "moves": [{"from": src, "to": dst, "state": "moving"}]}, f)
        code, out = self.m("undo", j, "--yes")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(f"{src}/main.swift"))

    @mac
    def test_icloud_only_files(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import migrate
        h = self.home
        plan = {"root": self.root, "moves": [{"from": f"{h}/Desktop/mon appli", "to": f"{self.root}/P"}]}
        old = migrate.is_dataless, migrate.MARGIN
        try:
            migrate.is_dataless = lambda st: True
            errs, notes, _ = migrate.review(plan, h)
            self.assertEqual(errs, [])
            self.assertTrue(any("only in iCloud" in n for n in notes))
            migrate.MARGIN = 1 << 60
            errs, _, _ = migrate.review(plan, h)
            self.assertTrue(any("not enough free space" in e for e in errs))
        finally:
            migrate.is_dataless, migrate.MARGIN = old

    def test_wikilinks_v2(self):
        d = f"{self.home}/notes"
        write(f"{d}/Mes idees (v2).md", "x")
        write(f"{d}/Plan.md", "[[Mes idees (v2)]] `[[Mes idees (v2)]]`\n```\n[[Mes idees (v2)]]\n```\n[[Mes idees (v2)#^abc]]")
        run(MIGRATE, "wikilinks", d, "--yes")
        text = read(f"{d}/Plan.md")
        self.assertIn("[Mes idees (v2)](<Mes idees (v2).md>)", text)
        self.assertIn("`[[Mes idees (v2)]]`", text)
        self.assertIn("```\n[[Mes idees (v2)]]\n```", text)
        self.assertNotIn("#^abc)", text)
        code, out = run(AUDIT, d)
        self.assertNotIn("dead link", out)

    def test_audit_v2(self):
        r = self.root
        write(f"{r}/INDEX.md", "x")
        write(f"{r}/CLAUDE.md", "a" * 400)
        write(f"{r}/Clients/CLAUDE.md", "b" * 400)
        write(f"{r}/Clients/A/CLAUDE.md", "- **Purpose**: {{purpose}}\n")
        write(f"{r}/Clients/A/PROGRESS.md", "x")
        code, out = run(AUDIT, r, "--json")
        rep = json.loads(out)
        self.assertGreaterEqual(rep["startup_tokens_est"]["Clients/A"], 200)
        self.assertTrue(any("placeholder" in w for w in rep["warnings"]))

    # v0.3
    @mac
    def test_failed_move_stops_and_nothing_follows_it(self):
        h, r = self.home, self.root
        app, devis = f"{h}/Desktop/mon appli", f"{h}/Downloads/devis client"
        os.makedirs(f"{h}/Work")
        os.symlink(f"{app}/notes.md", f"{h}/Work/to-app")
        os.symlink(f"{devis}/devis.pdf", f"{h}/Work/to-devis")
        os.makedirs(f"{r}/Locked")
        plan = self.plan([(app, f"{r}/Locked/Mon appli"), (devis, f"{r}/Clients/Devis")])
        os.chmod(f"{r}/Locked", 0o555)
        try:
            code, out = self.m("apply", plan, "--yes")
        finally:
            os.chmod(f"{r}/Locked", 0o755)
        self.assertEqual(code, 1, out)
        self.assertIn("stopped", out)
        self.assertTrue(os.path.isdir(app))
        self.assertTrue(os.path.isdir(devis))  # the next move was not made
        self.assertEqual(os.readlink(f"{h}/Work/to-app"), f"{app}/notes.md")
        self.assertEqual(os.readlink(f"{h}/Work/to-devis"), f"{devis}/devis.pdf")

    @mac
    def test_destination_inside_a_moving_folder(self):
        h, r = self.home, self.root
        os.makedirs(f"{r}/Ancien")
        write(f"{r}/Ancien/a.txt")
        code, out = self.m("check", self.plan([(f"{r}/Ancien", f"{r}/Nouveau"),
                                               (f"{h}/Desktop/mon appli", f"{r}/Ancien/Mon appli")]))
        self.assertEqual(code, 1, out)
        self.assertIn("which moves too", out)

    @mac
    def test_claude_working_inside_a_moving_folder(self):
        app = f"{self.home}/Desktop/mon appli"
        plan = self.plan([(app, f"{self.root}/Mon appli")])
        code, out = run(MIGRATE, "--home", self.home, "check", plan, cwd=app, env={"PWD": app})
        self.assertEqual(code, 1, out)
        self.assertIn("Claude is working inside", out)
        # started inside, then `cd ~`: the conversation's own history still tells where it started
        write(f"{self.home}/.claude/projects/x/sess-1.jsonl", json.dumps({"cwd": app}) + "\n")
        code, out = run(MIGRATE, "--home", self.home, "--claude-dir", f"{self.home}/.claude", "check", plan,
                        cwd=self.home, env={"PWD": self.home, "CLAUDE_CODE_SESSION_ID": "sess-1"})
        self.assertEqual(code, 1, out)
        self.assertIn("Claude is working inside", out)

    @mac
    def test_old_paths_named_elsewhere(self):
        h, r = self.home, self.root
        app = f"{h}/Desktop/mon appli"
        write(f"{h}/.zshrc", f'alias appli="cd \'{app}\'"\n')
        write(f"{h}/.claude/settings.json", json.dumps({"hooks": {"x": f"{app}/hook.sh"}}))
        write(f"{h}/.claude/.claude.json", json.dumps({"projects": {app: {"hasTrustDialogAccepted": True},
                                                                    f"{h}/autre": {}}}))
        os.makedirs(f"{h}/.claude/skills")
        os.symlink(app, f"{h}/.claude/skills/mon-skill")
        plan = self.plan([(app, f"{r}/Mon appli")])
        code, out = self.m("check", plan)
        self.assertEqual(code, 0, out)
        self.assertIn(".zshrc names", out)
        self.assertIn("settings.json names", out)
        self.assertIn(f"Claude's settings for {app}", out)
        self.assertNotIn(f"settings for {h}/autre", out)
        code, out = self.m("apply", plan, "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("to do by hand", out)
        self.assertEqual(os.readlink(f"{h}/.claude/skills/mon-skill"), f"{r}/Mon appli")

    @mac
    def test_network_share_point_refused(self):
        app = f"{self.home}/Desktop/mon appli"
        code, out = run(MIGRATE, "--home", self.home, "check", self.plan([(app, f"{self.root}/x")]),
                        env={"CONTEXT_LADDER_SHARE_POINTS": app})
        self.assertEqual(code, 1, out)
        self.assertIn("shared with other people", out)

    @mac
    def test_git_worktree_noted(self):
        h = self.home
        write(f"{h}/Desktop/mon appli/.git", f"gitdir: {h}/Documents/site boulangerie/.git/worktrees/x\n")
        os.makedirs(f"{h}/Documents/site boulangerie/.git/worktrees/x")
        code, out = self.m("check", self.plan([(f"{h}/Desktop/mon appli", f"{self.root}/A"),
                                               (f"{h}/Documents/site boulangerie", f"{self.root}/B")]))
        self.assertEqual(code, 0, out)
        self.assertIn("git worktree (run", out)
        self.assertIn("with worktrees elsewhere", out)

    def test_wikilinks_keep_windows_line_ends(self):
        d = f"{self.home}/notes"
        write(f"{d}/Idees.md", "x")
        with open(f"{d}/Plan.md", "wb") as f:
            f.write(b"voir [[Idees]]\r\nfin\r\n")
        run(MIGRATE, "wikilinks", d, "--yes")
        with open(f"{d}/Plan.md", "rb") as f:
            self.assertEqual(f.read(), b"voir [Idees](Idees.md)\r\nfin\r\n")

    def test_wikilinks_undo(self):
        d = f"{self.home}/notes"
        write(f"{d}/Idees.md", "x")
        write(f"{d}/Plan.md", "voir [[Idees]]")
        write(f"{d}/Autre.md", "et [[Idees]]")
        code, out = run(MIGRATE, "wikilinks", d, "--yes")
        self.assertIn("[Idees](Idees.md)", read(f"{d}/Plan.md"))
        journal = out.split("Journal: ")[1].split("\n")[0]
        write(f"{d}/Autre.md", "edited by the person since")
        code, out = run(MIGRATE, "undo", journal, "--yes")
        self.assertEqual(code, 1, out)  # the edited note is left alone, and said
        self.assertIn("edited since", out)
        self.assertEqual(read(f"{d}/Plan.md"), "voir [[Idees]]")
        self.assertEqual(read(f"{d}/Autre.md"), "edited by the person since")
        code, out = run(AUDIT, d)
        self.assertNotIn(".context-ladder", out)

    @mac
    def test_undo_after_crash_between_unlink_and_move(self):
        h = self.home
        note, link = f"{h}/Obsidian/P/CLAUDE.md", f"{h}/Work/P/CLAUDE.md"
        write(note, "# note")
        os.makedirs(os.path.dirname(link))  # the link was removed, then the program stopped
        j = f"{h}/journal.json"
        with open(j, "w") as f:
            json.dump({"root": f"{h}/Work", "moves": [{"from": note, "to": link, "state": "moving",
                                                     "replaced_link": note}]}, f)
        code, out = self.m("undo", j, "--yes")
        self.assertEqual(code, 0, out)
        self.assertEqual(os.readlink(link), note)

    def test_init_keeps_agents_md_read(self):
        p = f"{self.home}/proj"
        write(f"{p}/AGENTS.md", "rules for every AI tool")
        run(MIGRATE, "init", p)
        self.assertIn("@AGENTS.md", read(f"{p}/CLAUDE.md"))
        q = f"{self.home}/proj2"
        write(f"{q}/.claude/CLAUDE.md", "already here")
        run(MIGRATE, "init", q)
        self.assertFalse(os.path.exists(f"{q}/CLAUDE.md"))

    def test_audit_agents_md_hidden(self):
        r = self.root
        write(f"{r}/INDEX.md", "x")
        write(f"{r}/Clients/CLAUDE.md", "rules for clients")
        write(f"{r}/Clients/A/AGENTS.md", "rules")
        code, out = run(AUDIT, r)
        self.assertIn("ignored by Claude", out)
        write(f"{r}/Clients/A/CLAUDE.md", "@AGENTS.md")
        code, out = run(AUDIT, r)
        self.assertNotIn("ignored by Claude", out)

    @mac
    def test_long_path_history_name(self):
        # Names Claude Code 2.1.332 really created on 14/12/2026 (real runs in /private/tmp).
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import migrate
        x181 = "/private/tmp/clong2/" + "x" * 181
        self.assertEqual(migrate.encode_project("/private/tmp/clong2/" + "x" * 180), "-private-tmp-clong2-" + "x" * 180)
        self.assertEqual(migrate.encode_project(x181), ("-private-tmp-clong2-" + "x" * 181)[:200] + "-1d0ecx")
        e = "/private/tmp/clong/" + "a" * 60 + "/" + "b" * 60 + "/" + "c" * 60 + "/" + "d" * 40 + " \u00e9"
        self.assertTrue(migrate.encode_project(e).endswith("-fe2x05"))
        self.assertEqual(len(migrate.encode_project(e)), 207)
        # and a long folder's history follows the move
        h, r = self.home, self.root
        app = f"{h}/Desktop/mon appli"
        old = f"{h}/.claude/projects/{migrate.encode_project(app)}"
        write(f"{old}/s1.jsonl", json.dumps({"type": "user", "cwd": app}) + "\n")
        dest = f"{r}/Produits/" + ("Tres long nom " * 15).strip()
        code, out = self.m("apply", self.plan([(app, dest)]), "--yes")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(f"{h}/.claude/projects/{migrate.encode_project(dest)}/s1.jsonl"), out)

    def test_audit_template_pointer_not_a_duplicate(self):
        r = self.root
        write(f"{r}/INDEX.md", "x")
        for p in ("Clients/A", "Clients/B"):
            write(f"{r}/{p}/CLAUDE.md", "- **\u00c0 lire aussi** : `PROGRESS.md` (o\u00f9 on en est, t\u00e2ches ouvertes)\n")
            write(f"{r}/{p}/PROGRESS.md", "x")
        code, out = run(AUDIT, r)
        self.assertNotIn("same line", out)
        write(f"{r}/Clients/A/CLAUDE.md", "- Never send a quote without the signed contract attached first\n")
        write(f"{r}/Clients/B/CLAUDE.md", "- Never send a quote without the signed contract attached first\n")
        code, out = run(AUDIT, r)
        self.assertIn("same line", out)

    @mac
    def test_scan_writes_a_fresh_file_each_time(self):
        paths = []
        for _ in range(2):
            code, out = self.m("scan", "--json")
            self.assertEqual(code, 0, out)
            paths.append(out.split("written to ")[1].strip())
        self.assertNotEqual(paths[0], paths[1])
        self.assertTrue(all(os.path.isfile(p) for p in paths))
        for p in paths:
            shutil.rmtree(os.path.dirname(p))

    # v0.4: memory without moving, team projects, other systems
    def git(self, d, *a):
        return subprocess.run(["git", "-C", d, *a], capture_output=True, text=True).stdout

    def test_init_private_in_a_team_repo(self):
        p = f"{self.home}/code/team-app"
        write(f"{p}/CLAUDE.md", "# Team rules\n")
        subprocess.run(["git", "init", "-q", p], check=True)
        self.git(p, "add", "CLAUDE.md")
        code, out = run(MIGRATE, "init", "--private", p)
        self.assertEqual(code, 0, out)
        self.assertEqual(read(f"{p}/CLAUDE.md"), "# Team rules\n")
        self.assertFalse(os.path.exists(f"{p}/PROGRESS.md"))
        self.assertIn("## Open tasks", read(f"{p}/CLAUDE.local.md"))
        self.assertEqual(self.git(p, "status", "--porcelain", "--untracked-files=all").strip(), "A  CLAUDE.md")
        run(MIGRATE, "init", "--private", p)
        self.assertEqual(read(f"{p}/.git/info/exclude").count("CLAUDE.local.md"), 1)
        code, out = run(AUDIT, p)
        self.assertNotIn("not ignored by git", out)
        self.assertNotIn("without PROGRESS.md", out)

    def test_init_private_without_git(self):
        p = f"{self.home}/Documents/Client Dupont"
        os.makedirs(p)
        code, out = run(MIGRATE, "init", "--private", p)
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(f"{p}/CLAUDE.local.md"))
        self.assertIn("no git", out)

    def test_audit_warns_when_private_notes_would_be_shared(self):
        p = f"{self.home}/code/team-app"
        write(f"{p}/CLAUDE.local.md", "# mine\n")
        subprocess.run(["git", "init", "-q", p], check=True)
        code, out = run(AUDIT, p)
        self.assertIn("not ignored by git", out)

    def test_moves_need_macos_memory_does_not(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import migrate
        from unittest import mock
        import io, contextlib
        p = f"{self.home}/Desktop/mon appli"
        with mock.patch.object(migrate.sys, "platform", "win32"), contextlib.redirect_stdout(io.StringIO()) as e:
            self.assertEqual(migrate.main(["--home", self.home, "scan"]), 1)
            self.assertIn("macOS", e.getvalue())
            self.assertEqual(migrate.main(["init", p]), 0)
        self.assertTrue(os.path.isfile(f"{p}/CLAUDE.md"))

    # v0.5
    def test_audit_flags_real_iban_only(self):
        p = f"{self.home}/Clients/Acme"
        write(f"{p}/CLAUDE.md", "- Pay to FR76 3000 6000 0112 3456 7890 189\n")
        write(f"{p}/PROGRESS.md", "- Ref ABCD1234EFGH5678IJKL and order FR12 3456 7890 1234 5678 90\n")
        code, out = run(AUDIT, p, "--json")
        rep = json.loads(out)
        self.assertEqual(code, 1)
        self.assertTrue(any("CLAUDE.md:1" in e and "secret" in e for e in rep["errors"]), rep)
        self.assertFalse(any("PROGRESS.md" in e for e in rep["errors"]), rep)

    def test_audit_stale_progress(self):
        p = f"{self.home}/Clients/Acme"
        write(f"{p}/CLAUDE.md", "# Acme\n")
        write(f"{p}/PROGRESS.md", "# Progress\n")
        write(f"{p}/devis.txt", "v2")
        old = os.stat(f"{p}/devis.txt").st_mtime - 30 * 86400
        os.utime(f"{p}/PROGRESS.md", (old, old))
        code, out = run(AUDIT, p)
        self.assertIn("PROGRESS.md: older than the work", out)
        os.utime(f"{p}/PROGRESS.md", None)
        code, out = run(AUDIT, p)
        self.assertNotIn("older than the work", out)

    def test_audit_auto_memory_by_git_root(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        from migrate import encode_project
        cdir = f"{self.home}/.claude"
        repo = f"{self.home}/code/shop"
        write(f"{repo}/web/CLAUDE.md", "# web\n")
        write(f"{repo}/web/PROGRESS.md", "x\n")
        subprocess.run(["git", "init", "-q", repo], check=True)
        write(f"{cdir}/projects/{encode_project(os.path.realpath(repo))}/memory/MEMORY.md", "- a\n- b\n\n- c\n")
        code, out = run(AUDIT, repo, "--claude-dir", cdir)
        self.assertIn("auto memory has 3 lines", out)
        alone = f"{self.home}/Docs/Notes"
        write(f"{alone}/CLAUDE.md", "# n\n")
        code, out = run(AUDIT, alone, "--claude-dir", cdir)
        self.assertNotIn("auto memory", out)

    # v1 lot 3: config folder, alarms by cost
    def test_alarms_match_zones(self):
        """One source of numbers: the alarm tables of references/zones.md and audit.py agree."""
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import audit
        zones = read(os.path.join(ROOT, "references", "zones.md"))
        rows = {"global": "`~/.claude/CLAUDE.md` (global)", "project": "`PROGRESS.md`",
                "skill": "`SKILL.md` body", "reference": "`references/` of a skill",
                "agent": "`agents/*.md`", "command": "`commands/*.md`", "output_style": "`output-styles/*.md`",
                "description": "Skill description"}
        for zone, label in rows.items():
            line = next(x for x in zones.splitlines() if label in x)
            cell = line.rstrip(" |").split("|")[-1].strip()
            n = int(float(cell.split()[0]) * (1 if "character" in cell else 1000))
            self.assertEqual(n, audit.ALARM[zone], f"{zone}: zones.md says {cell}")

    def test_config_audit(self):
        c = f"{self.home}/.claude"
        write(f"{c}/CLAUDE.md", "- rule kept in two places, long enough to count\n" + "g" * 4100)
        write(f"{c}/skills/mine/SKILL.md", "---\nname: mine\ndescription: >\n  " + "d" * 420 +
              "\n---\n- rule kept in two places, long enough to count\n")
        write(f"{c}/skills/mine/references/long.md", "r" * 7000)
        write(f"{c}/skills/theirs/SKILL.md", "---\nname: theirs\ndescription: x\n---\n" + "t" * 9000)
        write(f"{c}/skills/theirs/LICENSE", "MIT")
        write(f"{c}/plugins/cache/p/1.0/skills/plug/SKILL.md", "---\nname: plug\n---\napi_key = abcdefghijklmnop\n")
        write(f"{c}/output-styles/s.md", "o" * 2500)
        write(f"{c}/rules/only-swift.md", "---\npaths: ['*.swift']\n---\n" + "w" * 800)
        code, out = run(AUDIT, "--config", c, "--json")
        self.assertEqual(code, 0, out)
        rep = json.loads(out)
        w = "\n".join(rep["warnings"])
        self.assertIn("config/CLAUDE.md: 4.1 KB, over its 4 KB alarm", w)
        self.assertIn("description 42", w)
        self.assertIn("output-styles/s.md: 2.5 KB, over its 2 KB alarm", w)
        self.assertIn("1 reference file(s) over 6 KB", "\n".join(rep["notes"]))  # soft: for info
        self.assertIn("same line in 2 config files", w)
        self.assertNotIn("theirs", w)  # third-party: listed, never flagged
        self.assertEqual(sorted(rep["config"]["third_party"]), ["plug", "theirs"])
        # start cost: global + own descriptions; not the rule with paths:, not references
        self.assertTrue(1100 < rep["config"]["startup_tokens_est"] < 1300, rep["config"]["startup_tokens_est"])
        code, out = run(AUDIT)
        self.assertEqual(code, 2)


    # 1.4: guards
    def test_guards_work_and_the_check_can_fail(self):
        """hook_check.py passes the guards as they are, and fails each one once broken."""
        check = os.path.join(ROOT, "scripts", "hook_check.py")
        code, out = run(check)
        self.assertEqual(code, 0, out)
        self.assertIn("8/8 guards passed", out)
        good = read(f"{ROOT}/scripts/guards.py")
        for guard, old, new in (
                ("size", "if size > alarm:", "if size > alarm * 10:"),
                ("secret", "plain(x) not in old and has_secret(x)", "plain(x) in old and has_secret(x)"),
                ("rewrite", "len(lost) >= 12 or", "len(lost) >= 1 or"),
                ("old-notes", 'age > conf["days"]', 'age > conf["days"] * 10'),
                ("save", "not updated_since(note, seen", "updated_since(note, seen"),
                ("monthly", "if last is None or time.time()", "if last is None and time.time()"),
                ("broken input never blocks the AI", "        except Exception:  # a guard", "        except KeyError:  # a guard"),
                ("guards deleted never block the AI", *(('[ ! -f "{slashes(program)}" ] || ', "") if os.name != "nt" else ("os.path.isfile(p) and ", "")))):
            self.assertEqual(good.count(old), 1, old)
            d = f"{self.home}/broken-{guard}"
            shutil.copytree(f"{ROOT}/scripts", d, ignore=shutil.ignore_patterns("__pycache__"))
            write(f"{d}/guards.py", good.replace(old, new))
            code, out = run(check, "--only", guard, "--guards", f"{d}/guards.py")
            self.assertEqual(code, 1, f"{guard}: {out}")
            self.assertIn(f"FAIL {guard}", out)

    # 1.5: guards in Codex
    def test_codex_guards_work(self):
        check = os.path.join(ROOT, "scripts", "hook_check.py")
        code, out = run(check, "--ai", "codex")
        self.assertEqual(code, 0, out)
        self.assertIn("9/9 guards passed", out)

    def test_codex_check_can_fail(self):
        check = os.path.join(ROOT, "scripts", "hook_check.py")
        good = read(f"{ROOT}/scripts/guards.py")
        for i, (old, new) in enumerate((
                ("os.path.normpath(os.path.join(cwd, head[2].strip()))", "head[2].strip()"),
                ('if plain(text[i]) == plain(anchor)', 'if text[i] == "never"'),
                ("ok = all(again", "ok = any(again"),
                ("key=lambda p: os.path.basename(p) in SAVED_IN)", "key=lambda p: 0)"),
                ("(had(target), before)", "(had(target), '')"),
                ("str.strip, plain)", "str.strip)"),
                ("kept, old = {*has, *elsewhere}", "kept, old = {*has}"),
                ("            moved.add(path)\n", ""))):
            self.assertEqual(good.count(old), 1, old)
            d = f"{self.home}/broken-{i}"
            shutil.copytree(f"{ROOT}/scripts", d, ignore=shutil.ignore_patterns("__pycache__"))
            write(f"{d}/guards.py", good.replace(old, new))
            code, out = run(check, "--ai", "codex", "--only", "patches", "--guards", f"{d}/guards.py")
            self.assertEqual(code, 1, f"{old}: {out}")
            self.assertIn("FAIL patches", out)

    def test_codex_guards_on_off(self):
        """hooks.json only: config.toml never touched, the person told to approve, Claude's settings left alone."""
        config = f"{self.home}/.codex"
        guards = os.path.join(ROOT, "scripts", "guards.py")

        def codex(*args):
            return run(guards, *args, "--ai", "codex", "--config", config)
        toml = 'model = "x"\n[hooks.state."a"]\ntrusted_hash = "1"\n'
        write(f"{config}/config.toml", toml)
        code, out = run(guards, "on", "--yes", "--config", config)  # forgot --ai codex
        self.assertEqual(code, 2, out)
        self.assertEqual(os.listdir(config), ["config.toml"])
        os.makedirs(f"{self.home}/dot")
        os.rename(config, f"{self.home}/dot/codex")
        os.symlink(f"{self.home}/dot/codex", config)
        code, out = run(guards, "on", "--yes", "--config", config, env={"HOME": self.home})
        self.assertEqual((code, os.listdir(config)), (2, ["config.toml"]), out)
        (os.rmdir if os.name == "nt" else os.remove)(config)  # the link, not the folder
        os.rename(f"{self.home}/dot/codex", config)
        code, out = codex("on", "size")
        self.assertIn("Nothing changed yet", out)
        self.assertNotIn("for info", out)
        self.assertEqual(os.listdir(config), ["config.toml"])
        code, out = codex("on", "size", "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("/hooks", out)
        self.assertEqual(list(json.loads(read(f"{config}/hooks.json"))["hooks"]), ["PostToolUse"])
        self.assertIn(".codex/hooks/workspace-atomic/guards.py", read(f"{config}/hooks.json").replace("\\\\", "/"))
        self.assertIn("on  size", codex("status")[1])
        copy = f"{config}/hooks/workspace-atomic/audit.py"
        write(copy, read(copy) + "# older\n")
        self.assertIn(f'guards.py on size --yes --ai codex --config "{os.path.realpath(config)}"', codex("status")[1])
        codex("off", "--yes")
        self.assertEqual(json.loads(read(f"{config}/hooks.json")), {"hooks": {}})
        self.assertEqual(read(f"{config}/config.toml"), toml)
        for text, off in (("[mcp_servers.x]\nhooks = false\n", False), ("features = { hooks = false }\n", True),
                          ("features.hooks = false\n", True), ("[features]\n\"hooks\" = false\n", True), ("[features]\nhooks = false\n[[hooks.Stop]]\n", True)):
            write(f"{config}/config.toml", text)
            out = codex("on")[1]
            self.assertEqual("has hooks = false" in out, off, text)
        self.assertIn("for info", out)

    def guards(self, *args):
        return run(os.path.join(ROOT, "scripts", "guards.py"), *args, "--config", f"{self.home}/.claude")

    def test_guards_on_off_keeps_settings(self):
        """Off until the yes; other settings and hooks untouched; off puts them back exactly."""
        f = f"{self.home}/.claude/settings.json"
        theirs = {"model": "opus", "hooks": {
            "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "mine.sh"}]}],
            "Notification": []}, "note": "\u00e9t\u00e9"}
        write(f, json.dumps(theirs))
        os.chmod(f, 0o600)
        before = read(f)
        code, out = self.guards("on")
        self.assertEqual(code, 0, out)
        self.assertIn("Nothing changed yet", out)
        self.assertEqual(read(f), before)
        self.assertFalse(os.path.exists(f"{self.home}/.claude/hooks"))
        code, out = self.guards("on", "size", "--yes", "--global-alarm", "6000")
        self.assertEqual(code, 0, out)
        now = json.loads(read(f))
        self.assertEqual(list(now["hooks"]), ["PreToolUse", "Notification", "PostToolUse"])
        if os.name != "nt":
            self.assertEqual(os.stat(f).st_mode & 0o777, 0o600)
        self.assertEqual([read(f"{self.home}/.claude/{x}") for x in os.listdir(f"{self.home}/.claude") if x.endswith(".bak")], [before])
        self.guards("on", "secret", "--yes")
        self.guards("on", "secret", "--yes")  # twice: still one line per event
        now = json.loads(read(f))
        self.assertEqual([len(now["hooks"][e]) for e in ("PreToolUse", "PostToolUse")], [2, 1])
        out = self.guards("status")[1]
        self.assertIn("on  size", out)
        self.assertIn("on  secret", out)
        self.assertIn("off save", out)
        self.assertEqual(json.loads(read(f"{self.home}/.claude/hooks/workspace-atomic/guards.json")),
                         {"ai": "claude", "global_alarm": 6000, "on": ["size", "secret"]})
        self.guards("off", "size", "--yes")
        self.assertNotIn("PostToolUse", json.loads(read(f))["hooks"])
        self.guards("off", "--yes")
        self.assertEqual(json.loads(read(f)), theirs)

    def test_guards_refuse_broken_settings_and_spot_an_old_copy(self):
        f = f"{self.home}/.claude/settings.json"
        write(f, '{"model": "opus", // a comment\n}')
        before = read(f)
        code, out = self.guards("on", "--yes")
        self.assertEqual(code, 1, out)
        self.assertEqual(read(f), before)
        latin = '{"model": "caf\u00e9"}'.encode("latin-1")  # read badly, never written back
        with open(f, "wb") as fh:
            fh.write(latin)
        self.assertEqual(self.guards("on", "--yes")[0], 1)
        with open(f, "rb") as fh:
            self.assertEqual(fh.read(), latin)
        write(f, '{"model": "opus"}')
        os.chmod(f, 0)  # unreadable; on Windows: read-only
        self.assertEqual(self.guards("on", "--yes")[0], 1)
        os.chmod(f, 0o600)
        self.assertEqual(json.loads(read(f)), {"model": "opus"})
        for odd in ('{"a": 1e400}', '{"env": {"A": "1"}, "env": {"B": "2"}}', '{"a": "\\ud800"}'):  # would come back changed
            write(f, odd)
            self.assertEqual(self.guards("on", "--yes")[0], 1, odd)
            self.assertEqual(read(f), odd)
        self.assertEqual(os.listdir(f"{self.home}/.claude"), ["settings.json"])
        os.remove(f)
        real = f"{self.home}/dotfiles/settings.json"  # settings kept elsewhere, behind a link
        write(real, "{}")
        os.symlink(real, f)
        self.assertEqual(self.guards("on", "size", "save", "--yes")[0], 0)
        self.assertTrue(os.path.islink(f))
        self.assertIn("guards.py", read(real))
        self.assertNotIn("older", self.guards("status")[1])
        copy = f"{self.home}/.claude/hooks/workspace-atomic/audit.py"
        write(copy, read(copy) + "# older\n")
        self.assertIn("older than this skill", self.guards("status")[1])
        where = os.path.realpath(f"{self.home}/.claude")
        line = f'guards.py on size save --yes --config "{where}"'
        self.assertIn(line, self.guards("status")[1])
        self.assertIn(line, run(AUDIT, "--config", f"{self.home}/.claude")[1])
        link = f"{self.home}/linked"  # the installed copy, reached through a link, turns itself off
        os.symlink(where, link)
        code, out = run(f"{link}/hooks/workspace-atomic/guards.py", "off", "size", "--yes", "--config", link)
        self.assertEqual(code, 0, out)
        self.assertNotIn("on  size", self.guards("status")[1])
        write(real, "{}")  # lines taken out by hand: no refresh without a new yes
        self.assertNotIn("older", self.guards("status")[1])
        self.assertNotIn("guards.py on", run(AUDIT, "--config", f"{self.home}/.claude")[1])

    def test_guards_say_when_their_python_is_gone(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import guards
        for ai in ("claude", "codex"):
            for python, want in ((sys.executable, None), ("C:\\gone\\python.exe", "C:\\gone\\python.exe")):
                program = f"{self.home}/hooks/workspace-atomic/guards.py"
                write(program, "")
                entry = {"command": python, "args": ["-I", "-c", guards.START, program, "run"]} if ai == "claude" else {"command": f'cmd /d /c if exist "{program}" call "{python}" "{program}" run'}
                self.assertEqual(guards.missing({"hooks": {"Stop": [{"hooks": [entry, {"command": "theirs.exe", "args": []}]}]}}), want)
        os.environ["WA_TEST_HOME"] = self.home
        self.assertIsNone(guards.missing({"hooks": {"Stop": [{"hooks": [{"command": 'python3 "$WA_TEST_HOME/hooks/workspace-atomic/guards.py" run'}]}]}}))
        gone = "/x/hooks/workspace-atomic/guards.py"  # 1.5.0 line, or settings copied from another computer
        self.assertEqual(guards.missing({"hooks": {"Stop": [{"hooks": [{"command": f'python3 "{gone}" run'}]}]}}), gone)

    def test_guards_program_gone_and_settings_with_an_invisible_mark(self):
        guards, config = os.path.join(ROOT, "scripts", "guards.py"), os.path.join(self.home, ".claude")
        write(f"{config}/settings.json", "\ufeff" + '{"model": "opus"}')
        code, out = run(guards, "on", "size", "--yes", "--config", config)
        self.assertEqual(code, 0, out)
        with open(f"{config}/settings.json", encoding="utf-8") as f:
            self.assertEqual(json.load(f)["model"], "opus")
        shutil.rmtree(f"{config}/hooks/workspace-atomic")
        code, out = run(guards, "status", "--config", config)
        self.assertIn("the guards cannot start", out)
        self.assertNotIn("None", out)
        code, out = run(AUDIT, "--config", config)
        self.assertIn("can no longer start", out)
        run(guards, "on", "size", "--yes", "--config", config)
        with open(f"{config}/settings.json", encoding="utf-8") as f:
            text = f.read()
        write(f"{config}/settings.json", re.sub(r"hooks([/\\]+)workspace-atomic", r"elsewhere\1hooks\1workspace-atomic", text))  # another home
        code, out = run(guards, "status", "--config", config)
        self.assertIn("not on this computer; to repair them: guards.py on size --yes", out)

    # 1.3: false secret alerts, other AIs
    def test_secret_lines(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        from audit import has_secret
        real = ["api_key = abcdefghijklmnop", "password: Soleil-2026-Bleu", "mot de passe : soleil2026",
                "password: sunshine", "- **Mot de passe** : Soleil-2026", "- **Password:** Soleil-2026",
                '"api_key": "a8f7d6e5c4b3"', "token: `a8f7d6e5c4b3a2`", "Token : Ab3/xY9+kLm2==",
                "password: /Tr0ub4dor&3", "secret=hunter2hunter2 for the server", "password: SunShineDay for the Wi-Fi",
                "key sk-abcdefghij0123456789", "ghp_abcdefghijklmnopqrstuv", "AKIAABCDEFGHIJKLMNOP",
                "password: in the vault, token: a8f7d6e5c4b3", "api_key: abcdefghijklmnop then restart",
                "password: `Soleil 2026 Bleu`, token: `a8f7d6e5c4b3`", "password: sunshine (Wi-Fi)",
                "password: $ecret2024", "password: $Abcdef123!", "password: [Xy12abCD99", "password: /x9Kq2/Lm8Pz",
                "password: Sunshine for the wifi", "mot de passe : chocolat, wifi du bureau", "password: sunshine is ours",
                "password: `mysqldump -u root -pHunter2abc shop`", "password: `correct horse battery`",
                "token: `curl -H \"Authorization: Bearer eyJhbGciOiJIUzI1\" https://x.io`",
                "password: ask password: Hunter2abc", "password: token: Hunter2abc",
                "API key: abcdefghijklmnop", "Cl\u00e9 API : abcdefghijklmnop", "secret_key: abcdefghijklmnop", "mdp : Soleil2024!",
                "passwd=Soleil2024", "Mot de passe wifi : Soleil2024!", "**Password (Gmail):** Soleil2024!",
                "| password | Soleil2024! |", "le mot de passe est Soleil2024!", "token: Bearer abcdefghijklmnop",
                'password: "my long phrase 2024"', "password: `mysql -u root -pSoleil/2024!`",
                "password: `curl -u admin:SoleilRouge! https://x.fr`", "password: `cat horse battery staple`",
                "postgres://admin:Soleil2024!@db.example.com/x", "-----BEGIN RSA " + "PRIVATE KEY-----"]
        real += [head + "Ab3" * 12 for head in ("github" + "_pat_", "gh" + "o_", "glp" + "at-", "sk" + "_live_", "AI" + "za", "xo" + "xb-")]
        false = ["mot de passe : demander avec insistance, pas ici", "Token : `/Users/me/.agents/secrets/some.env`. Compte : x",
                 "mot de passe : `security -a 'me' -s \"x\"`", "password: ~/.secrets/site.env", "token = $SITE_TOKEN",
                 "token: ${{ secrets.SITE_TOKEN }}", "password: <your-password>", "api_key: [removed]", "password: ********",
                 "Wi-Fi password: in the password manager", "secret: C:\\Users\\me\\keys\\site.env",
                 "see task-management-dashboard-v2", "token: process.env.SITE_TOKEN", "password: {{password}}",
                 "token: `gh auth token`", "password: `pass show wifi`", "api_key: OPENAI_API_KEY", "password: %PASSWORD%",
                 "password: YOUR_PASSWORD", "secret: config/secrets.yml", "mot de passe : Bitwarden", "password: required.",
                 "avec mot de passe : r\u00e9gularise ensuite", "mot de passe oubli\u00e9 : corriger le lien", "the password is stored elsewhere",
                 "| password | in the vault |", "password: `cat ~/.secrets/site.txt`", "postgres://user:$DB_PASSWORD@db.example.com",
                 'password: "ask the client first"', "https://example.com:8443/@me", "pwd: /Users/me/site",
                 "Clé API : uniquement dans le coffre"]
        self.assertEqual([x for x in real if not has_secret(x)], [], "secrets missed")
        self.assertEqual([x for x in false if has_secret(x)], [], "false alerts")

    def test_other_ai_tools(self):
        """--config also looks at the global rules of the other AIs of this computer."""
        h, c = self.home, f"{self.home}/.claude"
        shared = "- Always answer in French, with short sentences and no jargon.\n"
        write(f"{c}/CLAUDE.md", shared)
        os.makedirs(f"{h}/.codex")
        os.symlink(f"{c}/CLAUDE.md", f"{h}/.codex/AGENTS.md")
        write(f"{h}/.gemini/GEMINI.md", shared + "g" * 2500)
        write(f"{h}/.gemini/config/AGENTS.md", "h" * 2500)
        write(f"{h}/.vibe/AGENTS.md", "# Rules\npassword: Soleil-2026\n")
        os.makedirs(f"{h}/.copilot/logs")
        code, out = run(AUDIT, "--config", c, "--home", h, "--json")
        rep = json.loads(out)
        tools = {t["name"]: t for t in rep["ai_tools"]}
        self.assertEqual(sorted(tools), ["Codex", "Gemini", "Mistral Vibe"])
        self.assertTrue(tools["Codex"]["same_as_claude"])
        w, e, n = ("\n".join(rep[k]) for k in ("warnings", "errors", "notes"))
        self.assertRegex(w, r"Gemini: 5\.\d KB of global rules, over its 4 KB alarm")  # its files add up
        self.assertIn("Mistral Vibe", e)
        self.assertEqual(code, 1)
        self.assertNotIn("Codex", w + e + n)  # a link to Claude's file: nothing to say
        self.assertIn("Gemini repeats 1 line(s)", n)
        self.assertRegex(n, r"without global rules.*Copilot")
        code, out = run(AUDIT, "--config", c, "--home", h)
        self.assertIn("other AIs with global rules here: Codex (same file as Claude), Gemini, Mistral Vibe", out)

    def test_other_ai_broken_link(self):
        """Two names of one file count once. A link to a missing file: one clear error, not "folder without rules" as well."""
        h, c = self.home, f"{self.home}/.claude"
        write(f"{c}/CLAUDE.md", "- Short answers.\n")
        write(f"{h}/shared.md", "s" * 2500)
        os.makedirs(f"{h}/.gemini")
        for n in ("GEMINI.md", "AGENTS.md"):
            os.symlink(f"{h}/shared.md", f"{h}/.gemini/{n}")
        os.makedirs(f"{h}/.copilot")
        os.symlink(f"{h}/gone.md", f"{h}/.copilot/copilot-instructions.md")
        code, out = run(AUDIT, "--config", c, "--home", h, "--json")
        rep = json.loads(out)
        self.assertEqual(code, 1)
        self.assertIn("link to a missing file", "\n".join(rep["errors"]))
        self.assertNotIn("without global rules", "\n".join(rep["notes"]))
        self.assertNotIn("Gemini", "\n".join(rep["warnings"]))

    def test_backup_path_on_windows(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        from migrate import below
        self.assertEqual(below("/Users/me/a.md"), "Users/me/a.md")
        self.assertEqual(below("C:\\Users\\me\\a.md"), "C\\Users\\me\\a.md")

    def test_codex_override_and_home_variable(self):
        """Codex reads AGENTS.override.md instead of AGENTS.md, an empty one is skipped, CODEX_HOME moves the folder."""
        h, c = self.home, f"{self.home}/.claude"
        write(f"{c}/CLAUDE.md", "- x\n")
        write(f"{h}/.codex/AGENTS.md", "a" * 5000)
        write(f"{h}/.codex/AGENTS.override.md", "b" * 10)
        self.assertNotIn("over its", run(AUDIT, "--config", c, "--home", h)[1])
        write(f"{h}/.codex/AGENTS.override.md", "\n")
        self.assertIn("Codex: 5.0 KB", run(AUDIT, "--config", c, "--home", h)[1])
        write(f"{h}/elsewhere/AGENTS.md", "c" * 7000)
        out = run(AUDIT, "--config", c, env={"HOME": h, "CODEX_HOME": f"{h}/elsewhere"})[1]
        self.assertIn("Codex: 7.0 KB", out)

    def test_project_files_of_other_ais(self):
        write(f"{self.root}/Shop/GEMINI.md", "g" * 7000)
        write(f"{self.root}/Shop/.github/copilot-instructions.md", "password: Soleil-2026\n")
        out = run(AUDIT, self.root)[1]
        self.assertIn("Shop/GEMINI.md: 7.0 KB, over", out)
        self.assertIn("copilot-instructions.md:1: looks like a secret", out)

    def test_card_updates_itself(self):
        """The project card tells Claude to update PROGRESS.md without waiting for "save"."""
        run(MIGRATE, "--home", self.home, "init", f"{self.home}/Desktop/mon appli")
        self.assertRegex(read(f"{self.home}/Desktop/mon appli/CLAUDE.md"), r"PROGRESS\.md.*without being asked")

    def test_skill_files_within_alarm(self):
        """The skill keeps its own rules: SKILL.md, description and the notes read at each use stay under their alarm."""
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import audit
        text = read(f"{ROOT}/SKILL.md")
        self.assertLessEqual(len(text.encode()), audit.ALARM["skill"])
        self.assertLessEqual(len(audit.frontmatter(text)), audit.ALARM["description"])
        for f in ("welcome", "ai-tools", "hooks"):
            self.assertLessEqual(os.path.getsize(f"{ROOT}/references/{f}.md"), audit.ALARM["reference"], f)
            self.assertIn(f"references/{f}.md", text)


if __name__ == "__main__":
    unittest.main(verbosity=1)
