"""AI live-prompt router for practice video rooms.

- POST /api/practice/rooms/{room_id}/prompt-next → returns a fresh AI-generated
  conversation prompt tailored to the room's topic, level, and dialect.

Uses the existing Claude AI service.
"""
import json
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from auth import get_current_user_id
from db import get_db
from ai_service import _make_chat, _run_non_stream  # low-level helpers already exist
from emergentintegrations.llm.chat import UserMessage  # noqa: F401  (via _run_non_stream)

router = APIRouter(prefix="/api/practice", tags=["practice-ai"])


class PromptResponse(BaseModel):
    prompt: str
    followups: list[str] = []


@router.post("/rooms/{room_id}/prompt-next", response_model=PromptResponse)
async def prompt_next(room_id: str, user_id: str = Depends(get_current_user_id)):
    db = get_db()
    room = await db.practice_rooms.find_one({"id": room_id}, {"_id": 0})
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    if user_id not in (room["host_id"], room.get("guest_id")):
        raise HTTPException(status_code=403, detail="Not in this room")

    topic = room.get("topic") or "la vie quotidienne"
    level = room.get("level") or "A1"
    dialect = room.get("dialect") or "both"

    # Keep a rolling counter of prompts so subsequent calls generate fresh angles
    counter = int((room.get("prompt_counter") or 0)) + 1
    await db.practice_rooms.update_one({"id": room_id}, {"$set": {"prompt_counter": counter}})

    dialect_note = {
        "quebec": "Utilise des tournures et expressions québécoises quand c'est naturel.",
        "european": "Utilise du français métropolitain (Paris/France).",
        "both": "Français standard.",
    }.get(dialect, "")
    system = (
        "You are a warm French conversation coach helping two learners keep a live "
        "conversation going. Return ONLY a JSON object — no prose, no fences."
    )
    prompt_text = (
        f"Génère UNE question ouverte en français (niveau CEFR {level}, sujet: \"{topic}\", "
        f"variante n°{counter}) qui relance la conversation entre deux apprenants. "
        f"Ensuite, propose 3 relances plus courtes. {dialect_note} "
        "Réponds uniquement en JSON de cette forme (sans balises) :\n"
        '{"prompt": "…", "followups": ["…", "…", "…"]}'
    )

    chat = _make_chat(f"prompt-{room_id}-{counter}", system)
    raw = await _run_non_stream(chat, prompt_text)

    data = _extract(raw)
    if not data or not data.get("prompt"):
        return PromptResponse(
            prompt=f"Parlez d'un souvenir lié à {topic}.",
            followups=[
                "Pourquoi vous en souvenez-vous ?",
                "Comment cela influence-t-il votre quotidien ?",
                "Aimeriez-vous revivre ce moment ?",
            ],
        )
    return PromptResponse(
        prompt=str(data.get("prompt", "")).strip(),
        followups=[str(x).strip() for x in (data.get("followups") or [])][:3],
    )


def _extract(text: str):
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None
