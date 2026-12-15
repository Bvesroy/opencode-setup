#!/usr/bin/env python3
"""Refresh the `respan` provider block in ~/.config/opencode/opencode.jsonc
from the live Respan catalog.

    python3 ~/.config/opencode/respan-sync.py

Fetches every page of GET https://api.respan.ai/api/models with the API key
below, keeps the chat-capable models, and rewrites the `respan` entry of the
`provider` object in place (backup written next to the config each run).
"""

import json, os
import re
import shutil
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path

API_KEY = os.environ.get("RESPAN_API_KEY", "")
BASE_URL = "https://api.respan.ai/api/v1"
CATALOG_URL = "https://api.respan.ai/api/models"
CONFIG = Path.home() / ".config/opencode/opencode.jsonc"

# Non-chat models the catalog still advertises with function_call=true.
EXCLUDE = re.compile(
    r"gpt-image|chatgpt-image|imagen|flux|dall-e|sdxl|stable-diffusion|recraft|"
    r"ideogram|seedream|qwen-image|kolors|hunyuan-image|jimeng|cogview|photomaker|"
    r"veo|kling|seedance|hailuo|vidu|runway-|luma-|sora-|pika-|"
    r"tts|whisper|elevenlabs|playht|deepgram|assemblyai|suno|udio|bark|"
    r"stepaudio|realtime|audio-|"
    r"embed|bge-|gte-|e5-|jina-|nomic-|rerank|moderation|/ocr-|^ocr",
    re.I,
)

ACRONYMS = {
    "gpt": "GPT", "glm": "GLM", "llama": "Llama", "kimi": "Kimi", "qwen": "Qwen",
    "claude": "Claude", "gemini": "Gemini", "gemma": "Gemma",
    "deepseek": "DeepSeek", "grok": "Grok", "minimax": "MiniMax", "nemotron": "Nemotron",
    "phi": "Phi", "o1": "o1", "o3": "o3", "o4": "o4", "r1": "R1", "vl": "VL",
    "ocr": "OCR", "tts": "TTS", "sdk": "SDK", "api": "API", "mcp": "MCP",
    "cot": "CoT", "it": "IT", "ai": "AI", "moe": "MoE", "st": "ST", "code": "Code",
    "ultra": "Ultra", "mini": "Mini", "max": "Max", "pro": "Pro", "lite": "Lite",
    "flash": "Flash", "turbo": "Turbo", "air": "Air", "ex": "Ex", "hd": "HD",
}

ROUTE_LABEL = {
    "openrouter": "OpenRouter", "bedrock": "Bedrock", "deepinfra": "DeepInfra",
    "novita": "Novita", "empiriolabs": "EmpirioLabs", "openai": "OpenAI",
    "ionet": "Io.net", "azure_openai": "Azure OpenAI", "parasail": "Parasail",
    "featherless": "Featherless", "mistral": "Mistral", "google_gemini_ai": "Google",
    "zai": "Z.ai", "nebius": "Nebius", "anthropic": "Anthropic", "chutes": "Chutes",
    "baseten": "Baseten", "togetherai": "TogetherAI", "wafer": "Wafer",
    "respan": "Respan", "fireworks": "Fireworks", "relace": "Relace",
    "morphllm": "Morph", "minimax": "MiniMax", "cohere": "Cohere", "makora": "Makora",
    "meta": "Meta", "tera": "Tera", "xai": "xAI", "moonshot": "Moonshot",
    "cerebras": "Cerebras", "deepseek": "DeepSeek", "groq": "Groq",
    "azure_deepseek": "Azure DeepSeek", "together": "Together", "fireworks_ai": "Fireworks",
    "qwen": "Qwen", "tencent": "Tencent", "phonic": "Phonic", "sonus": "Sonnet",
}

DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def humanize(plain: str) -> str:
    """'deepseek-v4.1-flash-fast' -> 'DeepSeek V4.1 Flash Fast'."""
    out = []
    for tok in plain.replace("_", "-").split("-"):
        if not tok:
            continue
        if DATE.match(tok):
            out.append(tok)
            continue
        low = tok.lower()
        if low in ACRONYMS:
            out.append(ACRONYMS[low])
        elif re.fullmatch(r"[\d.]+", tok):
            out.append(tok)
        elif tok.isupper() and len(tok) <= 4:
            out.append(tok)
        else:
            out.append(tok[:1].upper() + tok[1:])
    return " ".join(out) or plain


def split_id(model_id):
    if "/" in model_id:
        route, plain = model_id.split("/", 1)
        return route, plain
    return "respan", model_id


def fetch_catalog():
    rows, page = [], 1
    while True:
        req = urllib.request.Request(
            f"{CATALOG_URL}?page={page}", headers={"Authorization": f"Bearer {API_KEY}"}
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.load(resp)
        batch = data.get("results", [])
        rows += batch
        if not batch or not data.get("next"):
            break
        page += 1
    return rows


def pick_output_limit(cap):
    for k in ("max_output_length", "max_completion_tokens", "max_output_tokens", "max_tokens"):
        v = cap.get(k)
        if isinstance(v, int) and v > 0:
            return v
    return None


def build_models(rows):
    selected = []
    for m in rows:
        cap = m.get("capability") or {}
        mods = m.get("output_modalities") or []
        if not cap.get("function_call") or "text" not in mods:
            continue
        if EXCLUDE.search(m["id"]):
            continue
        selected.append(m)

    plain_count = Counter(split_id(m["id"])[1] for m in selected)
    models, used = {}, Counter()
    for m in selected:
        mid = m["id"]
        route, plain = split_id(mid)
        cap = m.get("capability") or {}
        meta = m.get("metadata") or {}

        base = plain.split("/")[-1]
        free = base.endswith(":free")
        name = humanize(base[:-5] if free else base) + (" Free" if free else "")
        if plain_count[plain] > 1:
            name = f"{name} ({ROUTE_LABEL.get(route, humanize(route))})"

        ctx = m.get("max_context_window") or meta.get("context_size") or 128000
        if not isinstance(ctx, int) or ctx <= 0:
            ctx = 128000
        out = min(pick_output_limit(cap) or 8192, ctx)

        thinking = cap.get("thinking")
        reasoning = bool(
            cap.get("reasoning_support")
            or (isinstance(thinking, dict) and thinking.get("supported"))
            or cap.get("reasoning")
        )
        mods_in = m.get("input_modalities") or []

        entry = {"name": name}
        if meta.get("release_date"):
            entry["release_date"] = str(meta["release_date"])
        if "image" in mods_in or "file" in mods_in:
            entry["attachment"] = True
        if reasoning:
            entry["reasoning"] = True
        entry["tool_call"] = True
        entry["limit"] = {"context": ctx, "output": out}
        models[mid] = entry
        used[name] += 1

    for mid, entry in models.items():
        if used[entry["name"]] > 1:
            route, _ = split_id(mid)
            entry["name"] = f"{entry['name']} ({ROUTE_LABEL.get(route, humanize(route))})"
    return models


def provider_block(models):
    return {
        "npm": "@ai-sdk/openai-compatible",
        "name": "Respan",
        "options": {"baseURL": BASE_URL, "apiKey": API_KEY},
        "models": models,
    }


def splice(text, block):
    """Replace (or insert) the "respan" entry inside the top-level "provider" object."""
    lines = text.split("\n")
    start = next(
        (i for i, l in enumerate(lines) if re.match(r'^    "respan": \{$', l)), None
    )
    if start is not None:
        depth = 0
        end = start
        for i in range(start, len(lines)):
            depth += lines[i].count("{") - lines[i].count("}")
            if depth == 0:
                end = i
                break
        dumped = json.dumps({"respan": block}, indent=2).split("\n")[1:-1]
        # dumped body sits at 2-space indent; shift to 4 (provider key) + 2 = 6
        body = ["  " + l if l.strip() else l for l in dumped]
        body[0] = '    "respan": {'
        lines[start : end + 1] = body
        return "\n".join(lines)

    close = next(i for i, l in enumerate(lines) if l.strip() == '"providers": {') - 1
    assert lines[close].strip() == "}," and lines[close - 1].strip() == "}"
    body = json.dumps({"respan": block}, indent=2).split("\n")[1:-1]
    body = ["  " + l if l.strip() else l for l in body]
    lines[close - 1] += ","
    return "\n".join(lines[:close] + body + lines[close:])


def classify(status, body):
    """Map a chat-completions response onto a status bucket."""
    if status == 200:
        return "ok"
    msg = ""
    code = ""
    try:
        err = json.loads(body).get("error", {})
        msg = err.get("message", "")
        code = err.get("code", "")
    except Exception:
        msg = body[:200]
    if "needs Respan credits" in msg:
        return "needs_credits"
    if "is not available on Respan credits" in msg:
        return "needs_own_key"
    if "free promotion" in msg:
        return "promo_paused"
    if "serves no chat requests in a format" in msg:
        return "unsupported_format"
    if "is not available" in msg:
        return "not_available"
    if status == 429:
        return "rate_limited"
    return f"other:{code or status}"


def probe(model_ids, workers=12, timeout=45):
    """Send a 4-token request to each model; returns {model_id: status}."""
    import concurrent.futures
    import urllib.error

    def one(mid):
        payload = json.dumps(
            {"model": mid, "messages": [{"role": "user", "content": "hi"}], "max_tokens": 4}
        ).encode()
        req = urllib.request.Request(
            f"{BASE_URL}/chat/completions",
            data=payload,
            headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return mid, classify(resp.status, resp.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            return mid, classify(e.code, e.read().decode("utf-8", "replace"))
        except Exception as e:
            return mid, f"error:{type(e).__name__}"

    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        for mid, status in pool.map(one, model_ids):
            results[mid] = status
    return results


def apply_probe(results):
    """Mark every model the key cannot run as disabled; un-disable the rest."""
    text = CONFIG.read_text()
    parsed = json.loads(text)
    models = parsed["provider"]["respan"]["models"]
    changed = 0
    for mid, entry in models.items():
        ok = results.get(mid) == "ok"
        if ok and entry.get("disabled"):
            entry.pop("disabled")
            changed += 1
        elif not ok and not entry.get("disabled"):
            entry["disabled"] = True
            changed += 1
    block = provider_block(models)
    backup = CONFIG.with_suffix(".jsonc.bak-before-respan-" + time.strftime("%Y%m%d-%H%M%S"))
    shutil.copy2(CONFIG, backup)
    CONFIG.write_text(splice(CONFIG.read_text(), block))
    return changed, backup


def main():
    args = sys.argv[1:]
    rows = fetch_catalog()
    models = build_models(rows)
    block = provider_block(models)

    if "--probe" in args:
        config = json.loads(CONFIG.read_text())
        configured = list(config["provider"]["respan"]["models"].keys())
        results = probe(configured)
        tally = Counter(results.values())
        print("probe results:")
        for status, n in tally.most_common():
            print(f"  {n:5d}  {status}")
        report = Path.home() / ".config/opencode/respan-probe.json"
        report.write_text(json.dumps(results, indent=2))
        print(f"report: {report}")
        if "--apply" in args:
            changed, backup = apply_probe(results)
            print(f"disabled/un-disabled {changed} models; backup: {backup}")
        return

    backup = CONFIG.with_suffix(".jsonc.bak-before-respan-" + time.strftime("%Y%m%d-%H%M%S"))
    shutil.copy2(CONFIG, backup)
    CONFIG.write_text(splice(CONFIG.read_text(), block))

    parsed = json.loads(CONFIG.read_text())
    print(f"catalog rows: {len(rows)}")
    print(f"respan models: {len(parsed['provider']['respan']['models'])}")
    print(f"backup: {backup}")


if __name__ == "__main__":
    main()
