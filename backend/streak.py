"""Streak calculator: bump on activity + hourly background job to reset stale streaks."""
import asyncio
import logging
from datetime import datetime, timezone, timedelta, date

from db import get_db

logger = logging.getLogger("bonjour.streak")


def _today_utc() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _yesterday_utc() -> str:
    return (datetime.now(timezone.utc).date() - timedelta(days=1)).isoformat()


async def bump_streak(user_id: str) -> None:
    """Call this from every meaningful activity endpoint.

    Rules:
    - If last_active_date is today  → no change.
    - If last_active_date is yesterday → streak += 1 (or set to 1 if missing).
    - Otherwise (never or older) → streak = 1.
    Always sets last_active_date = today and last_active = now.
    """
    db = get_db()
    today = _today_utc()
    user = await db.users.find_one({"id": user_id}, {"_id": 0, "streak": 1, "last_active_date": 1})
    if not user:
        return

    last = user.get("last_active_date")
    cur_streak = int(user.get("streak", 0) or 0)

    if last == today:
        # already counted today
        await db.users.update_one(
            {"id": user_id},
            {"$set": {"last_active": datetime.now(timezone.utc).isoformat()}},
        )
        return

    if last == _yesterday_utc():
        new_streak = max(1, cur_streak) + 1
    else:
        new_streak = 1

    await db.users.update_one(
        {"id": user_id},
        {"$set": {
            "streak": new_streak,
            "last_active_date": today,
            "last_active": datetime.now(timezone.utc).isoformat(),
        }},
    )


async def reset_stale_streaks() -> int:
    """Reset streak to 0 for every user whose last_active_date is >= 2 days ago.
    Returns number of users updated."""
    db = get_db()
    cutoff = (datetime.now(timezone.utc).date() - timedelta(days=1)).isoformat()
    result = await db.users.update_many(
        {
            "streak": {"$gt": 0},
            "$or": [
                {"last_active_date": {"$exists": False}},
                {"last_active_date": None},
                {"last_active_date": {"$lt": cutoff}},
            ],
        },
        {"$set": {"streak": 0}},
    )
    return result.modified_count


async def streak_maintenance_loop(interval_seconds: int = 3600) -> None:
    """Background task started from FastAPI startup. Reset stale streaks every hour."""
    logger.info("Streak maintenance loop started (interval=%ss)", interval_seconds)
    while True:
        try:
            n = await reset_stale_streaks()
            if n:
                logger.info("Streak maintenance: reset %d stale streak(s)", n)
        except Exception:
            logger.exception("Streak maintenance error")
        await asyncio.sleep(interval_seconds)
