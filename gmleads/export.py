"""Выгрузка в Excel, CSV и Google Таблицу."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .normalize import COLUMNS, Company

WIDTHS = {
    "Название": 34,
    "Категория": 18,
    "Адрес": 46,
    "Телефон": 16,
    "Телефон (межд.)": 18,
    "Сайт": 30,
    "Рейтинг": 9,
    "Отзывов": 9,
    "Часы работы": 50,
    "Статус": 12,
    "Широта": 11,
    "Долгота": 11,
    "Ссылка на Google Maps": 26,
    "Place ID": 30,
}
HEADER_FILL = PatternFill("solid", fgColor="1F3B2C")
HEADER_FONT = Font(bold=True, color="FFFFFF")


def to_frame(companies: list[Company]) -> pd.DataFrame:
    return pd.DataFrame([c.row() for c in companies], columns=list(COLUMNS.values()))


def save_csv(companies: list[Company], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    # UTF-8 с BOM и «;» — так файл сразу открывается в Excel с кириллицей
    to_frame(companies).to_csv(path, index=False, sep=";", encoding="utf-8-sig")
    return path


def save_excel(companies: list[Company], path: Path, summary: dict[str, object]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    df = to_frame(companies)
    with pd.ExcelWriter(path, engine="openpyxl") as xl:
        df.to_excel(xl, sheet_name="Компании", index=False)
        pd.DataFrame(list(summary.items()), columns=["Параметр", "Значение"]).to_excel(
            xl, sheet_name="Сводка", index=False
        )
        ws = xl.sheets["Компании"]
        for col_idx, title in enumerate(df.columns, start=1):
            letter = get_column_letter(col_idx)
            ws.column_dimensions[letter].width = WIDTHS.get(title, 14)
            cell = ws.cell(row=1, column=col_idx)
            cell.fill, cell.font = HEADER_FILL, HEADER_FONT
            cell.alignment = Alignment(vertical="center")
        ws.freeze_panes = "B2"
        ws.auto_filter.ref = ws.dimensions
        link_cols = [
            i + 1 for i, t in enumerate(df.columns) if t in ("Сайт", "Ссылка на Google Maps")
        ]
        rating_col = list(df.columns).index("Рейтинг") + 1
        for row in range(2, ws.max_row + 1):
            for col in link_cols:
                cell = ws.cell(row=row, column=col)
                if cell.value:
                    cell.hyperlink = cell.value
                    cell.font = Font(color="1A5FB4", underline="single")
            ws.cell(row=row, column=rating_col).number_format = "0.0"
        s = xl.sheets["Сводка"]
        s.column_dimensions["A"].width = 32
        s.column_dimensions["B"].width = 60
        for cell in s[1]:
            cell.fill, cell.font = HEADER_FILL, HEADER_FONT
    return path


def save_google_sheet(
    companies: list[Company],
    spreadsheet_id: str,
    worksheet: str,
    credentials_file: str | Path,
    client=None,
) -> str:
    """Записывает таблицу на лист Google Таблицы (лист создаётся или очищается).

    Нужен сервисный аккаунт Google: его email добавляется в доступ к таблице как редактор.
    """
    import gspread

    if client is None:
        client = gspread.service_account(filename=str(credentials_file))
    book = client.open_by_key(spreadsheet_id)
    df = to_frame(companies).astype(object).where(lambda d: d.notna(), "")
    try:
        ws = book.worksheet(worksheet)
        ws.clear()
    except gspread.WorksheetNotFound:
        ws = book.add_worksheet(title=worksheet, rows=len(df) + 10, cols=len(df.columns))
    ws.update([list(df.columns)] + df.values.tolist(), value_input_option="USER_ENTERED")
    ws.freeze(rows=1)
    return f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}"


def default_name(query: str) -> str:
    slug = "".join(ch if ch.isalnum() else "-" for ch in query.lower()).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    return f"{slug or 'leads'}-{datetime.now():%Y%m%d-%H%M}"
