"""Print the analysis queries with Python's built-in SQLite driver."""
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    path = ROOT / "reports" / "rides.sqlite"
    if not path.exists():
        raise SystemExit("Run python build.py first to generate reports/rides.sqlite.")
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    statement = ""
    for line in (ROOT / "sql" / "analysis.sql").read_text(encoding="utf-8").splitlines():
        if line.startswith("--"):
            print(line[2:].strip())
            continue
        statement += line + "\n"
        if sqlite3.complete_statement(statement):
            result = db.execute(statement)
            header = [field[0] for field in result.description]
            rows = [header] + [[str(value) for value in row] for row in result]
            widths = [max(map(len, col)) for col in zip(*rows)]
            for row in rows:
                print("  ".join(cell.ljust(w) for cell, w in zip(row, widths)))
            print()
            statement = ""
    db.close()


if __name__ == "__main__":
    main()
