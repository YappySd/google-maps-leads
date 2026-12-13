"""Заглушка Google API для демо и тестов.

Отвечает как настоящие Places API (New) и Geocoding API, но на вымышленных данных:
названия, телефоны и сайты сгенерированы. Номера с кодом «000» не существуют,
а сайты в зоне .example зарезервированы и никуда не ведут.

Повторяет поведение настоящего API, которое важно для сбора:
не больше 20 мест на страницу, не больше 60 на один поиск, nextPageToken,
строгий прямоугольник locationRestriction и проверка ключа и маски полей.
"""

from __future__ import annotations

import base64
import json
import math
import random
from dataclasses import dataclass

import httpx

from .geo import BBox

DEMO_KEY = "demo-key"
KHARKIV = BBox(49.8890, 36.0960, 50.0960, 36.4560)
CENTER = (49.9935, 36.2304)

STREETS = [
    "вулиця Сумська",
    "вулиця Пушкінська",
    "проспект Науки",
    "проспект Героїв Харкова",
    "вулиця Клочківська",
    "вулиця Полтавський Шлях",
    "вулиця Академіка Павлова",
    "проспект Гагаріна",
    "проспект Тракторобудівників",
    "проспект Людвіга Свободи",
    "вулиця Ярослава Мудрого",
    "вулиця Культури",
    "вулиця Валентинівська",
    "вулиця Холодногірська",
    "вулиця Різдвяна",
    "проспект Ювілейний",
    "вулиця Чернишевська",
    "вулиця Отакара Яроша",
    "вулиця Космічна",
    "вулиця Харківських Дивізій",
]
NAME_A = [
    "Смайл",
    "Перлина",
    "Сяйво",
    "Альфа",
    "Едельвейс",
    "Лагуна",
    "Оріон",
    "Арніка",
    "Віта",
    "Сапфір",
    "Магнолія",
    "Верес",
    "Ірис",
    "Династія",
    "Новодент",
    "Медея",
    "Сімейна",
    "Білий",
    "Престиж",
    "Дантист",
    "Емаль",
    "Корона",
    "Конвалія",
    "Аполлонія",
]
NAME_B = ["Дент", "Клінік", "стоматологія", "Дентал Студія", "Smile Lab", "Dental", "+"]
HOURS = [
    [
        "понеділок: 09:00–20:00",
        "вівторок: 09:00–20:00",
        "середа: 09:00–20:00",
        "четвер: 09:00–20:00",
        "пʼятниця: 09:00–20:00",
        "субота: 10:00–16:00",
        "неділя: Зачинено",
    ],
    [
        "понеділок: 08:00–21:00",
        "вівторок: 08:00–21:00",
        "середа: 08:00–21:00",
        "четвер: 08:00–21:00",
        "пʼятниця: 08:00–21:00",
        "субота: 09:00–18:00",
        "неділя: 09:00–15:00",
    ],
    [
        "понеділок: 10:00–19:00",
        "вівторок: 10:00–19:00",
        "середа: 10:00–19:00",
        "четвер: 10:00–19:00",
        "пʼятниця: 10:00–19:00",
        "субота: Зачинено",
        "неділя: Зачинено",
    ],
]
TRANSLIT = str.maketrans(
    {
        "а": "a",
        "б": "b",
        "в": "v",
        "г": "h",
        "ґ": "g",
        "д": "d",
        "е": "e",
        "є": "ie",
        "ж": "zh",
        "з": "z",
        "и": "y",
        "і": "i",
        "ї": "i",
        "й": "i",
        "к": "k",
        "л": "l",
        "м": "m",
        "н": "n",
        "о": "o",
        "п": "p",
        "р": "r",
        "с": "s",
        "т": "t",
        "у": "u",
        "ф": "f",
        "х": "kh",
        "ц": "ts",
        "ч": "ch",
        "ш": "sh",
        "щ": "shch",
        "ь": "",
        "ю": "iu",
        "я": "ia",
        "ʼ": "",
        "'": "",
    }
)


def _slug(text: str) -> str:
    s = text.lower().translate(TRANSLIT)
    return "-".join("".join(ch if ch.isalnum() else " " for ch in s).split())


def generate_places(count: int = 420, seed: int = 57) -> list[dict]:
    """Вымышленные стоматологии Харькова: плотно в центре, реже на окраинах."""
    rnd = random.Random(seed)
    places, used = [], set()
    while len(places) < count:
        # смесь: центр города + несколько районных «кустов»
        hub = rnd.choices(
            [
                CENTER,
                (50.0300, 36.3400),
                (49.9500, 36.3900),
                (49.9550, 36.1600),
                (50.0500, 36.2050),
            ],
            weights=[8, 2, 2, 1.5, 1.5],
        )[0]
        lat = rnd.gauss(hub[0], 0.018)
        lng = rnd.gauss(hub[1], 0.028)
        if not KHARKIV.contains(lat, lng):
            continue
        name = f"{rnd.choice(NAME_A)} {rnd.choice(NAME_B)}"
        if name in used:
            name = f"{name} на {rnd.choice(STREETS).split()[-1]}"
        if name in used:
            continue
        used.add(name)
        n = len(places)
        street = rnd.choice(STREETS)
        house = rnd.randint(1, 180)
        mobile = rnd.random() < 0.35
        code = rnd.choice(["67", "50", "93"]) if mobile else "57"
        tail = f"{rnd.randint(0, 99):02d} {rnd.randint(0, 99):02d}"
        place = {
            "id": "ChIJdemo" + base64.urlsafe_b64encode(n.to_bytes(4, "big")).decode().rstrip("="),
            "displayName": {"text": name, "languageCode": "uk"},
            "primaryTypeDisplayName": {"text": "Стоматолог", "languageCode": "uk"},
            "formattedAddress": f"{street}, {house}, Харків, Харківська область, Україна, "
            f"61{rnd.randint(0, 199):03d}",
            "location": {"latitude": round(lat, 7), "longitude": round(lng, 7)},
            "googleMapsUri": f"https://maps.google.com/?cid={10**18 + n * 7919}",
            "businessStatus": rnd.choices(
                ["OPERATIONAL", "CLOSED_TEMPORARILY", "CLOSED_PERMANENTLY"], weights=[94, 4, 2]
            )[0],
        }
        if rnd.random() < 0.92:
            place["nationalPhoneNumber"] = f"0{code} 000 {tail}"
            place["internationalPhoneNumber"] = f"+380 {code} 000 {tail.replace(' ', '')}"
        if rnd.random() < 0.7:
            place["websiteUri"] = f"https://{_slug(name)}.example/"
        if rnd.random() < 0.95:
            place["rating"] = round(min(5.0, max(3.2, rnd.gauss(4.6, 0.35))), 1)
            place["userRatingCount"] = int(rnd.paretovariate(1.3) * 6)
        if rnd.random() < 0.9:
            place["regularOpeningHours"] = {"weekdayDescriptions": rnd.choice(HOURS)}
        places.append(place)
    return places


def _pick_fields(place: dict, mask: list[str]) -> dict:
    out = {}
    for path in mask:
        if not path.startswith("places."):
            continue
        top = path.split(".")[1]
        if top in place:
            out[top] = place[top]
    return out


@dataclass
class FakeGoogle:
    """httpx-транспорт, который ведёт себя как Places API и Geocoding API."""

    places: list[dict]
    key: str = DEMO_KEY
    city_bbox: BBox = KHARKIV
    margin: float = 0.001  # API иногда отдаёт места чуть за границей клетки

    def __post_init__(self) -> None:
        self.calls: list[dict] = []

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    def handle(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "maps.googleapis.com":
            return self._geocode(request)
        if request.url.path.endswith("places:searchText"):
            return self._search(request)
        return httpx.Response(404, json={"error": {"message": "not found"}})

    def _geocode(self, request: httpx.Request) -> httpx.Response:
        self.calls.append({"api": "geocode", "params": dict(request.url.params)})
        if request.url.params.get("key") != self.key:
            return httpx.Response(
                200,
                json={
                    "status": "REQUEST_DENIED",
                    "results": [],
                    "error_message": "The provided API key is invalid.",
                },
            )
        b = self.city_bbox
        return httpx.Response(
            200,
            json={
                "status": "OK",
                "results": [
                    {
                        "formatted_address": "Харків, Харківська область, Україна",
                        "geometry": {
                            "viewport": {
                                "northeast": {"lat": b.north, "lng": b.east},
                                "southwest": {"lat": b.south, "lng": b.west},
                            }
                        },
                    }
                ],
            },
        )

    def _search(self, request: httpx.Request) -> httpx.Response:
        if request.headers.get("X-Goog-Api-Key") != self.key:
            return httpx.Response(
                403,
                json={
                    "error": {
                        "code": 403,
                        "status": "PERMISSION_DENIED",
                        "message": "API key not valid.",
                    }
                },
            )
        mask = request.headers.get("X-Goog-FieldMask", "")
        if not mask:
            return httpx.Response(
                400,
                json={
                    "error": {
                        "code": 400,
                        "status": "INVALID_ARGUMENT",
                        "message": "FieldMask is required.",
                    }
                },
            )
        body = json.loads(request.content)
        self.calls.append({"api": "places", "body": dict(body)})
        token = body.pop("pageToken", None)
        rect = body["locationRestriction"]["rectangle"]
        box = BBox(
            rect["low"]["latitude"] - self.margin,
            rect["low"]["longitude"] - self.margin,
            rect["high"]["latitude"] + self.margin,
            rect["high"]["longitude"] + self.margin,
        )
        c_lat, c_lng = box.center
        hits = [
            p
            for p in self.places
            if box.contains(p["location"]["latitude"], p["location"]["longitude"])
        ]
        # «релевантность»: ближе к центру клетки — выше
        hits.sort(
            key=lambda p: math.hypot(
                p["location"]["latitude"] - c_lat, p["location"]["longitude"] - c_lng
            )
        )
        hits = hits[:60]
        start = 0
        if token:
            try:
                state = json.loads(base64.urlsafe_b64decode(token))
            except ValueError:
                return httpx.Response(
                    400,
                    json={
                        "error": {"status": "INVALID_ARGUMENT", "message": "Invalid page token."}
                    },
                )
            if state["body"] != body:
                return httpx.Response(
                    400,
                    json={
                        "error": {
                            "status": "INVALID_ARGUMENT",
                            "message": "Request parameters must match the initial request.",
                        }
                    },
                )
            start = state["start"]
        size = min(int(body.get("pageSize") or 20), 20)
        page = hits[start : start + size]
        resp: dict = {"places": [_pick_fields(p, mask.split(",")) for p in page]}
        if start + size < len(hits) and "nextPageToken" in mask:
            resp["nextPageToken"] = base64.urlsafe_b64encode(
                json.dumps({"body": body, "start": start + size}).encode()
            ).decode()
        return httpx.Response(200, json=resp)
