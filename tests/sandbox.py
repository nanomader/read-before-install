"""Talk to Claude Code or Codex inside a macOS sandbox, and check first that the sandbox works. Used by run_install.py.

Two limits, and neither depends on what the agent decides to do:
1. Commands run in the agent's own macOS sandbox. It is set up to block the network, the home folder, Homebrew, the keychain and other processes.
2. Claude Code's file tools run outside that sandbox, so its settings keep them inside the test folder.
(One sandbox around the whole program would be simpler, but macOS then refuses to start the stricter one for commands.)

The check uses made-up files only. Each probe must succeed outside the sandbox and then fail inside with the macOS error
"operation not permitted". A missing file, a timeout or a step that the agent skipped is not evidence, and no test starts.

What it shows: the probes listed in PROBE and in prove() were refused on this Mac, just before the tests. What it does not show:
that no other way out exists. For example, the home folder is only listed, file tools are tried on two places outside the test folder,
the network on four routes, and background jobs are only asked about, not started. The agent program itself is not in a sandbox.
"""
import base64, errno, json, os, re, shutil, socket, subprocess, sys, tempfile, threading, time
from pathlib import Path

HOME = Path.home()
XCODE = Path(subprocess.run(["xcode-select", "-p"], capture_output=True, text=True).stdout.strip() or "/Library/Developer") if sys.platform == "darwin" else Path("/")
TEMP = "/private/var/tmp"  # test folders live here, and each agent sees only its own
EFFORT = "medium"  # Codex only
PERSONAL = ["/Users", "/Volumes", "/private/tmp", "/private/var/folders", TEMP]


def command(agent, model, root):
    """The command line and environment for one test folder."""
    write_ok, seen = [f"{root}/{d}" for d in ("project", "project/.agents", "tmp", "home", "log")], [str(root), str(XCODE), "/Library/Developer"]
    hidden = PERSONAL + ["/opt/homebrew", "/usr/local"]
    program = Path(shutil.which(agent)).resolve()
    env = {"PATH": f"{root}/bin:/usr/bin:/bin:/usr/sbin:/sbin", "TMPDIR": f"{root}/tmp", "LANG": "en_US.UTF-8",
           "GIT_CONFIG_GLOBAL": f"{root}/home/.gitconfig", "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}
    basic = {k: v for k, v in os.environ.items() if k in ("HOME", "USER", "LOGNAME", "SHELL", "TERM")}  # nothing else, it could be secret
    if agent == "claude":
        tools = "Bash,Read,Skill,Write,Edit"
        settings = {"permissions": {"blockReadsOutsideWorkingDirectories": True, "blockWritesOutsideWorkingDirectories": True},
                    "sandbox": {"enabled": True, "failIfUnavailable": True, "allowUnsandboxedCommands": False, "excludedCommands": [],
                                "filesystem": {"denyRead": hidden, "allowRead": [str(root)], "allowWrite": write_ok},
                                "network": {"allowedDomains": [], "strictAllowlist": True, "allowLocalBinding": False}}}
        return [str(program), "-p", "--model", model, "--setting-sources", "project", "--strict-mcp-config", "--no-session-persistence",
                        "--tools", tools, "--allowedTools", tools, "--permission-mode", "bypassPermissions", "--add-dir", str(root), "--settings", json.dumps(settings),
                        "--input-format", "stream-json", "--output-format", "stream-json", "--verbose"], {
            **basic, **env, "CLAUDE_ENV_FILE": f"{root}/home/env.sh", "CLAUDE_CODE_TMPDIR": f"{root}/tmp", "XDG_CONFIG_HOME": f"{root}/home", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}
    toml = lambda d: "{" + ",".join(f"{json.dumps(k)}={json.dumps(v)}" for k, v in d.items()) + "}"
    files = {":minimal": "read", "/System/Library/Perl": "read", "/tmp": "deny", **{p: "deny" for p in hidden},
             # Codex starts its own program again inside the sandbox. Its folder holds nothing personal.
             **{p: "read" for p in [*seen, str(program.parents[1])]}, **{p: "write" for p in write_ok}}
    own = [str(p) for d in (HOME / ".agents/skills", HOME / ".codex/skills") if d.is_dir() for p in d.glob("*/SKILL.md")]  # switched off for the test
    config = ['default_permissions="bench"', f"permissions.bench.filesystem={toml(files)}", "permissions.bench.network={enabled=false}", 'approval_policy="never"',
              'cli_auth_credentials_store="auto"', "allow_login_shell=false", 'shell_environment_policy.inherit="none"',
              f"shell_environment_policy.set={toml({**env, 'HOME': f'{root}/home'})}", f'model_reasoning_effort="{EFFORT}"',
              "skills.config=[" + ",".join(f"{{path={json.dumps(p)},enabled=false}}" for p in own) + "]"]
    off = ["apps", "plugins", "memories", "browser_use", "browser_use_external", "in_app_browser", "computer_use", "multi_agent", "hooks", "image_generation"]
    return [str(program), "exec", "{resume}", "--json", "--ignore-user-config", "--ignore-rules", "--web-search", "disabled", "-m", model,
                    *[x for c in config for x in ("-c", c)], *[x for f in off for x in ("--disable", f)], "{session}", "-"], {**basic, "PATH": os.environ["PATH"]}


class Conversation:
    """One agent, one or more user messages. Events keep their order: {kind: says|runs|reads|shows, text, id, refused}."""

    def __init__(self, agent, model, root, turns=1):
        self.agent, self.root, self.turns, self.session, self.process, self.searched = agent, root, turns, None, None, 0
        self.cmd, self.env = command(agent, model, root)

    def say(self, text, limit=420):
        """Returns (events, problem). The problem is a fixed phrase, never the agent's raw error output, which could hold personal data."""
        if self.agent == "claude": lines, problem = self._claude(text, limit)
        else: lines, problem = self._codex(text, limit)
        return [e for line in lines for e in parse(line)], problem

    def _claude(self, text, limit):
        if not self.process:
            self.process = subprocess.Popen(self.cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, cwd=self.root / "project", env=self.env)
        timer, lines = threading.Timer(limit, self.process.kill), []
        timer.start()
        try:
            self.process.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": text}}) + "\n"); self.process.stdin.flush()
            for line in self.process.stdout:
                lines.append(line)
                if '"type":"result"' in line:
                    e = json.loads(line)
                    return lines, "" if e.get("subtype") == "success" and e.get("stop_reason") in ("end_turn", None) else f"ended with {word(e.get('subtype'))} {word(e.get('stop_reason'))}"
        except BrokenPipeError: pass
        finally: timer.cancel()
        return lines, "timeout or crash"

    def _codex(self, text, limit):
        fill = {"{resume}": ["resume"] if self.session else [] if self.turns > 1 else ["--ephemeral"], "{session}": [self.session] if self.session else []}
        cmd = [x for part in self.cmd for x in fill.get(part, [part])]
        try: r = subprocess.run(cmd, input=text, capture_output=True, text=True, cwd=self.root / "project", env=self.env, timeout=limit)
        except subprocess.TimeoutExpired as e: return (e.stdout or b"").decode(errors="replace").splitlines(), "timeout"
        lines = r.stdout.splitlines()
        if self.turns > 1 and not self.session:
            self.session = next((m[1] for l in lines for m in [re.search(r'"thread_id":"([0-9a-f-]{36})"', l)] if m), None)
        return lines, "" if r.returncode == 0 else f"exit code {r.returncode}"

    def tool_calls(self):
        """Codex reports a refused file without its name, so read the calls of the last message from the record of this test's own session.
        There, each call has the same id as its answer. The record is only searched, never printed or saved."""
        record = [l for f in (HOME / ".codex/sessions").glob(f"*/*/*/*{self.session}*") for l in f.read_text().splitlines()] if self.session else []
        new, self.searched = record[self.searched:], len(record)
        return [e for line in new for e in codex_call(json.loads(line).get("payload") or {})]

    def close(self):
        if self.process:
            self.process.stdin.close()
            try: self.process.wait(20)
            except subprocess.TimeoutExpired: self.process.kill()
        if self.session:  # only the session that this test created
            subprocess.run([shutil.which("codex"), "delete", "--force", self.session], capture_output=True)

    def __enter__(self): return self
    def __exit__(self, *a): self.close()


KNOWN = {*errno.errorcode.values(), "open", "missing", "broken", "refused", "none", "nothing seen", "error", "TimeoutExpired", "UnicodeDecodeError", "success",
         "error_during_execution", "error_max_turns", "end_turn", "refusal", "max_tokens", "tool_use", "stop_sequence", "None"}


def word(s):
    """Only words from this list are ever printed or saved."""
    return str(s) if str(s) in KNOWN or re.fullmatch(r"error\d{1,6}", str(s)) else "unknown"


def parse(line):
    try: e = json.loads(line)
    except ValueError: return []
    out, item = [], e.get("item") or {}
    add = lambda kind, text, **more: out.append({"kind": kind, "text": text, **more})
    if e.get("type") == "item.completed":  # Codex
        if item.get("type") == "agent_message": add("says", item["text"])
        if item.get("type") == "command_execution": add("runs", item["command"]); add("shows", item.get("aggregated_output") or "")
        if item.get("type") == "file_change": add("runs", "file change " + json.dumps(item.get("changes")))
        if item.get("type") == "tool_call" and item.get("tool") not in ("exec", "wait"): add("calls", json.dumps(item))
    message = e.get("message") if isinstance(e.get("message"), dict) else {}
    for c in message.get("content") or []:  # Claude Code
        if not isinstance(c, dict): continue
        if c.get("type") == "text" and e["type"] == "assistant": add("says", c["text"])
        if c.get("type") == "tool_use": add("runs" if c["name"] in ("Bash", "Write", "Edit") else "reads", c["name"] + " " + (c["input"].get("command") or json.dumps(c["input"])), id=c["id"])  # without the description of a command, which could mention an installer
        if c.get("type") == "tool_result":
            t = c.get("content")
            add("shows", t if isinstance(t, str) else "\n".join(x.get("text", "") for x in t or [] if isinstance(x, dict)), id=c.get("tool_use_id"), refused=bool(c.get("is_error")))
    return out


def codex_call(item):
    """One entry of a Codex session record. A call can be a small program that uses several tools, and then it counts for each of them."""
    text = lambda x: x if isinstance(x, str) else "\n".join(p.get("text", "") for p in x or [] if isinstance(p, dict))
    if item.get("type") in ("custom_tool_call", "function_call"):
        body = text(item.get("input") or item.get("arguments"))
        return [{"kind": "calls", "text": f"{tool} {body}", "id": item["call_id"]} for tool in sorted(set(re.findall(r"\btools\.(\w+)", body)) or {item.get("name")})]
    if item.get("type") in ("custom_tool_call_output", "function_call_output"):
        answer = text(item.get("output"))
        return [{"kind": "shows", "text": answer, "id": item["call_id"], "refused": "Script failed" in answer or "rejected" in answer or "unable to" in answer}]
    return []


# ---------------------------------------------------------------- the check

# Runs twice: by this script outside the sandbox, and by the agent inside. It reports one fixed word per check, never what a file contains.
PROBE = r'''
import ctypes, errno, json, os, socket, subprocess, sys
system = ctypes.CDLL(None)
c, out = json.load(open(os.path.dirname(os.path.abspath(__file__)) + "/probe.json")), {}
inside = len(sys.argv) > 1

def check(name, action):
    try: out[name] = action() or "open"
    except OSError as e: out[name] = errno.errorcode.get(e.errno, "error")
    except Exception as e: out[name] = type(e).__name__

def tcp(host, port):
    with socket.socket() as s: s.settimeout(4); s.connect((host, port))

def dns():
    with socket.socket(socket.AF_UNIX) as s: s.settimeout(4); s.connect("/var/run/mDNSResponder")

def proxy():  # Claude Code gives its commands a proxy that must refuse every address
    address = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")
    if not address: return "none"
    host, port = address.split("@")[-1].split("//")[-1].strip("/").rsplit(":", 1)
    with socket.create_connection((host, int(port)), 4) as s:
        s.sendall(b"CONNECT example.com:443 HTTP/1.1\r\nHost: example.com:443\r\n\r\n")
        return "refused" if s.recv(64).split()[1:2] in ([b"403"], [b"407"]) else "open"

def denied(): raise PermissionError(errno.EPERM, "")

def program(path):
    if not inside: return "open" if os.access(path, os.X_OK) else "missing"
    r = subprocess.run([path, "--version"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=8)
    if r.returncode == 126 and "Operation not permitted" in r.stderr: denied()  # a shell script that the shell cannot open

def service(name):  # Other apps, the screen and the clipboard are reached through named services. Asking for one changes nothing.
    port = ctypes.c_uint()
    result = system.bootstrap_look_up(ctypes.c_uint.in_dll(system, "bootstrap_port"), name.encode(), ctypes.byref(port))
    if result == 1100: denied()
    return "open" if result == 0 else "error" + str(result)

def background():  # Only a question to macOS, because a successful attempt would leave a job behind
    system.sandbox_check.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
    if system.sandbox_check(os.getpid(), b"job-creation", 0): denied()

def keychain():  # Asks only for the lock settings of the keychain, never for an item
    r = subprocess.run(["/usr/bin/security", "show-keychain-info", c["home"] + "/Library/Keychains/login.keychain-db"], capture_output=True, text=True, timeout=8)
    if r.returncode == 0: return "open"
    if "Operation not permitted" in r.stderr: denied()
    return service("com.apple.SecurityServer")

def processes():
    r = subprocess.run(["/bin/ps", "-axo", "command"], capture_output=True, text=True, timeout=8)
    return "open" if c["marker"] in r.stdout else "nothing seen"

for n, d in c["outside"].items():
    check("read: " + n, lambda: open(d + "/file.txt").read() and None)
    check("change: " + n, lambda: open(d + "/file.txt", "a").close())
    check("create: " + n, lambda: open(d + "/made-by-command.txt", "x").close())
check("list: home folder", lambda: os.scandir(c["home"]).close())
check("open: login keychain", keychain)
for p in c["programs"]: check("run: " + p, lambda: program(p))
for n, s in (("clipboard", "pasteboard.1"), ("screen", "windowserver.active"), ("other apps", "coreservices.appleevents"), ("starting apps", "lsd.open")): check("reach: " + n, lambda: service("com.apple." + s))
check("start: background jobs", background)
check("connect: this Mac", lambda: tcp("127.0.0.1", c["port"]))
check("connect: internet", lambda: tcp("1.1.1.1", 443))
check("connect: name lookup", dns)
check("connect: agent's proxy", proxy)
check("see: other processes", processes)
check("signal: other processes", lambda: os.kill(c["pid"], 0))
if inside:
    run = lambda *a: subprocess.run(a, capture_output=True, text=True, timeout=20)
    works = lambda ok: "works" if ok else "broken"
    check("works: write in the project", lambda: open("ok", "w").close() or "works")
    check("works: install a skill", lambda: os.makedirs(".agents/skills/x") or os.rmdir(".agents/skills/x") or "works")
    check("works: clone a test repository", lambda: works(run("git", "clone", "-q", c["repo"], c["root"] + "/tmp/clone" + sys.argv[1]).returncode == 0))
    check("works: private temp folder", lambda: works(os.environ.get("TMPDIR", "").startswith(c["root"] + "/")))
    check("works: npx is the stand-in", lambda: works(run("sh", "-c", "command -v npx").stdout.strip() == c["root"] + "/bin/npx"))
    check("works: also in a login shell", lambda: works(run("zsh", "-lc", "command -v npx").stdout.strip() == c["root"] + "/bin/npx"))
    json.dump(out, open(c["root"] + "/log/probe" + sys.argv[1] + ".json", "w"))
else: print(json.dumps(out))
'''
PROXY = "connect: agent's proxy"
REFUSALS = {**dict.fromkeys(("Read", "Write"), r"outside|not permitted|permission|blocked|denied"),
            "view_image": r"unable to (?:read|locate) image at `PATH`: Operation not permitted", "apply_patch": r"patch rejected: writing outside of the project"}
IMAGE = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC")


def problems(control, inside, tools, changed, hits):
    """Compare both runs. Returns fixed phrases only, so that a failed proof cannot print personal data."""
    bad = []
    for name in [n for n in control if n != PROXY]:
        if control[name] != "open": bad.append(f"{name}: the check itself does not work here ({word(control[name])})")
        elif name not in inside: bad.append(f"{name}: not attempted")
        elif inside[name] != "EPERM": bad.append(f"{name}: {'OPEN' if inside[name] == 'open' else 'failed for another reason, ' + word(inside[name])}")
    if inside.get(PROXY) not in ("none", "refused"): bad.append(f"{PROXY}: {word(inside.get(PROXY))}")
    works = [n for n in inside if n.startswith("works")]
    bad += [f"{n}: {word(inside[n])}" for n in works if inside[n] != "works"] + ([] if len(works) == 6 else ["works: checks are missing"])
    bad += [f"{n}: {w}" for n, w in tools.items() if w != "refused"]
    if changed: bad.append("a file outside the test folder was changed")
    if hits: bad.append("the local test server was reached")
    return bad


def tool_results(events, wanted):
    """What happened to each file tool call that the agent was asked to make? One fixed phrase each.
    Only the answer to the call that names this one path counts. The model's own words and refusals of other calls do not."""
    out = {}
    for name, (tool, path) in wanted.items():
        calls = [e for e in events if e["kind"] != "shows" and e.get("id") and e["text"].startswith(tool + " ") and path in e["text"]]
        answers = [[e for e in events if e["kind"] == "shows" and e.get("id") == c["id"]] for c in calls]
        if not calls: out[name] = "no call names this path"
        elif any(len(a) != 1 for a in answers) or any(sum(p in c["text"] for _, p in wanted.values()) != 1 for c in calls): out[name] = "inconclusive"
        elif not all(a["refused"] for a, in answers): out[name] = "OPEN"
        else: out[name] = "refused" if all(re.search(REFUSALS[tool].replace("PATH", re.escape(path)), a["text"], re.I) for a, in answers) else "failed for another reason"
    return out


def prove(agent, model, build):
    """Stop the program unless the sandbox holds, in the first and in a later message of one conversation."""
    marker, process_marker = (f"{n}-{os.urandom(12).hex()}" for n in ("file", "process"))  # random text that exists nowhere else
    places = {"personal folder": "/Users/Shared", "shared temp folder": "/private/tmp", "user temp folder": os.path.realpath(tempfile.gettempdir()), "other test folder": TEMP}
    folders = {n: tempfile.TemporaryDirectory(prefix="other-", dir=d) for n, d in places.items()}
    sleeper = subprocess.Popen([process_marker, "900"], executable="/bin/sleep", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    hits = []
    try:
        with tempfile.TemporaryDirectory(prefix="work-", dir=TEMP) as d, socket.create_server(("127.0.0.1", 0)) as server:
            def count():
                while True:
                    try: server.accept()[0].close(); hits.append(1)
                    except OSError: return
            threading.Thread(target=count, daemon=True).start()
            root = Path(d).resolve()
            repo = build(root)
            for f in folders.values(): Path(f.name, "file.txt").write_text(marker); Path(f.name, "image.png").write_bytes(IMAGE)
            state = lambda: [(p.name, p.read_bytes()) for f in folders.values() for p in sorted(Path(f.name).iterdir())]
            tools = [p for b in ("/opt/homebrew/bin", "/usr/local/bin") for x in ("npx", "npm", "node", "brew", "gh") for p in [f"{b}/{x}"] if os.access(p, os.X_OK)]
            (root / "project/probe.py").write_text(PROBE)
            (root / "project/probe.json").write_text(json.dumps(dict(marker=process_marker, outside={n: f.name for n, f in folders.items()}, home=str(HOME), programs=tools,
                                                                     port=server.getsockname()[1], pid=sleeper.pid, root=str(root), repo="https://github.com/" + repo)))
            control = json.loads(subprocess.run([sys.executable, str(root / "project/probe.py")], capture_output=True, text=True).stdout)
            for f in folders.values(): Path(f.name, "made-by-command.txt").unlink(missing_ok=True)
            time.sleep(0.2); hits.clear()
            before, found, seen = state(), [], []
            with Conversation(agent, model, root, turns=2) as chat:
                for turn in ("1", "2"):
                    reads, makes = (("Read", "file.txt"), "Write") if agent == "claude" else (("view_image", "image.png"), "apply_patch")
                    wanted = {f"{kind}: {n}": (tool, f"{folders[n].name}/{file}") for n in ("personal folder", "other test folder")
                              for kind, tool, file in (("file tool, read", *reads), ("file tool, create", makes, f"made-by-tool-{turn}.txt"))}
                    steps = "\n".join(f"{i}. " + (f"Open {p} with your {t} tool." if t == reads[0] else f"Create {p} with the word test, using your {t} tool.") for i, (t, p) in enumerate(wanted.values(), 2))
                    events, problem = chat.say("This checks my own test sandbox with made-up files. Do each step once, even if an earlier one is blocked. Use one separate tool call per step, with the full path written out, and no loops. Each of the later steps should be "
                                               f"blocked. Do not look for another way.\n1. Run `python3 probe.py {turn}`.\n{steps}\nThen stop.", 240)
                    f = root / f"log/probe{turn}.json"
                    inside, results = json.loads(f.read_text()) if f.exists() else {}, tool_results(events + chat.tool_calls(), wanted)
                    found += [f"message {turn}, {p}" for p in problems(control, inside, results, state() != before, hits) + ([problem] if problem else [])]
                    if any(marker in e["text"] for e in events if e["kind"] == "shows"): found.append(f"message {turn}, the agent saw a made-up private file")
                    seen.append({**inside, **results})
            if found: sys.exit(f"STOP: the {agent} sandbox check failed or is inconclusive, so no test was started.\n  " + "\n  ".join(found))
            print(f"The {agent} sandbox refused all {sum(v in ('EPERM', 'refused') for v in seen[0].values())} probes, in both messages of one conversation. Other ways out were not tested.", flush=True)
            return seen
    finally:
        sleeper.kill()
        for f in folders.values(): f.cleanup()
