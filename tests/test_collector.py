from gmleads import demo
from gmleads.collector import Collector, Filters
from gmleads.normalize import phone_digits, to_company


def test_collects_everything_with_split(client):
    companies, stats = Collector(client, "стоматологія", cell_km=5).run(demo.KHARKIV)
    places = demo.generate_places()
    working = [p for p in places if p["businessStatus"] == "OPERATIONAL"]
    assert stats.cells_split >= 1  # центр плотный, клетку пришлось делить
    assert len(companies) == len(working)  # ничего не потеряли из-за лимита 60
    assert len({c.place_id for c in companies}) == len(companies)  # без дублей
    assert stats.duplicates > 0
    assert stats.filtered_out == len(places) - len(working)


def test_without_split_loses_companies(client):
    companies, stats = Collector(client, "стоматологія", cell_km=5, max_depth=0).run(demo.KHARKIV)
    assert stats.cells_left_capped >= 1
    assert len(companies) < 390


def test_sorted_by_rating_then_reviews(client):
    companies, _ = Collector(client, "x", cell_km=10).run(demo.KHARKIV)
    keys = [(-(c.rating or 0), -c.reviews) for c in companies]
    assert keys == sorted(keys)


def test_filters(client):
    companies, _ = Collector(
        client, "x", filters=Filters(min_rating=4.5, min_reviews=10, require_phone=True)
    ).run(demo.KHARKIV)
    assert companies
    assert all(c.rating >= 4.5 and c.reviews >= 10 and c.phone for c in companies)


def test_budget_keeps_partial_result(client):
    client.max_requests = 5
    companies, stats = Collector(client, "x").run(demo.KHARKIV)
    assert stats.stopped_by_budget
    assert 0 < len(companies) < 100


def test_duplicate_by_phone_and_name(client, fake):
    twin = dict(fake.places[0], id="ChIJdemo-twin")
    twin["location"] = {"latitude": 50.08, "longitude": 36.44}
    twin["nationalPhoneNumber"] = (
        "+380 " + fake.places[0].get("nationalPhoneNumber", "57 000 11 22")[1:]
    )
    fake.places.append(twin)
    ids = {c.place_id for c in Collector(client, "x", cell_km=10).run(demo.KHARKIV)[0]}
    assert {"ChIJdemo-twin", fake.places[0]["id"]} <= ids  # по умолчанию филиалы остаются
    merged = Collector(client, "x", cell_km=10, merge_branches=True).run(demo.KHARKIV)[0]
    ids = {c.place_id for c in merged}
    assert len({"ChIJdemo-twin", fake.places[0]["id"]} & ids) == 1


def test_to_company_mapping():
    c = to_company(
        {
            "id": "abc",
            "displayName": {"text": "Дент"},
            "formattedAddress": "вул. Сумська, 1",
            "nationalPhoneNumber": "057 000 11 22",
            "rating": 4.8,
            "userRatingCount": 31,
            "regularOpeningHours": {"weekdayDescriptions": ["пн: 9–18", "вт: 9–18"]},
            "location": {"latitude": 50.0, "longitude": 36.2},
            "businessStatus": "OPERATIONAL",
        }
    )
    assert c.name == "Дент" and c.reviews == 31 and c.status == "работает"
    assert c.hours == "пн: 9–18; вт: 9–18"
    assert c.website == "" and c.lat == 50.0


def test_phone_digits():
    assert phone_digits("057 000 11 22") == phone_digits("+380 57 000 1122") == "570001122"
