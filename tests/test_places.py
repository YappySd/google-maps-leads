import json

import httpx
import pytest

from gmleads.geo import BBox
from gmleads.places import (
    DEFAULT_FIELDS,
    BudgetExceeded,
    PlacesClient,
    PlacesError,
)

CENTER_CELL = BBox(49.9718, 36.2160, 50.0132, 36.2760)


def test_request_has_key_mask_and_restriction(client, fake):
    client.search_text("стоматологія", CENTER_CELL)
    body = fake.calls[0]["body"]
    assert body["textQuery"] == "стоматологія"
    assert body["pageSize"] == 20
    assert body["languageCode"] == "uk"
    assert body["locationRestriction"]["rectangle"] == CENTER_CELL.to_rectangle()


def test_pagination_stops_at_60(client, fake):
    result = client.search_text("стоматологія", CENTER_CELL)
    assert result.pages == 3
    assert len(result.places) == 60
    assert result.capped
    # следующая страница запрашивается с теми же параметрами (иначе API вернёт 400)
    second = dict(fake.calls[1]["body"])
    assert second.pop("pageToken")
    assert second == fake.calls[0]["body"]


def test_small_cell_single_page(client):
    result = client.search_text("стоматологія", BBox(49.889, 36.096, 49.93, 36.156))
    assert result.pages == 1
    assert not result.capped


def test_only_requested_fields_returned(client):
    result = client.search_text("x", CENTER_CELL, fields=("places.id", "places.displayName"))
    assert set().union(*(p.keys() for p in result.places)) <= {"id", "displayName"}
    assert result.pages == 1  # без nextPageToken в маске нет и следующей страницы


def test_default_mask_has_paging_and_contacts():
    for f in ("nextPageToken", "places.nationalPhoneNumber", "places.websiteUri", "places.rating"):
        assert f in DEFAULT_FIELDS


def test_bad_key_gives_clear_error(fake):
    with PlacesClient("wrong", transport=fake.transport()) as c:
        with pytest.raises(PlacesError, match="403"):
            c.search_text("x", CENTER_CELL)


def test_missing_key():
    with pytest.raises(PlacesError, match="GOOGLE_MAPS_API_KEY"):
        PlacesClient("")


def test_retry_on_429(monkeypatch):
    monkeypatch.setattr("gmleads.places.time.sleep", lambda s: None)
    answers = iter(
        [httpx.Response(429), httpx.Response(503), httpx.Response(200, json={"places": []})]
    )
    with PlacesClient("k", transport=httpx.MockTransport(lambda r: next(answers))) as c:
        assert c.search_text("x", CENTER_CELL).places == []
        assert c.requests_made == 3


def test_budget_limit(client):
    client.max_requests = 2
    with pytest.raises(BudgetExceeded):
        client.search_text("стоматологія", CENTER_CELL)


def test_city_bbox(client, fake):
    area = client.city_bbox("Харків")
    assert area == fake.city_bbox
    assert fake.calls[-1]["params"]["address"] == "Харків"


def test_page_token_must_match_params(fake):
    # заглушка, как и настоящий API, не даёт сменить параметры между страницами
    transport = fake.transport()
    with httpx.Client(transport=transport) as http:
        headers = {"X-Goog-Api-Key": fake.key, "X-Goog-FieldMask": ",".join(DEFAULT_FIELDS)}
        body = {
            "textQuery": "a",
            "pageSize": 20,
            "locationRestriction": {"rectangle": CENTER_CELL.to_rectangle()},
        }
        first = http.post(
            "https://places.googleapis.com/v1/places:searchText", json=body, headers=headers
        ).json()
        changed = dict(body, textQuery="b", pageToken=first["nextPageToken"])
        resp = http.post(
            "https://places.googleapis.com/v1/places:searchText",
            content=json.dumps(changed),
            headers=headers,
        )
        assert resp.status_code == 400
