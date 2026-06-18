# Cinesis — Good Fit Test

An AI-dispatcher slice: read a messy driver phone call, extract what the driver
actually wants (**Part A**), then pick the best loads for them off the board,
ranked by effective rate per mile (**Part B**).

## Results

**Part A — extracted driver profile**

| Field | Value |
|---|---|
| Current Location | Gernsheim, HE (49.75, 8.48) |
| Home Base | Gernsheim, HE (49.75, 8.48) |
| Minimum Rate / Mile | €0.90/km equivalent (~€1.45/mile) |
| Equipment Type(s) | 3.5t Sprinter / Box Van |
| Weight Capacity | ~3,300 lb / 1,500 kg payload |

**Part B — top 3 eligible loads** (effective rate/mile, 3 dp)

| Rank | Load | Lane | Effective Rate/Mile |
|---|---|---|---|
| 1 | **L03** | Austin → Corpus Christi | **3.098** |
| 2 | **L08** | Dallas → McAllen | **2.480** |
| 3 | **L02** | Houston → Laredo | **2.418** |

## How it works

```
data/conversation.tsv ─► cinesis/extraction.py ─► DriverProfile ─┐
                                                                  ├─► cinesis/ranking.py ─► top 3
data/loads.csv ───────────────────────────────────────────────── ┘
```

**Part A — extraction.** `extraction.py` sends the transcript to OpenAI with a
forced function call (`record_driver_profile`) whose JSON schema *is* the driver
profile, so the model returns structured, validated output instead of prose. The
model extracts only semantic fields; **coordinates are resolved separately** by a
local geocoder (`geo.geocode`) because LLMs are unreliable at recalling exact
lat/long. If `OPENAI_API_KEY` is absent, a **deterministic, hand-verified
fallback profile** is used so the repo runs offline and the answer is
reproducible (it is also a regression fixture).

**Part B — rank & match.** `ranking.py` *filters before it ranks*:

1. trailer type ∈ the driver's equipment,
2. weight ≤ capacity,
3. row is complete enough to score (has price + destination coords),
4. effective rate/mile ≥ the driver's minimum.

Then it ranks survivors by `price / (deadhead_to_origin + loaded_miles +
deadhead_home)`, every leg a straight-line **haversine** distance from the given
lat/long: current location → origin → destination → home base.

## Assumptions

- Truck is **currently in Dallas**; **home base is San Antonio**.
- Driver runs a **hotshot gooseneck** → eligible trailers are exactly
  `{Hotshot, Gooseneck}`. Van and Flatbed loads are ineligible.
- Minimum rate is **$2.00/mi** (the driver's own floor). The dispatcher's
  "$4/mile" / "$2,000 weekly" lines are sales talk and are ignored.
- **Weight capacity (16,500 lb) is implied, not stated** — it's the typical max
  for a 1-ton hotshot gooseneck. It is recorded as an interpretation in the
  profile `notes`. (The answer is robust to this choice: every hotshot/gooseneck
  load on the board is ≤ 14,200 lb.)
- South-Texas lane preference (Laredo/Corpus/RGV/Midland/Odessa, avoid north) is
  a **soft tie-breaker**, not a hard filter, since the task's hard filters are
  equipment/weight/rate. All three winners happen to be South-TX lanes anyway.

## Handling incomplete rows

Rows are never allowed to crash the program. A row missing the data needed to
score it is marked **ineligible with an explicit reason**, not silently dropped:

- **L06** (Shreveport → Atlanta) — missing **price** → cannot compute a rate.
  (Also a Van, so equipment-ineligible regardless.)
- **L07** (Tulsa → ?) — missing **destination** coords → cannot compute loaded
  miles or deadhead-home.

Every load's verdict and reason is written to `outputs/part_b_top3.json`
(`all_evaluations`) for auditability.

## One high-paying load rejected as ineligible

**L04 — Plano → Memphis, $1,500** (tied for the 3rd-highest *listed* price on the
board). Rejected: it's a **Van** (driver runs only hotshot/gooseneck), it's
**38,000 lb** (far over a hotshot's capacity), and it runs **northeast**, against
the driver's stated South-Texas preference. The single highest-priced load, L08
($1,700), *is* eligible — but only because it passed the equipment/weight/rate
filter, which is the whole point: rank by fit-adjusted effective rate, not price.

## Run it

```bash
python run.py            # uses OpenAI if OPENAI_API_KEY is set, else fallback
python run.py --no-llm   # force the deterministic fallback profile

# tests
python -m venv .venv && . .venv/bin/activate
pip install pytest && python -m pytest -q

# optional FastAPI surface
pip install fastapi uvicorn
uvicorn cinesis.api:app --reload   # POST /extract, GET /match
```

Outputs land in `outputs/part_a_profile.json` and `outputs/part_b_top3.json`.

## Layout

```
cinesis/
  extraction.py   Part A — LLM (function-calling) extraction + deterministic fallback
  ranking.py      Part B — filter-before-rank + haversine scoring
  geo.py          haversine distance + offline geocoder
  api.py          optional FastAPI endpoints
data/             conversation.tsv, loads.csv
outputs/          generated JSON answers
tests/            pytest regression suite
run.py            end-to-end runner
```
