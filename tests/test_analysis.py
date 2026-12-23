import tempfile
import unittest
from pathlib import Path

from pricesummary.analysis import analyze, daily_changes, load_csv, max_drawdown, moving_average, write_svg

DATA = Path(__file__).resolve().parent.parent / "data"


class CalcTests(unittest.TestCase):
    def test_daily_changes(self):
        got = daily_changes([100, 110, 99])
        self.assertIsNone(got[0])
        self.assertAlmostEqual(got[1], 10.0)
        self.assertAlmostEqual(got[2], -10.0)

    def test_moving_average(self):
        self.assertEqual(moving_average([1, 2, 3, 4], 2), [None, 1.5, 2.5, 3.5])
        self.assertEqual(moving_average([1, 2], 5), [None, None])

    def test_max_drawdown(self):
        dd, hi, lo = max_drawdown([10, 12, 9, 11, 6, 8])
        self.assertAlmostEqual(dd, -50.0)
        self.assertEqual((hi, lo), (1, 4))

    def test_drawdown_when_always_rising(self):
        self.assertEqual(max_drawdown([1, 2, 3])[0], 0.0)


class CsvTests(unittest.TestCase):
    def write(self, text):
        tmp = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
        tmp.write(text)
        tmp.close()
        return tmp.name

    def test_sorts_by_date(self):
        path = self.write("date,close\n2026-01-03,3\n2026-01-02,2\n")
        rows = load_csv(path)
        self.assertEqual([r["date"] for r in rows], ["2026-01-02", "2026-01-03"])

    def test_missing_column(self):
        path = self.write("date,open\n2026-01-02,2\n")
        with self.assertRaises(ValueError):
            load_csv(path)

    def test_bad_number(self):
        path = self.write("date,close\n2026-01-02,abc\n")
        with self.assertRaises(ValueError):
            load_csv(path)

    def test_duplicate_date(self):
        path = self.write("date,close\n2026-01-02,1\n2026-01-02,2\n")
        with self.assertRaises(ValueError):
            load_csv(path)


class RealDataTests(unittest.TestCase):
    def test_sample_files(self):
        for code in ("600519", "000001"):
            rows = load_csv(DATA / f"{code}.csv")
            self.assertEqual(len(rows), 43)
            res = analyze(rows)
            self.assertLessEqual(res["drawdown"], 0)
            self.assertEqual(res["up"] + res["down"] + res["flat"], 42)

    def test_svg_written(self):
        rows = load_csv(DATA / "600519.csv")
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "c.svg"
            write_svg(out, "贵州茅台", analyze(rows))
            text = out.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("<svg"))
            self.assertIn("MA20", text)


if __name__ == "__main__":
    unittest.main()
