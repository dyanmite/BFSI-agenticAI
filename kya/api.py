"""Standalone scoring API required by the brief.

POST /score  body: one session JSON (see docs/SCHEMA.md)  ->  decision JSON
Run: uvicorn kya.api:app --port 8100
"""
from fastapi import FastAPI, Body
from kya.scorer import score

app = FastAPI(title="AgentPassport KYA scoring API")


@app.post("/score")
def score_session(session: dict = Body(...)):
    return score(session)


@app.get("/health")
def health():
    return {"ok": True}
