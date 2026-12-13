"""Обход города сеткой: клетки, где API упёрся в лимит 60, делятся на 4 части."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field

from .geo import BBox
from .normalize import Company, name_key, phone_digits, to_company
from .places import BudgetExceeded, PlacesClient

log = logging.getLogger(__name__)


@dataclass
class Filters:
    min_rating: float | None = None
    min_reviews: int = 0
    only_operational: bool = True
    require_phone: bool = False

    def accept(self, c: Company) -> bool:
        if self.only_operational and c.status not in ("работает", ""):
            return False
        if self.min_rating is not None and (c.rating or 0) < self.min_rating:
            return False
        if c.reviews < self.min_reviews:
            return False
        if self.require_phone and not c.phone:
            return False
        return True


@dataclass
class Stats:
    cells_planned: int = 0
    cells_searched: int = 0
    cells_split: int = 0
    cells_left_capped: int = 0
    found_raw: int = 0
    duplicates: int = 0
    filtered_out: int = 0
    requests: int = 0
    stopped_by_budget: bool = False
    searched_cells: list[tuple[BBox, int, int]] = field(
        default_factory=list
    )  # клетка, глубина, найдено


@dataclass
class Collector:
    client: PlacesClient
    query: str
    cell_km: float = 5.0
    max_depth: int = 3
    included_type: str | None = None
    filters: Filters = field(default_factory=Filters)
    merge_branches: bool = False  # филиалы с тем же названием и телефоном — одной строкой
    on_progress: Callable[[str], None] | None = None

    def run(self, area: BBox) -> tuple[list[Company], Stats]:
        stats = Stats()
        by_id: dict[str, Company] = {}
        seen_alt: dict[tuple[str, str], str] = {}
        queue: list[tuple[BBox, int]] = [(cell, 0) for cell in area.grid(self.cell_km)]
        stats.cells_planned = len(queue)
        self._say(f"Сетка: {len(queue)} клеток по ~{self.cell_km:g} км")

        try:
            while queue:
                cell, depth = queue.pop(0)
                result = self.client.search_text(self.query, cell, included_type=self.included_type)
                stats.cells_searched += 1
                stats.found_raw += len(result.places)
                stats.searched_cells.append((cell, depth, len(result.places)))
                new = 0
                for place in result.places:
                    company = to_company(place)
                    if not area.contains(company.lat or 0, company.lng or 0):
                        continue  # за границей города
                    alt = (name_key(company.name), phone_digits(company.phone))
                    if company.place_id in by_id or (
                        self.merge_branches and alt[1] and alt in seen_alt
                    ):
                        stats.duplicates += 1
                        continue
                    by_id[company.place_id] = company
                    if alt[1]:
                        seen_alt[alt] = company.place_id
                    new += 1
                note = ""
                if result.capped:
                    if depth < self.max_depth:
                        queue.extend((q, depth + 1) for q in cell.quarters())
                        stats.cells_split += 1
                        note = " → упёрлись в лимит 60, делим клетку на 4"
                    else:
                        stats.cells_left_capped += 1
                        note = " → лимит 60, глубже не делим (max_depth)"
                self._say(
                    f"[{stats.cells_searched:>2}] {'  ' * depth}клетка {cell.label()}: "
                    f"найдено {len(result.places)}, новых {new}{note}"
                )
        except BudgetExceeded as exc:
            stats.stopped_by_budget = True
            self._say(f"Остановка: {exc}. Собранное сохраняется.")

        companies = []
        for c in by_id.values():
            if self.filters.accept(c):
                companies.append(c)
            else:
                stats.filtered_out += 1
        companies.sort(key=lambda c: (-(c.rating or 0), -c.reviews, c.name))
        stats.requests = self.client.requests_made
        return companies, stats

    def _say(self, text: str) -> None:
        log.info(text)
        if self.on_progress:
            self.on_progress(text)
