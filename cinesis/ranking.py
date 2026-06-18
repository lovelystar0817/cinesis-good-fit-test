"""Part B — Rank & match.

Given the extracted `DriverProfile` and the load board, returns the top-N
*eligible* loads ranked by effective rate per mile:

    effective rate/mile = price / (deadhead_to_origin + loaded_miles + deadhead_home)

where every leg is a straight-line haversine distance:
    deadhead_to_origin = current location  -> load origin
    loaded_miles       = load origin       -> load destination
    deadhead_home      = load destination  -> home base

Eligibility (filter BEFORE ranking):
    1. trailer type is one the driver runs
    2. load weight <= driver capacity
    3. row is complete enough to evaluate (has price + destination coords)
    4. effective rate/mile >= driver's stated minimum

The highest *listed* price is deliberately not the selection criterion: a load
can be the highest-paying on the board and still be ineligible.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from .extraction import DriverProfile
from .geo import haversine_miles

MISSING_TOKENS = {"", "missing", "n/a", "na", "none", "null", "-"}


def _to_float(value: str) -> Optional[float]:
    if value is None:
        return None
    if value.strip().lower() in MISSING_TOKENS:
        return None
    try:
        return float(value.replace(",", "").replace("$", "").strip())
    except ValueError:
        return None


@dataclass
class Load:
    load_id: str
    origin: str
    origin_lat: Optional[float]
    origin_lon: Optional[float]
    destination: str
    dest_lat: Optional[float]
    dest_lon: Optional[float]
    trailer: str
    weight: Optional[float]
    price: Optional[float]

    @classmethod
    def from_row(cls, row: dict) -> "Load":
        return cls(
            load_id=row["Load ID"].strip(),
            origin=row["Origin"].strip(),
            origin_lat=_to_float(row["Origin Lat"]),
            origin_lon=_to_float(row["Origin Lon"]),
            destination=row["Destination"].strip(),
            dest_lat=_to_float(row["Dest Lat"]),
            dest_lon=_to_float(row["Dest Lon"]),
            trailer=row["Trailer"].strip(),
            weight=_to_float(row["Weight"]),
            price=_to_float(row["Price ($)"]),
        )


@dataclass
class Evaluation:
    load: Load
    eligible: bool
    reason: str
    deadhead_to_origin: Optional[float] = None
    loaded_miles: Optional[float] = None
    deadhead_home: Optional[float] = None
    total_miles: Optional[float] = None
    effective_rate: Optional[float] = None

    @property
    def effective_rate_rounded(self) -> Optional[float]:
        return None if self.effective_rate is None else round(self.effective_rate, 3)


def load_board(path: str | Path) -> List[Load]:
    with open(path, newline="", encoding="utf-8") as fh:
        return [Load.from_row(row) for row in csv.DictReader(fh)]


def evaluate_load(load: Load, profile: DriverProfile) -> Evaluation:
    """Apply the eligibility filter, then compute the effective rate."""
    runs = {e.lower() for e in profile.equipment_types}

    # 1. Equipment filter.
    if load.trailer.lower() not in runs:
        return Evaluation(load, False, f"trailer '{load.trailer}' not run by driver")

    # 2. Weight filter.
    if load.weight is None:
        return Evaluation(load, False, "missing weight")
    if load.weight > profile.weight_capacity_lb:
        return Evaluation(
            load,
            False,
            f"weight {load.weight:.0f} lb > capacity {profile.weight_capacity_lb} lb",
        )

    # 3. Data completeness — need price and destination coords to evaluate.
    if load.price is None:
        return Evaluation(load, False, "missing price — cannot compute rate")
    if load.dest_lat is None or load.dest_lon is None:
        return Evaluation(load, False, "missing destination — cannot compute miles")
    if load.origin_lat is None or load.origin_lon is None:
        return Evaluation(load, False, "missing origin coordinates")

    # Compute the three legs.
    deadhead_to_origin = haversine_miles(
        profile.current_lat, profile.current_lon, load.origin_lat, load.origin_lon
    )
    loaded_miles = haversine_miles(
        load.origin_lat, load.origin_lon, load.dest_lat, load.dest_lon
    )
    deadhead_home = haversine_miles(
        load.dest_lat, load.dest_lon, profile.home_lat, profile.home_lon
    )
    total = deadhead_to_origin + loaded_miles + deadhead_home
    if total <= 0:
        return Evaluation(load, False, "degenerate total mileage")

    effective_rate = load.price / total

    ev = Evaluation(
        load=load,
        eligible=True,
        reason="eligible",
        deadhead_to_origin=deadhead_to_origin,
        loaded_miles=loaded_miles,
        deadhead_home=deadhead_home,
        total_miles=total,
        effective_rate=effective_rate,
    )

    # 4. Minimum-rate filter (computed on effective rate/mile).
    if effective_rate < profile.min_rate_per_mile:
        ev.eligible = False
        ev.reason = (
            f"effective rate ${effective_rate:.3f}/mi "
            f"< minimum ${profile.min_rate_per_mile:.2f}/mi"
        )
    return ev


def rank_loads(
    loads: List[Load], profile: DriverProfile, top_n: int = 3
) -> tuple[List[Evaluation], List[Evaluation]]:
    """Return (top_n eligible evaluations sorted desc by effective rate,
    all evaluations) for transparency/debugging."""
    evaluations = [evaluate_load(load, profile) for load in loads]
    eligible = [e for e in evaluations if e.eligible]
    eligible.sort(key=lambda e: e.effective_rate, reverse=True)
    return eligible[:top_n], evaluations
