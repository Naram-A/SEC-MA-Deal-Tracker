"""One snapshot per run, one record per accession."""
import sqlite3
from pathlib import Path
from contextlib import closing
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

FIELDS = "filed form acquirer target deal_usd consideration breakup_usd filer sic accession source value_evidence fee_evidence".split()


def export(records, directory):
    directory = Path(directory)
    directory.mkdir(exist_ok=True, parents=True)
    book = Workbook()
    sheet = book.active
    sheet.title = "Deal candidates"
    sheet.freeze_panes = "C2"
    sheet.sheet_view.showGridLines = False
    sheet.append([k.replace("_", " ").title().replace("Usd", "USD").replace("Sic", "SIC") for k in FIELDS])
    for cell, width in zip(sheet[1], [15,13,34,34,22,20,21,38,10,26,26,55,55]):
        cell.fill = PatternFill("solid", fgColor="153453")
        cell.font = Font(color="FFFFFF", bold=True)
        sheet.column_dimensions[cell.column_letter].width = width
    sheet.row_dimensions[1].height = 24
    schema = ", ".join(k + (" REAL" if k.endswith("_usd") else " TEXT") for k in FIELDS)
    with closing(sqlite3.connect(directory / "ma_deals_output.sqlite")) as db, db:
        db.execute("BEGIN")
        db.execute("DROP TABLE IF EXISTS deals")
        db.execute(f"CREATE TABLE deals ({schema}, PRIMARY KEY(accession))")
        for record in records:
            row = [None if record[k] == "" else record[k] for k in FIELDS]
            db.execute("INSERT INTO deals VALUES (" + ",".join("?" for _ in row) + ")", row)
            sheet.append(row)
            for cell in sheet[sheet.max_row]:
                if isinstance(cell.value, str):
                    cell.data_type = "s"
                if cell.column in (5, 7):
                    cell.number_format = '"$"#,##0.00'
                if cell.column == 11 and cell.value.startswith("https://www.sec.gov/"):
                    cell.hyperlink = cell.value
                    cell.style = "Hyperlink"
                if cell.row % 2 == 0:
                    cell.fill = PatternFill("solid", fgColor="EAF4F6")
        sheet.auto_filter.ref = sheet.dimensions
        book.save(directory / "ma_deals_output.xlsx")
    return sheet.max_row - 1
