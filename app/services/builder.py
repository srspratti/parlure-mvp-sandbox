"""AI Course Builder pipeline (F1) — spec §5.1.

    PDF upload -> extract -> outline (AI or mock)
      -> ✋ TEACHER GATE 1: approve/edit outline
      -> per-module lesson generation + modality audit (F1.4)
      -> ✋ TEACHER GATE 2: review in course editor -> publish (F1.6 notify)

Everything is synchronous here for MVP simplicity; move `generate_course`
onto a task queue (RQ/Celery) once real PDFs + live AI make jobs slow.
"""
import io
import json

from sqlalchemy.orm import Session

from ..models import BuildJob, Course, Lesson, Module, ModulePrereq, User
from . import ai


def extract_pdf_text(data: bytes, filename: str) -> str:
    if filename.lower().endswith(".pdf"):
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        return "\n\n".join((page.extract_text() or "") for page in reader.pages)
    return data.decode("utf-8", errors="replace")  # .txt/.md fallback


def start_job(db: Session, teacher: User, filename: str, data: bytes,
              instructions: str) -> BuildJob:
    source = extract_pdf_text(data, filename)
    job = BuildJob(teacher_id=teacher.id, filename=filename,
                   instructions=instructions, source_text=source,
                   used_ai=ai.enabled())
    try:
        outline = ai.generate_outline(source, instructions)
        job.outline_json = json.dumps(outline, ensure_ascii=False)
        job.modality_report_json = json.dumps(ai.modality_report(outline),
                                              ensure_ascii=False)
        job.status = "outline_draft"
    except Exception as exc:                                  # keep the job inspectable
        job.status, job.error = "failed", str(exc)
    db.add(job)
    db.commit()
    return job


def approve_outline(db: Session, job: BuildJob, edited_outline: dict | None) -> None:
    """Teacher Gate 1. The teacher may pass back an edited outline."""
    if edited_outline:
        job.outline_json = json.dumps(edited_outline, ensure_ascii=False)
        job.modality_report_json = json.dumps(ai.modality_report(edited_outline),
                                              ensure_ascii=False)
    job.status = "outline_approved"
    db.commit()


def generate_course(db: Session, job: BuildJob) -> Course:
    """Generate full draft content into a *draft* Course the teacher reviews."""
    outline = job.outline()
    course = Course(teacher_id=job.teacher_id, title=outline["title"],
                    description=outline.get("description", ""), status="draft")
    db.add(course)
    db.flush()

    prev_module: Module | None = None
    for mi, mspec in enumerate(outline["modules"]):
        module = Module(course_id=course.id, order_index=mi,
                        title=mspec["title"],
                        est_minutes=mspec.get("est_minutes", 15))
        db.add(module)
        db.flush()
        # Linear prerequisite chain by default (teacher can edit later).
        if prev_module is not None:
            db.add(ModulePrereq(module_id=module.id,
                                requires_module_id=prev_module.id,
                                min_quiz_score=60))
        prev_module = module

        lessons = ai.generate_module_lessons(course.title, mspec,
                                             job.source_text, job.instructions)
        for li, l in enumerate(lessons):
            db.add(Lesson(module_id=module.id, order_index=li,
                          title=l["title"], type=l["type"],
                          est_minutes=l.get("est_minutes", 5),
                          content_json=json.dumps(l["content"], ensure_ascii=False),
                          ai_generated=True))

    job.course_id = course.id
    job.status = "generated"
    db.commit()
    return course
