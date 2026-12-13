"""Настройки: config.toml + .env + аргументы командной строки."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Settings:
    query: str = ""
    city: str = ""
    bbox: str = ""
    included_type: str = ""
    language: str = "uk"
    region: str = "ua"
    cell_km: float = 5.0
    max_depth: int = 3
    min_rating: float = 0.0
    min_reviews: int = 0
    only_operational: bool = True
    require_phone: bool = False
    merge_branches: bool = False
    max_requests: int = 500
    output_dir: str = "output"
    excel: bool = True
    csv: bool = True
    spreadsheet_id: str = ""
    worksheet: str = "Компании"
    credentials: str = "credentials/service_account.json"
    api_key: str = field(default="", repr=False)

    @classmethod
    def load(cls, path: str | Path | None) -> Settings:
        s = cls()
        if path and Path(path).exists():
            with open(path, "rb") as f:
                data = tomllib.load(f)
            sections = {
                "search": ["query", "city", "bbox", "included_type", "language", "region"],
                "grid": ["cell_km", "max_depth"],
                "filters": [
                    "min_rating",
                    "min_reviews",
                    "only_operational",
                    "require_phone",
                    "merge_branches",
                ],
                "limits": ["max_requests"],
                "output": ["excel", "csv"],
                "google_sheets": ["spreadsheet_id", "worksheet", "credentials"],
            }
            for section, keys in sections.items():
                for key in keys:
                    if key in data.get(section, {}):
                        setattr(s, key, data[section][key])
            if "dir" in data.get("output", {}):
                s.output_dir = data["output"]["dir"]
        s.api_key = os.getenv("GOOGLE_MAPS_API_KEY", "")
        s.spreadsheet_id = os.getenv("GOOGLE_SHEET_ID", s.spreadsheet_id)
        return s
