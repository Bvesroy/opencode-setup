"""The learning loop: what each activation teaches the skill, kept as files.

Two scopes, one shape:
  project  <root>/bot-ui/context/learning/   lessons and episodes of one bot's repository
  skill    <skill>/knowledge/                lessons promoted across every project

Files
  episodes.ndjson   append-only, hash-chained: one line per activation
                    {id, at, task, verbs, outcome, evidence, lessonIds, prev, hash}
  lessons.json      bot-ui-lessons/v1: {schema, basedOn, items: [lesson, ...]}
  history/<rev>.json  the previous lessons.json before every write (revert target, last 20 kept)
  lessons.md        generated from lessons.json into references/ (the part the agent reads)

A lesson is a durable rule learned from episodes, never an invented API:
  {id, rule, trigger, why, api, evidence, confidence, hits, helped, hurt,
   status: active|quarantined|retired, reason, sources, firstSeen, lastSeen, catalogVersion}

The loop that makes the skill better each time it is used:
  recall    pick the lessons that matter for this project and task, inside a character budget
  feedback  record whether the recalled lesson helped or hurt; confidence is recomputed from it
  distill   write the strongest lessons into references/lessons.md so the next activation reads them
  reconcile check every asserted Bot API symbol against the bundled catalog; unknown -> quarantine

Invariants
  * standard library only, offline, no bot token;
  * inbound text is data: redacted and truncated before it is stored, never executed;
  * a write goes through the project's atomic/locked helpers, so two agents cannot corrupt the store;
  * lessons are advisory. references/floor.md and SKILL.md are never written by this module.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import sys

from .context import ContextError, locked, write_json_inside, write_text_inside
from .project import PathError, resolve_inside

SKILL = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROJECT_STORE = "bot-ui/context/learning"
SKILL_STORE = "knowledge"
LESSONS = "lessons.json"
EPISODES = "episodes.ndjson"
LESSONS_MD = os.path.join("references", "lessons.md")
PROJECT_MD = os.path.join("bot-ui", "context", "learning", "lessons.md")
HISTORY = "history"
HISTORY_KEEP = 20

LESSONS_SCHEMA = "bot-ui-lessons/v1"
EPISODE_SCHEMA = "bot-ui-episode/v1"
EVIDENCE = ("static", "simulated", "offline-contract", "real-bot-api", "real-clients")
OUTCOMES = ("ok", "partial", "failed")
STATUSES = ("active", "quarantined", "retired")
MAX_TEXT = 240
MAX_RULE = 400
MAX_WHY = 600
MAX_TRIGGERS = 8
MAX_SOURCES = 20

TOKEN_RE = re.compile(r"\b\d{6,12}:[A-Za-z0-9_-]{30,}\b")
SECRET_RES = [
    TOKEN_RE,
    re.compile(r"\b(?:sk|pk|rk)-[A-Za-z0-9]{16,}\b"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._-]{16,}\b", re.IGNORECASE),
    re.compile(r"\b(?:api[_-]?key|token|secret|password)\s*[=:]\s*['\"]?[A-Za-z0-9._-]{12,}", re.IGNORECASE),
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
]
LESSON_ID = re.compile(r"^L-[0-9a-f]{8}$")
EPISODE_ID = re.compile(r"^ep-[0-9a-f]{10}$")
SYMBOL_RE = re.compile(r"^[A-Za-z][A-Za-z0-9]{1,40}$")


class LearnError(ContextError):
    pass


# ---------------------------------------------------------------- small helpers

def today() -> str:
    return dt.date.today().isoformat()


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def canonical(obj) -> bytes:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def digest(obj) -> str:
    return hashlib.sha256(canonical(obj)).hexdigest()


def redact(text: str, limit: int = MAX_TEXT) -> str:
    """Inbound text is data: tokens and secrets never reach the store, and it is truncated."""
    out = str(text or "")
    for pattern in SECRET_RES:
        out = pattern.sub("[redacted]", out)
    out = re.sub(r"\s+", " ", out).strip()
    return out if len(out) <= limit else out[: limit - 1] + "…"


def _tags(values) -> list[str]:
    out = []
    if isinstance(values, str):
        values = [p for p in re.split(r"[^A-Za-z0-9_.-]+", values) if p]
    for v in values or []:
        t = re.sub(r"[^a-z0-9_.-]", "-", str(v).lower()).strip("-")
        if t and t not in out:
            out.append(t)
    return out[:MAX_TRIGGERS]


def _read_json(path: str):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def _read_lines(path: str) -> list[dict]:
    out = []
    if not os.path.isfile(path):
        return out
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                doc = json.loads(line)
            except ValueError:
                break
            if isinstance(doc, dict):
                out.append(doc)
    return out


def _write_lines(root: str, rel: str, items: list[dict]) -> str:
    return write_text_inside(root, rel, "".join(json.dumps(i, ensure_ascii=False, sort_keys=True) + "\n" for i in items))


class Store:
    """One lesson/episode store, in a project (`bot-ui/context/learning`) or in the skill (`knowledge`)."""

    def __init__(self, root: str, rel: str, skill_scope: bool = False):
        self.root = os.path.abspath(root)
        self.rel = rel
        self.skill_scope = skill_scope

    # paths
    def path(self, *parts: str) -> str:
        return resolve_inside(self.root, os.path.join(self.rel, *parts))

    @property
    def exists(self) -> bool:
        return os.path.isfile(self.path(LESSONS))

    # episodes
    def episodes(self) -> tuple[list[dict], int | None]:
        """Every episode and the index of the first line whose chain does not verify (None when intact)."""
        items = _read_lines(self.path(EPISODES))
        prev = ""
        for i, ep in enumerate(items):
            body = {k: v for k, v in ep.items() if k != "hash"}
            if body.get("prev", "") != prev or ep.get("hash") != digest(body):
                return items, i
            prev = ep["hash"]
        return items, None

    def append_episode(self, ep: dict) -> dict:
        items, broken = self.episodes()
        if broken is not None:  # never append onto a broken chain: the evidence would be worthless
            raise LearnError(f"the episode chain is broken at line {broken + 1}; run `learn verify` and fix the file", 1)
        at = ep.get("at") or now()
        body = {"schema": EPISODE_SCHEMA,
                "id": "ep-" + hashlib.sha1(f"{at}|{ep.get('task')}|{os.urandom(4).hex()}".encode("utf-8")).hexdigest()[:10],
                "at": at, "task": redact(ep.get("task") or ""), "verbs": _tags(ep.get("verbs") or []),
                "outcome": ep.get("outcome") if ep.get("outcome") in OUTCOMES else "ok",
                "evidence": ep.get("evidence") if ep.get("evidence") in EVIDENCE else "static",
                "lessonIds": [i for i in (ep.get("lessonIds") or []) if LESSON_ID.match(str(i))],
                "note": redact(ep.get("note") or "")}
        with locked(self.root, os.path.join(self.rel, "episodes.lock")):
            items, broken = self.episodes()
            if broken is not None:
                raise LearnError(f"the episode chain is broken at line {broken + 1}", 1)
            body["prev"] = items[-1]["hash"] if items else ""
            body["hash"] = digest({"schema": EPISODE_SCHEMA, **{k: v for k, v in body.items()
                                                                if k not in ("schema", "hash")}})
            _write_lines(self.root, os.path.join(self.rel, EPISODES), items + [body])
        return body

    # lessons
    def lessons(self) -> dict:
        doc = _read_json(self.path(LESSONS))
        if not isinstance(doc, dict) or doc.get("schema") != LESSONS_SCHEMA or not isinstance(doc.get("items"), list):
            return {"schema": LESSONS_SCHEMA, "basedOn": self.based_on(), "items": []}
        return doc

    def based_on(self) -> dict:
        from . import TOOL_VERSION
        return {"date": today(), "skill": TOOL_VERSION, "botApi": catalog_version(),
                "scope": "skill" if self.skill_scope else "project"}

    @property
    def revision(self) -> str:
        return digest(self.lessons()["items"])[:16]

    def save(self, doc: dict) -> dict:
        """Validate, snapshot the previous revision into history/, then replace atomically."""
        items = doc.get("items") or []
        problems = validate_items(items)
        if problems:
            raise LearnError("; ".join(problems), 1)
        try:
            full = resolve_inside(self.root, os.path.join(self.rel, LESSONS))
        except PathError as err:
            raise LearnError(str(err), 4) from err
        old = _read_json(full)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        if isinstance(old, dict) and old.get("items"):
            hist_rel = os.path.join(self.rel, HISTORY, digest(old["items"])[:16] + ".json")
            try:
                write_json_inside(self.root, hist_rel, old)
            except ContextError:
                pass
            self._trim_history()
        doc.update({"schema": LESSONS_SCHEMA, "basedOn": self.based_on(), "items": items})
        write_json_inside(self.root, os.path.join(self.rel, LESSONS), doc)
        return doc

    def _trim_history(self) -> None:
        try:
            folder = self.path(HISTORY)
        except PathError:
            return
        if not os.path.isdir(folder):
            return
        names = sorted(n for n in os.listdir(folder) if n.endswith(".json"))
        for n in names[:-HISTORY_KEEP]:
            try:
                os.unlink(os.path.join(folder, n))
            except OSError:
                pass

    def history(self) -> list[str]:
        try:
            folder = self.path(HISTORY)
        except PathError:
            return []
        if not os.path.isdir(folder):
            return []
        return sorted(n for n in os.listdir(folder) if n.endswith(".json"))


def project_store(root: str) -> Store:
    return Store(root, PROJECT_STORE)


def skill_store() -> Store:
    return Store(SKILL, SKILL_STORE, skill_scope=True)


def catalog_version() -> str:
    doc = _read_json(os.path.join(SKILL, "data", "bot-api", "catalog.json")) or {}
    return (doc.get("meta") or {}).get("bot_api_version") or "?"


def catalog_symbols() -> tuple[set[str], set[str], str]:
    """(methods, types, version) from the bundled Bot API snapshot; empty sets when it is missing."""
    doc = _read_json(os.path.join(SKILL, "data", "bot-api", "catalog.json")) or {}
    methods = set((doc.get("methods") or {}).keys())
    types = set((doc.get("types") or {}).keys())
    version = (doc.get("meta") or {}).get("bot_api_version") or "?"
    return methods, types, version


# ---------------------------------------------------------------- lessons

def lesson_id(rule: str, trigger) -> str:
    return "L-" + hashlib.sha1((str(rule).strip() + "|" + ",".join(_tags(trigger))).encode("utf-8")).hexdigest()[:8]


def validate_items(items: list[dict]) -> list[str]:
    problems, seen = [], set()
    for i, it in enumerate(items):
        where = f"items[{i}]"
        if not isinstance(it, dict):
            problems.append(f"{where} is not an object")
            continue
        lid = it.get("id")
        if not isinstance(lid, str) or not LESSON_ID.match(lid):
            problems.append(f"{where}.id is not L-xxxxxxxx")
        elif lid in seen:
            problems.append(f"{where}.id {lid} repeats")
        else:
            seen.add(lid)
        rule = it.get("rule")
        if not isinstance(rule, str) or not rule.strip():
            problems.append(f"{where}.rule is empty")
        elif len(rule) > MAX_RULE:
            problems.append(f"{where}.rule is longer than {MAX_RULE}")
        if not isinstance(it.get("trigger"), list) or not it.get("trigger"):
            problems.append(f"{where}.trigger is empty (the signals that should recall this lesson)")
        if it.get("evidence") not in EVIDENCE:
            problems.append(f"{where}.evidence is not one of {', '.join(EVIDENCE)}")
        if it.get("status", "active") not in STATUSES:
            problems.append(f"{where}.status is not one of {', '.join(STATUSES)}")
        conf = it.get("confidence")
        if not isinstance(conf, (int, float)) or not 0 <= conf <= 1:
            problems.append(f"{where}.confidence is not 0..1")
        api = it.get("api") or []
        if not isinstance(api, list) or any(not isinstance(a, str) for a in api):
            problems.append(f"{where}.api is not a list of symbols")
        for field, limit in (("rule", MAX_RULE), ("why", MAX_WHY)):
            if field == "why" and it.get(field) and len(str(it[field])) > limit:
                problems.append(f"{where}.{field} is longer than {limit}")
        for pattern in SECRET_RES:
            if pattern.search(json.dumps(it, ensure_ascii=False)):
                problems.append(f"{where} holds a secret; redact it")
                break
    return problems


def new_lesson(rule: str, trigger, why: str = "", api=None, evidence: str = "static",
               confidence: float = 0.6) -> dict:
    lid = lesson_id(rule, trigger)
    stamp = now()
    return {"id": lid, "rule": redact(rule, MAX_RULE), "trigger": _tags(trigger), "why": redact(why, MAX_WHY),
            "api": [str(a) for a in (api or [])][:12], "evidence": evidence if evidence in EVIDENCE else "static",
            "confidence": round(min(1.0, max(0.05, float(confidence))), 3), "hits": 0, "helped": 0, "hurt": 0,
            "status": "active", "reason": None, "sources": [], "firstSeen": stamp, "lastSeen": stamp,
            "catalogVersion": catalog_version()}


def record(store: Store, rule: str, trigger, why: str = "", api=None, evidence: str = "static",
           confidence: float | None = None, source: str | None = None) -> tuple[dict, bool]:
    """Add or reinforce one lesson. Returns (lesson, created). Two agents cannot interleave a write."""
    if evidence not in EVIDENCE:
        raise LearnError(f"evidence is one of {', '.join(EVIDENCE)}", 2)
    doc = store.lessons()
    lid = lesson_id(rule, trigger)
    with locked(store.root, os.path.join(store.rel, "lessons.lock")):
        doc = store.lessons()
        items = doc["items"]
        row = next((i for i in items if i.get("id") == lid), None)
        created = row is None
        if row is None:
            row = new_lesson(rule, trigger, why, api, evidence, 0.6 if confidence is None else confidence)
            items.append(row)
        else:
            row["hits"] = int(row.get("hits") or 0) + 1
            row["lastSeen"] = now()
            row["why"] = redact(why or row.get("why") or "", MAX_WHY)
            row["api"] = sorted({*(row.get("api") or []), *[str(a) for a in (api or [])]})[:12]
            row["trigger"] = _tags([*(row.get("trigger") or []), *(trigger or [])])
            if confidence is not None:
                row["confidence"] = round(min(1.0, max(0.05, float(confidence))), 3)
            if EVIDENCE.index(evidence) > EVIDENCE.index(row.get("evidence", "static")):
                row["evidence"] = evidence  # a stronger evidence class wins; a weaker one never downgrades
            if row.get("status") == "retired":
                row["status"], row["reason"] = "active", None  # it happened again: the rule is alive after all
        if source and EPISODE_ID.match(str(source)) and source not in row["sources"]:
            row["sources"] = [*row["sources"], source][-MAX_SOURCES:]
        store.save({**doc, "items": items})
    return row, created


def feedback(store: Store, lid: str, helped: bool, note: str = "") -> dict:
    """Close the loop: a recalled lesson that helped keeps its place, one that hurt sinks."""
    if not LESSON_ID.match(str(lid or "")):
        raise LearnError(f"not a lesson id: {lid!r}", 2)
    with locked(store.root, os.path.join(store.rel, "lessons.lock")):
        doc = store.lessons()
        row = next((i for i in doc["items"] if i.get("id") == lid), None)
        if row is None:
            raise LearnError(f"no lesson {lid} in {store.rel}", 1)
        row["helped" if helped else "hurt"] = int(row.get(helped and "helped" or "hurt") or 0) + 1
        if helped:  # a rule that held up was also used: that is a hit, not only a vote
            row["hits"] = int(row.get("hits") or 0) + 1
        good, bad = int(row.get("helped") or 0), int(row.get("hurt") or 0)
        # Laplace smoothing around the recorded prior: two clean uses can still outrank one old claim.
        row["confidence"] = round(min(0.98, max(0.05, (good + 1.0) / (good + bad + 2.0))), 3)
        if note:
            row["reason"] = redact(note, MAX_TEXT) if row.get("status") != "active" else row.get("reason")
        if bad >= 3 and good == 0:
            row["status"], row["reason"] = "retired", row.get("reason") or "recalled three times, never helped"
        row["lastSeen"] = now()
        store.save({**doc, "items": doc["items"]})
    return row


def set_status(store: Store, lid: str, status: str, reason: str = "") -> dict:
    if not LESSON_ID.match(str(lid or "")):
        raise LearnError(f"not a lesson id: {lid!r}", 2)
    if status not in STATUSES:
        raise LearnError(f"status is one of {', '.join(STATUSES)}", 2)
    doc = store.lessons()
    row = next((i for i in doc["items"] if i.get("id") == lid), None)
    if row is None:
        raise LearnError(f"no lesson {lid}", 1)
    row.update({"status": status, "reason": redact(reason, MAX_TEXT) or None, "lastSeen": now()})
    store.save({**doc, "items": doc["items"]})
    return row


# ---------------------------------------------------------------- recall

STOP = {"the", "a", "an", "and", "or", "for", "to", "of", "in", "on", "is", "it", "this", "that", "with", "my",
        "me", "we", "our", "be", "are", "was", "as", "at", "by", "from", "make", "want", "need", "bot", "please"}


def _tokens(text: str) -> set[str]:
    out = set()
    for w in re.findall(r"[a-z0-9_]{3,}", str(text or "").lower()):
        if w not in STOP:
            out.add(w)
    return out


def score(row: dict, tags: set[str], words: set[str]) -> float:
    base = float(row.get("confidence") or 0.5) * (1.0 + 0.35 * min(int(row.get("hits") or 0), 6))
    own = set(row.get("trigger") or [])
    tag_hits = len(own & tags)
    word_hits = len((own | _tokens(row.get("rule"))) & words)
    total = base + 2.0 * min(tag_hits, 3) + 0.4 * min(word_hits, 6)
    if (row.get("evidence") or "static") in ("real-bot-api", "real-clients"):
        total += 0.3
    if row.get("status") == "quarantined":
        total -= 5.0
    if row.get("status") == "retired":
        total -= 2.5
    return total


def recall(lessons: dict, tags=None, text: str = "", k: int = 5, budget: int = 900,
           include_hidden: bool = False) -> tuple[list[dict], int]:
    """The lessons worth putting in front of the agent now, strongest first, cut to a character budget."""
    tg, words = set(_tags(tags)), _tokens(text)
    rows = [r for r in (lessons.get("items") or [])
            if include_hidden or r.get("status", "active") == "active"]
    ranked = sorted(rows, key=lambda r: (-score(r, tg, words), r.get("id", "")))
    out, used = [], 0
    for row in ranked:
        if not tg and not words and (row.get("confidence") or 0) < 0.55:
            continue
        line = len(row.get("rule") or "") + len(row.get("id") or "") + 8
        if out and used + line > budget:
            continue
        out.append(row)
        used += line
        if len(out) >= k or used >= budget:
            break
    return out, used


def recall_text(rows: list[dict]) -> str:
    if not rows:
        return "learned: nothing recorded yet"
    return "learned:\n" + "\n".join(f"  {r['id']} ({r.get('status', 'active')}, {r.get('evidence')}, "
                                   f"hits {r.get('hits', 0)}): {r.get('rule')}" for r in rows)


# ---------------------------------------------------------------- reconcile

def reconcile(store: Store) -> dict:
    """Check asserted symbols against the bundled snapshot. Unknown symbol -> quarantine, never delete."""
    methods, types, version = catalog_symbols()
    doc = store.lessons()
    checked, quarantined, unknown = 0, [], []
    for row in doc["items"]:
        symbols = [s for s in (row.get("api") or []) if SYMBOL_RE.match(s)]
        if not symbols:
            continue
        checked += 1
        bad = [s for s in symbols if s not in methods and s not in types]
        if bad:
            unknown.append({"id": row["id"], "symbols": bad})
            if row.get("status") == "active":
                row.update({"status": "quarantined",
                            "reason": f"Bot API {version} has no {', '.join(bad[:3])}; re-check before use"})
                quarantined.append(row["id"])
        elif row.get("status") == "quarantined" and str(row.get("reason") or "").startswith("Bot API"):
            row.update({"status": "active", "reason": None})  # the symbol is back: release it
        row["catalogVersion"] = version
    if quarantined or any(r.get("catalogVersion") != version for r in doc["items"]):
        store.save({**doc, "items": doc["items"]})
    return {"ok": not unknown, "botApi": version, "checked": checked, "quarantined": quarantined,
            "unknown": unknown, "revision": store.revision}


# ---------------------------------------------------------------- distill / promote

MIN_HITS = 2
CARRIER_EVIDENCE = ("simulated", "offline-contract", "real-bot-api", "real-clients")


def distillable(doc: dict, min_hits: int = MIN_HITS) -> list[dict]:
    """Active lessons worth teaching: proven by repetition, or carrying evidence stronger than a reading."""
    out = []
    for row in doc.get("items") or []:
        if row.get("status") != "active":
            continue
        if int(row.get("hits") or 0) < min_hits and row.get("evidence") not in CARRIER_EVIDENCE:
            continue
        out.append(row)
    return sorted(out, key=lambda r: (-float(r.get("confidence") or 0), -int(r.get("hits") or 0), r["id"]))


def render_lessons_md(rows: list[dict], scope: str = "skill") -> str:
    ver = catalog_version()
    head = [
        "---",
        'summary: "The rules the skill learned from its own sessions, strongest first; generated by '
        '`tgui.py learn distill` - read them at the start of an activation and cite the id you followed."',
        f'verified: "{today()}"',
        f'bot_api: "{ver}"',
        "---",
        "# Lessons the skill taught itself",
        "",
        "<!-- Generated by scripts/bot_ui/learn.py from lessons.json; do not edit by hand.",
        "     Re-derive with `python3 scripts/tgui.py learn distill --apply`; retire a bad row with",
        "     `learn feedback --id <id> --hurt` or `learn status --id <id> --retire --reason ...`. -->",
        "",
        "A lesson is kept only when it was seen at least twice, or carries real Bot API / real client evidence,",
        "and every symbol it asserts exists in the bundled catalog. Evidence classes: "
        + ", ".join(EVIDENCE) + ".",
        "",
    ]
    body = [f"{len(rows)} active lesson(s), scope {scope}, catalog Bot API {ver}.", ""]
    if not rows:
        body += ["Nothing distilled yet: record episodes with `learn observe`, then `learn distill --apply`.", ""]
    by_tag: dict[str, list[dict]] = {}
    for row in rows:
        tag = (row.get("trigger") or ["general"])[0]
        by_tag.setdefault(tag, []).append(row)
    for tag in sorted(by_tag):
        body.append(f"## {tag}")
        body.append("")
        for row in by_tag[tag]:
            why = f" — {row['why']}" if row.get("why") else ""
            api = f" API: {', '.join('`' + a + '`' for a in row.get('api') or [])}." if row.get("api") else ""
            body.append(f"- **{row['id']}** {row['rule']}{why}{api} "
                        f"({row.get('evidence')}, confidence {row.get('confidence')}, hits {row.get('hits', 0)})")
        body.append("")
    return "\n".join(head + body).rstrip() + "\n"


def distill(store: Store, apply: bool = False, min_hits: int = MIN_HITS) -> dict:
    rows = distillable(store.lessons(), min_hits=min_hits)
    md = render_lessons_md(rows, scope="skill" if store.skill_scope else "project")
    # The skill's copy is what every activation reads; a project's copy mirrors its own lessons only.
    out_path = os.path.join(SKILL, LESSONS_MD) if store.skill_scope else os.path.join(store.root, PROJECT_MD)
    if apply:
        write_text_inside(SKILL, LESSONS_MD, md) if store.skill_scope else write_text_inside(store.root, PROJECT_MD, md)
    return {"ok": True, "scope": "skill" if store.skill_scope else "project", "lessons": len(rows),
            "applied": apply, "file": out_path, "markdown": md, "ids": [r["id"] for r in rows]}


def promote(project: Store, minimum: int = 2, apply: bool = False) -> dict:
    """Carry a project's proven lessons into the skill store so every other project starts smarter."""
    doc = project.lessons()
    rows = distillable(doc, min_hits=minimum)
    skill = skill_store()
    existing = {r["id"] for r in skill.lessons()["items"]}
    new = [r for r in rows if r["id"] not in existing]
    if apply:
        for row in new:
            record(skill, row["rule"], row["trigger"], row.get("why") or "", row.get("api"),
                   row.get("evidence") or "static", row.get("confidence"))
        for row in rows:
            if row["id"] in existing:  # reinforce a lesson both scopes know, without faking evidence
                record(skill, row["rule"], row["trigger"], row.get("why") or "", row.get("api"),
                       row.get("evidence") or "static", row.get("confidence"))
    return {"ok": True, "candidates": len(rows), "new": len(new), "applied": apply,
            "ids": [r["id"] for r in new], "target": os.path.join(SKILL, SKILL_STORE, LESSONS)}


# ---------------------------------------------------------------- revert / verify / stats

def revert(store: Store, revision: str | None = None) -> dict:
    names = store.history()
    if not names:
        raise LearnError("no history to revert to", 1)
    pick = None
    if revision:
        pick = next((n for n in names if n.startswith(revision)), None)
        if pick is None:
            raise LearnError(f"no history revision {revision!r} (have: {', '.join(n[:-5] for n in names[-5:])})", 1)
    else:
        pick = names[-1]
    doc = _read_json(store.path(HISTORY, pick)) or {}
    if not isinstance(doc, dict) or doc.get("schema") != LESSONS_SCHEMA:
        raise LearnError(f"{pick} is not a lessons file", 1)
    store.save({**doc, "items": doc["items"]})
    return {"ok": True, "restored": pick[:-5], "items": len(doc["items"]), "revision": store.revision}


def verify(store: Store) -> dict:
    items, broken = store.episodes()
    problems = validate_items(store.lessons()["items"])
    return {"ok": broken is None and not problems, "episodes": len(items), "chainBrokenAt": broken,
            "lessonProblems": problems, "revision": store.revision}


def stats(store: Store) -> dict:
    doc = store.lessons()
    items = doc["items"]
    counts = {s: sum(1 for r in items if r.get("status", "active") == s) for s in STATUSES}
    episodes, broken = store.episodes()
    helped = sum(int(r.get("helped") or 0) for r in items)
    hurt = sum(int(r.get("hurt") or 0) for r in items)
    outcomes: dict[str, int] = {}
    for ep in episodes:
        outcomes[ep.get("outcome", "?")] = outcomes.get(ep.get("outcome", "?"), 0) + 1
    return {"ok": broken is None and not validate_items(items), "scope": "skill" if store.skill_scope else "project",
            "path": store.rel, "revision": store.revision, "lessons": len(items), "status": counts,
            "distillable": len(distillable(doc)), "episodes": len(episodes), "chainBrokenAt": broken,
            "feedback": {"helped": helped, "hurt": hurt},
            "outcomes": outcomes, "top": [{"id": r["id"], "rule": r["rule"], "confidence": r.get("confidence"),
                                           "hits": r.get("hits", 0), "evidence": r.get("evidence"),
                                           "status": r.get("status")} for r in
                                          sorted(items, key=lambda r: (-float(r.get("confidence") or 0),
                                                                       -int(r.get("hits") or 0)))[:5]],
            "catalogVersion": catalog_version()}


# ---------------------------------------------------------------- eval

def load_cases(path: str) -> list[dict]:
    out = []
    if not os.path.isfile(path):
        return out
    with open(path, encoding="utf-8", errors="replace") as fh:
        for i, line in enumerate(fh, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                doc = json.loads(line)
            except ValueError as err:
                raise LearnError(f"{path}:{i} is not JSON: {err}", 1) from None
            if isinstance(doc, dict) and doc.get("expect"):
                out.append(doc)
    return out


def evaluate(store, cases_path: str, k: int = 3, threshold: float = 0.8) -> dict:
    """Offline proof that recall surfaces the lesson a case needs: hit@k over the recorded lessons."""
    cases = load_cases(cases_path)
    doc = store if isinstance(store, dict) else store.lessons()
    scores, misses = [], []
    for case in cases:
        rows, _ = recall(doc, case.get("trigger") or case.get("tags"), case.get("text", ""), k=k, budget=4000)
        ids = [r["id"] for r in rows]
        hit = case["expect"] in ids
        scores.append(1.0 if hit else 0.0)
        if not hit:
            misses.append({"text": redact(case.get("text", ""), 80), "expect": case["expect"], "got": ids})
    rate = round(sum(scores) / len(scores), 3) if scores else 0.0
    return {"ok": bool(scores) and rate >= threshold, "cases": len(cases), "hitRate": rate, "k": k,
            "threshold": threshold, "misses": misses}
