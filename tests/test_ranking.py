"""Regression tests for extraction + ranking."""

from pathlib import Path

import pytest

from cinesis.extraction import fallback_profile
from cinesis.geo import haversine_miles
from cinesis.ranking import evaluate_load, load_board, rank_loads

ROOT = Path(__file__).resolve().parent.parent
LOADS = ROOT / "data" / "loads.csv"


@pytest.fixture
def profile():
    return fallback_profile()


@pytest.fixture
def loads():
    return load_board(LOADS)


def test_haversine_known_distance():
    # Dallas -> Houston is ~225 straight-line miles.
    d = haversine_miles(32.7767, -96.7970, 29.7604, -95.3698)
    assert 220 < d < 230


def test_top_3_identity_and_order(profile, loads):
    top3, _ = rank_loads(loads, profile, top_n=3)
    assert [e.load.load_id for e in top3] == ["L03", "L08", "L02"]


def test_top_3_rates(profile, loads):
    top3, _ = rank_loads(loads, profile, top_n=3)
    rates = [e.effective_rate_rounded for e in top3]
    assert rates == [3.098, 2.480, 2.418]


def test_van_is_filtered_on_equipment(profile, loads):
    l04 = next(l for l in loads if l.load_id == "L04")
    ev = evaluate_load(l04, profile)
    assert not ev.eligible
    assert "trailer" in ev.reason.lower()


def test_missing_destination_is_handled(profile, loads):
    l07 = next(l for l in loads if l.load_id == "L07")
    ev = evaluate_load(l07, profile)
    assert not ev.eligible
    assert "destination" in ev.reason.lower()


def test_missing_price_is_handled(profile):
    # A hotshot row with a missing price must not crash and must be ineligible.
    from cinesis.ranking import Load

    row = Load(
        load_id="LX",
        origin="Houston",
        origin_lat=29.7604,
        origin_lon=-95.3698,
        destination="Laredo",
        dest_lat=27.5306,
        dest_lon=-99.4803,
        trailer="Hotshot",
        weight=12000,
        price=None,
    )
    ev = evaluate_load(row, fallback_profile())
    assert not ev.eligible
    assert "price" in ev.reason.lower()


def test_only_three_eligible(profile, loads):
    _, all_evals = rank_loads(loads, profile)
    eligible = [e for e in all_evals if e.eligible]
    assert {e.load.load_id for e in eligible} == {"L02", "L03", "L08"}
