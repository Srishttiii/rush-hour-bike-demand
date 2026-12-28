"""Run from the repository root with python -m unittest discover -s tests."""
import csv
import json
import sqlite3
import unittest
from datetime import date, timedelta

import numpy as np

import build


class ForecastTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = sqlite3.connect(":memory:")
        cls.audit = build.load_data(cls.db)
        cls.rows = cls.db.execute("SELECT * FROM features ORDER BY day, hour").fetchall()
        cls.db.commit()

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def test_source_and_coverage(self):
        self.assertEqual(self.audit["hours"], 17379)
        self.assertEqual(self.audit["rentals"], 3292679)
        self.assertEqual(self.audit["missing"], 165)
        self.assertEqual(len(self.rows), self.audit["hours"])

    def test_split_is_chronological(self):
        train, valid, test = build.split(self.rows)
        self.assertEqual(train[0]["day"], "2011-01-29")
        self.assertLess(train[-1]["day"], valid[0]["day"])
        self.assertLess(valid[-1]["day"], test[0]["day"])
        self.assertEqual(len(test), 4376)
        self.assertEqual(test[0]["day"], "2012-07-01")
        self.assertTrue(np.isfinite(build.matrix(test)[:, 5]).all())

    def test_exact_weekly_match_despite_gaps(self):
        actual = {(r["day"], r["hour"]): r["actual"] for r in self.rows}
        for r in build.split(self.rows)[2]:
            week = date.fromisoformat(r["day"]) - timedelta(days=7)
            key = (week.isoformat(), r["hour"])
            self.assertEqual(r["lag_7"], actual.get(key))
            self.assertEqual(r["weekly_forecast"], actual.get(key, r["typical"]))

    def test_no_same_day_or_future_leakage(self):
        # Change every outcome and weather report from the forecast date on.
        # Every input to that day's forecast must stay exactly the same.
        day = "2012-09-10"
        old = [r for r in self.rows if r["day"] == day]
        self.assertEqual(len(old), 24)
        try:
            self.db.execute("""UPDATE rentals
                SET cnt=cnt+999, registered=registered+999, weather=4 WHERE day>=?""", (day,))
            new = self.db.execute("SELECT * FROM features WHERE day=? ORDER BY hour",
                                  (day,)).fetchall()
            self.assertNotEqual(old[0]["actual"], new[0]["actual"])
            np.testing.assert_allclose(build.matrix(old), build.matrix(new), equal_nan=True)
        finally:
            self.db.rollback()

    def test_rolling_window_by_hand(self):
        target = next(r for r in self.rows if r["day"] == "2012-11-05" and r["hour"] == 8)
        observed = [r["actual"] for r in self.rows if "2012-10-08" <= r["day"] < "2012-11-05"
                    and r["hour"] == 8 and r["workday"] == target["workday"]]
        self.assertAlmostEqual(sum(observed) / len(observed), target["typical"])

    def test_published_results(self):
        with (build.OUT / "hourly_predictions.csv").open(newline="") as f:
            points = list(csv.DictReader(f))
        report = json.loads((build.OUT / "metrics.json").read_text())
        self.assertEqual(len(points), report["test_n"])
        test = build.split(self.rows)[2]
        self.assertEqual([(r["day"], int(r["hour"]), int(r["actual"])) for r in points],
                         [(r["day"], r["hour"], r["actual"]) for r in test])
        for method, result in report["test"].items():
            mae = sum(abs(float(r[method]) - int(r["actual"])) for r in points) / len(points)
            self.assertAlmostEqual(mae, result["mae"], places=3)

    def test_commute_summary_against_hourly_rows(self):
        with (build.OUT / "hourly_predictions.csv").open(newline="") as f:
            hours = list(csv.DictReader(f))
        with (build.OUT / "commute_comparison.csv").open(newline="") as f:
            summaries = list(csv.DictReader(f))
        expected = {(p, h, w) for p in ["All"] + [f"2012-{m:02d}" for m in range(7, 13)]
                    for h in ("8", "17", "18") for w in ("0", "1")}
        self.assertEqual(len(summaries), 42)
        self.assertEqual({(r["period"], r["hour"], r["workday"]) for r in summaries}, expected)
        for row in summaries:
            sample = [r for r in hours if r["hour"] == row["hour"]
                      and r["workday"] == row["workday"]
                      and row["period"] in ("All", r["day"][:7])]
            n = len(sample)
            self.assertEqual(int(row["observations"]), n)
            model = [float(r["forecast"]) - int(r["actual"]) for r in sample]
            rolling = [float(r["typical"]) - int(r["actual"]) for r in sample]
            m = sum(map(abs, model)) / n
            b = sum(map(abs, rolling)) / n
            self.assertEqual(int(row["underpredictions"]), sum(x < 0 for x in model))
            checks = dict(model_mae=m, rolling_mae=b, model_bias=sum(model) / n,
                          model_advantage=b - m, mean_rentals=sum(int(r["actual"]) for r in sample) / n)
            for key, value in checks.items():
                self.assertAlmostEqual(float(row[key]), value, delta=0.000501)

    def test_commute_views_are_reproducible(self):
        # Replay the SQL on the export to avoid depending on a bundled database.
        db = sqlite3.connect(":memory:")
        db.execute("""CREATE TABLE predictions (
            day TEXT, hour INTEGER, workday INTEGER, actual INTEGER,
            forecast REAL, weekly REAL, typical REAL, weather INTEGER, used_fallback INTEGER)""")
        with (build.OUT / "hourly_predictions.csv").open(newline="") as f:
            rows = csv.reader(f)
            next(rows)
            db.executemany("INSERT INTO predictions VALUES (?,?,?,?,?,?,?,?,?)", rows)
        db.executescript((build.ROOT / "sql" / "commute.sql").read_text())
        counts = db.execute("""SELECT hour, SUM(observations) FROM commute_summary
                              WHERE period = 'All' GROUP BY hour ORDER BY hour""").fetchall()
        self.assertEqual(counts, [(8, 182), (17, 183), (18, 183)])
        with (build.OUT / "commute_comparison.csv").open(newline="") as f:
            exported = list(csv.reader(f))[1:]
        fresh = db.execute("""SELECT * FROM commute_summary
                           ORDER BY period <> 'All', hour, workday DESC, period""").fetchall()
        self.assertEqual([[str(v) for v in row] for row in fresh], exported)
        db.close()


if __name__ == "__main__":
    unittest.main()
