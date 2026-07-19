"""Flashcards router: CRUD, SM-2 review, AI generation."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException

from models import Flashcard, FlashcardCreate, FlashcardReview, AIExerciseRequest
from auth import get_current_user_id
from db import get_db
from sm2 import sm2_update
from ai_service import generate_flashcards_for_topic
from streak import bump_streak

router = APIRouter(prefix="/api/flashcards", tags=["flashcards"])


@router.post("")
async def create_flashcard(body: FlashcardCreate, user_id: str = Depends(get_current_user_id)):
    fc = Flashcard(user_id=user_id, **body.model_dump())
    await get_db().flashcards.insert_one(fc.model_dump())
    return fc.model_dump()


@router.get("/due")
async def due_flashcards(user_id: str = Depends(get_current_user_id), limit: int = 20):
    now = datetime.now(timezone.utc).isoformat()
    docs = await get_db().flashcards.find(
        {"user_id": user_id, "due_date": {"$lte": now}}, {"_id": 0}
    ).limit(limit).to_list(limit)
    return docs


@router.get("/all")
async def all_flashcards(user_id: str = Depends(get_current_user_id)):
    docs = await get_db().flashcards.find({"user_id": user_id}, {"_id": 0}).to_list(500)
    return docs


@router.post("/{card_id}/review")
async def review_flashcard(card_id: str, body: FlashcardReview, user_id: str = Depends(get_current_user_id)):
    db = get_db()
    doc = await db.flashcards.find_one({"id": card_id, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Flashcard not found")
    ef, interval, reps, next_due = sm2_update(
        doc.get("ef", 2.5), doc.get("interval", 0), doc.get("repetitions", 0), body.quality
    )
    await db.flashcards.update_one(
        {"id": card_id},
        {"$set": {
            "ef": ef,
            "interval": interval,
            "repetitions": reps,
            "due_date": next_due,
            "last_reviewed": datetime.now(timezone.utc).isoformat(),
        }},
    )
    await db.users.update_one({"id": user_id}, {"$inc": {"xp": 2}})
    await bump_streak(user_id)
    return {"ef": ef, "interval": interval, "repetitions": reps, "next_due": next_due}


@router.post("/ai-generate")
async def ai_generate_flashcards(body: AIExerciseRequest, user_id: str = Depends(get_current_user_id)):
    cards = await generate_flashcards_for_topic(body.topic, body.level, body.count)
    saved = []
    db = get_db()
    for c in cards:
        fc = Flashcard(
            user_id=user_id,
            front=c.get("front", ""),
            back=c.get("back", ""),
            example=c.get("example"),
        )
        await db.flashcards.insert_one(fc.model_dump())
        saved.append(fc.model_dump())
    return saved
