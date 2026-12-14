import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


class FinOpsTest(unittest.TestCase):
    def cli(self, out, owners=EXAMPLES / "owners.csv", costs=EXAMPLES / "costs.csv"):
        return subprocess.run(
            [sys.executable, str(ROOT / "finops.py"), "--month", "2026-10", "--costs",
             str(costs), "--owners", str(owners), "--output", str(out)],
            text=True, capture_output=True, check=False
        )

    def test_exact_totals_output_isolation_and_repeatability(self):
        with tempfile.TemporaryDirectory() as tmp:
            first, second = (Path(tmp) / name for name in ("one", "two"))
            self.assertEqual(self.cli(first).returncode, 0)
            self.assertEqual(self.cli(second).returncode, 0)
            a = json.loads((first / "2026-10_sub-a.json").read_text(encoding="utf8"))
            b = json.loads((first / "2026-10_sub-b.json").read_text(encoding="utf8"))
            self.assertEqual((a["total_minor"], a["top_10_total_minor"], a["other_minor"]), (8100, 7800, 300))
            self.assertEqual((b["total_minor"], b["top_10_total_minor"], b["other_minor"]), (4200, 4200, 0))
            self.assertEqual((a["owner_alias"], b["owner_alias"]), ("team-alpha", "team-beta"))
            self.assertEqual(len(a["top_10"]), 10)
            self.assertNotIn("UniqueLabService", str(a))
            self.assertNotIn("OutsideWindow", str(a))
            self.assertNotIn("Compute", str(b))
            for file in first.iterdir():
                self.assertEqual(file.read_bytes(), (second / file.name).read_bytes())
            self.assertNotEqual(self.cli(first).returncode, 0)

    def test_missing_or_conflicting_owner_blocks_the_entire_run(self):
        for rows in ("sub-a,team-alpha\n", "sub-a,team-alpha\nsub-b,team-beta\nsub-b,team-gamma\n"):
            with self.subTest(rows=rows), tempfile.TemporaryDirectory() as tmp:
                owners, out = (Path(tmp) / name for name in ("owners.csv", "reports"))
                owners.write_text("subscription_id,owner_alias\n" + rows, encoding="utf8")
                proc = self.cli(out, owners=owners)
                self.assertEqual(proc.returncode, 2)
                self.assertIn("Missing or conflicting owners: sub-b", proc.stderr)
                self.assertFalse(out.exists())

    def test_ties_are_sorted_and_invalid_costs_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            costs, out = (Path(tmp) / name for name in ("costs.csv", "reports"))
            header = "month,subscription_id,service,cost_brl\n"
            costs.write_text(header + "2026-10,sub-a,Zeta,0.99\n2026-10,sub-a,Alpha,0.99\n", encoding="utf8")
            self.assertEqual(self.cli(out, costs=costs).returncode, 0)
            report = json.loads((out / "2026-10_sub-a.json").read_text(encoding="utf8"))
            self.assertEqual([r["service"] for r in report["top_10"]], ["Alpha", "Zeta"])
            self.assertEqual(report["total_minor"], 198)
            costs.write_text(header + "2026-10,sub-a,Bad,0.001\n", encoding="utf8")
            blocked = out.with_name("blocked")
            self.assertEqual(self.cli(blocked, costs=costs).returncode, 2)
            self.assertFalse(blocked.exists())


if __name__ == "__main__":
    unittest.main()
