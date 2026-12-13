import gspread
import pandas as pd
from openpyxl import load_workbook

from gmleads import demo
from gmleads.collector import Collector
from gmleads.export import save_csv, save_excel, save_google_sheet


def _companies(client):
    return Collector(client, "x", cell_km=10).run(demo.KHARKIV)[0]


def test_excel(client, tmp_path):
    companies = _companies(client)
    path = save_excel(companies, tmp_path / "a.xlsx", {"Запрос": "x", "Компаний": len(companies)})
    df = pd.read_excel(path, sheet_name="Компании")
    assert len(df) == len(companies)
    assert list(df.columns[:4]) == ["Название", "Категория", "Адрес", "Телефон"]
    ws = load_workbook(path)["Компании"]
    assert ws.freeze_panes == "B2" and ws.auto_filter.ref
    site_col = [c.value for c in ws[1]].index("Сайт") + 1
    linked = [ws.cell(r, site_col) for r in range(2, ws.max_row + 1) if ws.cell(r, site_col).value]
    assert linked and all(c.hyperlink is not None for c in linked)
    assert pd.read_excel(path, sheet_name="Сводка").iloc[1, 1] == len(companies)


def test_csv_opens_in_excel(client, tmp_path):
    path = save_csv(_companies(client), tmp_path / "a.csv")
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")  # BOM для кириллицы в Excel
    assert "Название;Категория;Адрес" in raw.decode("utf-8-sig").splitlines()[0]


class FakeSheet:
    def __init__(self):
        self.data = None
        self.frozen = None

    def clear(self):
        self.data = []

    def update(self, values, value_input_option=None):
        self.data = values

    def freeze(self, rows):
        self.frozen = rows


class FakeBook:
    def __init__(self):
        self.sheets = {}

    def worksheet(self, title):
        if title not in self.sheets:
            raise gspread.WorksheetNotFound(title)
        return self.sheets[title]

    def add_worksheet(self, title, rows, cols):
        self.sheets[title] = FakeSheet()
        return self.sheets[title]


class FakeGspread:
    def __init__(self):
        self.book = FakeBook()

    def open_by_key(self, key):
        assert key == "SHEET"
        return self.book


def test_google_sheet(client):
    companies = _companies(client)
    gs = FakeGspread()
    url = save_google_sheet(companies, "SHEET", "Компании", "unused.json", client=gs)
    sheet = gs.book.sheets["Компании"]
    assert url.endswith("/SHEET")
    assert sheet.data[0][0] == "Название"
    assert len(sheet.data) == len(companies) + 1
    assert all(v is not None and v == v for row in sheet.data for v in row)  # без NaN
    save_google_sheet(companies[:3], "SHEET", "Компании", "unused.json", client=gs)
    assert len(sheet.data) == 4  # второй запуск перезаписывает лист
