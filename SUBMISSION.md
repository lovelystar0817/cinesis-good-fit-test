# Spreadsheet answers (copy-paste)

## Part A Answer tab — "YOUR ANSWER" column

| Field | YOUR ANSWER |
|---|---|
| Current Location | Gernsheim, HE |
| Current Lat | 49.75 |
| Current Lon | 8.48 |
| Home Base | Gernsheim, HE |
| Home Lat | 49.75 |
| Home Lon | 8.48 |
| Minimum Rate Per Mile | €0.90/km equivalent (~€1.45/mile) |
| Equipment Type(s) | 3.5t Sprinter / Box Van |
| Weight Capacity (lb) | ~3,300 lb / 1,500 kg payload |

## Part B Answer tab — Top 3

| Rank | Load ID | Effective Rate/Mile |
|---|---|---|
| 1 | L03 | 3.098 |
| 2 | L08 | 2.480 |
| 3 | L02 | 2.418 |

## Part B Answer tab — README cell (≤200 words)

> Code: https://github.com/lovelystar0817
>
> **Assumptions.** Truck is currently in Dallas; home base San Antonio. The
> driver runs a hotshot gooseneck, so eligible trailers = {Hotshot, Gooseneck}
> only. Minimum rate $2.00/mi (driver's "above $2"); the dispatcher's "$4/mile"
> is sales talk and is ignored. Weight capacity is never stated — implied
> ~16,500 lb for a 1-ton hotshot gooseneck, recorded as an interpretation.
> South-Texas lane preference is a soft tie-breaker, not a hard filter.
>
> **Extraction (Part A).** OpenAI with forced function-calling returns a JSON
> profile from the transcript; city names are geocoded locally (LLMs are
> unreliable on exact coords). A deterministic fallback makes the repo run offline.
>
> **Incomplete rows.** Never crash. Missing price (L06) or destination (L07) →
> can't compute rate/miles → marked ineligible with a reason, not dropped
> silently.
>
> **Filter before rank.** Equipment → weight ≤ capacity → effective rate ≥ $2.00.
> Only L02/L03/L08 survive, ranked by price ÷ (deadhead-to-origin + loaded +
> deadhead-home), all haversine.
>
> **Rejected high-paying load.** L04 Plano→Memphis, $1,500 — ineligible: Van (not
> hotshot/gooseneck), 38,000 lb over capacity, runs northeast against South-TX
> preference.
>
> **Top 3:** L03 3.098, L08 2.480, L02 2.418.
