"""Командная строка: python -m gmleads «стоматологія» --city Харків."""

from __future__ import annotations

import argparse
import logging
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from . import demo
from .collector import Collector, Filters
from .config import Settings
from .export import default_name, save_csv, save_excel, save_google_sheet
from .geo import BBox
from .places import PlacesClient, PlacesError


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m gmleads",
        description="База компаний из Google Maps по городу и категории (Places API).",
    )
    p.add_argument("query", nargs="?", help="что искать, например «стоматологія»")
    p.add_argument(
        "--config", default="config.toml", help="файл настроек (по умолчанию config.toml)"
    )
    p.add_argument("--city", help="город, например «Харків»")
    p.add_argument("--bbox", help="вместо города: юг,запад,север,восток")
    p.add_argument("--type", dest="included_type", help="строгий тип Google, например dentist")
    p.add_argument("--cell-km", type=float, help="размер клетки сетки, км")
    p.add_argument("--max-depth", type=int, help="сколько раз можно делить плотную клетку")
    p.add_argument("--min-rating", type=float, help="только с рейтингом не ниже")
    p.add_argument("--min-reviews", type=int, help="только с числом отзывов не меньше")
    p.add_argument("--with-closed", action="store_true", help="оставить закрытые компании")
    p.add_argument("--require-phone", action="store_true", help="только с телефоном")
    p.add_argument(
        "--merge-branches",
        action="store_true",
        help="филиалы с одним названием и телефоном — одной строкой",
    )
    p.add_argument("--max-requests", type=int, help="лимит запросов к API за запуск")
    p.add_argument("--out", help="папка для файлов (по умолчанию output)")
    p.add_argument("--name", help="имя файлов без расширения")
    p.add_argument("--no-csv", action="store_true", help="не сохранять CSV")
    p.add_argument("--sheet", help="ID Google Таблицы, куда записать результат")
    p.add_argument("--demo", action="store_true", help="демо без ключа: вымышленные данные")
    p.add_argument("-q", "--quiet", action="store_true", help="не печатать ход по клеткам")
    return p


def apply_args(s: Settings, a: argparse.Namespace) -> Settings:
    pairs = {
        "query": a.query,
        "city": a.city,
        "bbox": a.bbox,
        "included_type": a.included_type,
        "cell_km": a.cell_km,
        "max_depth": a.max_depth,
        "min_rating": a.min_rating,
        "min_reviews": a.min_reviews,
        "max_requests": a.max_requests,
        "output_dir": a.out,
        "spreadsheet_id": a.sheet,
    }
    for key, value in pairs.items():
        if value is not None:
            setattr(s, key, value)
    if a.with_closed:
        s.only_operational = False
    if a.require_phone:
        s.require_phone = True
    if a.no_csv:
        s.csv = False
    return s


def main(argv: list[str] | None = None, *, transport=None) -> int:
    load_dotenv()
    args = build_parser().parse_args(argv)
    s = apply_args(Settings.load(args.config), args)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    t0 = time.monotonic()

    def say(text: str) -> None:
        print(f"{datetime.now():%H:%M:%S} {text}", flush=True)

    if args.demo:
        s.api_key = demo.DEMO_KEY
        s.query = s.query or "стоматологія"
        s.city = s.city or "Харків"
        if transport is None:
            transport = demo.FakeGoogle(demo.generate_places()).transport()
        say("ДЕМО: заглушка Google API, данные вымышленные")
    if not s.query:
        print(
            "Укажите, что искать: python -m gmleads «стоматологія» --city Харків", file=sys.stderr
        )
        return 2
    if not (s.city or s.bbox):
        print("Укажите город (--city) или границы (--bbox)", file=sys.stderr)
        return 2

    try:
        with PlacesClient(
            s.api_key,
            language=s.language,
            region=s.region,
            max_requests=s.max_requests,
            transport=transport,
        ) as client:
            if s.bbox:
                area = BBox.parse(s.bbox)
                where = f"область {area.label()}"
            else:
                area = client.city_bbox(s.city)
                where = s.city
            say(f"Запрос «{s.query}», {where}: {area.width_km:.0f} × {area.height_km:.0f} км")
            collector = Collector(
                client,
                s.query,
                cell_km=s.cell_km,
                max_depth=s.max_depth,
                included_type=s.included_type or None,
                filters=Filters(
                    min_rating=s.min_rating or None,
                    min_reviews=s.min_reviews,
                    only_operational=s.only_operational,
                    require_phone=s.require_phone,
                ),
                merge_branches=args.merge_branches or s.merge_branches,
                on_progress=None if args.quiet else say,
            )
            companies, stats = collector.run(area)
    except PlacesError as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 1

    summary = {
        "Запрос": s.query,
        "Город / область": where,
        "Дата выгрузки": f"{datetime.now():%d.%m.%Y %H:%M}",
        "Режим": "демо (вымышленные данные)" if args.demo else "Google Places API",
        "Компаний в таблице": len(companies),
        "С телефоном": sum(1 for c in companies if c.phone),
        "С сайтом": sum(1 for c in companies if c.website),
        "Дубликатов убрано": stats.duplicates,
        "Отсеяно фильтрами": stats.filtered_out,
        "Клеток проверено": stats.cells_searched,
        "Клеток поделено": stats.cells_split,
        "Запросов к API": stats.requests,
        "Остановлено по лимиту": "да" if stats.stopped_by_budget else "нет",
    }
    out = Path(s.output_dir)
    name = args.name or default_name(f"{s.query} {s.city}")
    files = []
    if s.excel:
        files.append(save_excel(companies, out / f"{name}.xlsx", summary))
    if s.csv:
        files.append(save_csv(companies, out / f"{name}.csv"))
    if s.spreadsheet_id:
        try:
            url = save_google_sheet(companies, s.spreadsheet_id, s.worksheet, s.credentials)
            files.append(url)
        except Exception as exc:  # таблица не должна ронять уже собранные данные
            say(f"Google Таблица не обновлена: {exc}. Файлы сохранены.")

    say("Готово.")
    width = max(len(k) for k in summary)
    for key, value in summary.items():
        print(f"  {key:<{width}}  {value}")
    for f in files:
        print(f"  → {f}")
    print(f"  Время: {time.monotonic() - t0:.1f} с")
    return 0
