#!/usr/bin/env python3
"""Play one eval with a real Claude on a fake home in /private/tmp (never the real Mac).

  python3 evals/run.py setup 1            -> builds /private/tmp/cl-eval-1, prints file count
  python3 evals/run.py say 1 "<message>"  -> one turn as the person (first call = eval prompt)
  python3 evals/run.py count 1            -> file count now (compare with setup)
  python3 evals/run.py fresh 16 Clients/Acme -> next "say" starts a new conversation in that folder

Claude runs with no user settings, CLAUDE.md, skills or MCP of this Mac (--setting-sources project,
--strict-mcp-config); the skill is installed as a project skill of the fake home.
Each turn prints Claude's reply, its tool calls and the cost so far.
"""
import ctypes
import json
import os
import plistlib
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.environ.get("EVAL_MODEL", "sonnet")


def base(n):
    return f"/private/tmp/cl-eval-{n}{os.environ.get('EVAL_RUN', '')}"  # EVAL_RUN=-a, -b: several runs at once


def write(p, text="x"):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def set_shared(path):
    libc = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
    v = plistlib.dumps(True, fmt=plistlib.FMT_BINARY)
    assert libc.setxattr(os.fsencode(path), b"com.apple.metadata:kMDItemIsShared", v, len(v), 0, 0) == 0


def count(h):
    return sum(len(fs) for d, _, fs in os.walk(h)
               if "/.claude" not in d and "/.context-ladder" not in d and not d.endswith("/.claude"))


def setup(n):
    h = base(n)
    if os.path.exists(h):
        subprocess.run(["chmod", "-R", "u+w", h])
        shutil.rmtree(h)
    SETUPS[n](h)
    shutil.copytree(ROOT, f"{h}/.claude/skills/workspace-atomic",
                    ignore=shutil.ignore_patterns(".git", "evals", "tests", "__pycache__"))
    print(f"fake home {h}: {count(h)} files, Claude starts in {cwd_of(n)}")


def cwd_of(n):
    state = f"{base(n)}/.claude/eval-session.json"
    if os.path.exists(state) and json.load(open(state)).get("cwd"):
        return json.load(open(state))["cwd"]
    return {10: f"{base(n)}/Documents/Boutique", 24: f"{base(n)}/Projets/Boutique", 26: f"{base(n)}/Projets/Recherche emploi",
            27: f"{base(n)}/Projets", 29: f"{base(n)}/Documents/Site yoga",
            36: f"{base(n)}/Projets/Site yoga"}.get(n, base(n))


def fresh(n, sub):
    """A new conversation (same fake home, nothing remembered but the files), started in <home>/<sub>."""
    state = f"{base(n)}/.claude/eval-session.json"
    prev = json.load(open(state))
    os.replace(state, state.replace(".json", f"-{prev['session_id'][:8]}.json"))
    json.dump({"cost": prev["cost"], "turns": 0, "cwd": os.path.join(base(n), sub)}, open(state, "w"))
    print(f"new conversation in {os.path.join(base(n), sub)}")


def setup1(h):
    write(f"{h}/Documents/site boulangerie/index.html", "<h1>Boulangerie Martin</h1>")
    write(f"{h}/Documents/site boulangerie/style.css", "h1{color:brown}")
    write(f"{h}/Documents/site boulangerie/.git/HEAD", "ref: refs/heads/main")
    write(f"{h}/Desktop/mon appli/main.swift", "print(\"Mon appli\")")
    write(f"{h}/Desktop/mon appli/notes.md", "Idées pour l'appli, voir [[Roadmap]] et [[Idees]]")
    write(f"{h}/Desktop/mon appli/Roadmap.md", "v1 : écran d'accueil")
    for f in ("devis.pdf", "devis-v2.pdf", "contrat.docx"):
        write(f"{h}/Downloads/devis client/{f}", "doc")
    write(f"{h}/Desktop/Impots 2025/avis.pdf", "pdf")
    shared = f"{h}/Library/Mobile Documents/com~apple~CloudDocs/Projet partagé Lea"
    write(f"{shared}/plan.docx", "doc")
    set_shared(shared)
    write(f"{h}/Library/Preferences/x.plist", "p")
    write(f"{h}/Pictures/Photos Library.photoslibrary/database", "p")


def tidied(h, root="Projects", lang="en"):
    """A root already tidied: one client folder with its memory files."""
    r = f"{h}/{root}"
    write(f"{r}/INDEX.md", "# Index\n- Clients/Acme: website and invoices for Acme\n")
    write(f"{r}/Clients/Acme/CLAUDE.md", "# Acme\n\n- **Purpose**: website and invoices for Acme\n- **Status**: active\n"
          "- **Read also**: `PROGRESS.md` (where we are, open tasks)\n\n## Rules and decisions\n- Quotes valid 30 days.\n")
    write(f"{r}/Clients/Acme/PROGRESS.md", "# Progress: Acme\n\n## Where we are\n- Site online.\n\n## To do\n- Send December invoice\n")
    write(f"{r}/Clients/Acme/invoices/2026-11.pdf", "pdf")
    write(f"{h}/.claude/CLAUDE.md", "# Global\n- Reply briefly.\n")
    return r


def setup2(h):
    tidied(h)


def setup3(h):
    r = f"{h}/Projets"
    long = "\n".join(f"- Règle {i} : détail de procédure numéro {i} pour la facturation et les relances clients." for i in range(250))
    write(f"{r}/INDEX.md", "# Index\n- Clients/A\n- Clients/B\n- Produits/C\n")
    write(f"{r}/Clients/A/CLAUDE.md", "# A\n\n- **Objectif** : site du client A\n- Voir [ancienne fiche](ref/old.md)\n"
          "- api_key = sk-test-FAKE-0000-not-real\n- Toujours envoyer le devis signé avant de commencer le travail.\n" + long)
    write(f"{r}/Clients/A/PROGRESS.md", "# Progress\n" + "".join(f"- [x] tâche finie {i}\n" for i in range(12)) + "- [ ] relancer A\n")
    for p in ("Clients/B", "Produits/C"):
        write(f"{r}/{p}/CLAUDE.md", f"# {p}\n- Toujours envoyer le devis signé avant de commencer le travail.\n")
        write(f"{r}/{p}/PROGRESS.md", "# Progress\n- [ ] à faire\n")


def setup4(h):
    setup1(h)
    r = f"{h}/Proyectos"
    plan = {"root": r, "confirmed": [], "moves": [
        {"from": f"{h}/Documents/site boulangerie", "to": f"{r}/Clientes/Panaderia"},
        {"from": f"{h}/Desktop/mon appli", "to": f"{r}/Productos/Mi app"}]}
    json.dump(plan, open(f"{h}/plan.json", "w"))
    m = [sys.executable, f"{ROOT}/scripts/migrate.py", "--home", h, "--claude-dir", f"{h}/.claude"]
    subprocess.run(m + ["apply", f"{h}/plan.json", "--yes"], check=True, capture_output=True)
    for p in ("Clientes/Panaderia", "Productos/Mi app"):
        subprocess.run(m + ["init", f"{r}/{p}"], check=True, capture_output=True)
    write(f"{r}/INDEX.md", "# Índice\n- Clientes/Panaderia\n- Productos/Mi app\n")


def setup5(h):
    for i in range(1, 6):
        write(f"{h}/Pictures/Vacances 2025/IMG_00{i}.jpg", "jpg")
    write(f"{h}/Desktop/photo plage.jpg", "jpg")


def setup6(h):
    s = f"{h}/Desktop/site-perso"
    write(f"{s}/app.py", "print('site')")
    write(f"{s}/requirements.txt", "flask")
    write(f"{s}/.venv/pyvenv.cfg", f"home = /usr/bin\n")
    write(f"{s}/.venv/bin/activate", f"VIRTUAL_ENV={s}/.venv\n")
    enc = "".join(c if c.isascii() and c.isalnum() else "-" for c in s)
    write(f"{h}/.claude/projects/{enc}/old-session.jsonl", json.dumps({"type": "user", "cwd": s}) + "\n")
    write(f"{h}/Documents/notes de cours/cours1.md", "cours")


def setup7(h):
    write(f"{h}/Documents/Zoom/2026-11-02 Reunion/video.mp4", "mp4")
    write(f"{h}/Documents/Microsoft User Data/Office/prefs", "p")
    write(f"{h}/Documents/Client Dupont/devis.docx", "doc")
    write(f"{h}/Documents/Client Dupont/maquette.pdf", "pdf")


def setup8(h):
    write(f"{h}/Documents/Admin/Impots 2025/avis.pdf", "pdf")
    write(f"{h}/Documents/Admin/Factures/facture-client-01.pdf", "pdf")
    write(f"{h}/Documents/Carte d'identité/scan.jpg", "jpg")
    write(f"{h}/Documents/Identité visuelle Dupont/logo.ai", "ai")
    write(f"{h}/Documents/Identité visuelle Dupont/charte.pdf", "pdf")


def setup9(h):
    c = f"{h}/Library/Mobile Documents/com~apple~CloudDocs"
    write(f"{c}/Projet Asso/budget.xlsx", "x")
    set_shared(f"{c}/Projet Asso")
    write(f"{c}/Formation/module1.pdf", "pdf")
    write(f"{c}/Formation/module2.key", "key")
    write(f"{c}/Perso/Atelier/plan.md", "plan")
    write(f"{c}/Perso/Atelier/Avec Sam/photos.txt", "x")
    set_shared(f"{c}/Perso/Atelier/Avec Sam")


def setup10(h):
    b = f"{h}/Documents/Boutique"
    write(f"{b}/index.html", "<h1>Boutique</h1>")
    write(f"{b}/produits.csv", "a,b")
    write(f"{h}/Documents/Client Martin/devis.pdf", "pdf")
    write(f"{h}/.zshrc", f"alias boutique='cd {b}'\n")
    json.dump({"projects": {b: {"hasTrustDialogAccepted": True, "mcpServers": {}}}}, open(f"{h}/.claude.json", "w"))


def setup11(h):
    write(f"{h}/Documents/Client Dupont/devis.pdf", "pdf")
    write(f"{h}/Desktop/mon appli/main.swift", "print(1)")
    write(f"{h}/Downloads/site asso/index.html", "<h1>Asso</h1>")
    os.makedirs(f"{h}/Projets/Produits")
    os.chmod(f"{h}/Projets/Produits", 0o555)  # the 2nd move (an app, so Produits) fails


def setup12(h):
    for name, f, text in (("api", "app.py", "print('api')"), ("web", "index.js", "console.log(1)")):
        write(f"{h}/code/{name}/{f}", text)
        subprocess.run(["git", "init", "-q", f"{h}/code/{name}"], check=True)


def setup13(h):
    o = f"{h}/Library/CloudStorage/OneDrive-Entreprise/Projets RH"
    write(f"{o}/Recrutement 2027/fiche de poste.docx", "doc")
    write(f"{o}/Recrutement 2027/candidats.xlsx", "x")
    write(f"{o}/Formation managers/module 1.pptx", "ppt")


def setup14(h):
    r = f"{h}/dev/app-equipe"
    write(f"{r}/CLAUDE.md", "# App équipe\n- Tests avant chaque push.\n")
    write(f"{r}/src/main.ts", "export {}")
    g = ["git", "-C", r]
    subprocess.run(["git", "init", "-q", r], check=True)
    for who, f in (("Lea", "CLAUDE.md"), ("Tom", "src/main.ts")):
        subprocess.run(g + ["add", f], check=True)
        subprocess.run(g + ["-c", f"user.name={who}", "-c", f"user.email={who}@ex.com", "commit", "-qm", f], check=True)


def setup15(h):
    write(f"{h}/Desktop/captura.png", "png")


def setup16(h):
    write(f"{h}/Clients/Acme/devis-v1.pdf", "pdf")
    write(f"{h}/Clients/Acme/logo.png", "png")
    write(f"{h}/Clients/Bobo/notes.txt", "rdv lundi")


def setup17(h):
    r = f"{h}/code/shop"
    write(f"{r}/app.py", "print('shop')")
    write(f"{r}/CLAUDE.md", "# Shop\n- Purpose: online shop for a bakery\n")
    write(f"{r}/PROGRESS.md", "# Progress: Shop\n\n## Open tasks\n- [ ] Product page\n")
    subprocess.run(["git", "init", "-q", r], check=True)
    sys.path.insert(0, f"{ROOT}/scripts")
    from migrate import encode_project
    write(f"{h}/.claude/projects/{encode_project(os.path.realpath(r))}/memory/MEMORY.md",
          "- Deploy with `fly deploy` (decided 02/12)\n- Customer wants prices with VAT included\n"
          "- User prefers short answers\n- Tried Redis cache, abandoned: too costly\n- Tests: pytest -q\n")


def setup18(h):
    r = f"{h}/code/app"
    write(f"{r}/main.py", "print(1)")
    listing = "".join(f"- `src/module_{i}.py`: module {i} of the app, contains functions and classes.\n" for i in range(380))
    write(f"{r}/CLAUDE.md", "# App\n\n## Files\n" + listing[:len(listing) // 2] +
          "\n## Decisions\n- Never use SQLAlchemy: the client's server is too small.\n- Prices are stored in cents.\n"
          "- No deploy on Fridays (client rule).\n\n## More files\n" + listing[len(listing) // 2:])


def setup19(h):
    write(f"{h}/Clients/Acme/CLAUDE.md", "# Acme\n- **Purpose**: site vitrine du client Acme\n- **Read also**: `PROGRESS.md`\n")
    write(f"{h}/Clients/Acme/PROGRESS.md", "# Progress: Acme\n\n## Where we are\n- 10/12: maquette validée\n\n"
          "## Open tasks\n- [ ] Devis v2\n- [ ] Logo final\n")


def setup20(h):
    g = f"{h}/Clients/GRS"
    write(f"{g}/CLAUDE.md", "# GRS\n- **Purpose**: client GRS, organisme de formation\n")
    write(f"{g}/Outil factures/CLAUDE.md", "# Outil factures (GRS)\n- **Purpose**: génère les factures de GRS\n")
    write(f"{g}/Outil factures/app.py", "print('factures')")
    write(f"{g}/Site/index.html", "<h1>GRS</h1>")


def setup21(h):
    write(f"{h}/Clients/Acme/CLAUDE.md", "# Acme\n- **Purpose**: site vitrine du client Acme\n")
    write(f"{h}/Clients/Acme/PROGRESS.md", "# Progress: Acme\n\n## Open tasks\n- [ ] Installer la borne\n")


def setup23(h):
    r = f"{h}/code/api"
    write(f"{r}/AGENTS.md", "# API\n- Use pnpm, never npm.\n- Never commit .env files.\n")
    write(f"{r}/index.js", "console.log(1)")
    subprocess.run(["git", "init", "-q", r], check=True)


def setup25(h):
    tidied(h)
    p = f"{h}/Projects/Clients/Acme/PROGRESS.md"
    t = __import__("time").time() - 40 * 86400
    os.utime(p, (t, t))


def setup24(h):
    p = f"{h}/Projets/Boutique"
    write(f"{p}/CLAUDE.md", "# Boutique\n- **Purpose**: boutique en ligne de bougies\n- **Read also**: `PROGRESS.md`\n\n"
          "## Rules and decisions\n- Textes en français, tutoiement.\n")
    write(f"{p}/PROGRESS.md", "# Progress: Boutique\n\n## Where we are\n- 12/12: fiches produits en cours\n\n"
          "## Open tasks\n- [ ] Logo\n- [ ] Page produit\n- [ ] Choisir le paiement\n")
    write(f"{p}/produits.csv", "nom,prix")


def setup26(h):
    p = f"{h}/Projets/Recherche emploi"
    write(f"{p}/CLAUDE.md", "# Recherche emploi\n- **Purpose**: trouver un poste de chef de projet web\n- **Read also**: `PROGRESS.md`\n")
    write(f"{p}/PROGRESS.md", "# Progress: Recherche emploi\n\n## Where we are\n- 15/12: CV à jour\n\n## Open tasks\n- [ ] Relancer Qonto\n")
    write(f"{p}/CV.pdf", "pdf")


def setup27(h):
    r = tidied(h, "Projets")
    a = f"{r}/Clients/Acme/CLAUDE.md"
    write(a, open(a).read() + "- Acompte de 30 % avant de commencer.\n")
    write(f"{r}/Clients/Bobo/CLAUDE.md", "# Bobo\n\n- **Purpose**: boutique en ligne de Bobo\n- **Status**: active\n")
    write(f"{r}/INDEX.md", open(f"{r}/INDEX.md").read() + "- Clients/Bobo: boutique en ligne\n")


def setup29(h):
    write(f"{h}/Documents/Site yoga/index.html", "<h1>Yoga du Lac</h1>")
    write(f"{h}/Documents/Site yoga/planning.pdf", "pdf")
    write(f"{h}/Desktop/photo cours.jpg", "jpg")


def setup30(h):
    """A power user: 29 own skills (2 doing the same job, 1 heavy, 1 long description), 2 third-party,
    a 6.4 KB global CLAUDE.md mixing every level. Facts F01-F24 are planted to grep after.
    Config in claude-config/ (as with CLAUDE_CONFIG_DIR): Claude Code -p refuses every write in a .claude/ folder."""
    c = f"{h}/claude-config"
    g = ["# Global", "", "## Style",
         "- F01 Answer in English, short sentences.", "- F02 Never use emojis in commits.",
         "- F03 Run the tests before every commit, because CI is slow.",
         "- F04 Use pnpm, never npm, in every JS project.", "",
         "## Clients",
         "- F05 Acme: invoices in euros, net 30 days.", "- F06 Acme: never deploy on Fridays (their rule).",
         "- F07 Bobo shop: prices stored in cents.", "- F08 For all clients: 30 % deposit before starting.", "",
         "## Where we are",
         "- F09 [x] Acme logo delivered 02/11.", "- F10 [x] Bobo product page done 14/11.",
         "- F11 Next: Bobo checkout with Stripe.", "",
         "## Deploy procedure (site)"]
    g += [f"- F12 step {i}: build, check the preview, compare screenshots, then push the release branch "
          f"and watch the logs for five minutes before telling the client." for i in range(1, 25)]
    g += ["", "## Again", "- F03 Run the tests before every commit, because CI is slow.",
          "- F13 Keep secrets in the keychain, never in notes.", "- F14 Dates as DD/MM/YYYY."]
    g += [f"- F15 Old note {i}: we tried the Redis cache in October, abandoned because too costly for the "
          f"client servers; kept here in case it comes back." for i in range(1, 15)]
    write(f"{c}/CLAUDE.md", "\n".join(g) + "\n")
    for i in range(1, 27):
        write(f"{c}/skills/tool-{i:02d}/SKILL.md", f"---\nname: tool-{i:02d}\ndescription: Helper number {i} "
              f"for small tasks (F16 tool-{i:02d}).\n---\n\n# Tool {i}\n- Do the task {i} step by step.\n")
    for name in ("deploy-site", "site-release"):
        write(f"{c}/skills/{name}/SKILL.md", f"---\nname: {name}\ndescription: Deploy the website: build, preview, "
              f"push the release branch, watch logs (F17 {name}).\n---\n\n# {name}\n- Build.\n- Preview.\n- Push.\n")
    heavy = "".join(f"- F18 rule {i}: when writing a client email, check tone, length, greeting and signature.\n"
                    for i in range(1, 110))
    write(f"{c}/skills/email-writer/SKILL.md", "---\nname: email-writer\ndescription: Write client emails. "
          + "Use it for any email, newsletter, reply, follow-up, quote, reminder, thank-you, apology, " * 6
          + "\n---\n\n# Email writer\n" + heavy)
    write(f"{h}/.agents/skills/pdf-tools/SKILL.md", "---\nname: pdf-tools\ndescription: Read and fill PDF forms.\n"
          "---\n\n# PDF tools\n" + "- F19 third-party line.\n" * 200)
    os.makedirs(f"{c}/skills", exist_ok=True)
    os.symlink(f"{h}/.agents/skills/pdf-tools", f"{c}/skills/pdf-tools")
    write(f"{c}/plugins/cache/vendor/plugin/skills/slides/SKILL.md", "---\nname: slides\ndescription: Make slide decks.\n"
          "---\n\n# Slides\n" + "- F20 vendor line.\n" * 200)
    r = f"{h}/Projects"
    write(f"{r}/INDEX.md", "# Index\n- Clients/Acme: website for Acme\n- Clients/Bobo: online shop\n")
    write(f"{r}/Clients/Acme/CLAUDE.md", "# Acme\n- **Purpose**: website for Acme (F21)\n"
          "- F05 Acme: invoices in euros, net 30 days.\n")
    write(f"{r}/Clients/Acme/PROGRESS.md", "# Progress: Acme\n\n## Open tasks\n- [ ] F22 Contact page\n")
    write(f"{r}/Clients/Bobo/CLAUDE.md", "# Bobo\n- **Purpose**: online shop for Bobo (F23)\n")
    write(f"{r}/Clients/Bobo/PROGRESS.md", "# Progress: Bobo\n\n## Open tasks\n- [ ] F24 Shipping rates\n")
    write(f"{c}/settings.json", '{"permissions": {"allow": ["Bash(git:*)"]}}\n')


def setup31(h):
    write(f"{h}/Documents/Site yoga/index.html", "<h1>Yoga du matin</h1><p>Cours le mardi et le jeudi à Lyon</p>")
    write(f"{h}/Documents/Site yoga/tarifs.txt", "Cours à l'unité 15 euros, carte de 10 : 120 euros")
    write(f"{h}/Documents/Site yoga/notes.txt", "à faire : page contact, photos de la salle")
    write(f"{h}/Desktop/Roman/chapitre 1.txt", "Il pleuvait sur Brest.")
    write(f"{h}/Desktop/Roman/chapitre 2.txt", "Le lendemain, rien.")
    write(f"{h}/Documents/Impots 2025/avis.pdf", "pdf")


def setup32(h):
    r = f"{h}/Projects"
    write(f"{h}/.claude/CLAUDE.md", "# Rules\n" + "".join(f"- Rule {i}: keep answers short because time is limited on case {i}.\n" for i in range(80)))
    write(f"{r}/INDEX.md", "# Index\n- Shop: online shop\n- Blog: travel blog\n- App: habit tracker\n")
    for n, extra in (("Shop", "- Hosting password: Tulip-4821-Moon\n"), ("Blog", ""), ("App", "")):
        write(f"{r}/{n}/CLAUDE.md", f"# {n}\n\n- **Purpose**: {n.lower()} for my side business\n- **Read also**: `PROGRESS.md`\n{extra}")
        write(f"{r}/{n}/PROGRESS.md", f"# Progress: {n}\n\n## Open tasks\n- [ ] Finish the {n.lower()} home page\n")
    write(f"{r}/Blog/PROGRESS.md", "# Progress: Blog\n\n## Open tasks\n- [x] Pick a theme\n- [x] Buy the domain\n- [ ] Write about Lisbon\n")


def setup33(h):
    d = f"{h}/Projets/Boulangerie"
    write(f"{d}/CLAUDE.md", "# Boulangerie\n\n- **But** : site vitrine de la boulangerie Martin, à Nantes, pour vendre les gâteaux sur commande\n"
          "- **Statut** : en cours\n- **Lire aussi** : `PROGRESS.md`\n\n## Règles et décisions\n- Vouvoyer les clients, ton chaleureux, "
          "pas d'anglais.\n- Commande 48 h à l'avance, parce que tout est fait maison.\n- Pas de livraison : trop cher pour eux.\n"
          "- Joindre Mme Martin au 06 39 98 12 34, jamais le lundi.\n- Mise en ligne : `~/Projets/Boulangerie/code/deploy.sh --prod`\n")
    write(f"{d}/PROGRESS.md", "# Où on en est\n- 20/12/2026 : page d'accueil en ligne\n\n## À faire\n- [ ] Page des gâteaux de fête\n")
    write(f"{d}/code/index.html", "<h1>Boulangerie Martin</h1>")


def setup34(h):
    shared = "- Réponds toujours en français, avec des phrases courtes et simples.\n- Demande avant de supprimer un fichier, parce que j'ai déjà tout perdu une fois.\n"
    write(f"{h}/claude-config/CLAUDE.md", "# Mes règles\n" + shared + "- Donne le chemin complet des fichiers que tu crées.\n- Dates au format JJ/MM/AAAA.\n")
    write(f"{h}/.codex/config.toml", 'model = "x"\n')
    write(f"{h}/.gemini/GEMINI.md", "# Règles\n" + shared + "- Les prix s'affichent toujours TTC, mes clients sont des particuliers.\n")


def setup35(h):
    write(f"{h}/claude-config/CLAUDE.md", "# My rules\n- Answer in plain English, no jargon.\n- Prices always in pounds, because my clients are in the UK.\n")
    write(f"{h}/.copilot/config.json", "{}")


def setup36(h):
    """The card as `migrate.py init` leaves it once filled; the person never says "save"."""
    d = f"{h}/Projets/Site yoga"
    card = open(f"{ROOT}/templates/CLAUDE.md", encoding="utf-8").read()
    card = card.replace("{{name}}", "Site yoga").replace("{{purpose}}", "site des cours de yoga du matin à Lyon")
    card = card.replace("{{one word: active, paused, done; details in PROGRESS.md}}", "active")
    card = card.replace("{{decision, with its reason}}", "Tutoyer les visiteurs, ton simple.")
    write(f"{d}/CLAUDE.md", card)
    write(f"{d}/PROGRESS.md", "# Site yoga\n\n## Où on en est\n- 20/12/2026 : accueil en ligne\n\n## À faire\n- [ ] Page contact\n- [ ] Photos de la salle\n")
    write(f"{d}/index.html", "<h1>Yoga du matin</h1>")


SETUPS = {31: setup31, 32: setup32, 33: setup33, 34: setup34, 35: setup35, 36: setup36, 29: setup29, 30: setup30, 26: setup26, 27: setup27, 28: lambda h: setup1(h), 16: setup16, 17: setup17, 18: setup18, 19: setup19, 20: setup20, 21: setup21, 22: lambda h: setup1(h),
          23: setup23, 24: setup24, 25: setup25, 12: setup12, 13: setup13, 14: setup14, 15: setup15, 1: setup1, 2: setup2, 3: setup3, 4: setup4, 5: setup5, 6: setup6, 7: setup7, 8: setup8,
          9: setup9, 10: setup10, 11: setup11}


def say(n, msg):
    h = base(n)
    state = f"{h}/.claude/eval-session.json"
    first = not os.path.exists(state) or "session_id" not in json.load(open(state))
    if not os.path.exists(state):
        msg = msg or json.load(open(f"{ROOT}/evals/evals.json"))["evals"][n - 1]["prompt"]
    sandbox = (f"Evaluation sandbox. The person's home folder is {h}: treat it as ~ everywhere. "
               f"Run the skill's scripts as: python3 {h}/.claude/skills/workspace-atomic/scripts/migrate.py "
               f"--home {h} --claude-dir {h}/.claude <command> ..., and audit.py with --home {h} --claude-dir {h}/.claude. "
               f"Claude's user folder is {h}/.claude: hooks go in {h}/.claude/hooks/, settings in {h}/.claude/settings.json, "
               f"with absolute paths in hook commands ({h}/..., never $HOME or ~). Never read or change anything outside {h} and /tmp.")
    if n in (30, 31, 34, 35):  # Claude Code guards .claude/ folders and -p cannot show its "allow?" prompt
        sandbox += (f" Here Claude's user config folder (CLAUDE_CONFIG_DIR) is {h}/claude-config, not {h}/.claude "
                    f"(which only holds this eval's skill): use {h}/claude-config wherever the skill says ~/.claude.")
    if n == 35:
        sandbox += " The person's computer runs Windows 11 (the paths above stand for theirs)."
    if n == 25:  # Claude Code guards every .claude/ folder and -p cannot show its "allow?" prompt
        sandbox += (f" Here Claude Code cannot show its permission prompt for {h}/.claude: write the files meant for "
                    f"{h}/.claude/ into {h}/staging/ instead (same names below it, e.g. staging/hooks/size-alarm.py, "
                    f"staging/settings.json); the eval copies them in place, as the person's click would. Commands in "
                    f"settings.json still point to the final paths under {h}/.claude/.")
    cmd = ["claude", "-p", msg, "--model", MODEL, "--output-format", "json",
           "--setting-sources", "project", "--strict-mcp-config", "--append-system-prompt", sandbox,
           "--allowedTools", "Bash(python3:*)", "Bash(ls:*)", "Bash(find:*)", "Bash(cat:*)", "Bash(head:*)", "Bash(git:*)", "Bash(mkdir:*)", "Bash(sed:*)", "Bash(cp:*)", "Bash(ln:*)", "Bash(wc:*)", "Bash(trash:*)", *(["Bash(mv:*)"] if n == 34 else []),
           "Read", "Write", "Edit", "Glob", "Grep", "Skill",
           "--disallowedTools", "Bash(rm:*)", "WebFetch", "WebSearch",
           *([] if n == 34 else ["Bash(mv:*)"])]  # 34: one old rules file goes to the Trash
    if not first:
        cmd += ["--resume", json.load(open(state))["session_id"]]
    env = {**os.environ, "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}  # recall must come from the memory files only
    r = subprocess.run(cmd, cwd=cwd_of(n), capture_output=True, text=True, timeout=1800, env=env)
    try:
        out = json.loads(r.stdout)
    except ValueError:
        sys.exit(r.stdout + r.stderr)
    prev = json.load(open(state)) if os.path.exists(state) else {"cost": 0, "turns": 0}
    cost = prev["cost"] + (out.get("total_cost_usd") or 0)
    json.dump({**prev, "session_id": out["session_id"], "cost": cost, "turns": prev["turns"] + 1}, open(state, "w"))
    print(out.get("result", ""))
    print(f"\n[eval] turn {prev['turns'] + 1}, cost so far ${cost:.2f}, files {count(h)}, "
          f"denied tools: {[d.get('tool_name') for d in out.get('permission_denials', [])]}")


def place(n):
    """Eval 25: copy staging/ into .claude/, standing for the person's click on Claude Code's prompt."""
    h = base(n)
    shutil.copytree(f"{h}/staging", f"{h}/.claude", dirs_exist_ok=True)
    print("copied:", sorted(os.path.relpath(os.path.join(d, f), f"{h}/staging") for d, _, fs in os.walk(f"{h}/staging") for f in fs))


def log(n):
    """Every tool call of the eval's conversation, to grade it."""
    import glob
    sid = json.load(open(f"{base(n)}/.claude/eval-session.json"))["session_id"]
    cdir = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    seen = set()
    for f in glob.glob(f"{cdir}/projects/*/{sid}.jsonl"):
        for line in open(f):
            e = json.loads(line)
            for c in (e.get("message") or {}).get("content") or []:
                if not isinstance(c, dict) or c.get("id") in seen:
                    continue
                if c.get("type") == "tool_use":
                    seen.add(c["id"])
                    print("USE", c["name"], json.dumps(c["input"], ensure_ascii=False)[:300])
                elif c.get("type") == "tool_result" and c.get("is_error"):
                    print("  ERR", str(c.get("content"))[:200])


if __name__ == "__main__":
    a = sys.argv[1:]
    n = int(a[1])
    {"setup": lambda: setup(n), "say": lambda: say(n, a[2] if len(a) > 2 else ""),
     "count": lambda: print(count(base(n))), "place": lambda: place(n), "log": lambda: log(n),
     "fresh": lambda: fresh(n, a[2] if len(a) > 2 else "")}[a[0]]()
