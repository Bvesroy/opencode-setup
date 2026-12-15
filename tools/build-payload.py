#!/usr/bin/env python3
"""Build the publishable payload from the current machine's OpenCode setup.

- Every literal API key / token / password in the JSON(C) configs (and in
  respan-sync.py) is replaced with an Official OpenCode {env:NAME} reference.
- Absolute home paths become __HOME__ / __CONFIG_DIR__ / __AGENTS_DIR__
  tokens that the installer rewrites for the target machine.
- Machine-only MCP servers (local project venvs/binaries that cannot exist
  elsewhere) are kept but disabled.
- Auth state, sessions, databases, logs and *.bak config backups are
  EXCLUDED - they never enter the payload. See payload/EXCLUDED.md.

Stdlib only. Run:  python3 tools/build-payload.py
"""
import json
import os
import re
import shutil
from pathlib import Path

HOME = Path.home()
CFG = HOME / ".config" / "opencode"
AGENTS = HOME / ".agents"
OPENCODE_HOME = HOME / ".opencode"
OUT = Path(__file__).resolve().parent.parent / "payload"

SECRET_KEYS = {"apikey", "api_key", "token", "accesstoken", "refreshtoken",
               "secret", "password", "authorization", "auth"}
ENV_VARS = {}  # name -> set of "where used" labels
EXCLUDED = []
COPIED = {"files": 0, "bytes": 0}


def snake(s):
    s = re.sub(r"[^A-Za-z0-9]+", "_", str(s)).strip("_").upper()
    return s or "VALUE"


def register_env(name, where):
    ENV_VARS.setdefault(name, set()).add(where)
    return "{env:" + name + "}"


def env_name_for(path, key):
    """path: list of keys from root. key: the secret key itself."""
    if key.upper().endswith("_API_KEY") or key.upper() in ("JEV_API_KEY",):
        return key.upper()
    parts = [snake(p) for p in path]
    # provider.<name>... / providers.<name>... -> <NAME>_API_KEY
    for i, p in enumerate(path):
        if p in ("provider", "providers") and i + 1 < len(path):
            base = snake(path[i + 1])
            # providers.<p>.models.<model>.settings.apiKey -> first token of model
            if "models" in parts:
                mi = path.index("models")
                if mi + 1 < len(path):
                    model_first = snake(str(path[mi + 1]).split("/")[0].split("-")[0].split("_")[0]
                                        .split("+")[0].split(".")[0])
                    # Prefer provider-named keys when model token is generic
                    if model_first not in ("DEEPSEEK", "MODEL", "GPT"):
                        base = model_first
            return base + "_API_KEY"
    if "mcp" in path:
        mi = path.index("mcp")
        if mi + 1 < len(path):
            return snake(path[mi + 1]) + "_API_KEY"
    if path:
        return snake(path[-1]) + "_API_KEY"
    return "API_KEY"


def sanitize_string(value, path, key, where):
    low = key.lower()
    is_secret = (low in SECRET_KEYS or key.upper().endswith("_API_KEY"))
    if is_secret and isinstance(value, str) and value != "":
        if "{env:" in value and len(value) < 60 and " " not in value.strip():
            register_env(value[value.index("{env:") + 5:value.index("}")], where)
            return value
        name = env_name_for(path, key)
        ref = register_env(name, where)
        if value.startswith("Bearer "):
            return "Bearer " + ref
        return ref
    # baseURL path tokens that look like routing secrets (16+ hex chars)
    if low in ("baseurl", "url") and isinstance(value, str):
        def repl(m):
            seg = m.group(0)
            pname = path[1] if len(path) > 1 else "PROVIDER"
            return register_env(snake(pname) + "_BASE_PATH", where)
        value = re.sub(r"[0-9a-f]{16,}", repl, value)
    # portable path tokens (longest first)
    s = str(value)
    s = s.replace(str(CFG), "__CONFIG_DIR__")
    s = s.replace(str(AGENTS), "__AGENTS_DIR__")
    s = s.replace(str(HOME), "__HOME__")
    return s


def is_portable_command(cmd0):
    if not os.path.isabs(cmd0):
        return True
    if cmd0.startswith(str(CFG)) or cmd0.startswith(str(AGENTS)):
        return True
    if "/homebrew/" in cmd0 or cmd0.endswith("/uvx") or cmd0.endswith("/engram"):
        return True
    return False


def sanitize(obj, path, where):
    if isinstance(obj, dict):
        out = {}
        # machine-only MCP command -> disable
        if path and path[0] == "mcp" and (len(path) == 2 or (len(path) == 3 and path[1] == "servers")) and isinstance(obj.get("command"), list) and obj["command"]:
            if os.path.isabs(str(obj["command"][0])) and not is_portable_command(str(obj["command"][0])):
                obj = dict(obj)
                obj["enabled"] = False
        for k, v in obj.items():
            if isinstance(v, str):
                out[k] = sanitize_string(v, path + [k], k, where)
            else:
                out[k] = sanitize(v, path + [k], where)
        if isinstance(obj.get("command"), list) and obj["command"]:
            c0 = str(obj["command"][0])
            if os.path.isabs(c0) and "homebrew" not in c0 and not c0.endswith("/uvx") and not c0.endswith("/engram"):
                out["command"] = [os.path.basename(c0)] + out["command"][1:]
            elif os.path.isabs(c0) and ("homebrew" in c0 or c0.endswith("/uvx") or c0.endswith("/engram")):
                out["command"] = [os.path.basename(c0)] + out["command"][1:]
        return out
    if isinstance(obj, list):
        return [sanitize(x, path, where) for x in obj]
    if isinstance(obj, str):
        return sanitize_string(obj, path, "", where)
    return obj


FLOW = {}


def strip_jsonc(s):
    out, i, instr, esc = [], 0, False, False
    while i < len(s):
        c = s[i]
        if instr:
            out.append(c)
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                instr = False
            i += 1
            continue
        if c == '"':
            instr, _ = True, out.append(c)
            i += 1
            continue
        if c == "/" and i + 1 < len(s) and s[i + 1] == "/":
            while i < len(s) and s[i] != "\n":
                i += 1
            continue
        if c == "/" and i + 1 < len(s) and s[i + 1] == "*":
            i += 2
            while i + 1 < len(s) and not (s[i] == "*" and s[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(c)
        i += 1
    return re.sub(r",\s*([}\]])", r"\1", "".join(out))


def sanitize_config_file(src: Path, dst: Path, where: str):
    data = json.loads(strip_jsonc(src.read_text(encoding="utf-8")))
    clean = sanitize(data, [], where)
    # skills search paths: point at the installed agents skills tree
    if isinstance(clean.get("skills"), list):
        fixed = []
        for entry in clean["skills"]:
            e = str(entry)
            if "agent-skills" in e or e.startswith("~/projects/") or e.startswith("__HOME__/projects/"):
                fixed.append("__AGENTS_DIR__/skills")
            else:
                fixed.append(e)
        clean["skills"] = sorted(set(fixed))
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(clean, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    COPIED["files"] += 1


SKIP_NAMES = {".git", "__pycache__", ".DS_Store", "node_modules", ".gitsy"}
SKIP_FILES = {".pinokio-managed.json", ".DS_Store"}
SKIP_SUFFIXES = {".pyc", ".pyo"}


def copy_tree(src: Path, dst: Path, label: str):
    if not src.exists():
        EXCLUDED.append(f"{label}: source missing ({src})")
        return
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in SKIP_NAMES]
        rp = Path(root)
        rel = rp.relative_to(src)
        for f in files:
            if Path(f).suffix in SKIP_SUFFIXES or f in SKIP_FILES:
                continue
            s = rp / f
            d = dst / rel / f
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(s, d)
            COPIED["files"] += 1
            COPIED["bytes"] += s.stat().st_size


def copy_file(src: Path, dst: Path, label: str, transform=None):
    if not src.exists():
        EXCLUDED.append(f"{label}: source missing ({src})")
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    if transform:
        text = src.read_text(encoding="utf-8")
        dst.write_text(transform(text), encoding="utf-8")
    else:
        shutil.copy2(src, dst)
    COPIED["files"] += 1
    COPIED["bytes"] += dst.stat().st_size


TEXT_SUFFIXES = {".md", ".json", ".jsonc", ".toml", ".py", ".sh", ".js", ".mjs",
                 ".ts", ".tsx", ".txt", ".yaml", ".yml", ".html", ".css", ".csv"}


def tokenize_payload():
    """Replace the source machine's absolute home paths in payload text files
    with installer tokens (__HOME__ / __CONFIG_DIR__ / __AGENTS_DIR__)."""
    home_s, cfg_s, agents_s = str(HOME), str(CFG), str(AGENTS)
    for root, _dirs, files in os.walk(OUT):
        for f in files:
            p = Path(root) / f
            if p.suffix.lower() not in TEXT_SUFFIXES or p.stat().st_size > 3_000_000:
                continue
            try:
                text = p.read_text(encoding="utf-8")
            except (UnicodeDecodeError, ValueError):
                continue
            new = text.replace(cfg_s, "__CONFIG_DIR__").replace(agents_s, "__AGENTS_DIR__") \
                      .replace(home_s, "__HOME__") \
                      .replace("GoogleDrive-bvesroy@gmail.com", "GoogleDrive-YOUR_EMAIL")
            if new != text:
                p.write_text(new, encoding="utf-8")


def sanitize_respan(text):
    text2 = re.sub(r'API_KEY\s*=\s*"[^"]*"',
                   'API_KEY = os.environ.get("RESPAN_API_KEY", "")', text)
    if 'import os' not in text2 and "import json" in text2:
        text2 = text2.replace("import json", "import json, os", 1)
    register_env("RESPAN_API_KEY", "config/optional/respan-sync.py")
    return text2


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    pcfg = OUT / "config"

    # --- main configs (sanitized) ---
    sanitize_config_file(CFG / "opencode.jsonc", pcfg / "opencode.jsonc", "opencode.jsonc")
    sanitize_config_file(CFG / "opencode.json", pcfg / "opencode.json", "opencode.json")
    copy_file(CFG / "cli.json", pcfg / "cli.json", "cli.json")
    copy_file(CFG / "package.json", pcfg / "package.json", "config package.json")

    # --- config subtrees ---
    copy_tree(CFG / "agents", pcfg / "agents", "agents/")
    copy_tree(CFG / "agent", pcfg / "agent", "agent/")
    copy_tree(CFG / "commands", pcfg / "commands", "commands/")
    copy_tree(CFG / "plugins", pcfg / "plugins", "plugins/")
    copy_file(CFG / "skill-mcp.mjs", pcfg / "skill-mcp.mjs", "skill-mcp.mjs")
    copy_file(CFG / "jev-mcp.mjs", pcfg / "jev-mcp.mjs", "jev-mcp.mjs")
    copy_file(CFG / ".gitignore", pcfg / ".gitignore", "config .gitignore")

    # config skills mods. dereference symlinks, skip junk
    skills_dst = pcfg / "skills"
    for entry in sorted((CFG / "skills").iterdir()):
        copy_tree(entry, skills_dst / entry.name, f"config skills/{entry.name}")

    # optional respan helpers (key sanitized)
    copy_file(CFG / "respan-sync.py", pcfg / "optional" / "respan-sync.py",
              "respan-sync.py", transform=sanitize_respan)
    copy_file(CFG / "respan-watch.py", pcfg / "optional" / "respan-watch.py", "respan-watch.py")

    # --- ~/.opencode (commands only; binaries in bin/ are NOT payload) ---
    copy_tree(OPENCODE_HOME / "commands", OUT / "opencode-home" / "commands", "~/.opencode/commands")

    # --- ~/.agents library ---
    copy_tree(AGENTS / "skills", OUT / "agents-home" / "skills", "~/.agents/skills")
    copy_file(AGENTS / ".skill-lock.json", OUT / "agents-home" / ".skill-lock.json", ".skill-lock.json")
    copy_file(AGENTS / "mcp.json", OUT / "agents-home" / "mcp.json", "~/.agents/mcp.json")

    tokenize_payload()

    EXCLUDED.extend([
        "~/.local/share/opencode/** (auth.json, mcp-auth.json, opencode.db, sessions, logs, snapshots) - run `opencode auth login` after install",
        "~/.config/opencode/service.json (local service password - regenerated by OpenCode)",
        "~/.config/opencode/opencode.jsonc.bak* and other *.bak* backups (contain literal keys - never published)",
        "~/.config/opencode/respan-probe.json (one-off probe output, not configuration)",
        "~/.opencode/bin/opencode* (platform binaries - installer installs OpenCode for your OS/arch)",
        "~/.opencode/skills/gitto|gitsy (duplicates of ~/.agents/skills/gitto|gitsy - installed once from there)",
        "skill .git directories, .gitsy/ local state, __pycache__, *.pyc, .DS_Store (regenerable / machine-local)",
    ])

    # --- env registry outputs ---
    env_lines = []
    for name in sorted(ENV_VARS):
        where = ", ".join(sorted(ENV_VARS[name]))
        env_lines.append(f"# {name}  (used by: {where})\n{name}=")
    env_example = "# Copy values you need. Never commit a filled .env.\n# See docs/ENV-VARS.md in the repo root.\n" + "\n".join(env_lines) + "\n"
    repo_root = OUT.parent
    (repo_root / ".env.example").write_text(env_example, encoding="utf-8")
    (pcfg / ".env.example").write_text(env_example, encoding="utf-8")

    (OUT / "EXCLUDED.md").write_text(
        "# Deliberately excluded from the payload\n\n"
        "These exist on the source machine and are **not** published. The installer\n"
        "recreates what it can locally; credentials and history are yours to re-create.\n\n"
        + "\n".join(f"- `{e}`" for e in EXCLUDED) + "\n", encoding="utf-8")

    # third-party notices from the skills lockfile
    notices = [
        "# Third-party notices",
        "",
        "The installers, sanitizer and authored config in this repo are MIT (see LICENSE).",
        "Vendored **skills** under `payload/agents-home/skills/` and `payload/config/skills/`",
        "are third-party works reproduced verbatim so a fresh machine gets the identical",
        "library offline. Their licenses remain with their respective authors; the lockfile",
        "sources below identify upstream repositories. Remove any skill you do not want.",
        "",
    ]
    lock_path = AGENTS / ".skill-lock.json"
    if lock_path.exists():
        lock = json.loads(lock_path.read_text(encoding="utf-8")).get("skills", {})
        srcs = {}
        for name, meta in lock.items():
            srcs.setdefault(meta.get("source", "?"), []).append(name)
        notices.append("## Locked skill sources (`~/.agents/.skill-lock.json`)")
        notices.append("")
        for src in sorted(srcs):
            notices.append(f"- `{src}` - {len(srcs[src])} skill(s): " + ", ".join(sorted(srcs[src])[:12])
                           + (" ..." if len(srcs[src]) > 12 else ""))
        notices.append("")
    notices += [
        "## Marketplace clones present on the source machine",
        "",
        "- `claude-agent-loop-skill` (`.marketplaces/claude-agent-loop-skill`)",
        "- `trailofbits` (`Trail of Bits` skills/plugins marketplace clone)",
        "",
        "Skills without a lockfile entry were installed from these and other public",
        "marketplaces; their upstream terms apply.",
    ]
    (repo_root / "THIRD-PARTY-NOTICES.md").write_text("\n".join(notices) + "\n", encoding="utf-8")

    inv = {
        "payload_files": COPIED["files"],
        "payload_bytes": COPIED["bytes"],
        "env_vars": sorted(ENV_VARS),
        "env_var_count": len(ENV_VARS),
        "excluded_count": len(EXCLUDED),
    }
    print(json.dumps(inv, indent=2))


if __name__ == "__main__":
    main()
