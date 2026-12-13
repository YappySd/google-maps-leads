import pytest

from gmleads import demo
from gmleads.places import PlacesClient


@pytest.fixture
def fake():
    return demo.FakeGoogle(demo.generate_places())


@pytest.fixture
def client(fake, monkeypatch):
    monkeypatch.setattr("gmleads.places.time.sleep", lambda s: None)
    with PlacesClient(demo.DEMO_KEY, transport=fake.transport()) as c:
        yield c
