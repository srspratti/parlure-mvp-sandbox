"""Server-rendered web UI (learner + teacher). Interactive pieces
(quiz, recorder, ask-flow, builder) call the JSON API from static/app.js —
the same API the future Flutter apps will use."""
import json

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from ..config import BASE_DIR, TIER_VOICE_QUOTA
from ..db import get_db
from ..models import (BuildJob, Course, Enrollment, Lesson, Notification,
                      Question, User, VoiceThread)
from ..security import get_optional_user
from ..services.learning import course_overview, lesson_completed, module_state

from ..services.mdlite import render as md_render

router = APIRouter(include_in_schema=False)
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
templates.env.filters["md"] = md_render


def ctx(request: Request, user: User | None, db: Session | None = None, **kw):
    unread = 0
    if user and db:
        unread = db.query(Notification).filter_by(user_id=user.id, read=False).count()
    return {"request": request, "user": user, "unread": unread, **kw}


@router.get("/", response_class=HTMLResponse)
def root(request: Request, db: Session = Depends(get_db),
         user: User | None = Depends(get_optional_user)):
    if not user:
        return RedirectResponse("/login")
    return RedirectResponse("/teach" if user.role in ("teacher", "admin") else "/app")


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse(request, "login.html", ctx(request, None))


@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    return templates.TemplateResponse(request, "register.html", ctx(request, None))


# ---------------------------------------------------------------- learner
@router.get("/app", response_class=HTMLResponse)
def learner_home(request: Request, db: Session = Depends(get_db),
                 user: User | None = Depends(get_optional_user)):
    if not user:
        return RedirectResponse("/login")
    enrolled_ids = {e.course_id for e in db.query(Enrollment).filter_by(user_id=user.id)}
    my_courses, catalog = [], []
    for c in db.query(Course).filter_by(status="published"):
        if c.id in enrolled_ids:
            states = [module_state(db, user, m) for m in c.modules]
            pct = int(sum(s["pct"] for s in states) / max(1, len(states)))
            my_courses.append({"c": c, "pct": pct})
        else:
            catalog.append(c)
    notes = (db.query(Notification).filter_by(user_id=user.id)
             .order_by(Notification.created_at.desc()).limit(8).all())
    return templates.TemplateResponse(request, "learner_home.html", ctx(
        request, user, db, my_courses=my_courses, catalog=catalog, notes=notes))


@router.get("/app/course/{course_id}", response_class=HTMLResponse)
def course_page(course_id: int, request: Request, db: Session = Depends(get_db),
                user: User | None = Depends(get_optional_user)):
    if not user:
        return RedirectResponse("/login")
    course = db.get(Course, course_id)
    if not course:
        return RedirectResponse("/app")
    rows = []
    for row in course_overview(db, user, course):
        m = row["module"]
        rows.append({**row, "lessons": [
            {"l": l, "done": lesson_completed(db, user.id, l.id)}
            for l in m.lessons]})
    return templates.TemplateResponse(request, "course.html", ctx(
        request, user, db, course=course, rows=rows,
        is_teacher=user.role in ("teacher", "admin")))


@router.get("/app/lesson/{lesson_id}", response_class=HTMLResponse)
def lesson_page(lesson_id: int, request: Request, db: Session = Depends(get_db),
                user: User | None = Depends(get_optional_user)):
    if not user:
        return RedirectResponse("/login")
    lesson = db.get(Lesson, lesson_id)
    if not lesson:
        return RedirectResponse("/app")
    st = module_state(db, user, lesson.module)
    if not st["unlocked"] and user.role == "learner":
        return templates.TemplateResponse(request, "locked.html", ctx(
            request, user, db, reason=st["lock_reason"], lesson=lesson))
    content = lesson.content()
    quiz_public = None
    if lesson.type == "quiz":
        quiz_public = [{"q": q["q"], "options": q["options"]}
                       for q in content.get("questions", [])]
    return templates.TemplateResponse(request, "lesson.html", ctx(
        request, user, db, lesson=lesson, content=content,
        quiz_json=json.dumps(quiz_public) if quiz_public else None,
        done=lesson_completed(db, user.id, lesson.id),
        course=lesson.module.course))


@router.get("/app/course/{course_id}/ask", response_class=HTMLResponse)
def ask_page(course_id: int, request: Request, db: Session = Depends(get_db),
             user: User | None = Depends(get_optional_user)):
    if not user:
        return RedirectResponse("/login")
    course = db.get(Course, course_id)
    mine = (db.query(Question).filter_by(course_id=course_id, learner_id=user.id)
            .order_by(Question.created_at.desc()).all())
    return templates.TemplateResponse(request, "ask.html", ctx(
        request, user, db, course=course, mine=mine))


@router.get("/app/course/{course_id}/voice", response_class=HTMLResponse)
def voice_page(course_id: int, request: Request, db: Session = Depends(get_db),
               user: User | None = Depends(get_optional_user)):
    if not user:
        return RedirectResponse("/login")
    course = db.get(Course, course_id)
    q = db.query(VoiceThread).filter_by(course_id=course_id)
    threads = (q.filter_by(teacher_id=user.id) if user.role in ("teacher", "admin")
               else q.filter_by(learner_id=user.id)).all()
    quota = TIER_VOICE_QUOTA.get(user.tier, 0)
    return templates.TemplateResponse(request, "voice.html", ctx(
        request, user, db, course=course, threads=threads, quota=quota))


# ---------------------------------------------------------------- teacher
@router.get("/teach", response_class=HTMLResponse)
def teach_home(request: Request, db: Session = Depends(get_db),
               user: User | None = Depends(get_optional_user)):
    if not user or user.role not in ("teacher", "admin"):
        return RedirectResponse("/login")
    courses = db.query(Course).filter_by(teacher_id=user.id).all()
    return templates.TemplateResponse(request, "teacher_home.html",
                                      ctx(request, user, db, courses=courses))


@router.get("/teach/builder", response_class=HTMLResponse)
def builder_page(request: Request, db: Session = Depends(get_db),
                 user: User | None = Depends(get_optional_user)):
    if not user or user.role not in ("teacher", "admin"):
        return RedirectResponse("/login")
    jobs = (db.query(BuildJob).filter_by(teacher_id=user.id)
            .order_by(BuildJob.created_at.desc()).limit(5).all())
    return templates.TemplateResponse(request, "builder.html",
                                      ctx(request, user, db, jobs=jobs))
