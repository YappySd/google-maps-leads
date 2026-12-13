"""Клиент официального Google Places API (New) и Geocoding API.

Документация:
- Text Search (New): https://developers.google.com/maps/documentation/places/web-service/text-search
- Geocoding API: https://developers.google.com/maps/documentation/geocoding
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field

import httpx

from .geo import BBox

log = logging.getLogger(__name__)

PLACES_URL = "https://places.googleapis.com/v1/places:searchText"
GEOCODE_URL = "https://maps.googleapis.com/maps/api/geocode/json"

# Только те поля, которые попадают в таблицу. Чем меньше полей, тем дешевле запрос.
DEFAULT_FIELDS = (
    "places.id",
    "places.displayName",
    "places.primaryTypeDisplayName",
    "places.formattedAddress",
    "places.nationalPhoneNumber",
    "places.internationalPhoneNumber",
    "places.websiteUri",
    "places.rating",
    "places.userRatingCount",
    "places.regularOpeningHours.weekdayDescriptions",
    "places.location",
    "places.googleMapsUri",
    "places.businessStatus",
    "nextPageToken",
)

PAGE_SIZE = 20  # максимум API за один запрос
RESULT_CAP = 60  # максимум API за один поиск (3 страницы)
RETRY_STATUSES = {429, 500, 502, 503, 504}


class PlacesError(RuntimeError):
    """Ошибка API, которую нет смысла повторять (ключ, квота, параметры)."""


class BudgetExceeded(RuntimeError):
    """Достигнут лимит запросов из настроек."""


@dataclass
class SearchResult:
    places: list[dict]
    pages: int
    capped: bool  # API отдал максимум: в этой клетке, скорее всего, есть ещё


@dataclass
class PlacesClient:
    api_key: str
    language: str = "uk"
    region: str = "ua"
    max_requests: int | None = None
    retries: int = 4
    backoff: float = 1.5
    transport: httpx.BaseTransport | None = None
    timeout: float = 30.0
    requests_made: int = field(default=0, init=False)

    def __post_init__(self) -> None:
        if not self.api_key:
            raise PlacesError(
                "Нет ключа API. Укажите GOOGLE_MAPS_API_KEY в .env или запустите с --demo"
            )
        self._http = httpx.Client(transport=self.transport, timeout=self.timeout)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> PlacesClient:
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # ---------- низкий уровень ----------

    def _request(self, method: str, url: str, **kwargs) -> dict:
        if self.max_requests is not None and self.requests_made >= self.max_requests:
            raise BudgetExceeded(f"Лимит запросов исчерпан: {self.max_requests}")
        delay = self.backoff
        for attempt in range(1, self.retries + 1):
            self.requests_made += 1
            try:
                resp = self._http.request(method, url, **kwargs)
            except httpx.TransportError as exc:
                if attempt == self.retries:
                    raise PlacesError(f"Сеть недоступна: {exc}") from exc
                log.warning("Сетевая ошибка (%s), повтор через %.1f с", exc, delay)
            else:
                if resp.status_code in RETRY_STATUSES and attempt < self.retries:
                    log.warning("Ответ %s, повтор через %.1f с", resp.status_code, delay)
                elif resp.is_error:
                    raise PlacesError(_explain_error(resp))
                else:
                    return resp.json()
            time.sleep(delay)
            delay *= 2
        raise PlacesError("Не удалось получить ответ API")  # pragma: no cover

    # ---------- Places API ----------

    def search_text(
        self,
        query: str,
        bbox: BBox,
        *,
        included_type: str | None = None,
        fields: tuple[str, ...] = DEFAULT_FIELDS,
        max_pages: int = RESULT_CAP // PAGE_SIZE,
    ) -> SearchResult:
        """Ищет компании по запросу строго внутри прямоугольника, со всеми страницами."""
        body: dict = {
            "textQuery": query,
            "pageSize": PAGE_SIZE,
            "languageCode": self.language,
            "regionCode": self.region,
            "locationRestriction": {"rectangle": bbox.to_rectangle()},
        }
        if included_type:
            body["includedType"] = included_type
        headers = {
            "X-Goog-Api-Key": self.api_key,
            "X-Goog-FieldMask": ",".join(fields),
            "Content-Type": "application/json",
        }
        places: list[dict] = []
        pages = 0
        token = None
        while pages < max_pages:
            # при переходе по страницам все параметры должны совпадать с первым запросом
            payload = dict(body, pageToken=token) if token else body
            data = self._request("POST", PLACES_URL, json=payload, headers=headers)
            pages += 1
            places.extend(data.get("places", []))
            token = data.get("nextPageToken")
            if not token:
                break
        return SearchResult(places=places, pages=pages, capped=len(places) >= RESULT_CAP)

    # ---------- Geocoding API ----------

    def city_bbox(self, city: str) -> BBox:
        """Границы города (viewport) по названию."""
        data = self._request(
            "GET",
            GEOCODE_URL,
            params={"address": city, "key": self.api_key, "language": self.language},
        )
        status = data.get("status")
        if status != "OK" or not data.get("results"):
            msg = data.get("error_message") or status
            raise PlacesError(f"Не удалось найти город «{city}»: {msg}")
        vp = data["results"][0]["geometry"]["viewport"]
        return BBox(
            south=vp["southwest"]["lat"],
            west=vp["southwest"]["lng"],
            north=vp["northeast"]["lat"],
            east=vp["northeast"]["lng"],
        )


def _explain_error(resp: httpx.Response) -> str:
    try:
        err = resp.json().get("error", {})
        message = err.get("message", resp.text)
        status = err.get("status", "")
    except ValueError:
        message, status = resp.text, ""
    hints = {
        400: "проверьте параметры запроса",
        401: "ключ не принят",
        403: "ключ не принят или Places API (New) не включён в проекте Google Cloud",
        429: "превышена квота, уменьшите скорость или поднимите лимит в Google Cloud",
    }
    hint = hints.get(resp.status_code, "")
    return f"Google API {resp.status_code} {status}: {message}" + (f" ({hint})" if hint else "")
