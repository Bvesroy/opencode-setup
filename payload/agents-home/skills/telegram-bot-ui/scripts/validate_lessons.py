#!/usr/bin/env python3
"""Validate the learning loop's files: the lesson stores, the episode chains and references/lessons.md.

Portable: standard library only. Safe: reads local files only, never needs a bot token, never
touches the network, never sends a Telegram message.

Checks, for the skill store (`knowledge/`) and, with --root, the project store
(`<root>/bot-ui/context/learning/`):
  * lessons.json is bot-ui-lessons/v1 and every item passes the schema in scripts/bot_ui/learn.py
    (id shape, non-empty rule and trigger, a known evidence class and status, confidence 0..1);
  * episodes.ndjson verifies as a hash chain (nothing edited, inserted or removed after the fact);
  * no bot token or obvious secret appears in either file;
  * a lesson that asserts a Bot API symbol names a symbol the bundled catalog has, or it is
    quarantined (asserted symbol -> method or type of the same snapshot);
  * references/lessons.md exists whenever a lesson is distillable, carries the required front
    matter and lists every distillable id - a lesson the agent never reads teaches nothing;
  * references/INDEX.md links lessons.md, so the skill's own reference validator stays quiet.

Exit code 0 on success, 1 on any error. Warnings do not fail the run.

Usage:  python3 scripts/validate_lessons.py [--root DIR] [--json]
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bot_ui import learn  # noqa: E402

FRONT_RE = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _problems_for_store(store: learn.Store, label: str) -> tuple[list[dict], dict]:
    out: list[dict] = []
    doc = store.lessons()
    items = doc.get("items") or []
    if doc.get("schema") != learn.LESSONS_SCHEMA:
        out.append({"severity": "error", "code": "LESSONS_SCHEMA", "where": f"{label}:{learn.LESSONS}",
                    "message": f"schema is {doc.get('schema')!r}, expected {learn.LESSONS_SCHEMA}"})
    for problem in learn.validate_items(items):
        out.append({"severity": "error", "code": "LESSON_ITEM", "where": f"{label}:{learn.LESSONS}",
                    "message": problem})
    episodes, broken = store.episodes()
    if broken is not None:
        out.append({"severity": "error", "code": "EPISODE_CHAIN", "where": f"{label}:{learn.EPISODES}",
                    "message": f"line {broken + 1} does not verify: the chain was edited after the fact"})
    methods, types, version = learn.catalog_symbols()
    for row in items:
        bad = [s for s in (row.get("api") or []) if learn.SYMBOL_RE.match(s) and s not in methods and s not in types]
        if bad and row.get("status") != "quarantined":
            out.append({"severity": "error", "code": "API_UNKNOWN", "where": f"{label}:{row['id']}",
                        "message": f"asserts {', '.join(bad)}, which Bot API {version} does not have; "
                                   f"`learn reconcile` quarantines it"})
        if row.get("status") == "quarantined" and not row.get("reason"):
            out.append({"severity": "warning", "code": "NO_REASON", "where": f"{label}:{row['id']}",
                        "message": "quarantined without a reason"})
    for name in (learn.LESSONS, learn.EPISODES):
        try:
            path = store.path(name)
        except Exception:
            continue
        if os.path.isfile(path):
            try:
                with open(path, encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
            except OSError:
                continue
            for pattern in learn.SECRET_RES:
                if pattern.search(text):
                    out.append({"severity": "error", "code": "SECRET", "where": f"{label}:{name}",
                                "message": "a token or secret is stored here; redact it and rebuild the chain"})
                    break
    summary = {"label": label, "path": store.rel, "items": len(items), "episodes": len(episodes),
               "distillable": len(learn.distillable(doc)), "revision": store.revision,
               "catalogVersion": version}
    return out, summary


def _problems_for_markdown(skill: str, stores: list[learn.Store]) -> tuple[list[dict], dict]:
    out: list[dict] = []
    skill_store = next((s for s in stores if s.skill_scope), None)
    project_store = next((s for s in stores if not s.skill_scope), None)
    path = os.path.join(skill, learn.LESSONS_MD)
    rel = os.path.normpath(learn.LESSONS_MD).replace(os.sep, "/")
    want = {r["id"] for r in learn.distillable(skill_store.lessons())} if skill_store else set()
    if not os.path.isfile(path):
        if want:
            out.append({"severity": "error", "code": "LESSONS_MD_MISSING", "where": rel,
                        "message": f"{len(want)} distillable lesson(s) but no file: run `learn distill --apply`"})
        return out, {"file": rel, "exists": False, "distillable": len(want)}
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    match = FRONT_RE.match(text)
    if not match:
        out.append({"severity": "error", "code": "FRONT_MATTER", "where": rel,
                    "message": "no front matter: summary, verified and bot_api are required"})
    else:
        head = dict(line.split(":", 1) for line in match.group(1).splitlines() if ":" in line)
        head = {k.strip(): v.strip().strip('"') for k, v in head.items()}
        for key in ("summary", "verified", "bot_api"):
            if not head.get(key):
                out.append({"severity": "error", "code": "FRONT_MATTER", "where": rel,
                            "message": f"front matter has no {key}"})
        if head.get("verified") and not DATE_RE.match(head["verified"]):
            out.append({"severity": "error", "code": "FRONT_MATTER", "where": rel,
                        "message": f"verified {head['verified']!r} is not YYYY-MM-DD"})
        try:
            if head.get("verified") and datetime.date.fromisoformat(head["verified"]) > datetime.date.today():
                out.append({"severity": "warning", "code": "FUTURE_DATE", "where": rel,
                            "message": "verified is in the future"})
        except ValueError:
            pass
    missing = sorted(i for i in want if i not in text)
    if missing:
        out.append({"severity": "error", "code": "LESSONS_MD_STALE", "where": rel,
                    "message": f"distillable lesson(s) absent from the file: {', '.join(missing)}; "
                               f"run `learn distill --apply`"})
    index = os.path.join(skill, "references", "INDEX.md")
    linked = False
    if os.path.isfile(index):
        with open(index, encoding="utf-8", errors="replace") as fh:
            linked = "lessons.md" in fh.read()
    if not linked:
        out.append({"severity": "warning", "code": "INDEX_UNLINKED", "where": "references/INDEX.md",
                    "message": "the references index does not list lessons.md"})
    if project_store:  # the project's own mirror: only informational, the skill copy is the one read
        want_p = {r["id"] for r in learn.distillable(project_store.lessons())}
        if want_p:
            try:
                p_path = project_store.path(learn.PROJECT_MD.split(os.sep)[-1])
            except Exception:
                p_path = ""
            if not os.path.isfile(p_path):
                out.append({"severity": "warning", "code": "PROJECT_MD_MISSING", "where": project_store.rel,
                            "message": f"{len(want_p)} distillable project lesson(s) with no mirror; "
                                       f"run `learn distill --scope project --apply`"})
    return out, {"file": rel, "exists": True, "distillable": len(want), "listed": len(want) - len(missing)}


def validate(root: str | None = None) -> dict:
    skill = learn.SKILL
    stores = [learn.skill_store()]
    if root:
        stores.append(learn.project_store(os.path.abspath(root)))
    problems: list[dict] = []
    rows = []
    for store in stores:
        p, s = _problems_for_store(store, "skill" if store.skill_scope else "project")
        problems += p
        rows.append(s)
    p, md = _problems_for_markdown(skill, stores)
    problems += p
    return {"ok": not [x for x in problems if x["severity"] == "error"], "skill": skill,
            "botApi": learn.catalog_version(), "stores": rows, "lessonsMd": md, "problems": problems}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="validate_lessons.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", help="also validate this project's store (bot-ui/context/learning)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    res = validate(args.root)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"learning loop: skill {os.path.relpath(res['skill'])} · Bot API {res['botApi']}")
        for s in res["stores"]:
            print(f"  {s['label']:7} {s['path']}: {s['items']} lesson(s), {s['episodes']} episode(s), "
                  f"{s['distillable']} distillable, revision {s['revision'][:12]}")
        print(f"  lessons.md: {res['lessonsMd']['file']} "
              f"({'present' if res['lessonsMd']['exists'] else 'missing'}, "
              f"{res['lessonsMd'].get('listed', 0)} of {res['lessonsMd']['distillable']} listed)")
        for x in res["problems"]:
            print(f"{x['severity']:7} {x['code']:18} {x['where']}: {x['message']}")
        print("ok" if res["ok"] else f"{len([x for x in res['problems'] if x['severity'] == 'error'])} error(s)")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
