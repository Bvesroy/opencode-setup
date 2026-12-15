#!/usr/bin/env python3
"""Tests for the learning loop (scripts/bot_ui/learn.py and scripts/validate_lessons.py).

Standard library only, offline, no bot token. Each test builds its own temporary project and skill
copy, so nothing here writes to the real skill or to a real bot.

  python3 tests/test_learn.py -v
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(SKILL, "scripts"))
sys.path.insert(0, SKILL)

from bot_ui import learn  # noqa: E402

TOKEN = "123456789:AAH" + "x" * 33


class LearnTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="learn-test-")
        self.skill = os.path.join(self.tmp, "skill")
        os.makedirs(os.path.join(self.skill, "references"))
        os.makedirs(os.path.join(self.skill, "data"))
        os.makedirs(os.path.join(self.skill, "data", "bot-api"))
        shutil.copy(os.path.join(SKILL, "data", "bot-api", "catalog.json"),
                    os.path.join(self.skill, "data", "bot-api", "catalog.json"))
        with open(os.path.join(self.skill, "VERSION"), "w", encoding="utf-8") as fh:
            fh.write("test\n")
        self._old_skill = learn.SKILL
        learn.SKILL = self.skill
        self.project = os.path.join(self.tmp, "bot")
        os.makedirs(self.project)
        self.store = learn.project_store(self.project)
        self.skill_store = learn.skill_store()

    def tearDown(self) -> None:
        learn.SKILL = self._old_skill
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ------------------------------------------------------------ redaction

    def test_redact_masks_tokens_and_keys(self) -> None:
        text = f"token {TOKEN} and sk-abcdefghijklmnopqrstuvwx and api_key=supersecretvalue123"
        out = learn.redact(text)
        self.assertNotIn("AAH", out)
        self.assertNotIn("sk-abcdefg", out)
        self.assertNotIn("supersecretvalue123", out)
        self.assertIn("[redacted]", out)

    def test_redact_truncates_long_text(self) -> None:
        out = learn.redact("x" * 5000)
        self.assertLessEqual(len(out), learn.MAX_TEXT)
        self.assertTrue(out.endswith("…"))

    # ------------------------------------------------------------ episodes

    def test_episode_chain_verifies_and_detects_tampering(self) -> None:
        for i in range(3):
            self.store.append_episode({"task": f"task {i}", "verbs": ["audit"], "outcome": "ok"})
        items, broken = self.store.episodes()
        self.assertEqual(len(items), 3)
        self.assertIsNone(broken)
        # an edited line breaks the chain at that line, not silently later
        path = self.store.path(learn.EPISODES)
        lines = open(path, encoding="utf-8").read().splitlines()
        doc = json.loads(lines[1])
        doc["task"] = "something else"
        lines[1] = json.dumps(doc, sort_keys=True)
        open(path, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
        _, broken = self.store.episodes()
        self.assertEqual(broken, 1)
        with self.assertRaises(learn.LearnError):
            self.store.append_episode({"task": "after the break"})

    def test_observe_keeps_no_secret(self) -> None:
        ep = self.store.append_episode({"task": f"used {TOKEN}", "outcome": "ok", "evidence": "static"})
        self.assertNotIn("AAH", ep["task"])
        raw = open(self.store.path(learn.EPISODES), encoding="utf-8").read()
        self.assertNotIn(TOKEN, raw)

    # ------------------------------------------------------------ lessons

    def test_record_dedupes_and_counts_hits(self) -> None:
        row, created = learn.record(self.store, "Answer callbacks first", ["callbacks", "keyboard"],
                                    "spinner", ["answerCallbackQuery"], "offline-contract")
        self.assertTrue(created)
        again, created2 = learn.record(self.store, "Answer callbacks first", ["callbacks", "keyboard"],
                                       "spinner", ["answerCallbackQuery"], "offline-contract")
        self.assertFalse(created2)
        self.assertEqual(row["id"], again["id"])
        self.assertEqual(again["hits"], 1)
        self.assertEqual(len(self.store.lessons()["items"]), 1)

    def test_new_lesson_shape(self) -> None:
        row, _ = learn.record(self.store, "never invent api", ["learn"], "catalog", ["sendMessage"], "static")
        self.assertRegex(row["id"], learn.LESSON_ID)
        self.assertEqual(row["status"], "active")
        self.assertEqual(row["catalogVersion"], learn.catalog_version())
        self.assertEqual(learn.validate_items([row]), [])

    def test_feedback_moves_confidence_and_retires(self) -> None:
        row, _ = learn.record(self.store, "r", ["t"], "", None, "static")
        helped = learn.feedback(self.store, row["id"], helped=True)
        self.assertGreater(float(helped["confidence"]), 0.6)
        self.assertEqual(helped["hits"], 1)
        for _ in range(3):
            last = learn.feedback(self.store, row["id"], helped=False)
        self.assertEqual(last["status"], "active")  # it helped once: three hurts do not retire it
        self.assertLess(float(last["confidence"]), 0.6)
        fresh, _ = learn.record(self.store, "unproven guess", ["t2"], "", None, "static")
        for _ in range(3):
            last = learn.feedback(self.store, fresh["id"], helped=False)
        self.assertEqual(last["status"], "retired")  # never helped, three hurts: retired with a reason
        self.assertTrue(last["reason"])

    def test_quarantine_releases_when_symbol_returns(self) -> None:
        row, _ = learn.record(self.store, "call sendNope", ["t"], "", ["sendNope"], "static")
        res = learn.reconcile(self.store)
        self.assertFalse(res["ok"])
        self.assertIn(row["id"], res["quarantined"])
        item = next(i for i in self.store.lessons()["items"] if i["id"] == row["id"])
        self.assertEqual(item["status"], "quarantined")
        # a lesson whose symbols all exist stays active and carries the catalog version
        ok_row, _ = learn.record(self.store, "call sendMessage", ["t2"], "", ["sendMessage"], "static")
        learn.reconcile(self.store)
        self.assertEqual(next(i for i in self.store.lessons()["items"]
                             if i["id"] == ok_row["id"])["status"], "active")

    # ------------------------------------------------------------ recall

    def test_recall_prefers_matching_tags_and_respects_budget(self) -> None:
        for i in range(6):
            learn.record(self.store, f"rule number {i} about keyboards " + "x" * 80, [f"tag{i}"], "", None, "static")
        learn.record(self.store, "answer the callback query before editing", ["callbacks"], "", None,
                     "offline-contract")
        rows, used = learn.recall(self.store.lessons(), ["callbacks"], "the button spins", k=3, budget=400)
        self.assertEqual(rows[0]["rule"], "answer the callback query before editing")
        self.assertLessEqual(used, 400)
        self.assertLessEqual(len(rows), 3)

    def test_recall_hides_quarantined(self) -> None:
        row, _ = learn.record(self.store, "bad api", ["t"], "", ["sendNope"], "static")
        learn.reconcile(self.store)
        rows, _ = learn.recall(self.store.lessons(), ["t"], "bad api", k=5)
        self.assertEqual([r["id"] for r in rows], [])
        rows, _ = learn.recall(self.store.lessons(), ["t"], "bad api", k=5, include_hidden=True)
        self.assertEqual([r["id"] for r in rows], [row["id"]])

    # ------------------------------------------------------------ distill / promote

    def test_distill_renders_and_writes_markdown(self) -> None:
        learn.record(self.store, "answer callbacks first", ["callbacks"], "spinner", ["answerCallbackQuery"],
                     "offline-contract")
        res = learn.distill(self.store)
        self.assertTrue(res["markdown"].startswith("---"))
        self.assertIn('summary: "', res["markdown"])
        self.assertIn('bot_api: "', res["markdown"])
        self.assertIn("## callbacks", res["markdown"])
        self.assertFalse(res["applied"])
        project_md = os.path.join(self.project, "bot-ui", "context", "learning", "lessons.md")
        self.assertFalse(os.path.exists(project_md))
        learn.distill(self.store, apply=True)          # project scope mirrors into the project
        self.assertTrue(os.path.isfile(project_md))
        self.assertIn(res["ids"][0], open(project_md, encoding="utf-8").read())
        skill_row, _ = learn.record(self.skill_store, "reconcile before teaching", ["learn"], "", None,
                                    "offline-contract")
        skill_res = learn.distill(self.skill_store, apply=True)   # skill scope writes references/
        path = os.path.join(self.skill, "references", "lessons.md")
        self.assertTrue(os.path.isfile(path))
        self.assertIn(skill_row["id"], open(path, encoding="utf-8").read())
        self.assertEqual(skill_res["scope"], "skill")

    def test_promote_carries_project_lessons_to_the_skill(self) -> None:
        learn.record(self.store, "answer callbacks first", ["callbacks"], "", None, "simulated")
        learn.record(self.store, "answer callbacks first", ["callbacks"], "", None, "simulated")
        res = learn.promote(self.store, minimum=2, apply=True)
        self.assertEqual(res["new"], 1)
        self.assertEqual(len(self.skill_store.lessons()["items"]), 1)
        self.assertEqual(learn.promote(self.store, minimum=2, apply=True)["new"], 0)

    # ------------------------------------------------------------ revert / verify

    def test_revert_restores_the_previous_revision(self) -> None:
        learn.record(self.store, "first", ["a"], "", None, "static")
        learn.record(self.store, "second", ["b"], "", None, "static")
        before = len(self.store.lessons()["items"])
        self.assertEqual(before, 2)
        res = learn.revert(self.store)
        self.assertEqual(res["items"], 1)
        self.assertEqual(len(self.store.lessons()["items"]), 1)
        self.assertEqual(len(self.store.history()), 2)  # the write before the revert, and the revert's own

    def test_verify_reports_chain_and_schema(self) -> None:
        learn.record(self.store, "first", ["a"], "", None, "static")
        self.store.append_episode({"task": "did a thing", "outcome": "ok"})
        res = learn.verify(self.store)
        self.assertTrue(res["ok"])
        self.assertEqual(res["episodes"], 1)

    def test_stats_summarises(self) -> None:
        learn.record(self.store, "a rule", ["t"], "", None, "offline-contract")
        res = learn.stats(self.store)
        self.assertEqual(res["lessons"], 1)
        self.assertEqual(res["status"]["active"], 1)
        self.assertEqual(res["distillable"], 1)

    # ------------------------------------------------------------ eval

    def test_eval_measures_hit_rate(self) -> None:
        row, _ = learn.record(self.store, "answer callbacks before editing", ["callbacks"], "", None,
                              "offline-contract")
        cases = os.path.join(self.tmp, "cases.jsonl")
        with open(cases, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps({"text": "the button spins", "tags": ["callbacks"], "expect": row["id"]}) + "\n")
        res = learn.evaluate(self.store, cases, k=1, threshold=1.0)
        self.assertTrue(res["ok"])
        self.assertEqual(res["hitRate"], 1.0)
        with open(cases, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps({"text": "nothing matches", "tags": ["zzz"], "expect": "L-00000000"}) + "\n")
        self.assertFalse(learn.evaluate(self.store, cases, k=1, threshold=0.8)["ok"])

    # ------------------------------------------------------------ the validator

    def test_validator_catches_a_missing_markdown_and_an_unknown_symbol(self) -> None:
        import validate_lessons
        learn.record(self.store, "call sendNope", ["t"], "", ["sendNope"], "static")
        learn.record(self.skill_store, "answer callbacks first", ["callbacks"], "", None, "offline-contract")
        res = validate_lessons.validate(self.project)
        codes = {p["code"] for p in res["problems"]}
        self.assertIn("API_UNKNOWN", codes)
        self.assertIn("LESSONS_MD_MISSING", codes)
        self.assertFalse(res["ok"])

    def test_validator_is_clean_after_distill_and_reconcile(self) -> None:
        import validate_lessons
        learn.record(self.store, "answer callbacks first", ["callbacks"], "spinner", ["answerCallbackQuery"],
                     "offline-contract")
        with open(os.path.join(self.skill, "references", "INDEX.md"), "w", encoding="utf-8") as fh:
            fh.write("| references/lessons.md |\n")
        learn.distill(self.store, apply=True)
        res = validate_lessons.validate(self.project)
        self.assertTrue(res["ok"], res["problems"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
