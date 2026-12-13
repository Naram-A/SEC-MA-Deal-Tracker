"""Render a local, read-only view of a tracker snapshot. No web server required."""
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path


def build(database, output):
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        data = [dict(row) for row in db.execute(
            "SELECT filed, form, acquirer, target, deal_usd, breakup_usd, "
            "consideration, source, accession FROM deals ORDER BY deal_usd DESC")]
    template = Path(__file__).with_name("dashboard.html").read_text(encoding="utf8")
    payload = json.dumps(data, allow_nan=False).replace("<", r"\u003c")
    output.write_text(template.replace("/*DATA*/[]", payload), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--output", type=Path, default=Path("fees.html"))
    args = parser.parse_args()
    if args.output.suffix.lower() != ".html":
        parser.error("Choose an .html output file")
    build(args.database, args.output)
