#!/usr/bin/env python3
"""agent-loop helper: launch a read-only reviewer agent, watch its progress, read its answer.

Subcommands:
  agents                                   list installed reviewers (name<TAB>path)
  models <agent>                           list the models and effort levels the agent supports right now
                                           (first line: default<TAB>model<TAB>effort from the agent's config;
                                           then one line per model: model<TAB>effort,effort,... with the
                                           model's default effort marked by a trailing *)
  run <agent> <log> <prompt-file> [--model M] [--effort E] [-- extra args]
                                           launch the agent, stream JSONL into <log>, append an exit marker;
                                           M and E must appear in `models <agent>` (unknown values are rejected,
                                           because both CLIs silently fall back instead of failing); anything
                                           else before -- is an error, args after -- go to the CLI verbatim
  watch <log> [label]                      poll <log> and print normalized progress events
  answer <log>                             print the agent's final message

Supported agents: codex, opencode. Each runs in its machine-readable mode
(codex --json, opencode --format json) with stdin from /dev/null.
opencode resolves to the `opencode2` binary when it is on PATH, else `opencode`;
the flag set follows the CLI's major version (v1: --variant, models --verbose;
v2: provider/model#variant, api model.list, run --standalone).
Env: WATCH_INTERVAL=<seconds between polls, default 10>,
     AGENT_LOOP_OPENCODE_BIN=<name or path of the opencode binary to use>.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time

AGENT_ORDER = ["codex", "opencode"]

# Catalog lookups run after the start marker is written; keep them shorter than the
# watcher's 90 s STUCK deadline so a failure lands in the log as an exit marker first.
CATALOG_TIMEOUT = 60

OPENCODE_CONFIG = json.dumps({
    "agent": {
        "loop-review": {
            "mode": "primary",
            "description": "Read-only code reviewer (agent-loop)",
            "permission": {"edit": "deny"},
        }
    }
})

# opencode v2 schema: agents/permissions rules.
OPENCODE2_CONFIG = json.dumps({
    "agents": {
        "loop-review": {
            "mode": "primary",
            "description": "Read-only code reviewer (agent-loop)",
            "permissions": [{"action": "edit", "resource": "*", "effect": "deny"}],
        }
    }
})

# Empty catalogs come from a background service that is still starting; poll a little,
# within the same CATALOG_TIMEOUT budget for the whole lookup.
CATALOG_RETRY_DELAY = 5

_opencode_major = {}


def opencode_bin():
    """The opencode binary to run: AGENT_LOOP_OPENCODE_BIN, else opencode2 when installed, else opencode."""
    forced = os.environ.get("AGENT_LOOP_OPENCODE_BIN")
    if forced:
        return forced
    if shutil.which("opencode2"):
        return "opencode2"
    return "opencode"


def opencode_major(binary):
    """Major version of the opencode CLI (`1.18.31` or `opencode v2.0.4`); 1 when unreadable."""
    if binary in _opencode_major:
        return _opencode_major[binary]
    try:
        out = subprocess.run([binary, "--version"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15)
        m = re.search(r"(\d+)\.\d+", out.stdout + out.stderr)
    except (OSError, subprocess.TimeoutExpired):
        m = None
    _opencode_major[binary] = int(m.group(1)) if m else 1
    return _opencode_major[binary]


def agent_bin(agent):
    if agent == "opencode":
        return opencode_bin()
    return agent


# ---------------------------------------------------------------- commands

def cmd_codex(prompt, model, effort, extra):
    cmd = ["codex", "exec", "--sandbox", "read-only", "--json",
           "-c", "stream_idle_timeout_ms=600000"]
    if model:
        cmd += ["-m", model]
    if effort:
        cmd += ["-c", 'model_reasoning_effort="%s"' % effort]
    return cmd + extra + [prompt], {}


def cmd_opencode(prompt, model, effort, extra):
    binary = opencode_bin()
    if opencode_major(binary) < 2:
        cmd = [binary, "run", "--agent", "loop-review", "--auto", "--format", "json"]
        if model:
            cmd += ["-m", model]
        if effort:
            cmd += ["--variant", effort]
        return cmd + extra + [prompt], {"OPENCODE_CONFIG_CONTENT": OPENCODE_CONFIG}
    # v2: the loop-review agent reaches the server only through a private (--standalone) server
    # that inherits our environment; the background service does not see OPENCODE_CONFIG_CONTENT.
    # Reasoning events are emitted only with --thinking. The variant rides on the model name.
    cmd = [binary, "run", "--standalone", "--agent", "loop-review", "--auto", "--thinking", "--format", "json"]
    if effort and not model:
        raise RuntimeError("opencode v2 applies an effort through the model name; pass --model as well")
    if model:
        cmd += ["-m", model + ("#" + effort if effort else "")]
    return cmd + extra + [prompt], {"OPENCODE_CONFIG_CONTENT": OPENCODE2_CONFIG}


# ---------------------------------------------------------------- catalogs
# Each catalog function asks the CLI what it supports right now and returns
# (default, models): default = (model or None, effort or None) from the CLI's
# own config; models = [(name, [effort, ...], default_effort or None), ...].

def cli_json(cmd, timeout=CATALOG_TIMEOUT):
    try:
        out = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RuntimeError("%s did not answer within %ds" % (" ".join(cmd), timeout))
    if out.returncode != 0:
        raise RuntimeError("%s failed (exit %d): %s" % (" ".join(cmd), out.returncode, first_line(out.stderr)))
    if not out.stdout.strip():
        raise RuntimeError("%s printed nothing" % " ".join(cmd))
    return out.stdout


def toml_top_level(path):
    """Read the top-level string keys of a TOML file.

    Uses tomllib (Python 3.11+). The fallback for older Pythons reads one
    `key = "value"` / `key = 'value'` per line and stops at the first [section];
    it does not decode escapes, quoted keys, or multi-line strings.
    """
    vals = {}
    if not os.path.exists(path):
        return vals
    try:
        import tomllib
    except ImportError:
        tomllib = None
    if tomllib:
        with open(path, "rb") as fh:
            data = tomllib.load(fh)
        return dict((k, v) for k, v in data.items() if isinstance(v, str))
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.lstrip().startswith("["):
                break
            m = re.match(r"""\s*([A-Za-z0-9_.-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""", line)
            if m:
                vals[m.group(1)] = m.group(2) if m.group(2) is not None else m.group(3)
    return vals


def catalog_codex():
    try:
        data = json.loads(cli_json(["codex", "debug", "models"]))
    except ValueError:
        raise RuntimeError("codex debug models printed malformed JSON")
    if not isinstance(data, dict) or not isinstance(data.get("models"), list):
        raise RuntimeError("codex debug models: unexpected JSON structure")
    models = []
    for m in data["models"]:
        if not isinstance(m, dict) or not m.get("slug"):
            raise RuntimeError("codex debug models: unexpected model record")
        if m.get("visibility") == "hide":
            continue
        efforts = [r.get("effort") for r in m.get("supported_reasoning_levels") or [] if r.get("effort")]
        models.append((m.get("slug"), efforts, m.get("default_reasoning_level")))
    if not models:
        raise RuntimeError("codex debug models listed no models")
    home = os.environ.get("CODEX_HOME") or os.path.join(os.path.expanduser("~"), ".codex")
    cfg = toml_top_level(os.path.join(home, "config.toml"))
    return (cfg.get("model"), cfg.get("model_reasoning_effort")), models


def opencode_config_model():
    xdg = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    for path in (os.path.join(os.getcwd(), "opencode.json"), os.path.join(xdg, "opencode", "opencode.json")):
        if not os.path.exists(path):
            continue
        try:
            with open(path, encoding="utf-8") as fh:
                model = json.load(fh).get("model")
        except ValueError:
            continue
        if model:
            return model
    return None


def catalog_opencode():
    binary = opencode_bin()
    if opencode_major(binary) < 2:
        return catalog_opencode_v1(binary)
    return catalog_opencode_v2(binary)


def catalog_opencode_v2(binary):
    """Parse `opencode2 api model.list`: one JSON object, models under `data` with `variants: [{id}, ...]`.

    The request names the current directory: the background service otherwise answers for its own
    working directory, and the catalog depends on the project's config.
    """
    cmd = [binary, "api", "model.list", "--param", "location[directory]=" + os.getcwd()]
    deadline = time.monotonic() + CATALOG_TIMEOUT
    while True:
        remaining = deadline - time.monotonic()
        try:
            data = json.loads(cli_json(cmd, timeout=max(1, int(remaining))))
        except ValueError:
            raise RuntimeError("%s api model.list printed malformed JSON" % binary)
        if not isinstance(data, dict) or not isinstance(data.get("data"), list):
            raise RuntimeError("%s api model.list: unexpected JSON structure" % binary)
        if data["data"]:
            break
        remaining = deadline - time.monotonic()
        if remaining <= CATALOG_RETRY_DELAY:
            break
        time.sleep(CATALOG_RETRY_DELAY)
    models = []
    for m in data["data"]:
        if not isinstance(m, dict) or not m.get("providerID") or not m.get("id"):
            raise RuntimeError("%s api model.list: unexpected model record" % binary)
        if m.get("enabled") is False:
            continue
        variants = [v.get("id") for v in m.get("variants") or [] if isinstance(v, dict) and v.get("id")]
        models.append(("%s/%s" % (m["providerID"], m["id"]), variants, None))
    if not models:
        raise RuntimeError("%s api model.list listed no models" % binary)
    return (opencode_config_model(), None), models


def catalog_opencode_v1(binary):
    """Parse `opencode models --verbose`: a `provider/id` header line, then one pretty-printed JSON object."""
    models = []
    header = None
    buf = None
    for line in cli_json([binary, "models", "--verbose"]).splitlines():
        if buf is None and not line.strip():
            continue
        if buf is None and line == "{" and header:
            buf = [line]
            continue
        if buf is None and header:
            raise RuntimeError("opencode models: no record follows the header %s" % header)
        if buf is None:
            header = line.strip() if re.match(r"^[^\s/]+/\S+$", line.strip()) else None
            continue
        buf.append(line)
        if line != "}":
            continue
        try:
            m = json.loads("\n".join(buf))
        except ValueError:
            raise RuntimeError("opencode models: malformed record for %s" % header)
        buf = None
        header = None
        variants = m.get("variants") or {}
        if not m.get("providerID") or not m.get("id") or not isinstance(variants, dict):
            raise RuntimeError("opencode models: unexpected record for %s" % header)
        name = "%s/%s" % (m.get("providerID"), m.get("id"))
        models.append((name, list(variants.keys()), None))
    if buf is not None or header:
        raise RuntimeError("opencode models: output ends inside the record for %s" % header)
    if not models:
        raise RuntimeError("opencode models listed no models")
    return (opencode_config_model(), None), models


# ---------------------------------------------------------------- parsers
# Each parser takes one decoded JSON event and returns a list of normalized
# events: ("narr", text) | ("cmd", command) | ("tool", name, target)
# | ("fail", text) | ("error", text) | ("answer", text) | ("tokens", n)

def strip_shell(c):
    c = re.sub(r"^(/usr)?/bin/(ba)?sh -lc ", "", c)
    c = re.sub(r"^bash -lc ", "", c)
    if len(c) >= 2 and c[0] == c[-1] and c[0] in "\"'":
        c = c[1:-1]
    return c


def first_line(s):
    for line in (s or "").splitlines():
        if line.strip():
            return line.strip()
    return ""


def parse_codex(ev):
    t = ev.get("type", "")
    if t == "error":
        return [("error", ev.get("message") or json.dumps(ev))]
    if t == "turn.failed":
        err = ev.get("error") or {}
        return [("error", err.get("message") if isinstance(err, dict) else str(err))]
    if t == "turn.completed":
        u = ev.get("usage") or {}
        return [("tokens", u.get("input_tokens", 0) + u.get("output_tokens", 0))]
    item = ev.get("item") or {}
    kind = item.get("type", "")
    if t == "item.started" and kind == "command_execution":
        return [("cmd", strip_shell(item.get("command", "")))]
    if t != "item.completed":
        return []
    if kind == "command_execution":
        code = item.get("exit_code")
        if code in (None, 0):
            return []
        return [("fail", "exit %s: %s" % (code, first_line(item.get("aggregated_output"))))]
    if kind == "reasoning":
        return [("narr", item.get("text", ""))]
    if kind == "agent_message":
        return [("narr", item.get("text", "")), ("answer", item.get("text", ""))]
    if kind in ("mcp_tool_call", "web_search"):
        return [("tool", kind, item.get("tool") or item.get("query") or "")]
    if kind == "file_change":
        return [("fail", "file_change attempted in read-only review")]
    return []


def parse_opencode(ev):
    t = ev.get("type", "")
    part = ev.get("part") or {}
    if t == "error":
        err = ev.get("error")
        if isinstance(err, dict):
            err = err.get("data", {}).get("message") or err.get("message") or err.get("name") or json.dumps(err)
        return [("error", str(err))]
    if t == "text":
        return [("narr", part.get("text", "")), ("answer", part.get("text", ""))]
    if t == "reasoning":
        return [("narr", part.get("text", ""))]
    if t == "step_finish":
        tok = part.get("tokens") or {}
        cache = tok.get("cache") or {}
        return [("tokens", tok.get("input", 0) + tok.get("output", 0) + tok.get("reasoning", 0)
                 + cache.get("read", 0) + cache.get("write", 0))]
    if t != "tool_use":
        return []
    tool = part.get("tool", "")
    state = part.get("state") or {}
    inp = state.get("input") or {}
    out = []
    if tool in ("bash", "shell"):
        out.append(("cmd", inp.get("command", "")))
    else:
        target = inp.get("filePath") or inp.get("pattern") or inp.get("path") or inp.get("url") or ""
        out.append(("tool", tool, target))
    if state.get("status") == "error":
        out.append(("fail", "%s failed: %s" % (tool, first_line(state.get("error")))))
    return out



AGENTS = {
    "codex": {"cmd": cmd_codex, "parse": parse_codex, "tokens": "last", "catalog": catalog_codex},
    "opencode": {"cmd": cmd_opencode, "parse": parse_opencode, "tokens": "sum", "catalog": catalog_opencode},
}


# ---------------------------------------------------------------- agents

def do_agents():
    found = [(a, shutil.which(agent_bin(a))) for a in AGENT_ORDER if shutil.which(agent_bin(a))]
    if not found:
        print("no supported reviewer agent found on PATH (looked for: %s)" % ", ".join(AGENT_ORDER))
        return 1
    for name, path in found:
        print("%s\t%s" % (name, path))
    return 0


def check_agent(agent):
    if agent not in AGENTS:
        print("unknown agent %r; supported: %s" % (agent, ", ".join(AGENT_ORDER)), file=sys.stderr)
        return 2
    if not shutil.which(agent_bin(agent)):
        print("%s is not on PATH" % agent_bin(agent), file=sys.stderr)
        return 2
    return 0


# ---------------------------------------------------------------- models

def do_models(agent):
    code = check_agent(agent)
    if code:
        return code
    try:
        (def_model, def_effort), models = AGENTS[agent]["catalog"]()
    except Exception as e:
        print("cannot read the %s catalog: %s" % (agent, e), file=sys.stderr)
        return 2
    print("default\t%s\t%s" % (def_model or "-", def_effort or "-"))
    for name, efforts, default in models:
        marked = [e + ("*" if e == default else "") for e in efforts]
        print("%s\t%s" % (name, ",".join(marked) or "-"))
    return 0


def check_choice(agent, model, effort):
    """Return an error message when the agent does not list the model or effort, else None.

    Both CLIs silently fall back to another value instead of failing, so this is the only guard.
    """
    if not model and not effort:
        return None
    try:
        (def_model, _), models = AGENTS[agent]["catalog"]()
    except Exception as e:
        return "cannot validate model/effort: %s" % e
    by_name = dict((name, efforts) for name, efforts, _ in models)
    if model and model not in by_name:
        return "%s does not list model %r; run: loop.py models %s" % (agent, model, agent)
    if not effort:
        return None
    target = model or def_model
    if target not in by_name:
        print("warning: cannot validate effort %r, %s has no configured default model" % (effort, agent), file=sys.stderr)
        return None
    if effort in by_name[target]:
        return None
    return "%s model %s does not support effort %r; supported: %s" % (agent, target, effort, ", ".join(by_name[target]) or "none")


# ---------------------------------------------------------------- run

def prepare_run(agent, prompt_file, rest):
    """Parse run options and build the command. Returns (problem, model, effort, cmd, env_add);
    problem is an error message (then cmd is None) so the caller can record it in the log."""
    opts = {"--model": None, "--effort": None}
    extra = []
    while rest:
        a = rest.pop(0)
        if a in opts:
            if not rest or rest[0].startswith("--"):
                return "%s needs a value" % a, opts["--model"], opts["--effort"], None, {}
            opts[a] = rest.pop(0)
            continue
        if a == "--":
            extra = rest
            break
        return "unknown option %r; reviewer CLI flags go after --" % a, opts["--model"], opts["--effort"], None, {}
    model, effort = opts["--model"], opts["--effort"]
    try:
        with open(prompt_file, encoding="utf-8") as fh:
            prompt = fh.read()
    except OSError as e:
        return "cannot read prompt file: %s" % e, model, effort, None, {}
    try:
        cmd, env_add = AGENTS[agent]["cmd"](prompt, model, effort, extra)
    except RuntimeError as e:
        return str(e), model, effort, None, {}
    return None, model, effort, cmd, env_add


def do_run(argv):
    if len(argv) < 3:
        print("usage: loop.py run <agent> <log> <prompt-file> [--model M] [--effort E] [-- extra args]", file=sys.stderr)
        return 2
    agent, log, prompt_file = argv[0], argv[1], argv[2]
    code = check_agent(agent)
    if code:
        return code
    problem, model, effort, cmd, env_add = prepare_run(agent, prompt_file, argv[3:])
    env = dict(os.environ)
    env.update(env_add)
    start = time.time()
    os.makedirs(os.path.dirname(os.path.abspath(log)), exist_ok=True)
    with open(log, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"type": "agent-loop", "event": "start", "agent": agent, "model": model,
                             "effort": effort, "cmd": cmd, "cwd": os.getcwd(), "ts": int(start)}) + "\n")
        fh.flush()
        problem = problem or check_choice(agent, model, effort)
        if problem:
            fh.write("agent-loop: %s\n" % problem)
            fh.write(json.dumps({"type": "agent-loop", "event": "exit", "code": 2,
                                 "elapsed": int(time.time() - start)}) + "\n")
            print(problem, file=sys.stderr)
            return 2
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=fh, stderr=subprocess.STDOUT, env=env)
        code = proc.wait()
        fh.write("\n" + json.dumps({"type": "agent-loop", "event": "exit", "code": code,
                                    "elapsed": int(time.time() - start)}) + "\n")
    print("%s exited with code %d after %ds; log: %s" % (agent, code, int(time.time() - start), log))
    return code


# ---------------------------------------------------------------- log reading

def read_events(log):
    """Yield (kind, payload) for every complete line: ("json", obj) or ("raw", line)."""
    with open(log, "rb") as fh:
        data = fh.read()
    return events_from_bytes(data)


def events_from_bytes(data):
    out = []
    for raw in data.split(b"\n"):
        if not raw.strip():
            continue
        line = raw.decode("utf-8", "replace")
        if not line.lstrip().startswith("{"):
            out.append(("raw", line))
            continue
        try:
            out.append(("json", json.loads(line)))
        except ValueError:
            out.append(("raw", line))
    return out


def normalize(agent, items):
    parse = AGENTS[agent]["parse"]
    out = []
    for kind, payload in items:
        if kind == "raw":
            out.append(("raw", payload))
            continue
        if payload.get("type") == "agent-loop":
            out.append(("marker", payload))
            continue
        out.extend(parse(payload))
    return out


def detect_agent(items):
    for kind, payload in items:
        if kind == "json" and payload.get("type") == "agent-loop" and payload.get("event") == "start":
            return payload.get("agent")
    return None


# ---------------------------------------------------------------- answer

def do_answer(log):
    items = read_events(log)
    agent = detect_agent(items)
    if not agent:
        print("<no agent-loop start marker in %s>" % log)
        return 1
    answer = None
    for ev in normalize(agent, items):
        if ev[0] == "answer" and ev[1].strip():
            answer = ev[1]
    if answer:
        print(answer)
        return 0
    print("<no final answer found>")
    with open(log, "rb") as fh:
        fh.seek(0, 2)
        size = fh.tell()
        fh.seek(max(0, size - 12000))
        print(fh.read().decode("utf-8", "replace"))
    return 1


# ---------------------------------------------------------------- watch

class Watcher:
    def __init__(self, log, label):
        self.log = log
        self.label = label
        self.start = time.time()
        self.interval = int(os.environ.get("WATCH_INTERVAL", "10"))
        self.pos = 0
        self.buf = b""
        self.agent = None
        self.cmds = 0
        self.last_cmd = "none yet"
        self.tokens = 0
        self.answer = ""
        self.frozen = 0
        self.quiet = 0
        self.stuck_checked = False
        self.last_error = None

    def elapsed(self):
        s = int(time.time() - self.start)
        return "+%dm%02ds" % (s // 60, s % 60)

    def say(self, text):
        print("[%s %s] %s" % (self.label, self.elapsed(), text), flush=True)

    def run(self):
        for _ in range(30):
            if os.path.exists(self.log):
                break
            time.sleep(1)
        if not os.path.exists(self.log):
            print("[%s] ERROR: log file never appeared: %s" % (self.label, self.log))
            return 1
        while True:
            time.sleep(self.interval)
            size = os.path.getsize(self.log)
            if size > self.pos:
                self.frozen = 0
                done = self.consume(size)
                if done:
                    return 0
            else:
                self.frozen += self.interval
                self.quiet += self.interval
            if not self.stuck_checked and time.time() - self.start >= 90:
                self.stuck_checked = True
                if self.cmds == 0 and self.tokens == 0 and not self.answer and size < 600:
                    self.say("STUCK: no agent output after 90s (%d bytes) -- check the agent's auth/login "
                             "(run it by hand once), then kill the process tree and relaunch the round" % size)
                    return 0
            if self.frozen >= 360:
                self.say("STALLED: no output growth for 6 min at %d bytes -- the agent may be wedged; kill and relaunch" % size)
                return 0
            if self.quiet >= 60:
                self.quiet = 0
                self.say("heartbeat: still running, %d commands so far, %d bytes of output; last command: %s"
                         % (self.cmds, size, self.last_cmd))

    def consume(self, size):
        with open(self.log, "rb") as fh:
            fh.seek(self.pos)
            chunk = fh.read(size - self.pos)
        self.pos = size
        self.buf += chunk
        cut = self.buf.rfind(b"\n")
        if cut < 0:
            return False
        data, self.buf = self.buf[:cut + 1], self.buf[cut + 1:]
        items = events_from_bytes(data)
        if not self.agent:
            self.agent = detect_agent(items)
        if not self.agent:
            for kind, payload in items:
                if kind == "raw":
                    self.say("| " + payload[:300])
            return False
        printed = 0
        raw_shown = 0
        for ev in normalize(self.agent, items):
            kind = ev[0]
            if kind == "raw":
                raw_shown += 1
                if raw_shown <= 10:
                    self.say("| " + ev[1][:300])
                printed += 1
                continue
            if kind == "marker":
                if ev[1].get("event") != "exit":
                    continue
                self.say("done: %d commands, %s tokens, exit %s; verdict: %s"
                         % (self.cmds, self.tokens or "?", ev[1].get("code"),
                            first_line(self.answer)[:200] or "<no final answer found>"))
                return True
            if kind == "narr":
                lines = [l for l in ev[1].splitlines() if l.strip()]
                for i, line in enumerate(lines):
                    if i == 40:
                        self.say("... (narration continues; read the log for the rest)")
                        break
                    self.say(line[:500])
                printed += len(lines)
                continue
            if kind == "cmd":
                self.cmds += 1
                self.last_cmd = ev[1][:160]
                self.say("$ " + ev[1][:300])
                printed += 1
                continue
            if kind == "tool":
                self.cmds += 1
                self.last_cmd = ("%s %s" % (ev[1], ev[2]))[:160]
                self.say("> %s %s" % (ev[1], ev[2][:250]))
                printed += 1
                continue
            if kind == "fail":
                self.say("! " + ev[1][:300])
                printed += 1
                continue
            if kind == "error":
                if ev[1] == self.last_error:
                    continue
                self.last_error = ev[1]
                self.say("! error: " + str(ev[1])[:300])
                printed += 1
                continue
            if kind == "answer":
                self.answer = ev[1]
                continue
            if kind == "tokens":
                if AGENTS[self.agent]["tokens"] == "sum":
                    self.tokens += ev[1]
                else:
                    self.tokens = ev[1]
                continue
        if printed:
            self.quiet = 0
        else:
            self.quiet += self.interval
        return False


# ---------------------------------------------------------------- main

def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    sub = argv[0]
    if sub == "agents":
        return do_agents()
    if sub == "models":
        if len(argv) < 2:
            print("usage: loop.py models <agent>", file=sys.stderr)
            return 2
        return do_models(argv[1])
    if sub == "run":
        return do_run(argv[1:])
    if sub == "watch":
        if len(argv) < 2:
            print("usage: loop.py watch <log> [label]", file=sys.stderr)
            return 2
        return Watcher(argv[1], argv[2] if len(argv) > 2 else "agent").run()
    if sub == "answer":
        if len(argv) < 2:
            print("usage: loop.py answer <log>", file=sys.stderr)
            return 2
        return do_answer(argv[1])
    print("unknown subcommand %r" % sub, file=sys.stderr)
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
