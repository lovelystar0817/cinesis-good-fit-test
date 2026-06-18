"""End-to-end runner: extract the driver profile (Part A) and rank loads (Part B).

Usage:
    python run.py            # uses LLM if OPENAI_API_KEY is set, else fallback
    python run.py --no-llm   # force the deterministic fallback profile

Writes machine-readable results to outputs/ and prints a human summary.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from cinesis.extraction import extract_profile, load_transcript
from cinesis.ranking import load_board, rank_loads

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUT = ROOT / "outputs"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--no-llm", action="store_true", help="force the deterministic fallback profile"
    )
    args = parser.parse_args()

    OUT.mkdir(exist_ok=True)

    # --- Part A: extraction ---
    transcript = load_transcript(DATA / "conversation.tsv")
    profile = extract_profile(transcript, use_llm=False if args.no_llm else None)
    (OUT / "part_a_profile.json").write_text(
        json.dumps(profile.to_dict(), indent=2), encoding="utf-8"
    )

    # --- Part B: rank & match ---
    loads = load_board(DATA / "loads.csv")
    top3, all_evals = rank_loads(loads, profile, top_n=3)

    part_b = {
        "top_3": [
            {
                "rank": i + 1,
                "load_id": e.load.load_id,
                "effective_rate_per_mile": e.effective_rate_rounded,
                "lane": f"{e.load.origin} -> {e.load.destination}",
                "price": e.load.price,
                "deadhead_to_origin_mi": round(e.deadhead_to_origin, 1),
                "loaded_mi": round(e.loaded_miles, 1),
                "deadhead_home_mi": round(e.deadhead_home, 1),
                "total_mi": round(e.total_miles, 1),
            }
            for i, e in enumerate(top3)
        ],
        "all_evaluations": [
            {
                "load_id": e.load.load_id,
                "eligible": e.eligible,
                "reason": e.reason,
                "effective_rate_per_mile": e.effective_rate_rounded,
            }
            for e in all_evals
        ],
    }
    (OUT / "part_b_top3.json").write_text(
        json.dumps(part_b, indent=2), encoding="utf-8"
    )

    # --- Human summary ---
    print("=" * 64)
    print("PART A — Driver Profile")
    print("=" * 64)
    p = profile.to_dict()
    for key in [
        "current_location",
        "current_lat",
        "current_lon",
        "home_base",
        "home_lat",
        "home_lon",
        "min_rate_per_mile",
        "equipment_types",
        "weight_capacity_lb",
    ]:
        print(f"  {key:22}: {p[key]}")

    print("\n" + "=" * 64)
    print("PART B — Eligibility (filter before rank)")
    print("=" * 64)
    for e in all_evals:
        rate = "" if e.effective_rate_rounded is None else f"{e.effective_rate_rounded:>6.3f}/mi"
        flag = "PASS" if e.eligible else "drop"
        print(f"  {e.load.load_id}  [{flag}]  {rate:>11}  {e.reason}")

    print("\n" + "=" * 64)
    print("PART B — TOP 3 ELIGIBLE LOADS (by effective rate/mile)")
    print("=" * 64)
    for i, e in enumerate(top3, 1):
        print(
            f"  #{i}  {e.load.load_id}  {e.effective_rate_rounded:.3f}/mi   "
            f"{e.load.origin} -> {e.load.destination}  "
            f"(${e.load.price:.0f} / {e.total_miles:.0f} mi)"
        )
    print(f"\nWrote {OUT/'part_a_profile.json'} and {OUT/'part_b_top3.json'}")


if __name__ == "__main__":
    main()
