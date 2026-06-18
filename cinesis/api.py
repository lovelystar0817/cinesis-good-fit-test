"""Optional FastAPI surface (the role lists FastAPI as preferred).

Exposes the extraction and ranking steps as HTTP endpoints so the same logic can
power an autonomous dispatcher workflow.

Run:
    uvicorn cinesis.api:app --reload
Then POST a transcript to /extract, or GET /match to score the bundled board.
"""

from __future__ import annotations

from pathlib import Path

try:
    from fastapi import FastAPI
    from pydantic import BaseModel
except ImportError as exc:  # pragma: no cover
    raise SystemExit(
        "FastAPI is optional. Install with: pip install fastapi uvicorn"
    ) from exc

from .extraction import extract_profile, load_transcript
from .ranking import load_board, rank_loads

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

app = FastAPI(title="Cinesis Dispatcher", version="1.0.0")


class TranscriptIn(BaseModel):
    transcript: str
    use_llm: bool | None = None


@app.post("/extract")
def extract(body: TranscriptIn) -> dict:
    """Part A: extract a structured driver profile from a raw transcript."""
    return extract_profile(body.transcript, use_llm=body.use_llm).to_dict()


@app.get("/match")
def match(top_n: int = 3) -> dict:
    """Part B: extract from the bundled transcript and rank the bundled board."""
    profile = extract_profile(load_transcript(DATA / "conversation.tsv"))
    top, _ = rank_loads(load_board(DATA / "loads.csv"), profile, top_n=top_n)
    return {
        "profile": profile.to_dict(),
        "top_loads": [
            {
                "rank": i + 1,
                "load_id": e.load.load_id,
                "effective_rate_per_mile": e.effective_rate_rounded,
                "lane": f"{e.load.origin} -> {e.load.destination}",
            }
            for i, e in enumerate(top)
        ],
    }
