import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from datetime import datetime
from openpyxl import load_workbook
from main import screen, ROOT
from scraper import filings, SEC
from extractor import extract
from exporter import export


class Tracker(unittest.TestCase):
    def setUp(self):
        samples = json.loads((ROOT / "samples.json").read_text())
        self.rows = [(r, r.pop("text")) for r in samples]

    def test_terms(self):
        expected = [
            ("Apex Systems Inc.", "Birch Software Inc.", 2400000000, "Cash", 72000000),
            ("Harbor Bio Corp.", "Vale Labs Inc.", 810000000, "Stock", None),
            ("Lake Energy LLC", "Ridge Oil Inc.", 325000000, "Cash + Stock", 9750000)]
        for (_, text), want in zip(self.rows, expected):
            self.assertEqual(tuple(extract(text).values())[:5], want)

    def test_per_share(self):
        self.assertIsNone(extract("Purchase price of $47.50 per share.")["deal_usd"])

    def test_reverse(self):
        self.assertIsNone(extract("Reverse termination fee of $30 million")["breakup_usd"])

    def test_filters(self):
        self.assertEqual(len(list(screen(self.rows, ["TENDER OFFER"], 325000000))), 1)
        self.assertEqual(len(list(screen(self.rows, [], 900000000))), 1)

    def test_exports(self):
        with tempfile.TemporaryDirectory() as d:
            records = list(screen(self.rows, [], 0))
            export(records, d)
            export(records, d)
            book = load_workbook(Path(d) / "ma_deals_output.xlsx")
            db = sqlite3.connect(Path(d) / "ma_deals_output.sqlite")
            self.assertEqual(list(book.active.values)[1:], db.execute("SELECT * FROM deals").fetchall())
            db.close()
            book.close()

    def test_contact(self):
        with self.assertRaises(ValueError):
            SEC("anonymous")

    @patch("scraper.datetime")
    def test_index_to_text(self, clock):
        clock.now.return_value = datetime(2025, 2, 3)
        client = Mock()
        client.get.side_effect = [
            b"1|A|8-K|2025-02-03|edgar/data/1/a.txt\n1|A|8-K|2025-02-03|edgar/data/1/b.txt",
            json.dumps({"sic": "7372", "filings": {"recent": {
                "accessionNumber": ["a", "b"], "items": ["2.02", "1.01,9.01"],
                "primaryDocument": ["skip.htm", "deal.htm"]}}}),
            b"<html><body>Merger <b>agreement</b></body></html>"]
        rows = list(filings(client, 1, ("737",)))
        self.assertEqual(rows[0][1], "Merger agreement")
        self.assertEqual(rows[0][0]["accession"], "b")
        self.assertEqual(client.get.call_count, 3)
