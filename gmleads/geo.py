"""Прямоугольники на карте и разбиение города на сетку."""

from __future__ import annotations

import math
from dataclasses import dataclass

KM_PER_DEG_LAT = 110.574
KM_PER_DEG_LNG_EQUATOR = 111.320


@dataclass(frozen=True)
class BBox:
    """Прямоугольник: юго-западный и северо-восточный углы."""

    south: float
    west: float
    north: float
    east: float

    def __post_init__(self) -> None:
        if not (-90 <= self.south < self.north <= 90):
            raise ValueError(f"Неверные широты: {self.south} .. {self.north}")
        if not (-180 <= self.west < self.east <= 180):
            raise ValueError(f"Неверные долготы: {self.west} .. {self.east}")

    @classmethod
    def parse(cls, text: str) -> BBox:
        """Из строки «юг,запад,север,восток», например «49.88,36.10,50.10,36.45»."""
        parts = [float(p) for p in text.replace(" ", "").split(",")]
        if len(parts) != 4:
            raise ValueError("Нужно 4 числа: юг,запад,север,восток")
        return cls(*parts)

    @property
    def center(self) -> tuple[float, float]:
        return (self.south + self.north) / 2, (self.west + self.east) / 2

    @property
    def height_km(self) -> float:
        return (self.north - self.south) * KM_PER_DEG_LAT

    @property
    def width_km(self) -> float:
        lat = math.radians(self.center[0])
        return (self.east - self.west) * KM_PER_DEG_LNG_EQUATOR * math.cos(lat)

    def contains(self, lat: float, lng: float) -> bool:
        return self.south <= lat <= self.north and self.west <= lng <= self.east

    def to_rectangle(self) -> dict:
        """Формат `locationRestriction.rectangle` для Places API."""
        return {
            "low": {"latitude": self.south, "longitude": self.west},
            "high": {"latitude": self.north, "longitude": self.east},
        }

    def quarters(self) -> list[BBox]:
        """Делит прямоугольник на 4 равные части."""
        mid_lat, mid_lng = self.center
        return [
            BBox(self.south, self.west, mid_lat, mid_lng),
            BBox(self.south, mid_lng, mid_lat, self.east),
            BBox(mid_lat, self.west, self.north, mid_lng),
            BBox(mid_lat, mid_lng, self.north, self.east),
        ]

    def grid(self, cell_km: float) -> list[BBox]:
        """Режет прямоугольник на клетки примерно cell_km × cell_km."""
        if cell_km <= 0:
            raise ValueError("Размер клетки должен быть больше нуля")
        rows = max(1, math.ceil(self.height_km / cell_km))
        cols = max(1, math.ceil(self.width_km / cell_km))
        d_lat = (self.north - self.south) / rows
        d_lng = (self.east - self.west) / cols
        cells = []
        for r in range(rows):
            for c in range(cols):
                south = self.south + r * d_lat
                west = self.west + c * d_lng
                # последняя строка и колонка заканчиваются ровно на границе
                north = self.north if r == rows - 1 else south + d_lat
                east = self.east if c == cols - 1 else west + d_lng
                cells.append(BBox(south, west, north, east))
        return cells

    def label(self) -> str:
        return f"{self.south:.4f},{self.west:.4f} – {self.north:.4f},{self.east:.4f}"
