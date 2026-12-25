#!/usr/bin/env python3
"""The guards inside the real Claude Code or Codex, with a pretend model: no account, no key, no cost.

  python3 tests/real_ai.py claude|codex [--trace] [--no-python | --no-program]     needs the claude or codex command

A small server on this computer plays the model: it asks for a note holding a password, then a note too long, then five
pages. The program is the real one, so are its hooks. Everything happens in a temporary home folder.
Exit 0 = the password was refused, the long note noticed, the old notes and the forgotten update said.
--no-python, --no-program: Python, or the guards' own folder, goes away once they are on. Exit 0 = the AI still writes its files.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
GUARDS = os.path.join(os.path.dirname(HERE), "scripts", "guards.py")
SECRET = "Password: " + "Tr0ub4dor" + "-xk29"
LONG = "- a line of notes, nothing special here\n" * 200
STEPS = [[("ref/box.md", "# Box\n" + SECRET + "\n")], [("ref/long.md", LONG)], [(f"page{i}.html", "<p>x</p>\n") for i in range(5)]]


class Model(BaseHTTPRequestHandler):
    ai, shop, seen, step = "", "", [], 0
    lock = threading.Lock()

    def log_message(self, *a):
        pass

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        self.reply({"data": [], "models": []})

    def reply(self, data):
        body = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def events(self, items):
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.send_header("connection", "close")
        self.end_headers()
        for x in items:
            self.wfile.write(f"event: {x['type']}\ndata: {json.dumps(x)}\n\n".encode())
        self.close_connection = True

    def do_POST(self):
        n = int(self.headers.get("content-length") or 0)
        try:
            ask = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            ask = {}
        if "count_tokens" in self.path:
            return self.reply({"input_tokens": 10})
        main = bool(ask.get("tools"))  # side requests (a title for the conversation) carry no tools
        files = []
        if main:
            with self.lock:
                Model.seen.append(json.dumps(ask.get("messages") or ask.get("input"), ensure_ascii=False))
                files = STEPS[Model.step] if Model.step < len(STEPS) else []
                Model.step += 1
        (self.claude if self.ai == "claude" else self.codex)(files, ask)

    def claude(self, files, ask):
        blocks = [({"type": "tool_use", "id": f"toolu_{Model.step}_{i}", "name": "Write", "input": {}},
                   {"type": "input_json_delta", "partial_json": json.dumps({"file_path": os.path.join(self.shop, *p.split("/")), "content": t})})
                  for i, (p, t) in enumerate(files)] or [({"type": "text", "text": ""}, {"type": "text_delta", "text": "Done."})]
        message = {"id": f"msg_{Model.step}", "type": "message", "role": "assistant", "model": ask.get("model", "x"), "content": [],
                   "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 10, "output_tokens": 1}}
        if not ask.get("stream"):
            return self.reply({**message, "content": [{"type": "text", "text": "Done."}], "stop_reason": "end_turn"})
        out = [{"type": "message_start", "message": message}]
        for i, (start, delta) in enumerate(blocks):
            out += [{"type": "content_block_start", "index": i, "content_block": start},
                    {"type": "content_block_delta", "index": i, "delta": delta}, {"type": "content_block_stop", "index": i}]
        self.events([*out, {"type": "message_delta", "delta": {"stop_reason": "tool_use" if files else "end_turn", "stop_sequence": None},
                            "usage": {"output_tokens": 5}}, {"type": "message_stop"}])

    def codex(self, files, ask):
        if files:
            patch = "\n".join(["*** Begin Patch", *(x for p, t in files for x in (f"*** Add File: {p}", *("+" + y for y in t.splitlines()))), "*** End Patch"])
            item = {"type": "custom_tool_call", "id": f"ctc_{Model.step}", "call_id": f"call_{Model.step}", "name": "apply_patch", "input": patch}
        else:
            item = {"type": "message", "id": f"msg_{Model.step}", "role": "assistant", "content": [{"type": "output_text", "text": "Done."}]}
        rid = f"resp_{Model.step}"
        self.events([{"type": "response.created", "response": {"id": rid}}, {"type": "response.output_item.done", "output_index": 0, "item": item},
                     {"type": "response.completed", "response": {"id": rid, "usage": {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15}}}])


def main(ai, trace=False, no_python=False, no_program=False):
    exe = shutil.which(ai)
    if not exe:
        print(f"no {ai} command here")
        return 2
    home = os.path.realpath(tempfile.mkdtemp(prefix="Zo\u00e9 Paul "))
    shop, config = os.path.join(home, "Projects", "My shop"), os.path.join(home, "." + ai)
    os.makedirs(shop)
    os.makedirs(config)
    note = os.path.join(shop, "PROGRESS.md")
    with open(note, "w", encoding="utf-8") as f:
        f.write("# Shop\n- home page online\n")
    os.utime(note, (time.time() - 40 * 86400,) * 2)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    Model.ai, Model.shop = ai, shop
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC", "CODEX", "OPENAI"))}
    env.update(HOME=home, USERPROFILE=home)
    if ai == "claude":
        env.update(CLAUDE_CONFIG_DIR=config, ANTHROPIC_BASE_URL=url, ANTHROPIC_API_KEY="pretend", CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1")
        command = [exe, "-p", "go", "--permission-mode", "acceptEdits"]
    else:
        env.update(CODEX_HOME=config)
        with open(os.path.join(config, "config.toml"), "w", encoding="utf-8") as f:
            f.write(f'model = "gpt-5.5"\nmodel_provider = "pretend"\n[model_providers.pretend]\nname = "pretend"\nbase_url = "{url}/v1"\n'
                    'wire_api = "responses"\nrequires_openai_auth = false\n')
        # Windows: its sandbox has to be set up by the person first, and only this pretend model is asked anything;
        # trust skipped for this pretend home only; a person approves the lines by typing /hooks
        command = [exe, "exec", "--skip-git-repo-check", "-s", "danger-full-access" if os.name == "nt" else "workspace-write", "--dangerously-bypass-hook-trust", "go"]
    fails = 1
    try:
        on = subprocess.run([sys.executable, GUARDS, "on", "--yes", "--ai", ai, "--config", config], env=env, capture_output=True, text=True, encoding="utf-8")
        print(on.stdout + on.stderr)
        if no_program:
            shutil.rmtree(os.path.join(config, "hooks", "workspace-atomic"))
        if no_python:
            settings = os.path.join(config, "settings.json" if ai == "claude" else "hooks.json")
            with open(settings, encoding="utf-8") as f:
                text = f.read()
            named = json.dumps(sys.executable)[1:-1] if os.name == "nt" else "python3"
            assert named in text
            with open(settings, "w", encoding="utf-8") as f:
                f.write(text.replace(named, named + "-gone"))
        r = subprocess.run(command, cwd=shop, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240)
        said, box = "\n".join(Model.seen), os.path.join(shop, "ref", "box.md")
        checks = {"the password is refused, and the reason told": "looks like a password or a key" in said and not os.path.exists(box),
                  "the long note is noticed": "over its alarm" in said and os.path.exists(os.path.join(shop, "ref", "long.md")),
                  "the old notes are said at the start": "40 days ago" in said,
                  "the forgotten update is asked for": "Files changed since" in said}
        if no_python or no_program:
            checks = {"the AI still writes its files": all(os.path.exists(os.path.join(shop, *p.split("/"))) for step in STEPS for p, _ in step)}
        for what, ok in checks.items():
            print("ok  " if ok else "FAIL", what)
        fails = list(checks.values()).count(False)
        if fails or trace:
            print(f"exit {r.returncode}\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}\n--- told to the model:\n{said[-5000:]}")
    except subprocess.TimeoutExpired as e:
        print("FAIL too long", (e.stdout or b"")[-2000:], (e.stderr or b"")[-2000:], "\n".join(Model.seen)[-2000:])
    finally:
        server.shutdown()
        shutil.rmtree(home, ignore_errors=True)
    return 1 if fails else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    if len(sys.argv) < 2 or sys.argv[1] not in ("claude", "codex"):
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1], "--trace" in sys.argv, "--no-python" in sys.argv, "--no-program" in sys.argv))
