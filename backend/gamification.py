"""Badge definitions and XP → level mapping."""
from typing import List
from models import Badge, Level


ALL_BADGES: List[Badge] = [
    Badge(id="first_lesson", name="Premier Pas", description="Complete your first lesson", icon="Footprints", criteria="lessons_completed>=1"),
    Badge(id="week_streak", name="Une Semaine", description="7-day learning streak", icon="Flame", criteria="streak>=7"),
    Badge(id="month_streak", name="Trente Jours", description="30-day learning streak", icon="Trophy", criteria="streak>=30"),
    Badge(id="cent_xp", name="Centurion", description="Earn 100 XP", icon="Star", criteria="xp>=100"),
    Badge(id="mille_xp", name="Mille Étoiles", description="Earn 1000 XP", icon="Sparkles", criteria="xp>=1000"),
    Badge(id="first_conversation", name="Bonjour!", description="Complete your first practice session", icon="MessageCircle", criteria="practice>=1"),
    Badge(id="ten_flashcards", name="Mémoire Vive", description="Review 10 flashcards", icon="Brain", criteria="flashcards>=10"),
    Badge(id="polyglot", name="Bilingue", description="Complete a full course", icon="Award", criteria="courses_completed>=1"),
]

BADGE_MAP = {b.id: b for b in ALL_BADGES}


def xp_to_level(xp: int) -> Level:
    if xp >= 5000:
        return "C2"
    if xp >= 3000:
        return "C1"
    if xp >= 1500:
        return "B2"
    if xp >= 700:
        return "B1"
    if xp >= 250:
        return "A2"
    return "A1"


def check_badges(stats: dict) -> List[str]:
    """Given a stats dict, return list of badge IDs the user has qualified for."""
    earned: list[str] = []
    if stats.get("lessons_completed", 0) >= 1:
        earned.append("first_lesson")
    if stats.get("streak", 0) >= 7:
        earned.append("week_streak")
    if stats.get("streak", 0) >= 30:
        earned.append("month_streak")
    if stats.get("xp", 0) >= 100:
        earned.append("cent_xp")
    if stats.get("xp", 0) >= 1000:
        earned.append("mille_xp")
    if stats.get("practice", 0) >= 1:
        earned.append("first_conversation")
    if stats.get("flashcards", 0) >= 10:
        earned.append("ten_flashcards")
    if stats.get("courses_completed", 0) >= 1:
        earned.append("polyglot")
    return earned
