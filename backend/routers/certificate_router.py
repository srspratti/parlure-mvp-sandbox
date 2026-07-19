"""Certificate router: PDF download for completed courses."""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from auth import get_current_user_id
from db import get_db, get_user_doc
from certificate import build_certificate_pdf

router = APIRouter(prefix="/api/certificate", tags=["certificate"])


@router.get("/{course_id}")
async def download_certificate(course_id: str, user_id: str = Depends(get_current_user_id)):
    db = get_db()
    course = await db.courses.find_one({"id": course_id}, {"_id": 0})
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    enr = await db.enrollments.find_one({"user_id": user_id, "course_id": course_id})
    if not enr:
        raise HTTPException(status_code=400, detail="Not enrolled in this course")
    if float(enr.get("progress_pct", 0)) < 100:
        raise HTTPException(status_code=400, detail="Course not completed")

    user = await get_user_doc(user_id)

    pdf_bytes = build_certificate_pdf(
        learner_name=user.get("name", "Apprenant"),
        course_title=course.get("title", "Cours de français"),
        course_level=course.get("level", "A1"),
        course_dialect=course.get("dialect", "both"),
        teacher_name=course.get("teacher_name", "Enseignant Bonjour"),
        completion_date_iso=enr.get("last_active", ""),
        lessons_completed=len(enr.get("completed_lessons", [])) or 1,
        xp_earned=user.get("xp", 0),
    )
    filename = f"certificat-{course_id[:8]}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )
