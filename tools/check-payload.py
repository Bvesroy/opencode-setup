#!/usr/bin/env python3
"""Validate the payload ships safely: configs parse, no literal secrets,
no source-machine home paths, env references all documented. Exit 1 on failure."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAYLOAD = ROOT / "payload"
failures = []


def walk_secrets(obj, where, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k.lower() in ("apikey", "api_key") and isinstance(v, str) and "{env:" not in v:
                failures.append(f"literal apiKey at {where}:{path}.{k}")
            if k.upper().endswith("_API_KEY") and isinstance(v, str) and "{env:" not in v:
                failures.append(f"literal secret value at {where}:{path}.{k}")
            walk_secrets(v, where, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, x in enumerate(obj):
            walk_secrets(x, where, f"{path}[{i}]")


configs = [PAYLOAD / "config" / "opencode.jsonc", PAYLOAD / "config" / "opencode.json"]
refs = set()
for cfg in configs:
    text = cfg.read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except Exception as e:
        failures.append(f"{cfg.name} does not parse: {e}")
        continue
    walk_secrets(data, cfg.name)
    refs |= set(re.findall(r"\{env:([A-Z0-9_]+)\}", text))
    if "{file:" in text:
        failures.append(f"{cfg.name} still contains a {{file:}} reference")

env_file = ROOT / ".env.example"
documented = set(re.findall(r"^([A-Z][A-Z0-9_]*)=", env_file.read_text(encoding="utf-8"), re.M))
missing = refs - documented
if missing:
    failures.append(f"env refs missing from .env.example: {sorted(missing)}")

# Authored areas must not carry any absolute home path. Vendored third-party
# skills may contain example paths in upstream docs, so they are not scanned here.
home_re = re.compile(r"/Users/[A-Za-z0-9._-]+/|\bC:\\Users\\")
authored = list((PAYLOAD / "config").rglob("*")) + list((PAYLOAD / "opencode-home").rglob("*"))
for p in authored:
    if not p.is_file() or p.suffix.lower() not in {".json", ".jsonc", ".md", ".toml", ".py", ".sh", ".js", ".mjs", ".ts", ".tsx", ".txt"}:
        continue
    if p.stat().st_size > 3_000_000:
        continue
    try:
        text = p.read_text(encoding="utf-8")
    except (UnicodeDecodeError, ValueError):
        continue
    if home_re.search(text):
        failures.append(f"source-machine home path in {p.relative_to(ROOT)}")

if failures:
    print("PAYLOAD CHECK FAILED:")
    for f in failures[:50]:
        print(" -", f)
    sys.exit(1)
print(f"payload ok: {len(configs)} configs parse, {len(refs)} env refs documented, "
      f"no literal secrets, no source home paths")
