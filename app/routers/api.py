"""JSON API — consumed by the bundled web UI today and by the Flutter
apps tomorrow (Bearer token auth already supported, see security.py)."""
import json
from datetime import datetime, timezone

from fastapi import (APIRouter, Depends, File, Form, HTTPException,
                     Response, UploadFile)
from fastapi.responses import FileResponse
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from ..config import TIER_VOICE_QUOTA, settings
from ..db import get_db
from ..models import (Answer, Course, Enrollment, Lesson, LiveClassRequest,
                      Notification, Question, User, VoiceMessage, VoiceThread)
from ..security import (create_token, get_current_user, hash_password,
                        require_teacher, verify_password)
from ..services import ai
from ..services.learning import (course_overview, lesson_completed,
                                 mark_completed, module_state,
                                 next_best_lessons, notify, notify_enrolled)
from ..services.similarity import rank
from ..services.storage import storage

router = APIRouter(prefix="/api", tags=["api"])


# ------------------------------------------------------------------ auth
class RegisterIn(BaseModel):
    email: EmailStr
    password: str
    name: str
    role: str = "learner"        # learner | teacher


class LoginIn(BaseModel):
    email: EmailStr
    password: str


def _set_cookie(resp: Response, token: str):
    resp.set_cookie("parlure_token", token, httponly=True, samesite="lax",
                    secure=settings.environment == "prod",
                    max_age=settings.token_ttl_hours * 3600)


@router.post("/auth/register")
def register(body: RegisterIn, resp: Response, db: Session = Depends(get_db)):
    if body.role not in ("learner", "teacher"):
        raise HTTPException(400, "role must be learner or teacher")
    if db.query(User).filter_by(email=body.email.lower()).first():
        raise HTTPException(409, "Un compte existe déjà avec ce courriel.")
    # Sandbox pilot: every new account is "gold" (tiers/payments out of scope).
    # In full-product mode, new learners start on a trial tier instead.
    if settings.pilot_mode == "sandbox":
        new_tier = "gold"
    else:
        new_tier = "premium" if body.role == "learner" else "basic"   # trial tier
    user = User(email=body.email.lower(), name=body.name.strip(),
                password_hash=hash_password(body.password), role=body.role,
                tier=new_tier)
    db.add(user)
    db.commit()
    token = create_token(user)
    _set_cookie(resp, token)
    return {"token": token, "user": {"id": user.id, "name": user.name,
                                     "role": user.role, "tier": user.tier}}


@router.post("/auth/login")
def login(body: LoginIn, resp: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter_by(email=body.email.lower()).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Courriel ou mot de passe invalide.")
    token = create_token(user)
    _set_cookie(resp, token)
    return {"token": token, "user": {"id": user.id, "name": user.name,
                                     "role": user.role, "tier": user.tier}}


@router.post("/auth/logout")
def logout(resp: Response):
    resp.delete_cookie("parlure_token")
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {"id": user.id, "email": user.email, "name": user.name,
            "role": user.role, "tier": user.tier}


# --------------------------------------------------------------- courses
@router.get("/courses")
def list_courses(db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    enrolled = {e.course_id for e in db.query(Enrollment).filter_by(user_id=user.id)}
    out = []
    for c in db.query(Course).filter_by(status="published"):
        out.append({"id": c.id, "title": c.title, "description": c.description,
                    "teacher": c.teacher.name, "enrolled": c.id in enrolled})
    return out


@router.post("/courses/{course_id}/enroll")
def enroll(course_id: int, db: Session = Depends(get_db),
           user: User = Depends(get_current_user)):
    course = db.get(Course, course_id)
    if not course or course.status != "published":
        raise HTTPException(404, "Cours introuvable.")
    if not db.query(Enrollment).filter_by(user_id=user.id, course_id=course_id).first():
        db.add(Enrollment(user_id=user.id, course_id=course_id))
        db.commit()
    return {"ok": True}


@router.get("/courses/{course_id}")
def course_detail(course_id: int, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(404, "Cours introuvable.")
    modules = []
    for row in course_overview(db, user, course):
        m = row["module"]
        modules.append({
            "id": m.id, "title": m.title, "est_minutes": m.est_minutes,
            "unlocked": row["unlocked"], "completed": row["completed"],
            "pct": row["pct"], "lock_reason": row["lock_reason"],
            "lessons": [{"id": l.id, "title": l.title, "type": l.type,
                         "est_minutes": l.est_minutes,
                         "done": lesson_completed(db, user.id, l.id)}
                        for l in m.lessons]})
    return {"id": course.id, "title": course.title,
            "description": course.description, "modules": modules}


@router.get("/lessons/{lesson_id}")
def lesson_detail(lesson_id: int, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    lesson = db.get(Lesson, lesson_id)
    if not lesson:
        raise HTTPException(404, "Leçon introuvable.")
    st = module_state(db, user, lesson.module)
    if not st["unlocked"] and user.role == "learner":
        raise HTTPException(423, st["lock_reason"] or "Module verrouillé.")
    content = lesson.content()
    if lesson.type == "quiz":     # never leak answers to the client
        content = {"questions": [{"q": q["q"], "options": q["options"]}
                                 for q in content.get("questions", [])]}
    return {"id": lesson.id, "title": lesson.title, "type": lesson.type,
            "est_minutes": lesson.est_minutes, "content": content,
            "done": lesson_completed(db, user.id, lesson.id)}


@router.post("/lessons/{lesson_id}/complete")
def complete_lesson(lesson_id: int, db: Session = Depends(get_db),
                    user: User = Depends(get_current_user)):
    lesson = db.get(Lesson, lesson_id)
    if not lesson:
        raise HTTPException(404)
    if lesson.type == "quiz":
        raise HTTPException(400, "Soumets le quiz pour compléter cette leçon.")
    mark_completed(db, user, lesson)
    return {"ok": True}


class QuizSubmit(BaseModel):
    answers: list[int]


@router.post("/lessons/{lesson_id}/quiz")
def submit_quiz(lesson_id: int, body: QuizSubmit,
                db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    lesson = db.get(Lesson, lesson_id)
    if not lesson or lesson.type != "quiz":
        raise HTTPException(404, "Quiz introuvable.")
    qs = lesson.content().get("questions", [])
    if len(body.answers) != len(qs):
        raise HTTPException(400, "Réponds à toutes les questions.")
    correct = sum(1 for i, q in enumerate(qs) if body.answers[i] == q["answer"])
    score = round(100 * correct / max(1, len(qs)))
    mark_completed(db, user, lesson, score=score)
    return {"score": score, "passed": score >= 60,
            "review": [{"q": q["q"], "your": body.answers[i],
                        "correct": q["answer"], "explain": q.get("explain", "")}
                       for i, q in enumerate(qs)]}


@router.get("/learning/next")
def time_fit(minutes: int = 10, course_id: int | None = None,
             db: Session = Depends(get_db),
             user: User = Depends(get_current_user)):
    picks = next_best_lessons(db, user, minutes, course_id)
    return [{"lesson_id": p["lesson"].id, "title": p["lesson"].title,
             "type": p["lesson"].type, "est_minutes": p["lesson"].est_minutes,
             "course": p["course"].title, "module": p["module"].title}
            for p in picks]


# ----------------------------------------------------------------- Q & A
class AskIn(BaseModel):
    text: str


@router.post("/courses/{course_id}/questions/preview")
def ask_preview(course_id: int, body: AskIn, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    """F5.1 — surface similar already-answered questions before submitting."""
    answered = (db.query(Question).filter_by(course_id=course_id, status="answered")
                .join(Answer, Answer.question_id == Question.id)
                .filter(Answer.is_private.is_(False)).all())
    matches = []
    if answered:
        corpus = [f"{q.text} {q.answer.text if q.answer else ''}" for q in answered]
        for idx, score in rank(body.text, corpus)[:3]:
            if score >= settings.qa_similarity_threshold:
                q = answered[idx]
                matches.append({"question_id": q.id, "question": q.text,
                                "answer": q.answer.text, "score": round(score, 2)})
    return {"matches": matches}


class AskConfirm(BaseModel):
    text: str
    deflected_by: int | None = None   # id of the existing question that resolved it


@router.post("/courses/{course_id}/questions")
def ask_confirm(course_id: int, body: AskConfirm, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(404)
    q = Question(course_id=course_id, learner_id=user.id, text=body.text.strip())
    if body.deflected_by:
        q.status, q.deflected_by_id = "deflected", body.deflected_by
    else:
        notify(db, course.teacher_id, "question",
               f"Nouvelle question de {user.name} — {course.title}",
               "/teach")
    db.add(q)
    db.commit()
    return {"id": q.id, "status": q.status}


@router.get("/courses/{course_id}/questions")
def my_questions(course_id: int, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    rows = (db.query(Question).filter_by(course_id=course_id, learner_id=user.id)
            .order_by(Question.created_at.desc()).all())
    return [{"id": q.id, "text": q.text, "status": q.status,
             "answer": q.answer.text if q.answer else None} for q in rows]


# ------------------------------------------------------------ voice (F3)
def _voice_threads_this_month(db: Session, user: User) -> int:
    now = datetime.now(timezone.utc)
    start = datetime(now.year, now.month, 1)
    return (db.query(VoiceThread)
            .filter(VoiceThread.learner_id == user.id,
                    VoiceThread.created_at >= start).count())


@router.post("/courses/{course_id}/voice-threads")
def create_thread(course_id: int, title: str = Form("Pratique orale"),
                  db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(404)
    # Sandbox pilot: no paywall. We skip the quota check entirely so testers
    # can create as many voice threads as they like. (In full-product mode this
    # branch is inactive and the per-tier quota below is enforced.)
    if settings.pilot_mode != "sandbox":
        quota = TIER_VOICE_QUOTA.get(user.tier, 0)
        if user.role == "learner" and _voice_threads_this_month(db, user) >= quota:
            raise HTTPException(402, f"Quota mensuel atteint pour le palier "
                                     f"{user.tier} ({quota} fils/mois). Passe au "
                                     f"palier supérieur pour continuer.")
    t = VoiceThread(learner_id=user.id, teacher_id=course.teacher_id,
                    course_id=course_id, title=title)
    db.add(t)
    db.commit()
    return {"id": t.id}


@router.get("/courses/{course_id}/voice-threads")
def list_threads(course_id: int, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    q = db.query(VoiceThread).filter_by(course_id=course_id)
    q = (q.filter_by(teacher_id=user.id) if user.role in ("teacher", "admin")
         else q.filter_by(learner_id=user.id))
    return [{"id": t.id, "title": t.title,
             "messages": len(t.messages)} for t in q]


@router.post("/voice-threads/{thread_id}/messages")
async def post_voice(thread_id: int, audio: UploadFile = File(...),
                     text_note: str = Form(""), duration_s: int = Form(0),
                     db: Session = Depends(get_db),
                     user: User = Depends(get_current_user)):
    thread = db.get(VoiceThread, thread_id)
    if not thread or user.id not in (thread.learner_id, thread.teacher_id):
        raise HTTPException(404)
    data = await audio.read()
    if len(data) > 15 * 1024 * 1024:
        raise HTTPException(413, "Enregistrement trop volumineux (max 15 Mo / ~3 min).")
    rel = storage.put(data, audio.filename or "note.webm")
    transcript = ai.transcribe(rel)                     # None until STT is wired
    notes = (ai.voice_feedback_notes(transcript)        # teacher-only AI assist
             if user.id == thread.learner_id else None)
    msg = VoiceMessage(thread_id=thread_id, sender_id=user.id, media_path=rel,
                       duration_s=duration_s, text_note=text_note,
                       transcript=transcript, ai_notes=notes)
    db.add(msg)
    other = thread.teacher_id if user.id == thread.learner_id else thread.learner_id
    notify(db, other, "reply", f"Nouveau message vocal de {user.name}",
           f"/app/course/{thread.course_id}/voice")
    db.commit()
    return {"id": msg.id}


@router.get("/voice-threads/{thread_id}/messages")
def thread_messages(thread_id: int, db: Session = Depends(get_db),
                    user: User = Depends(get_current_user)):
    thread = db.get(VoiceThread, thread_id)
    if not thread or user.id not in (thread.learner_id, thread.teacher_id):
        raise HTTPException(404)
    is_teacher = user.id == thread.teacher_id
    return [{"id": m.id, "mine": m.sender_id == user.id,
             "sender": "teacher" if m.sender_id == thread.teacher_id else "learner",
             "text_note": m.text_note, "duration_s": m.duration_s,
             "audio_url": f"/api/media/{m.media_path}",
             # AI notes are visible to the TEACHER ONLY (F3.4 hard rule)
             "ai_notes": m.ai_notes if is_teacher else None,
             "at": m.created_at.isoformat()} for m in thread.messages]


@router.get("/media/{path:path}")
def media(path: str, user: User = Depends(get_current_user)):
    try:
        return FileResponse(storage.path(path))
    except Exception:
        raise HTTPException(404)


# ------------------------------------------------------------ live class
@router.post("/courses/{course_id}/live-requests")
def request_live(course_id: int, topic: str = Form(...),
                 preferred_times: str = Form(""),
                 db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(404)
    r = LiveClassRequest(learner_id=user.id, teacher_id=course.teacher_id,
                         course_id=course_id, topic=topic,
                         preferred_times=preferred_times)
    db.add(r)
    notify(db, course.teacher_id, "live_class",
           f"{user.name} demande une classe en direct — {topic}", "/teach")
    db.commit()
    return {"id": r.id, "status": r.status}


# ---------------------------------------------------------- notifications
@router.get("/notifications")
def notifications(db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    rows = (db.query(Notification).filter_by(user_id=user.id)
            .order_by(Notification.created_at.desc()).limit(30).all())
    return [{"id": n.id, "type": n.type, "message": n.message,
             "link": n.link, "read": n.read,
             "at": n.created_at.isoformat()} for n in rows]


@router.post("/notifications/read-all")
def read_all(db: Session = Depends(get_db),
             user: User = Depends(get_current_user)):
    db.query(Notification).filter_by(user_id=user.id, read=False).update({"read": True})
    db.commit()
    return {"ok": True}


@router.get("/health")
def health():
    return {"ok": True, "app": "parlure", "ai_mode": "live" if ai.enabled() else "mock",
            "pilot_mode": settings.pilot_mode}
