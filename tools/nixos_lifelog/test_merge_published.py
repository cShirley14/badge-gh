import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge_published  # noqa: E402
lifelog = merge_published.lifelog


def ids(n):
    return "%016x" % n


class MergeTests(unittest.TestCase):
    def test_history_is_additive_across_dropped_entries(self):
        badge = lifelog.initial_state()
        for n, tag in enumerate(("AA", "BB", "CC"), 1):
            lifelog.add_generation(badge, "MET", tag, ids(n))
        first = lifelog.copy_state(badge)
        lifelog.mark_published(badge)
        badge["generations"] = badge["generations"][2:]  # badge dropped gens 1-2
        lifelog.add_generation(badge, "ORG", "GH", ids(4))
        merged = merge_published.merge([("lifelog.json", first), ("batch-1.json", badge)])
        self.assertEqual([e["gen"] for e in merged["generations"]], [1, 2, 3, 4])
        self.assertEqual((merged["current"], merged["next_gen"]), (4, 5))
        self.assertNotIn("published", merged)

    def test_deleted_after_publish_stays_and_conflicts_fail(self):
        a = lifelog.initial_state()
        lifelog.add_generation(a, "MET", "AA", ids(1))
        lifelog.add_generation(a, "MET", "BB", ids(2))
        b = lifelog.copy_state(a)
        lifelog.delete_current(b)
        merged = merge_published.merge([("a", a), ("b", b)])
        self.assertEqual([e["gen"] for e in merged["generations"]], [1, 2])
        self.assertEqual(merged["current"], 1)
        c = lifelog.copy_state(b)
        lifelog.add_generation(c, "MET", "ZZ", ids(9))
        c["generations"][-1].update(gen=2, hash=lifelog.fnv1a("2:MET:ZZ"))
        c["next_gen"], c["current"] = 3, 2
        with self.assertRaisesRegex(ValueError, "conflicts"):
            merge_published.merge([("a", a), ("c", c)])

    def test_reads_legacy_file_then_batches_in_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            published = Path(tmp) / "published"
            (published / "batches").mkdir(parents=True)
            s = lifelog.initial_state()
            lifelog.add_generation(s, "MET", "AA", ids(1))
            (published / "lifelog.json").write_text(json.dumps(s))
            lifelog.add_generation(s, "MET", "BB", ids(2))
            (published / "batches" / "batch-20261203T000000Z.json").write_text(json.dumps(s))
            names = [f.name for f in merge_published.snapshot_files(tmp)]
            self.assertEqual(names, ["lifelog.json", "batch-20261203T000000Z.json"])


if __name__ == "__main__":
    unittest.main()
