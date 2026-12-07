"""Check report.py adds trials of one ref together.
Run: docker run --rm -v "$PWD:/w" -w /w dstack-junior python -m unittest evals/junior/test_report.py
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import report


def cell(root, label, case, passes):
    d = os.path.join(root, label, case)
    os.makedirs(d)
    checks = [{"id": f"c{i}", "row": "I1", "kind": "exec", "desc": "d", "pass": p} for i, p in enumerate(passes)]
    with open(os.path.join(d, "grade.json"), "w") as f:
        json.dump({"checks": checks}, f)
    with open(os.path.join(d, "session.json"), "w") as f:
        json.dump({"skills_invoked": ["de-mode"] if label.endswith(".t2") else [], "de_mode": label.endswith(".t2")}, f)


class TrialsTest(unittest.TestCase):
    def test_split_label(self):
        self.assertEqual(report.split_label("after-b"), ("after-b", 1))
        self.assertEqual(report.split_label("after-b.t3"), ("after-b", 3))

    def test_trials_are_pooled_per_ref(self):
        with tempfile.TemporaryDirectory() as root:
            cell(root, "main", "dup", [True, False])
            cell(root, "main.t2", "dup", [True, True])
            cell(root, "main.t3", "dup", [False, False])
            cells = report.load(root)
            trials = cells[("dup", "main")]
            self.assertEqual([t for t, _, _ in trials], [1, 2, 3])
            self.assertEqual(report.frac(report.pooled(trials)), "3/6")
            self.assertEqual(len({r for _, r in cells}), 1)


if __name__ == "__main__":
    unittest.main()
