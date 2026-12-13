import pytest

from gmleads.geo import BBox

AREA = BBox(49.889, 36.096, 50.096, 36.456)


def test_grid_covers_area_without_gaps():
    cells = AREA.grid(5)
    assert len(cells) == 30  # 26 × 23 км → 6 × 5 клеток
    assert min(c.south for c in cells) == AREA.south
    assert max(c.north for c in cells) == AREA.north
    assert min(c.west for c in cells) == AREA.west
    assert max(c.east for c in cells) == AREA.east
    area_sum = sum((c.north - c.south) * (c.east - c.west) for c in cells)
    assert area_sum == pytest.approx((AREA.north - AREA.south) * (AREA.east - AREA.west))


def test_quarters_share_center():
    qs = AREA.quarters()
    lat, lng = AREA.center
    assert len(qs) == 4
    assert {q.north for q in qs[:2]} == {lat}
    assert {q.west for q in qs[1::2]} == {lng}


def test_size_in_km():
    assert AREA.height_km == pytest.approx(22.9, abs=0.2)
    assert AREA.width_km == pytest.approx(25.8, abs=0.3)


def test_parse_and_validation():
    assert BBox.parse("49.889, 36.096, 50.096, 36.456") == AREA
    with pytest.raises(ValueError):
        BBox.parse("1,2,3")
    with pytest.raises(ValueError):
        BBox(50, 36, 49, 37)


def test_rectangle_format():
    assert AREA.to_rectangle() == {
        "low": {"latitude": 49.889, "longitude": 36.096},
        "high": {"latitude": 50.096, "longitude": 36.456},
    }
