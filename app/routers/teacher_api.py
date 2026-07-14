"""Teacher-facing API: roster & progress (F8), answering questions (F5),
the AI Course Builder pipeline (F1), on-the-fly content + notifications
(F1.6), and live-class scheduling (F4)."""
import json
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import (Answer, BuildJob, Course, Enrollment, Lesson,
                      LiveClassRequest, Module, Question, User)
from ..security import require_teacher
from ..services import ai
from ..services.builder import approve_outline, generate_course, start_job
from ..services.learning import (course_overview, module_state, notify,
                                 notify_enrolled)

router = APIRouter(prefix="/api/teach", tags=["teacher"],
                   dependencies=[Depends(require_teacher)])


def _own_course(db: Session, teacher: User, course_id: int) -> Course:
    course = db.get(Course, course_id)
    if not course or (course.teacher_id != teacher.id and teacher.role != "admin"):
        raise HTTPException(404, "Cours introuvable.")
    return course


# ----------------------------------------------------------- dashboard
@router.get("/overview")
def overview(db: Session = Depends(get_db),
             teacher: User = Depends(require_teacher)):
    courses = db.query(Course).filter_by(teacher_id=teacher.id).all()
    out = []
    for c in courses:
        roster = []
        for enr in db.query(Enrollment).filter_by(course_id=c.id):
            student = db.get(User, enr.user_id)
            states = [module_state(db, student, m) for m in c.modules]
            done = sum(1 for s in states if s["completed"])
            pct = int(sum(s["pct"] for s in states) / max(1, len(states)))
            roster.append({"id": student.id, "name": student.name,
                           "tier": student.tier, "modules_done": done,
                           "modules_total": len(c.modules), "pct": pct})
        out.append({"id": c.id, "title": c.title, "status": c.status,
                    "students": roster})
    pending = (db.query(Question)
               .join(Course, Course.id == Question.course_id)
               .filter(Course.teacher_id == teacher.id,
                       Question.status == "pending").count())
    live = (db.query(LiveClassRequest)
            .filter_by(teacher_id=teacher.id, status="requested").count())
    return {"courses": out, "pending_questions": pending, "live_requests": live}


# ------------------------------------------------------------ questions
@router.get("/questions")
def question_queue(db: Session = Depends(get_db),
                   teacher: User = Depends(require_teacher)):
    rows = (db.query(Question)
            .join(Course, Course.id == Question.course_id)
            .filter(Course.teacher_id == teacher.id,
                    Question.status == "pending")
            .order_by(Question.created_at).all())
    out = []
    for q in rows:
        out.append({"id": q.id, "text": q.text, "learner": q.learner.name,
                    "course_id": q.course_id,
                    "ai_draft": ai.draft_answer(q.text,
                                                db.get(Course, q.course_id).title)})
    return out


class AnswerIn(BaseModel):
    text: str
    is_private: bool = False


@router.post("/questions/{question_id}/answer")
def answer_question(question_id: int, body: AnswerIn,
                    db: Session = Depends(get_db),
                    teacher: User = Depends(require_teacher)):
    q = db.get(Question, question_id)
    if not q:
        raise HTTPException(404)
    _own_course(db, teacher, q.course_id)
    db.add(Answer(question_id=q.id, teacher_id=teacher.id,
                  text=body.text.strip(), is_private=body.is_private))
    q.status = "answered"
    notify(db, q.learner_id, "answered",
           "Ta question a reçu une réponse ✔", f"/app/course/{q.course_id}/ask")
    db.commit()
    return {"ok": True}


# ---------------------------------------------------- builder pipeline
@router.post("/builder/jobs")
async def builder_start(file: UploadFile = File(...),
                        instructions: str = Form(""),
                        db: Session = Depends(get_db),
                        teacher: User = Depends(require_teacher)):
    data = await file.read()
    if len(data) > 25 * 1024 * 1024:
        raise HTTPException(413, "PDF trop volumineux (max 25 Mo).")
    job = start_job(db, teacher, file.filename or "cours.pdf", data, instructions)
    if job.status == "failed":
        raise HTTPException(500, f"Échec de l'analyse : {job.error}")
    return {"job_id": job.id, "status": job.status,
            "outline": job.outline(),
            "modality_report": json.loads(job.modality_report_json),
            "used_ai": job.used_ai}


class OutlineApprove(BaseModel):
    outline: dict | None = None      # teacher-edited outline (optional)


@router.post("/builder/jobs/{job_id}/approve-outline")
def builder_approve(job_id: int, body: OutlineApprove,
                    db: Session = Depends(get_db),
                    teacher: User = Depends(require_teacher)):
    job = db.get(BuildJob, job_id)
    if not job or job.teacher_id != teacher.id:
        raise HTTPException(404)
    if job.status != "outline_draft":
        raise HTTPException(409, f"Statut inattendu : {job.status}")
    approve_outline(db, job, body.outline)              # ✋ Teacher Gate 1
    course = generate_course(db, job)
    return {"course_id": course.id, "status": job.status}


@router.post("/courses/{course_id}/publish")
def publish(course_id: int, db: Session = Depends(get_db),
            teacher: User = Depends(require_teacher)):
    course = _own_course(db, teacher, course_id)        # ✋ Teacher Gate 2
    course.status = "published"
    n = notify_enrolled(db, course, "new_content",
                        f"« {course.title} » est maintenant disponible !",
                        f"/app/course/{course.id}")
    db.commit()
    return {"ok": True, "notified": n}


# --------------------------------------------- content on the fly (F1.6)
@router.post("/courses/{course_id}/modules/{module_id}/lessons")
def add_lesson(course_id: int, module_id: int,
               title: str = Form(...), type: str = Form("text"),
               est_minutes: int = Form(5), body: str = Form(""),
               db: Session = Depends(get_db),
               teacher: User = Depends(require_teacher)):
    course = _own_course(db, teacher, course_id)
    module = db.get(Module, module_id)
    if not module or module.course_id != course.id:
        raise HTTPException(404)
    if type not in ("text", "audio", "speaking"):
        raise HTTPException(400, "Type non pris en charge ici (text|audio|speaking).")
    content = ({"prompt": body} if type == "speaking"
               else {"body": body, "transcript": body} if type == "audio"
               else {"body": body})
    lesson = Lesson(module_id=module.id, order_index=len(module.lessons),
                    title=title, type=type, est_minutes=est_minutes,
                    content_json=json.dumps(content, ensure_ascii=False))
    db.add(lesson)
    n = notify_enrolled(db, course, "new_content",
                        f"Nouveau contenu ajouté à « {course.title} » : {title}",
                        f"/app/course/{course.id}")
    db.commit()
    return {"lesson_id": lesson.id, "notified": n}


# ------------------------------------------------------------ live class
@router.get("/live-requests")
def live_requests(db: Session = Depends(get_db),
                  teacher: User = Depends(require_teacher)):
    rows = (db.query(LiveClassRequest)
            .filter_by(teacher_id=teacher.id)
            .order_by(LiveClassRequest.created_at.desc()).all())
    return [{"id": r.id, "learner": r.learner.name, "topic": r.topic,
             "preferred_times": r.preferred_times, "status": r.status,
             "scheduled_at": r.scheduled_at.isoformat() if r.scheduled_at else None,
             "meeting_url": r.meeting_url} for r in rows]


@router.post("/live-requests/{req_id}/schedule")
def schedule_live(req_id: int, when_iso: str = Form(...),
                  meeting_url: str = Form(""),
                  db: Session = Depends(get_db),
                  teacher: User = Depends(require_teacher)):
    r = db.get(LiveClassRequest, req_id)
    if not r or r.teacher_id != teacher.id:
        raise HTTPException(404)
    r.status = "scheduled"
    r.scheduled_at = datetime.fromisoformat(when_iso)
    # In prod: create a Daily.co room via API here and store the URL.
    r.meeting_url = meeting_url or f"https://parlure.daily.co/demo-{r.id}"
    notify(db, r.learner_id, "live_class",
           f"Classe en direct confirmée : {r.topic} — {when_iso}",
           r.meeting_url)
    db.commit()
    return {"ok": True, "meeting_url": r.meeting_url}
