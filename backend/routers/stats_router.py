"""Stats / gamification router: user stats, leaderboard, badges."""
from fastapi import APIRouter, Depends

from models import UserStats
from auth import get_current_user_id
from db import get_db, get_user_doc
from gamification import ALL_BADGES, BADGE_MAP, check_badges

router = APIRouter(prefix="/api", tags=["gamification"])


@router.get("/me/stats", response_model=UserStats)
async def my_stats(user_id: str = Depends(get_current_user_id)):
    db = get_db()
    user = await get_user_doc(user_id)
    enrollments = await db.enrollments.find({"user_id": user_id}, {"_id": 0}).to_list(200)
    lessons_completed = sum(len(e.get("completed_lessons", [])) for e in enrollments)
    courses_completed = sum(1 for e in enrollments if e.get("progress_pct", 0) >= 100)
    practice_count = await db.practice_rooms.count_documents({
        "$or": [{"host_id": user_id}, {"guest_id": user_id}],
        "status": "completed",
    })
    practice_minutes = 0
    async for r in db.practice_rooms.find({
        "$or": [{"host_id": user_id}, {"guest_id": user_id}],
        "status": "completed",
    }):
        practice_minutes += r.get("duration_min", 0)
    flashcards_reviewed = await db.flashcards.count_documents({
        "user_id": user_id, "last_reviewed": {"$ne": None}
    })

    earned_ids = check_badges({
        "xp": user.get("xp", 0),
        "streak": user.get("streak", 0),
        "lessons_completed": lessons_completed,
        "practice": practice_count,
        "flashcards": flashcards_reviewed,
        "courses_completed": courses_completed,
    })
    badges = [BADGE_MAP[b] for b in earned_ids if b in BADGE_MAP]

    return UserStats(
        xp=user.get("xp", 0),
        streak=user.get("streak", 0),
        level=user.get("level", "A1"),
        total_lessons_completed=lessons_completed,
        total_practice_minutes=practice_minutes,
        total_flashcards_reviewed=flashcards_reviewed,
        badges=badges,
    )


@router.get("/leaderboard")
async def leaderboard(limit: int = 20):
    docs = await get_db().users.find(
        {}, {"_id": 0, "hashed_password": 0}
    ).sort("xp", -1).limit(limit).to_list(limit)
    return docs


@router.get("/badges/all")
async def all_badges():
    return [b.model_dump() for b in ALL_BADGES]
