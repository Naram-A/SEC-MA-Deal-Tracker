import tempfile
import unittest
from pathlib import Path
from playwright.sync_api import sync_playwright
from exporter import export
from fee_dashboard import build


class Dashboard(unittest.TestCase):
    def test_filters_and_median(self):
        with tempfile.TemporaryDirectory() as directory, sync_playwright() as p:
            rows = [dict(filed="2025", form=form, acquirer="A", target="</script>",
                         deal_usd=100, breakup_usd=fee, consideration=None, filer="A",
                         sic="1234", accession=str(i), source="Synthetic",
                         value_evidence=None, fee_evidence=None)
                    for i, (form, fee) in enumerate([("8-K", 2), ("S-4", 6), ("8-K", None)])]
            export(rows, directory)
            path = Path(directory) / "fees.html"
            build(path.parent / "ma_deals_output.sqlite", path)
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(path.as_uri())
            self.assertEqual(page.inner_text("#median"), "4.00%")
            page.select_option("#form", "8-K")
            self.assertEqual(page.inner_text("#median"), "2.00%")
            page.check("#only")
            self.assertEqual(page.inner_text("#count"), "1")
            page.fill("#search", "missing")
            self.assertTrue(page.is_visible("#empty"))
            browser.close()
