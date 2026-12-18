import time
from collections import defaultdict, deque
from typing import Literal

import logging

import anthropic
from google.genai import errors as genai_errors
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.analyst import agent
from app.api.security import require_role
from app.config import settings
from app.database.audit import audit
from app.database.models import Dataset, User
from app.database.session import get_db

log = logging.getLogger("sentinel.analyst")
router = APIRouter(prefix="/datasets/{dataset_id}/analyst", tags=["analyst"])
_recent: dict[int, deque] = defaultdict(deque)  # shortcut: per-process limiter; use a shared store with several workers


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    history: list[Turn] = Field(default_factory=list, max_length=10)


def _limit(user_id: int) -> None:
    q, now = _recent[user_id], time.monotonic()
    while q and now - q[0] > 600:
        q.popleft()
    if len(q) >= settings.analyst_questions_per_10min:
        raise HTTPException(429, "Too many questions; try again in a few minutes")
    q.append(now)


@router.get("/status")
def status(dataset_id: int, _: User = Depends(require_role("admin", "analyst", "viewer"))):
    return {"configured": agent.analyst_configured(), "provider": agent.current_provider(), "model": agent.model_in_use()}


@router.post("/ask")
def ask(dataset_id: int, body: Question, user: User = Depends(require_role("admin", "analyst")), db: Session = Depends(get_db)):
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(404, "Dataset not found")
    if ds.status != "ready":
        raise HTTPException(409, f"Dataset is {ds.status}; preprocess it first")
    if not agent.analyst_configured():
        raise HTTPException(503, "The AI analyst is not configured: set SENTINEL_ANTHROPIC_API_KEY or SENTINEL_GEMINI_API_KEY on the server")
    _limit(user.id)
    try:
        out = agent.ask(dataset_id, body.question, [t.model_dump() for t in body.history], db)
    except anthropic.AuthenticationError:
        raise HTTPException(503, "The AI analyst's credentials were rejected")
    except anthropic.RateLimitError:
        raise HTTPException(429, "The model is rate limited; try again shortly")
    except anthropic.APIError:
        raise HTTPException(502, "The model service failed; try again")
    except genai_errors.APIError as e:
        log.warning("Gemini request failed: %s %s", e.code, str(e)[:300])
        if e.code in (401, 403):
            raise HTTPException(503, "The AI analyst's credentials were rejected")
        if e.code == 429:
            raise HTTPException(429, "The model is rate limited; try again shortly")
        if e.code in (500, 503, 504):
            raise HTTPException(503, "The model is busy right now; try again in a moment")
        raise HTTPException(502, "The model service failed; try again")
    audit(db, "analyst.ask", user.id, f"dataset {dataset_id}, {len(body.question)} chars, tools: {','.join(s['tool'] for s in out['sources'])}")
    return out
