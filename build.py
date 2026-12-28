"""Rebuild the database, evaluate daily forecasts and bundle the offline report."""
import csv
import hashlib
import json
import os
import sqlite3
from datetime import date
from pathlib import Path

# Keep the small model fast on machines with many cores.
os.environ.setdefault("OMP_NUM_THREADS", "2")
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "reports"
SOURCE = ROOT / "data" / "hour.csv"
SHA256 = "e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f"
WARMUP_END = "2011-01-29"
VALID_START = "2012-04-01"
TEST_START = "2012-07-01"
INPUTS = ("hour", "month", "weekday", "holiday", "workday", "typical", "recent",
          "weekday_mean", "lag_1", "lag_7", "last_week_workday")
COLUMNS = ("day", "hour", "workday", "actual", "forecast", "weekly", "typical",
           "weather", "used_fallback")


def load_data(db, source=SOURCE):
    """Validate the bundled snapshot and let SQLite enforce row constraints."""
    if hashlib.sha256(source.read_bytes()).hexdigest() != SHA256:
        raise ValueError("This build expects the original UCI hour.csv, with CRLF line endings.")
    db.row_factory = sqlite3.Row
    db.executescript((ROOT / "sql" / "features.sql").read_text(encoding="utf-8"))
    with source.open(encoding="utf-8", newline="") as f:
        fields = ("dteday", "hr", "weekday", "holiday", "workingday", "weathersit",
                  "casual", "registered", "cnt")
        db.executemany("INSERT INTO rentals VALUES (?,?,?,?,?,?,?,?,?)",
                       ([r[k] for k in fields] for r in csv.DictReader(f)))
    audit = db.execute("SELECT MIN(day), MAX(day), COUNT(*), SUM(cnt) FROM rentals").fetchone()
    start, end, count, total = audit
    nominal = ((date.fromisoformat(end) - date.fromisoformat(start)).days + 1) * 24
    return dict(start=start, end=end, hours=count, missing=nominal - count, rentals=total)


def split(rows):
    """The first 28 calendar days supply history only."""
    train = [r for r in rows if WARMUP_END <= r["day"] < VALID_START]
    valid = [r for r in rows if VALID_START <= r["day"] < TEST_START]
    test = [r for r in rows if TEST_START <= r["day"]]
    return train, valid, test


def matrix(rows):
    # Explicit allowlist excludes actual, same-hour weather and rider subtotals.
    return np.asarray([[row[k] for k in INPUTS] for row in rows], dtype=float)


def column(rows, name):
    return np.asarray([r[name] for r in rows], dtype=float)


def predict(train, future, variant):
    """Compare predicting rental counts with predicting a multiple of usual demand."""
    def scale(rows):
        # Stabilize the ratio at hours with very few rentals.
        return column(rows, "typical") + 20 if variant == "relative" else 1

    model = HistGradientBoostingRegressor(
        loss="absolute_error", max_iter=125, max_leaf_nodes=15, learning_rate=0.07,
        min_samples_leaf=30, early_stopping=False, random_state=42,
    )
    model.fit(matrix(train), column(train, "actual") / scale(train))
    return np.maximum(0, model.predict(matrix(future)) * scale(future))


def scores(actual, forecast):
    err = np.abs(forecast - actual)
    return {"mae": round(float(err.mean()), 3),
            "rmse": round(float(np.sqrt(np.mean(err ** 2))), 3),
            "wape_pct": round(float(100 * err.sum() / actual.sum()), 3)}


def evaluate(rows):
    train, valid, test = split(rows)
    candidates = {}
    for variant in ("direct", "relative"):
        pred = predict(train, valid, variant)
        candidates[variant] = scores(column(valid, "actual"), pred)
    winner = min(candidates, key=lambda key: candidates[key]["mae"])
    # Refit the selected model once. Historical features continue to update daily.
    final_pred = predict(train + valid, test, winner).round(3)
    methods = {"weekly": column(test, "weekly_forecast").round(3),
               "typical": column(test, "typical").round(3), "forecast": final_pred}
    metrics = {k: scores(column(test, "actual"), v) for k, v in methods.items()}
    report = dict(train_n=len(train), validation_n=len(valid), test_n=len(test),
                  validation=candidates, selected=winner, test=metrics)
    points = [
        (r["day"], r["hour"], r["workday"], r["actual"], float(final_pred[i]),
         float(methods["weekly"][i]), float(methods["typical"][i]),
         r["observed_weather"], int(r["lag_7"] is None))
        for i, r in enumerate(test)
    ]
    return report, points


def bundle(report, points, commute):
    template = (ROOT / "web" / "template.html").read_text(encoding="utf-8")
    data = json.dumps({"report": report, "points": points, "commute": commute}, separators=(",", ":"),
                      allow_nan=False)
    if template.count("/*BUILD_DATA*/") != 1:
        raise ValueError("The web template must have one data placeholder")
    (ROOT / "index.html").write_text(template.replace("/*BUILD_DATA*/", data),
                                     encoding="utf-8")


def main():
    OUT.mkdir(exist_ok=True)
    db = sqlite3.connect(":memory:")
    audit = load_data(db)
    rows = db.execute("SELECT * FROM features ORDER BY day, hour").fetchall()
    report, points = evaluate(rows)
    report["source"] = audit
    report["weekly_fallbacks"] = sum(p[-1] for p in points)
    db.execute("""CREATE TABLE predictions (
        day TEXT, hour INTEGER, workday INTEGER, actual INTEGER, forecast REAL,
        weekly REAL, typical REAL, weather INTEGER, used_fallback INTEGER,
        PRIMARY KEY(day, hour))""")
    db.executemany("INSERT INTO predictions VALUES (?,?,?,?,?,?,?,?,?)", points)
    db.executescript((ROOT / "sql" / "commute.sql").read_text(encoding="utf-8"))
    results = db.execute("""SELECT * FROM commute_summary
        ORDER BY period <> 'All', hour, workday DESC, period""")
    commute = [dict(row) for row in results]
    with (OUT / "commute_comparison.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(commute[0]))
        writer.writeheader()
        writer.writerows(commute)
    db.commit()
    disk = sqlite3.connect(OUT / "rides.sqlite")
    db.backup(disk)
    disk.close()
    db.close()
    with (OUT / "hourly_predictions.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(COLUMNS)
        writer.writerows(points)
    summary = json.dumps(report, indent=2, allow_nan=False)
    (OUT / "metrics.json").write_text(summary + "\n", encoding="utf-8")
    print(summary)
    bundle(report, points, commute)


if __name__ == "__main__":
    main()
