"""Пример выгрузки и картинки для README из настоящего демо-прогона.

    python tools/render_docs.py

Запускает сбор на заглушке Google API (как `python -m gmleads --demo`), сохраняет
examples/*.xlsx и *.csv и рисует docs/run.png (лог), docs/table.png (таблица)
и docs/grid.png (сетка поиска на карте).
"""

from __future__ import annotations

import io
import sys
from contextlib import redirect_stdout
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gmleads import demo  # noqa: E402
from gmleads.cli import main  # noqa: E402
from gmleads.collector import Collector  # noqa: E402
from gmleads.places import PlacesClient  # noqa: E402

FONT_DIRS = ["/usr/share/fonts", "C:/Windows/Fonts", "/Library/Fonts"]


def font(names: list[str], size: int) -> ImageFont.FreeTypeFont:
    for d in FONT_DIRS:
        for path in Path(d).rglob("*.ttf") if Path(d).exists() else []:
            if path.name in names:
                return ImageFont.truetype(str(path), size)
    return ImageFont.load_default(size)


MONO = ["DejaVuSansMono.ttf", "consola.ttf", "Menlo.ttc"]
MONO_B = ["DejaVuSansMono-Bold.ttf", "consolab.ttf"]
SHEET = ["Carlito-Regular.ttf", "calibri.ttf", "DejaVuSans.ttf"]
SHEET_B = ["Carlito-Bold.ttf", "calibrib.ttf", "DejaVuSans-Bold.ttf"]


def run_demo() -> list[str]:
    out = io.StringIO()
    with redirect_stdout(out):
        code = main(
            [
                "--demo",
                "--config",
                "none.toml",
                "--out",
                str(ROOT / "examples"),
                "--name",
                "stomatologiya-kharkiv-demo",
            ]
        )
    assert code == 0, out.getvalue()
    return out.getvalue().splitlines()


def render_log(lines: list[str]) -> None:
    cells = [i for i, s in enumerate(lines) if "] " in s and "клетка" in s]
    keep = set(range(cells[0])) | set(cells[:4])
    keep |= {i for i in cells if "лимит" in s_(lines, i) or "  клетка" in s_(lines, i)}
    keep |= set(range(cells[-1] + 1, len(lines)))
    shown, skipped = [], 0
    for i, line in enumerate(lines):
        if i in keep:
            if skipped:
                shown.append(f"         … ещё {skipped} клеток …")
                skipped = 0
            shown.append(line.replace(str(ROOT) + "/", ""))
        else:
            skipped += 1
    shown.insert(0, "$ python -m gmleads --demo")
    f, fb = font(MONO, 21), font(MONO_B, 21)
    pad, lh = 34, 31
    w = int(max(f.getlength(s) for s in shown)) + pad * 2
    h = 46 + pad + lh * len(shown) + pad
    img = Image.new("RGB", (w, h), "#16181d")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w, 40], fill="#23262e")
    for k, c in enumerate(["#ff5f57", "#febc2e", "#28c840"]):
        d.ellipse([18 + k * 26, 13, 32 + k * 26, 27], fill=c)
    d.text((w / 2, 20), "gmleads — демо-прогон", font=font(MONO, 17), fill="#8b93a7", anchor="mm")
    y = 46 + pad - 8
    for s in shown:
        color, ff = "#d7dae0", f
        if s.startswith("$"):
            color, ff = "#7ee2a8", fb
        elif "лимит" in s:
            color = "#f5c86b"
        elif s.startswith("  →"):
            color = "#7cc4ff"
        elif "Готово" in s or s.startswith("  Компаний"):
            color, ff = "#ffffff", fb
        elif "…" in s:
            color = "#6c7385"
        d.text((pad, y), s, font=ff, fill=color)
        y += lh
    img.save(ROOT / "docs/run.png", optimize=True)


def s_(lines: list[str], i: int) -> str:
    return lines[i]


def render_table() -> None:
    import pandas as pd

    df = pd.read_excel(ROOT / "examples/stomatologiya-kharkiv-demo.xlsx", sheet_name="Компании")
    cols = ["Название", "Адрес", "Телефон", "Сайт", "Рейтинг", "Отзывов", "Часы работы"]
    widths = [250, 380, 150, 290, 82, 82, 300]
    rows = df[cols].head(14).fillna("")
    f, fb = font(SHEET, 19), font(SHEET_B, 19)
    rh, head_w = 34, 46
    w, h = head_w + sum(widths), rh * (len(rows) + 2) + 6
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)
    # строка букв колонок, как в Excel
    d.rectangle([0, 0, w, rh], fill="#f3f3f3")
    x = head_w
    for k, cw in enumerate(widths):
        d.text((x + cw / 2, rh / 2), "ABCDEFG"[k], font=f, fill="#555", anchor="mm")
        d.line([x, 0, x, h], fill="#d4d4d4")
        x += cw
    d.rectangle([head_w, rh, w, rh * 2], fill="#1f3b2c")
    for r in range(len(rows) + 2):
        y = rh * r
        d.line([0, y, w, y], fill="#d4d4d4")
        if r >= 1:
            d.text((head_w / 2, y + rh / 2), str(r), font=f, fill="#555", anchor="mm")
    x = head_w
    for title, cw in zip(cols, widths, strict=True):
        d.text((x + 8, rh + rh / 2), title, font=fb, fill="white", anchor="lm")
        for r, value in enumerate(rows[title].tolist()):
            text = f"{value:.1f}" if title == "Рейтинг" and value != "" else str(value)
            if title == "Отзывов" and value != "":
                text = str(int(value))
            color = "#1a5fb4" if title == "Сайт" else "#222"
            while f.getlength(text) > cw - 14 and len(text) > 3:
                text = text[:-2] + "…" if not text.endswith("…") else text[:-2] + "…"
            anchor_x = x + cw - 8 if title in ("Рейтинг", "Отзывов") else x + 8
            d.text(
                (anchor_x, rh * (r + 2) + rh / 2),
                text,
                font=f,
                fill=color,
                anchor="rm" if title in ("Рейтинг", "Отзывов") else "lm",
            )
        x += cw
    img.save(ROOT / "docs/table.png", optimize=True)


def render_grid() -> None:
    fake = demo.FakeGoogle(demo.generate_places())
    with PlacesClient(demo.DEMO_KEY, transport=fake.transport()) as client:
        companies, stats = Collector(client, "стоматологія", cell_km=5).run(demo.KHARKIV)
    area = demo.KHARKIV
    scale = 36  # пикселей на км
    pad, legend = 40, 230
    w = int(area.width_km * scale) + pad * 2
    h = int(area.height_km * scale) + pad * 2 + legend

    def xy(lat: float, lng: float) -> tuple[float, float]:
        x = pad + (lng - area.west) / (area.east - area.west) * (w - pad * 2)
        y = pad + (area.north - lat) / (area.north - area.south) * (h - legend - pad * 2)
        return x, y

    img = Image.new("RGB", (w, h), "#f6f3ec")
    d = ImageDraw.Draw(img)
    for c in companies:
        x, y = xy(c.lat, c.lng)
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill="#c8553d")
    labels, capped = [], []
    for cell, depth, found in stats.searched_cells:
        x0, y1 = xy(cell.south, cell.west)
        x1, y0 = xy(cell.north, cell.east)
        color = "#2b6f5b" if depth == 0 else "#1d4ed8"
        if found >= 60:
            capped.append([x0 - 3, y0 - 3, x1 + 3, y1 + 3])
            continue  # её цифру закрывают клетки второго уровня
        d.rectangle([x0, y0, x1, y1], outline=color, width=2 if depth == 0 else 3)
        labels.append(((x0 + x1) / 2, (y0 + y1) / 2, str(found), color, depth))
    for rect in capped:
        d.rectangle(rect, outline="#d18f00", width=6)
    for x, y, text, color, depth in labels:
        ft = font(SHEET_B, 22 - 3 * depth)
        tw = ft.getlength(text)
        d.rounded_rectangle(
            [x - tw / 2 - 8, y - 15, x + tw / 2 + 8, y + 15],
            radius=8,
            fill="#ffffff",
            outline=color,
            width=2,
        )
        d.text((x, y), text, font=ft, fill=color, anchor="mm")
    ly = h - legend + 30
    f, fb = font(SHEET, 22), font(SHEET_B, 26)
    d.text(
        (pad, ly), "Как скрипт обходит город (демо, Харків, 26 × 23 км)", font=fb, fill="#1d1d1b"
    )
    items = [
        ("box", "#2b6f5b", "клетка 5 × 5 км, цифра — сколько мест вернул API"),
        ("box", "#d18f00", "API отдал максимум 60: клетка делится на 4"),
        ("box", "#1d4ed8", "клетки второго уровня"),
        (
            "dot",
            "#c8553d",
            f"компания ({len(companies)} в таблице, {stats.requests} поисковых запросов)",
        ),
    ]
    for k, (kind, color, text) in enumerate(items):
        y = ly + 48 + k * 38
        if kind == "box":
            d.rectangle([pad, y - 11, pad + 26, y + 11], outline=color, width=4)
        else:
            d.ellipse([pad + 7, y - 6, pad + 19, y + 6], fill=color)
        d.text((pad + 42, y), text, font=f, fill="#333", anchor="lm")
    img.save(ROOT / "docs/grid.png", optimize=True)


if __name__ == "__main__":
    (ROOT / "docs").mkdir(exist_ok=True)
    log_lines = run_demo()
    render_log(log_lines)
    render_table()
    render_grid()
    print("docs/run.png, docs/table.png, docs/grid.png, examples/ — готово")
