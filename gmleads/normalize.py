"""Ответ API → плоская строка таблицы."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

STATUS_RU = {
    "OPERATIONAL": "работает",
    "CLOSED_TEMPORARILY": "временно закрыто",
    "CLOSED_PERMANENTLY": "закрыто навсегда",
}

COLUMNS = {
    "name": "Название",
    "category": "Категория",
    "address": "Адрес",
    "phone": "Телефон",
    "phone_intl": "Телефон (межд.)",
    "website": "Сайт",
    "rating": "Рейтинг",
    "reviews": "Отзывов",
    "hours": "Часы работы",
    "status": "Статус",
    "lat": "Широта",
    "lng": "Долгота",
    "maps_url": "Ссылка на Google Maps",
    "place_id": "Place ID",
}


@dataclass
class Company:
    place_id: str
    name: str
    category: str
    address: str
    phone: str
    phone_intl: str
    website: str
    rating: float | None
    reviews: int
    hours: str
    status: str
    lat: float | None
    lng: float | None
    maps_url: str

    def row(self) -> dict:
        data = asdict(self)
        return {title: data[key] for key, title in COLUMNS.items()}


def to_company(place: dict) -> Company:
    loc = place.get("location") or {}
    hours = (place.get("regularOpeningHours") or {}).get("weekdayDescriptions") or []
    return Company(
        place_id=place.get("id", ""),
        name=(place.get("displayName") or {}).get("text", ""),
        category=(place.get("primaryTypeDisplayName") or {}).get("text", ""),
        address=place.get("formattedAddress", ""),
        phone=place.get("nationalPhoneNumber", ""),
        phone_intl=place.get("internationalPhoneNumber", ""),
        website=place.get("websiteUri", ""),
        rating=place.get("rating"),
        reviews=int(place.get("userRatingCount") or 0),
        hours="; ".join(hours),
        status=STATUS_RU.get(place.get("businessStatus", ""), place.get("businessStatus", "")),
        lat=loc.get("latitude"),
        lng=loc.get("longitude"),
        maps_url=place.get("googleMapsUri", ""),
    )


def phone_digits(phone: str) -> str:
    """Последние 9 цифр номера: так «057 …» и «+380 57 …» совпадают."""
    digits = re.sub(r"\D", "", phone or "")
    return digits[-9:] if len(digits) >= 9 else digits


def name_key(name: str) -> str:
    return re.sub(r"[^\w]+", "", (name or "").lower())
