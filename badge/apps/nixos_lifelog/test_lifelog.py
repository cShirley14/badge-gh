import unittest

import lifelog


class LifelogTests(unittest.TestCase):
    def test_rollback_branch_and_collect(self):
        state = lifelog.initial_state()
        first = lifelog.add_generation(state, "ORG", "GH")
        second = lifelog.add_generation(state, "MET", "SM")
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

    def test_linear_gc_unroots_ancestors_and_explains_rollback(self):
        state = lifelog.initial_state()
        for tag in ("AA", "BB", "CC"):
            lifelog.add_generation(state, "MET", tag)
        self.assertEqual(lifelog.gc_summary(state), (2, 0))
        self.assertIsNone(lifelog.rollback_problem(state, 1))
        self.assertEqual(lifelog.collect(state), [])
        self.assertEqual(lifelog.gc_summary(state), (0, 0))
        self.assertEqual(lifelog.rollback_problem(state, 1), "GEN 01 IS NO LONGER A ROOT")
        lifelog.validate(state)
    def test_rollback_to_current_is_refused(self):
        state = lifelog.initial_state()
        lifelog.add_generation(state, "MET", "AA")
        lifelog.add_generation(state, "MET", "BB")
        self.assertEqual(lifelog.rollback_problem(state, 2), "ALREADY ON GEN 02 - PICK ANOTHER")
        lifelog.switch_generation(state, 1)
        self.assertEqual(lifelog.gc_summary(state), (1, 1))
    def test_person_tags_take_two_initials_and_legacy_three_still_load(self):
        state = lifelog.initial_state()
        self.assertEqual(lifelog.new_tag_max("MET"), 2)
        lifelog.add_generation(state, "MET", "AB")
        with self.assertRaises(ValueError):
            lifelog.add_generation(state, "MET", "ABC")
        lifelog.add_generation(state, "ORG", "GHB")
        lifelog.add_generation(state, "SES", "AIM304")
        legacy = {"gen": 9, "parent": state["current"], "prefix": "MET", "tag": "SAM",
                  "hash": lifelog.fnv1a("9:MET:SAM"), "root": True}
        state["generations"].append(legacy)
        state["current"], state["next_gen"] = 9, 10
        lifelog.validate(state)
    def test_delete_current_after_gc_keeps_ancestors(self):
        # The user's case: 3 linear gens, already collected, delete gen 3, keep 1 and 2.
        state = lifelog.initial_state()
        for tag in ("AA", "BB", "CC"):
            lifelog.add_generation(state, "MET", tag)
        lifelog.collect(state)
        self.assertEqual(lifelog.gc_summary(state), (0, 0))
        self.assertIsNone(lifelog.delete_current_problem(state))
        self.assertEqual(lifelog.delete_current(state), 3)
        self.assertEqual([e["gen"] for e in state["generations"]], [1, 2])
        self.assertEqual(state["current"], 2)
        self.assertTrue(state["generations"][1]["root"])
        lifelog.validate(state)
        self.assertEqual(lifelog.add_generation(state, "MET", "DD")["gen"], 4)
    def test_delete_current_refuses_with_children_and_empties_last(self):
        state = lifelog.initial_state()
        lifelog.add_generation(state, "MET", "AA")
        lifelog.add_generation(state, "MET", "BB")
        lifelog.switch_generation(state, 1)
        self.assertEqual(lifelog.delete_current_problem(state), "GEN 01 HAS NEWER ENTRIES")
        with self.assertRaises(ValueError):
            lifelog.delete_current(state)
        single = lifelog.initial_state()
        lifelog.add_generation(single, "MET", "AA")
        lifelog.delete_current(single)
        self.assertEqual((single["generations"], single["current"]), ([], None))
        lifelog.validate(single)
        self.assertEqual(lifelog.delete_current_problem(single), "NO GENERATIONS YET")
    def test_capacity_blocks_until_published_then_makes_room(self):
        state = lifelog.initial_state()
        for i in range(lifelog.CAPACITY):
            lifelog.add_generation(state, "MET", "A" + lifelog.ALPHABET[i % 36])
        self.assertEqual(lifelog.unpublished_count(state), lifelog.CAPACITY)
        with self.assertRaises(ValueError):
            lifelog.add_generation(state, "MET", "ZZ")
        lifelog.mark_published(state)
        self.assertEqual((lifelog.published_upto(state), lifelog.unpublished_count(state)),
                         (lifelog.CAPACITY, 0))
        entry = lifelog.add_generation(state, "MET", "ZZ")
        self.assertEqual(len(state["generations"]), lifelog.CAPACITY)
        self.assertNotIn(1, [e["gen"] for e in state["generations"]])  # oldest dropped
        self.assertEqual(entry["parent"], lifelog.CAPACITY)
        lifelog.validate(state)
        copy = lifelog.copy_state(state)
        self.assertEqual(copy["published"], lifelog.CAPACITY)
        lifelog.validate(copy)
    def test_dropped_parent_is_allowed_only_if_published(self):
        state = lifelog.initial_state()
        lifelog.add_generation(state, "MET", "AA")
        lifelog.add_generation(state, "MET", "BB")
        state["generations"] = state["generations"][1:]  # gen 1 dropped, parent of gen 2
        with self.assertRaises(ValueError):
            lifelog.validate(state)
        state["published"] = 1
        lifelog.validate(state)
        self.assertEqual(lifelog.gc_preview(state), [])
        self.assertEqual(lifelog.delete_current_problem(state), "GEN 01 IS ONLY ON GITHUB")
        state["published"] = 5
        with self.assertRaises(ValueError):
            lifelog.validate(state)  # marker must be below next_gen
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
