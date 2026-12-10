import unittest
from copy import deepcopy

from spec_drift import change_kind, compare, description_hash, newly_mismatched, probe_values


class SpecDriftTests(unittest.TestCase):
    def setUp(self):
        self.good = {"SEARCH-01": True, "SEARCH-02": True, "SEARCH-03": True,
                     "SEARCH-04": True, "SEARCH-05": True,
                     "SEARCH-06": ["Amber atlas", "Comet atlas"]}
        self.spec = {"requirements": [
            {"id": key, "test": key, "expected": expected, "expect": key,
             "expect_digest": description_hash(key)}
            for key, expected in self.good.items()
        ]}


    def test_code_only(self):
        self.assertEqual(change_kind(["demo_app.py"]), "code_only")
        rows = compare(self.spec, dict(self.good, **{"SEARCH-02": False}))
        self.assertEqual([r["id"] for r in newly_mismatched([], rows)], ["SEARCH-02"])

    def test_spec_only(self):
        self.assertEqual(change_kind(["specification.json"]), "spec_only")
        self.spec["requirements"][-1]["expected"] = ["Zebra atlas"]
        rows = compare(self.spec, self.good)
        self.assertEqual([r["id"] for r in newly_mismatched([], rows)], ["SEARCH-06"])

    def test_both_with_match_and_mismatch(self):
        self.assertEqual(change_kind(["demo_app.py", "specification.json"]), "both")
        self.spec["requirements"][-1]["expected"] = ["Zebra atlas"]
        rows = compare(self.spec, dict(self.good, **{"SEARCH-06": ["Zebra atlas"]}))
        self.assertEqual(newly_mismatched([], rows), [])
        rows = compare(self.spec, dict(self.good, **{"SEARCH-06": ["Blue atlas"]}))
        self.assertEqual([r["id"] for r in newly_mismatched([], rows)], ["SEARCH-06"])

    def test_repeat_stays_silent_and_new_actual_is_distinct(self):
        self.spec["requirements"][-1]["expected"] = ["Zebra atlas"]
        rows = compare(self.spec, self.good)
        f = newly_mismatched([], rows)[0]["fingerprint"]
        self.assertEqual(newly_mismatched([f], rows), [])
        other = compare(self.spec, dict(self.good, **{"SEARCH-06": ["Blue atlas"]}))
        self.assertEqual(len(newly_mismatched([f], other)), 1)

    def test_missing_or_prose_only_spec_is_unverified(self):
        self.spec["requirements"][0]["expect"] = "a changed prose requirement"
        values = deepcopy(self.good)
        del values["SEARCH-02"]
        rows = compare(self.spec, values)
        self.assertEqual([r["status"] for r in rows[:2]], ["unverified", "unverified"])
        self.assertEqual(newly_mismatched([], rows), [])

    def test_metadata_only_and_missing_base(self):
        self.assertEqual(change_kind(["README.md", "test_spec_drift.py"]), "neither")
        self.assertEqual(change_kind(None), "unverified")

    def test_real_fictional_probes_are_well_typed(self):
        self.assertEqual(set(probe_values()), set(self.good))
