# -*- coding: utf-8 -*-
"""python -X utf8 -I output/rag/test_embedding_units.py   (표준 라이브러리 unittest)"""
import hashlib
import json
import sys
import unittest
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_embedding_units as b  # noqa: E402

CHUNKS = b.read_csv("knowledge_chunks.csv")
SECTIONS = b.read_csv("source_sections.csv")
SOURCES = b.read_csv("source_documents.csv")
BY_ID = {c["chunk_id"]: c for c in CHUNKS}
UNITS, EXCLUDED = b.build(CHUNKS, SECTIONS, SOURCES)
FILE_UNITS = [json.loads(l) for l in (HERE / "embedding_units.jsonl").read_text("utf-8").splitlines()]


class TestUnits(unittest.TestCase):
    def test_chunk_ids_exist_in_source_csv(self):
        for u in UNITS:
            for cid in u["chunk_ids"]:
                self.assertIn(cid, BY_ID, f"{u['unit_id']}: {cid} 없음")

    def test_single_status_per_unit(self):
        for u in UNITS:
            statuses = {BY_ID[c]["approval_status"] for c in u["chunk_ids"]}
            self.assertEqual(statuses, {u["approval_status"]}, u["unit_id"])

    def test_pending_excluded(self):
        self.assertTrue(all(u["approval_status"] != "pending" for u in UNITS))
        pend = {c["chunk_id"] for c in CHUNKS if c["approval_status"] == "pending"}
        self.assertEqual(pend, {c["chunk_id"] for c in EXCLUDED})
        used = {cid for u in UNITS for cid in u["chunk_ids"]}
        self.assertFalse(used & pend)

    def test_every_usable_chunk_exactly_once(self):
        cnt = Counter(cid for u in UNITS for cid in u["chunk_ids"])
        usable = {c["chunk_id"] for c in CHUNKS if c["approval_status"] != "pending"}
        self.assertEqual(set(cnt), usable)
        self.assertTrue(all(v == 1 for v in cnt.values()))

    def test_same_source_and_block_and_order(self):
        for u in UNITS:
            cs = [BY_ID[c] for c in u["chunk_ids"]]
            self.assertEqual({c["source_id"] for c in cs}, {u["source_id"]})
            self.assertEqual({c["source_block_id"] for c in cs}, {u["source_block_id"]})
            orders = [int(c["order_no"]) for c in cs]
            self.assertEqual(orders, sorted(orders), u["unit_id"])

    def test_length_limit(self):
        for u in UNITS:
            self.assertEqual(u["char_count"], len(u["embed_text"]))
            if len(u["chunk_ids"]) > 1:
                self.assertLessEqual(u["char_count"], b.MAX_CHARS, u["unit_id"])

    def test_embed_text_contains_titles_and_originals(self):
        sec = {s["section_id"]: s["title"] for s in SECTIONS}
        src = {s["source_id"]: s["title"] for s in SOURCES}
        for u in UNITS:
            self.assertTrue(u["embed_text"].startswith(src[u["source_id"]] + "\n" + sec[u["source_block_id"]]))
            for cid in u["chunk_ids"]:
                self.assertIn(BY_ID[cid]["text_original"].strip(), u["embed_text"])
                self.assertIn(BY_ID[cid]["short_title"].strip(), u["embed_text"])

    def test_hashes_match_db_formula(self):
        for u in UNITS:
            for cid, h in zip(u["chunk_ids"], u["chunk_input_hashes"]):
                c = BY_ID[cid]
                self.assertEqual(h, hashlib.md5((c["short_title"] + "\n" + c["text_original"]).encode()).hexdigest())

    def test_unit_ids_unique_and_deterministic(self):
        ids = [u["unit_id"] for u in UNITS]
        self.assertEqual(len(ids), len(set(ids)))
        again, _ = b.build(list(reversed(CHUNKS)), SECTIONS, SOURCES)
        self.assertEqual(ids, [u["unit_id"] for u in again])
        self.assertEqual([u["chunk_ids"] for u in UNITS], [u["chunk_ids"] for u in again])

    def test_jsonl_file_matches_build(self):
        strip = lambda us: [{k: v for k, v in u.items() if k not in ("model", "embedding")} for u in us]
        self.assertEqual(strip(FILE_UNITS), strip(UNITS))
        for u in FILE_UNITS:
            self.assertEqual(set(u), {"unit_id", "source_id", "source_block_id", "chunk_ids", "chunk_input_hashes",
                                      "approval_status", "char_count", "embed_text", "embed_text_hash", "model", "embedding"})
            self.assertEqual(u["model"] is None, u["embedding"] is None)


if __name__ == "__main__":
    unittest.main(verbosity=1)
