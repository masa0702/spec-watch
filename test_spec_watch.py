from copy import deepcopy
from datetime import date, timedelta
import unittest
from spec_watch import assess, changes, collect, observe, page, read, specification_hash

class SpecWatchTests(unittest.TestCase):
    def setUp(self):
        self.spec = read("specification.json")
        self.cfg = read("decision.json")
        self.target = {"repository":"demo/spec-watch", "branch":"dev", "sha":"sha-a"}
        self.end = date(2026,12,10)

    def metrics(self, values, count=125):
        return [{"date":(self.end-timedelta(days=2-i)).isoformat(), "p95_ms":v,
                 "samples":count, "cohort":self.cfg["cohort"]} for i,v in enumerate(values) if v is not None]

    def report(self, partial=False, values=(280,290,300)):
        return {"target": self.target, "spec":assess(self.spec,self.target,collect(self.spec,self.target,partial)),
                "adr":observe(self.cfg,self.metrics(values),self.end), "case":"test", "notification_candidates":[]}

    def test_score_fail_skip(self):
        r=self.report(True)["spec"]
        self.assertEqual((r["total"],r["percent"]),(6,66.7))
        self.assertEqual(r["counts"],{"pass":4,"fail":1,"unverified":1,"unknown":0})

    def test_stale_sha_and_wrong_branch(self):
        for bad in ({**self.target,"sha":"sha-b"},{**self.target,"branch":"main"}):
            self.assertIsNone(assess(self.spec,self.target,collect(self.spec,bad))["percent"])

    def test_stale_spec_and_unapproved_spec(self):
        older={**self.spec,"version":"old"}
        self.assertIsNone(assess(self.spec,self.target,collect(older,self.target))["percent"])
        absent={**self.spec,"version":None}
        self.assertIsNone(assess(absent,self.target,collect(absent,self.target))["percent"])

    def test_invalid_test_evidence(self):
        evidence=collect(self.spec,self.target)
        evidence["tests"]["SEARCH-01"]="pass"
        self.assertEqual(assess(self.spec,self.target,evidence)["requirements"][0]["status"],"unknown")

    def test_adr_threshold_gap_and_sample_count(self):
        for values,n,want in [([320,340,410],125,"review"),([300]*3,125,"normal"),([320,None,410],125,"missing"),([320]*3,99,"missing"),([320,300,410],125,"watch")]:
            with self.subTest(values=values,count=n):
                self.assertEqual(observe(self.cfg,self.metrics(values,n),self.end)["status"],want)

    def test_adr_recovery_preserves_pending_through_missing(self):
        review=observe(self.cfg,self.metrics([320]*3),self.end)
        missing=observe(self.cfg,self.metrics([320,None,410]),self.end,review["tracking_state"])
        self.assertTrue(missing["review_open"])
        self.assertEqual(observe(self.cfg,self.metrics([300]*3),self.end,missing["tracking_state"])["status"],"recovered")

    def test_one_hundred_percent_and_review_at_once(self):
        r=self.report(values=(320,340,410))
        self.assertEqual((r["spec"]["percent"],r["adr"]["status"]),(100,"review"))
        h=page(r)
        self.assertIn("100.0%",h)
        self.assertIn("見直し候補",h)

    def test_no_repeated_notification_across_unchanged_state(self):
        r=self.report(True)
        self.assertEqual(changes(None,r),[])
        moved=deepcopy(r)
        moved["target"]["sha"]="sha-b"
        self.assertEqual(changes(r,moved),[])

    def test_same_percentage_different_breakage(self):
        a=self.report(True)
        b=deepcopy(a)
        b["spec"]["requirements"][0]["status"]="fail"
        b["spec"]["requirements"][1]["status"]="pass"
        self.assertEqual({x["id"] for x in changes(a,b)},{"SEARCH-01","SEARCH-02"})

    def test_spec_version_is_not_a_regression(self):
        a=self.report(True)
        b=self.report(True)
        b["spec"]["spec_hash"]=specification_hash({**self.spec, "version":"new"})
        self.assertEqual([x["state"] for x in changes(a,b)],["new_version"])

    def test_html_escapes_input(self):
        r=self.report()
        r["case"]="<script>alert(1)</script>"
        self.assertNotIn("<script>",page(r))
        self.assertIn("&lt;script&gt;",page(r))

if __name__ == "__main__":
    unittest.main()
