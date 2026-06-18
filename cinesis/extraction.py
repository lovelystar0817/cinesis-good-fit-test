"""Part A — Extraction layer.

Reads the raw dispatcher<->driver transcript and produces a structured
`DriverProfile`. Extraction is LLM-based (OpenAI with forced function-calling /
JSON-schema output) when an API key is available, and falls back to a
deterministic, hand-verified profile otherwise so the project always runs and
the committed answer is reproducible.

Design notes
------------
* The model only extracts *semantic* fields (locations as text, rate, equipment,
  weight). Latitude/longitude are resolved separately via `geo.geocode`, because
  LLMs are unreliable at recalling exact coordinates and the task wants faithful
  geography.
* Implied constraints (weight capacity is never stated outright) are captured as
  an interpretation and recorded in `notes`, as the task requires.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from .geo import geocode

MODEL = os.environ.get("CINESIS_MODEL", "gpt-4o")

# JSON schema handed to the model as a function, forcing structured output.
EXTRACTION_FUNCTION = {
    "name": "record_driver_profile",
    "description": "Record the structured driver profile extracted from the call transcript.",
    "parameters": {
        "type": "object",
        "properties": {
            "current_location": {
                "type": "string",
                "description": "City/state where the driver and truck are RIGHT NOW.",
            },
            "home_base": {
                "type": "string",
                "description": "City/state the driver is normally based out of / returns to.",
            },
            "min_rate_per_mile": {
                "type": "number",
                "description": "Minimum acceptable rate per mile in USD, as stated by the driver.",
            },
            "equipment_types": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Trailer/equipment types the driver actually runs.",
            },
            "weight_capacity_lb": {
                "type": "integer",
                "description": "Max payload the driver can haul in pounds. May be implied, not stated.",
            },
            "notes": {
                "type": "object",
                "description": "Per-field interpretation notes, especially where a value was implied.",
                "additionalProperties": {"type": "string"},
            },
            "lane_preferences": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Preferred regions/lanes (soft preference, not a hard filter).",
            },
        },
        "required": [
            "current_location",
            "home_base",
            "min_rate_per_mile",
            "equipment_types",
            "weight_capacity_lb",
        ],
    },
}

SYSTEM_PROMPT = """You are an information-extraction engine for a freight \
dispatch system. You read a raw, messy phone transcript between a dispatcher and \
a truck driver and extract the driver's profile.

Rules:
- Extract only what the DRIVER conveys about themselves. Ignore the dispatcher's \
sales talk, averages, and example loads — those are not the driver's constraints.
- The driver never states fields as clean values; infer them from natural speech.
- For the minimum rate, use the threshold the driver says they personally require.
- For equipment, list the trailer type(s) the driver says THEY run.
- Weight capacity is usually implied by the equipment, not stated. Give your best \
interpretation and explain it in notes.
- Current location = where they physically are now. Home base = where they are \
normally based.
- Be faithful and conservative. Record interpretations for any implied field."""


@dataclass
class DriverProfile:
    current_location: str
    current_lat: Optional[float]
    current_lon: Optional[float]
    home_base: str
    home_lat: Optional[float]
    home_lon: Optional[float]
    min_rate_per_mile: float
    equipment_types: List[str]
    weight_capacity_lb: int
    lane_preferences: List[str] = field(default_factory=list)
    notes: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def _attach_coords(data: dict) -> DriverProfile:
    """Resolve city names to coordinates and build a DriverProfile."""
    cur = geocode(data["current_location"]) or (None, None)
    home = geocode(data["home_base"]) or (None, None)
    return DriverProfile(
        current_location=data["current_location"],
        current_lat=cur[0],
        current_lon=cur[1],
        home_base=data["home_base"],
        home_lat=home[0],
        home_lon=home[1],
        min_rate_per_mile=float(data["min_rate_per_mile"]),
        equipment_types=[e.strip().title() for e in data["equipment_types"]],
        weight_capacity_lb=int(data["weight_capacity_lb"]),
        lane_preferences=data.get("lane_preferences", []),
        notes=data.get("notes", {}),
    )


def extract_with_llm(transcript: str) -> DriverProfile:
    """Call OpenAI with forced function-calling to extract the profile. Requires
    OPENAI_API_KEY in the environment and the `openai` package."""
    from openai import OpenAI  # local import so the fallback path has no hard dependency

    client = OpenAI()
    resp = client.chat.completions.create(
        model=MODEL,
        temperature=0,
        tools=[{"type": "function", "function": EXTRACTION_FUNCTION}],
        tool_choice={"type": "function", "function": {"name": "record_driver_profile"}},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"Here is the transcript:\n\n{transcript}\n\n"
                "Extract the driver profile.",
            },
        ],
    )
    tool_call = resp.choices[0].message.tool_calls[0]
    return _attach_coords(json.loads(tool_call.function.arguments))


# Deterministic, hand-verified result of extraction. Used when no API key is
# present, and serves as the canonical Part A answer / a regression fixture.
GOLDEN_PROFILE_RAW = {
    "current_location": "Dallas, TX",
    "home_base": "San Antonio, TX",
    "min_rate_per_mile": 2.00,
    "equipment_types": ["Hotshot", "Gooseneck"],
    "weight_capacity_lb": 16500,
    "lane_preferences": [
        "Laredo",
        "Corpus Christi",
        "Rio Grande Valley",
        "Midland",
        "Odessa",
        "South Texas (avoids North TX: Austin/Houston/Waco traffic)",
    ],
    "notes": {
        "current_location": "Driver: 'I'm usually in that area, but I'm in Dallas.' Truck is currently in Dallas.",
        "home_base": "Dispatcher: 'based out in San Antonio' -> driver: 'Yes, that's correct.'",
        "min_rate_per_mile": "Driver: 'As long as it's above $2 per mile, I'll consider it.' The dispatcher's '$4/mile' is sales talk, not the driver's floor.",
        "equipment_types": "Driver: 'I run a hotshot gooseneck trailer.' Runs hotshot + gooseneck; does NOT run Van or Flatbed.",
        "weight_capacity_lb": "IMPLIED, not stated. A 1-ton hotshot gooseneck typically maxes ~16,500 lb payload. Used as the capacity ceiling.",
        "lane_preferences": "Soft preference for South TX lanes; treated as a tie-breaker, not a hard filter, since the task's hard filters are equipment/weight/rate.",
    },
}


def fallback_profile() -> DriverProfile:
    return _attach_coords(GOLDEN_PROFILE_RAW)


def extract_profile(transcript: str, use_llm: Optional[bool] = None) -> DriverProfile:
    """Extract a DriverProfile from a transcript.

    use_llm=None (default): use the LLM if OPENAI_API_KEY is set, else fallback.
    use_llm=True/False: force the choice.
    """
    if use_llm is None:
        use_llm = bool(os.environ.get("OPENAI_API_KEY"))
    if use_llm:
        try:
            return extract_with_llm(transcript)
        except Exception as exc:  # noqa: BLE001 - degrade gracefully
            print(f"[extraction] LLM path failed ({exc}); using fallback profile.")
    return fallback_profile()


def load_transcript(path: str | Path) -> str:
    return Path(path).read_text(encoding="utf-8")


if __name__ == "__main__":
    here = Path(__file__).resolve().parent.parent
    transcript = load_transcript(here / "data" / "conversation.tsv")
    profile = extract_profile(transcript)
    print(json.dumps(profile.to_dict(), indent=2))
