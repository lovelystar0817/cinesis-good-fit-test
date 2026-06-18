"""Geographic helpers: haversine distance and a tiny offline geocoder.

The ranking task specifies *straight-line haversine distance* from the provided
lat/long, so that is exactly what `haversine_miles` computes. Coordinates for the
driver's current location and home base are resolved with a small static lookup
table (`geocode`) rather than a live geocoding API, so the project runs offline
and deterministically. In production this would be a call to a geocoding service
(Google / Mapbox / Nominatim) — the function signature is the seam for that swap.
"""

from __future__ import annotations

import math
from typing import Optional, Tuple

# Mean Earth radius in miles (IUGG mean radius 6371.0088 km -> miles).
EARTH_RADIUS_MILES = 3958.7613

# Minimal city -> (lat, lon) table. Values for cities that also appear on the
# load board reuse the board's coordinates so every leg is computed on a
# consistent reference frame.
_CITY_COORDS = {
    "dallas, tx": (32.7767, -96.7970),
    "dallas": (32.7767, -96.7970),
    "san antonio, tx": (29.4241, -98.4936),
    "san antonio": (29.4241, -98.4936),
    "houston, tx": (29.7604, -95.3698),
    "houston": (29.7604, -95.3698),
    "austin, tx": (30.2672, -97.7431),
    "austin": (30.2672, -97.7431),
    "corpus christi, tx": (27.8006, -97.3964),
    "corpus christi": (27.8006, -97.3964),
    "laredo, tx": (27.5306, -99.4803),
    "laredo": (27.5306, -99.4803),
    "midland, tx": (31.9973, -102.0779),
    "odessa, tx": (31.8457, -102.3676),
    "mcallen, tx": (26.2034, -98.2300),
}


def haversine_miles(
    lat1: float, lon1: float, lat2: float, lon2: float
) -> float:
    """Great-circle (straight-line) distance between two points in miles."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    return EARTH_RADIUS_MILES * 2 * math.asin(math.sqrt(a))


def geocode(place: str) -> Optional[Tuple[float, float]]:
    """Resolve a free-text place name to (lat, lon), or None if unknown."""
    if not place:
        return None
    return _CITY_COORDS.get(place.strip().lower())
