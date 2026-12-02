import unittest

import lifelog


class LifelogTests(unittest.TestCase):
    def test_rollback_branch_and_collect(self):
        state = lifelog.initial_state()
        first = lifelog.add_generation(state, "ORG", "GH")
        second = lifelog.add_generation(state, "MET", "SAM")
        lifelog.switch_generation(state, first["gen"])
        third = lifelog.add_generation(state, "SES", "AIM304")

        self.assertEqual(third["parent"], first["gen"])
        self.assertEqual(lifelog.gc_preview(state), [second["gen"]])
        self.assertEqual(lifelog.collect(state), [second["gen"]])
        self.assertEqual([entry["gen"] for entry in state["generations"]], [1, 3])
        self.assertFalse(state["generations"][0]["root"])
        self.assertTrue(state["generations"][1]["root"])
        lifelog.validate(state)
        with self.assertRaises(ValueError):
            lifelog.switch_generation(state, first["gen"])
        self.assertEqual(lifelog.add_generation(state, "SWG", "OK")["gen"], 4)

    def test_tags_and_corrupt_state(self):
        state = lifelog.initial_state()
        for prefix, tag in [("MET", "A"), ("ORG", "TOOLONG"), ("SES", "HELLO!!")]:
            with self.assertRaises(ValueError):
                lifelog.add_generation(state, prefix, tag)
        entry = lifelog.add_generation(state, "MET", "GH")
        entry["hash"] = "not-a-hash"
        with self.assertRaises(ValueError):
            lifelog.validate(state)

    def test_copy_does_not_change_saved_state(self):
        state = lifelog.initial_state()
        lifelog.add_generation(state, "ORG", "GH")
        candidate = lifelog.copy_state(state)
        lifelog.add_generation(candidate, "MET", "OK")
        self.assertEqual(len(state["generations"]), 1)
        self.assertEqual(state["current"], 1)

    def test_encounter_ids_and_legacy_entries(self):
        state = lifelog.initial_state()
        lifelog.add_generation(state, "MET", "GH")
        entry = lifelog.add_generation(state, "MET", "OK", "0123456789abcdef")
        lifelog.validate(state)
        self.assertEqual(lifelog.encounter_url(entry),
                         "https://cshirley14.github.io/badge-gh/#1.0123456789abcdef.2.MET.OK")
        lifelog.add_generation(state, "SES", "NIX", "0123456789abcdef")
        with self.assertRaises(ValueError):
            lifelog.validate(state)


if __name__ == "__main__":
    unittest.main()
