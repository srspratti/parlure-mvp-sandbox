"""Learning mechanics shared by the API and web UI:
prerequisite locking (F2), progress, and time-fit lesson picking (F6)."""
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import (Course, Enrollment, Lesson, Module, ModulePrereq,
                      Notification, ProgressEvent, User)


# ------------------------------------------------------------- progress
def lesson_completed(db: Session, user_id: int, lesson_id: int) -> bool:
    return db.query(ProgressEvent.id).filter_by(
        user_id=user_id, lesson_id=lesson_id, verb="completed").first() is not None


def best_score(db: Session, user_id: int, lesson_id: int) -> float | None:
    return db.query(func.max(ProgressEvent.score)).filter_by(
        user_id=user_id, lesson_id=lesson_id, verb="scored").scalar()


def _module_completion_recorded(db: Session, user_id: int, module: Module) -> bool:
    """Sticky completion: once earned, adding new lessons to the module later
    (F1.6) must not re-lock downstream modules. Recorded as an xAPI-shaped
    event on the module's first lesson with verb 'module_completed'."""
    if not module.lessons:
        return False
    return db.query(ProgressEvent.id).filter_by(
        user_id=user_id, lesson_id=module.lessons[0].id,
        verb="module_completed").first() is not None


def _record_module_completion_if_earned(db: Session, user: User, module: Module) -> None:
    if _module_completion_recorded(db, user.id, module):
        return
    done = all(lesson_completed(db, user.id, l.id) for l in module.lessons)
    quiz_ok = all((best_score(db, user.id, l.id) or 0) >= 60
                  for l in module.lessons if l.type == "quiz")
    if module.lessons and done and quiz_ok:
        db.add(ProgressEvent(user_id=user.id, lesson_id=module.lessons[0].id,
                             verb="module_completed"))


def module_state(db: Session, user: User, module: Module) -> dict:
    """-> {unlocked, completed, pct, lock_reason}"""
    total = len(module.lessons)
    done = sum(1 for l in module.lessons if lesson_completed(db, user.id, l.id))
    quiz_ok = all(
        (best_score(db, user.id, l.id) or 0) >= 60
        for l in module.lessons if l.type == "quiz"
    ) if any(l.type == "quiz" for l in module.lessons) else True
    completed = total > 0 and done == total and quiz_ok

    unlocked, reason = True, ""
    for pr in db.query(ModulePrereq).filter_by(module_id=module.id):
        req = db.get(Module, pr.requires_module_id)
        if _module_completion_recorded(db, user.id, req):
            continue                      # earned before — stays unlocked
        req_done = all(lesson_completed(db, user.id, l.id) for l in req.lessons)
        req_quizzes = [l for l in req.lessons if l.type == "quiz"]
        req_score_ok = all((best_score(db, user.id, l.id) or 0) >= pr.min_quiz_score
                           for l in req_quizzes)
        if not (req_done and req_score_ok):
            unlocked = False
            reason = (f"Termine « {req.title} »"
                      + (f" avec {pr.min_quiz_score}%+ au quiz" if req_quizzes else "")
                      + " pour débloquer.")
            break
    return {"unlocked": unlocked, "completed": completed,
            "pct": int(100 * done / total) if total else 0, "lock_reason": reason}


def course_overview(db: Session, user: User, course: Course) -> list[dict]:
    return [{"module": m, **module_state(db, user, m)} for m in course.modules]


def mark_completed(db: Session, user: User, lesson: Lesson,
                   score: float | None = None) -> None:
    if score is not None:
        db.add(ProgressEvent(user_id=user.id, lesson_id=lesson.id,
                             verb="scored", score=score))
    if not lesson_completed(db, user.id, lesson.id):
        # Quizzes only complete on a pass (>=60); other types complete on view.
        if lesson.type != "quiz" or (score is not None and score >= 60):
            db.add(ProgressEvent(user_id=user.id, lesson_id=lesson.id, verb="completed"))
    db.flush()
    _record_module_completion_if_earned(db, user, lesson.module)
    db.commit()


# -------------------------------------------------------------- time-fit
def next_best_lessons(db: Session, user: User, minutes: int,
                      course_id: int | None = None) -> list[dict]:
    """F6.2 — 'I have N minutes': unlocked, incomplete lessons that fit,
    in curriculum order, greedily packed into the time budget."""
    q = db.query(Enrollment).filter_by(user_id=user.id)
    if course_id:
        q = q.filter_by(course_id=course_id)
    picks, budget = [], minutes
    for enr in q:
        course = db.get(Course, enr.course_id)
        if not course or course.status != "published":
            continue
        for m in course.modules:
            st = module_state(db, user, m)
            if not st["unlocked"]:
                continue
            for l in m.lessons:
                if lesson_completed(db, user.id, l.id):
                    continue
                if l.est_minutes <= budget:
                    picks.append({"lesson": l, "course": course, "module": m})
                    budget -= l.est_minutes
                if budget <= 0:
                    return picks
    return picks


# ---------------------------------------------------------- notifications
def notify(db: Session, user_id: int, type_: str, message: str, link: str = "") -> None:
    db.add(Notification(user_id=user_id, type=type_, message=message, link=link))


def notify_enrolled(db: Session, course: Course, type_: str,
                    message: str, link: str = "") -> int:
    n = 0
    for enr in db.query(Enrollment).filter_by(course_id=course.id):
        notify(db, enr.user_id, type_, message, link)
        n += 1
    return n
