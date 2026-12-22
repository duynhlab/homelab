"""check_all.py: stale files, errors and the WARN ratchet.

Uses the committed sequence view (no Graphviz needed) as a known-good diagram
in a scratch repository root.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(SKILL)))
sys.path.insert(0, os.path.join(SKILL, "scripts"))

import check_all  # noqa: E402

FIXTURE = "docs/architecture/api/product-cache-miss"


class TestCheckAll(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.root, "docs/architecture/api"))
        for ext in (".ir.yaml", ".drawio"):
            shutil.copy(os.path.join(REPO, FIXTURE + ext), os.path.join(self.root, FIXTURE + ext))
        self.drawio = FIXTURE + ".drawio"

    def tearDown(self):
        shutil.rmtree(self.root)

    def run_main(self, *args):
        argv, sys.argv = sys.argv, ["check_all.py", "--root", self.root, *args]
        try:
            with contextlib.redirect_stdout(io.StringIO()) as out:
                code = check_all.main()
        finally:
            sys.argv = argv
        return code, out.getvalue()

    def write_baseline(self, data):
        with open(os.path.join(self.root, check_all.BASELINE), "w") as fh:
            json.dump(data, fh)

    def test_clean_diagram_passes(self):
        problems, counts = check_all.check(self.root)
        self.assertEqual(problems, [])
        self.assertEqual(counts, {self.drawio: 0})

    def test_hand_edited_drawio_is_stale(self):
        with open(os.path.join(self.root, self.drawio), "a") as fh:
            fh.write("<!-- hand edit -->")
        problems, _ = check_all.check(self.root)
        self.assertTrue(any("stale" in p for p in problems))

    def test_warnings_above_baseline_fail(self):
        real = check_all.validate.validate
        warn = {"severity": "WARN", "rule_id": "geometry.edge_crossing", "objects": [], "message": "", "fix": ""}
        check_all.validate.validate = lambda d, ir: real(d, ir) + [warn, warn]
        try:
            self.write_baseline({self.drawio: 1})
            code, out = self.run_main()
            self.assertEqual(code, 1)
            self.assertIn("baseline allows 1", out)
            self.write_baseline({self.drawio: 2})
            self.assertEqual(self.run_main()[0], 0)
        finally:
            check_all.validate.validate = real

    def test_new_diagram_needs_no_baseline_when_clean(self):
        self.write_baseline({})
        self.assertEqual(self.run_main()[0], 0)

    def test_update_writes_counts(self):
        code, _ = self.run_main("--update")
        self.assertEqual(code, 0)
        with open(os.path.join(self.root, check_all.BASELINE)) as fh:
            self.assertEqual(json.load(fh), {self.drawio: 0})


if __name__ == "__main__":
    unittest.main()
