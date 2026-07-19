"""Courses router: CRUD, AI generation, lesson editor CRUD, enrollment, SCORM upload/tracking."""
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import JSONResponse

from models import (
    Course, CourseCreate, CourseUpdate, AICourseRequest, Lesson,
    LessonCreate, LessonUpdate, LessonReorder,
    Enrollment, ScormTracking,
)
from auth import get_current_user_id
from db import get_db, strip_mongo, get_user_doc
from ai_service import generate_course
from gamification import xp_to_level
from streak import bump_streak
from scorm_service import extract_scorm_package, remove_scorm_package, ScormError

router = APIRouter(prefix="/api", tags=["courses"])


# ---------- Course CRUD ----------
@router.get("/courses")
async def list_courses(
    dialect: Optional[str] = None,
    level: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = 50,
):
    query: dict = {"published": True}
    if dialect and dialect != "both":
        query["dialect"] = {"$in": [dialect, "both"]}
    if level:
        query["level"] = level
    if q:
        query["$or"] = [
            {"title": {"$regex": q, "$options": "i"}},
            {"description": {"$regex": q, "$options": "i"}},
        ]
    docs = await get_db().courses.find(query, {"_id": 0}).limit(limit).to_list(limit)
    return docs


@router.get("/courses/{course_id}")
async def get_course(course_id: str):
    doc = await get_db().courses.find_one({"id": course_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Course not found")
    return doc


@router.post("/courses")
async def create_course(body: CourseCreate, user_id: str = Depends(get_current_user_id)):
    user = await get_user_doc(user_id)
    if user["role"] not in ("teacher", "community"):
        raise HTTPException(status_code=403, detail="Only teachers can create courses")
    course = Course(
        teacher_id=user_id,
        teacher_name=user["name"],
        **body.model_dump(),
    )
    await get_db().courses.insert_one(course.model_dump())
    return course.model_dump()


@router.patch("/courses/{course_id}")
async def update_course(course_id: str, body: CourseUpdate, user_id: str = Depends(get_current_user_id)):
    db = get_db()
    course = await db.courses.find_one({"id": course_id})
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    if course["teacher_id"] != user_id:
        raise HTTPException(status_code=403, detail="Not your course")
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if updates:
        await db.courses.update_one({"id": course_id}, {"$set": updates})
    return await db.courses.find_one({"id": course_id}, {"_id": 0})


@router.post("/courses/ai-generate")
async def ai_generate_course(body: AICourseRequest, user_id: str = Depends(get_current_user_id)):
    user = await get_user_doc(user_id)
    generated = await generate_course(
        title=body.title,
        description=body.description or "",
        dialect=body.dialect,
        level=body.level,
        topics=body.topics,
        lessons_count=body.lessons_count,
    )
    lessons = [Lesson(**l) for l in generated.get("lessons", [])]
    course = Course(
        teacher_id=user_id,
        teacher_name=user["name"],
        title=body.title,
        description=generated.get("description", body.description or ""),
        dialect=body.dialect,
        level=body.level,
        topics=body.topics,
        tags=generated.get("tags", []),
        lessons=lessons,
        is_ai_generated=True,
    )
    await get_db().courses.insert_one(course.model_dump())
    return course.model_dump()


@router.post("/courses/{course_id}/publish")
async def publish_course(course_id: str, user_id: str = Depends(get_current_user_id)):
    db = get_db()
    course = await db.courses.find_one({"id": course_id})
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    if course["teacher_id"] != user_id:
        raise HTTPException(status_code=403, detail="Not your course")
    await db.courses.update_one({"id": course_id}, {"$set": {"published": True}})
    return {"published": True}


@router.get("/teacher/courses")
async def teacher_courses(user_id: str = Depends(get_current_user_id)):
    docs = await get_db().courses.find({"teacher_id": user_id}, {"_id": 0}).to_list(200)
    return docs


# ---------- Lesson editor ----------
async def _ensure_teacher_owns(course_id: str, user_id: str) -> dict:
    course = await get_db().courses.find_one({"id": course_id})
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    if course["teacher_id"] != user_id:
        raise HTTPException(status_code=403, detail="Not your course")
    return course


@router.post("/courses/{course_id}/lessons")
async def add_lesson(course_id: str, body: LessonCreate, user_id: str = Depends(get_current_user_id)):
    await _ensure_teacher_owns(course_id, user_id)
    lesson = Lesson(**body.model_dump())
    await get_db().courses.update_one(
        {"id": course_id},
        {"$push": {"lessons": lesson.model_dump()}},
    )
    return lesson.model_dump()


@router.patch("/courses/{course_id}/lessons/{lesson_id}")
async def edit_lesson(course_id: str, lesson_id: str, body: LessonUpdate, user_id: str = Depends(get_current_user_id)):
    course = await _ensure_teacher_owns(course_id, user_id)
    lessons = course.get("lessons", [])
    idx = next((i for i, l in enumerate(lessons) if l.get("id") == lesson_id), -1)
    if idx == -1:
        raise HTTPException(status_code=404, detail="Lesson not found")
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    set_ops = {f"lessons.{idx}.{k}": v for k, v in updates.items()}
    if set_ops:
        await get_db().courses.update_one({"id": course_id}, {"$set": set_ops})
    return await get_db().courses.find_one({"id": course_id}, {"_id": 0})


@router.delete("/courses/{course_id}/lessons/{lesson_id}")
async def delete_lesson(course_id: str, lesson_id: str, user_id: str = Depends(get_current_user_id)):
    await _ensure_teacher_owns(course_id, user_id)
    await get_db().courses.update_one(
        {"id": course_id},
        {"$pull": {"lessons": {"id": lesson_id}}},
    )
    return {"ok": True}


@router.post("/courses/{course_id}/lessons/reorder")
async def reorder_lessons(course_id: str, body: LessonReorder, user_id: str = Depends(get_current_user_id)):
    course = await _ensure_teacher_owns(course_id, user_id)
    lessons = course.get("lessons", [])
    by_id = {l.get("id"): l for l in lessons}
    ordered = [by_id[i] for i in body.lesson_ids if i in by_id]
    # append any lessons not mentioned to the end to avoid data loss
    mentioned = set(body.lesson_ids)
    for l in lessons:
        if l.get("id") not in mentioned:
            ordered.append(l)
    await get_db().courses.update_one({"id": course_id}, {"$set": {"lessons": ordered}})
    return await get_db().courses.find_one({"id": course_id}, {"_id": 0})


# ---------- SCORM 1.2 ----------
@router.post("/courses/{course_id}/scorm")
async def upload_scorm(course_id: str, file: UploadFile = File(...), user_id: str = Depends(get_current_user_id)):
    await _ensure_teacher_owns(course_id, user_id)
    content = await file.read()
    try:
        from scorm_service import validate_upload, detect_scorm_version, SCORM_CONTENT_DIR
        validate_upload(file.content_type, len(content))
        entry_href = extract_scorm_package(course_id, content)
        scorm_version = detect_scorm_version(SCORM_CONTENT_DIR / course_id)
    except ScormError as e:
        raise HTTPException(status_code=400, detail=str(e))
    scorm_url = f"/api/scorm/{course_id}/{entry_href}"
    await get_db().courses.update_one(
        {"id": course_id},
        {"$set": {"is_scorm": True, "scorm_url": scorm_url, "scorm_version": scorm_version}},
    )
    return {"scorm_url": scorm_url, "entry_href": entry_href, "scorm_version": scorm_version}


@router.delete("/courses/{course_id}/scorm")
async def remove_scorm(course_id: str, user_id: str = Depends(get_current_user_id)):
    await _ensure_teacher_owns(course_id, user_id)
    remove_scorm_package(course_id)
    db = get_db()
    await db.courses.update_one(
        {"id": course_id},
        {"$set": {"is_scorm": False, "scorm_url": None}},
    )
    # Cascade-delete tracking rows so learners get a clean slate if course is re-uploaded
    await db.scorm_tracking.delete_many({"course_id": course_id})
    return {"ok": True}


@router.post("/courses/{course_id}/scorm/track")
async def track_scorm(course_id: str, body: ScormTracking, user_id: str = Depends(get_current_user_id)):
    """Persist CMI subset on Commit/Finish from the SCORM player.

    Caller must be enrolled in the course.
    """
    db = get_db()
    enr = await db.enrollments.find_one({"user_id": user_id, "course_id": course_id})
    if not enr:
        raise HTTPException(status_code=400, detail="Not enrolled in this course")

    doc = {
        "user_id": user_id,
        "course_id": course_id,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        **{k: v for k, v in body.model_dump().items() if v is not None},
    }
    await db.scorm_tracking.update_one(
        {"user_id": user_id, "course_id": course_id},
        {"$set": doc},
        upsert=True,
    )

    # If the SCO reports passed/completed, mark enrollment as 100 %.
    status_value = (body.lesson_status or "").lower()
    completion_2004 = (body.completion_status or "").lower()
    success_2004 = (body.success_status or "").lower()
    is_done = (
        status_value in ("passed", "completed")
        or completion_2004 == "completed"
        or success_2004 == "passed"
    )
    if is_done:
        if enr.get("progress_pct", 0) < 100:
            await db.enrollments.update_one(
                {"user_id": user_id, "course_id": course_id},
                {"$set": {"progress_pct": 100.0, "last_active": datetime.now(timezone.utc).isoformat()}},
            )
            await db.users.update_one({"id": user_id}, {"$inc": {"xp": 40}})
            fresh = await db.users.find_one({"id": user_id})
            await db.users.update_one({"id": user_id}, {"$set": {"level": xp_to_level(fresh.get("xp", 0))}})
            await bump_streak(user_id)
    return {"ok": True}


@router.get("/courses/{course_id}/scorm/tracking")
async def get_scorm_tracking(course_id: str, user_id: str = Depends(get_current_user_id)):
    doc = await get_db().scorm_tracking.find_one(
        {"user_id": user_id, "course_id": course_id}, {"_id": 0}
    )
    return doc or {}


# ---------- Enrollment ----------
@router.post("/courses/{course_id}/enroll")
async def enroll(course_id: str, user_id: str = Depends(get_current_user_id)):
    db = get_db()
    course = await db.courses.find_one({"id": course_id})
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    existing = await db.enrollments.find_one({"user_id": user_id, "course_id": course_id})
    if existing:
        return strip_mongo(existing)
    en = Enrollment(user_id=user_id, course_id=course_id, course_title=course.get("title", ""))
    await db.enrollments.insert_one(en.model_dump())
    await db.courses.update_one({"id": course_id}, {"$inc": {"enrolled_count": 1}})
    return en.model_dump()


@router.get("/enrollments/my")
async def my_enrollments(user_id: str = Depends(get_current_user_id)):
    docs = await get_db().enrollments.find({"user_id": user_id}, {"_id": 0}).to_list(200)
    return docs


@router.post("/courses/{course_id}/lessons/{lesson_id}/complete")
async def complete_lesson(course_id: str, lesson_id: str, user_id: str = Depends(get_current_user_id)):
    db = get_db()
    course = await db.courses.find_one({"id": course_id})
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    enr = await db.enrollments.find_one({"user_id": user_id, "course_id": course_id})
    if not enr:
        raise HTTPException(status_code=400, detail="Not enrolled")
    completed = set(enr.get("completed_lessons", []))
    already = lesson_id in completed
    completed.add(lesson_id)
    total = max(1, len(course.get("lessons", [])))
    progress = round(100 * len(completed) / total, 1)

    await db.enrollments.update_one(
        {"user_id": user_id, "course_id": course_id},
        {"$set": {
            "completed_lessons": list(completed),
            "progress_pct": progress,
            "last_active": datetime.now(timezone.utc).isoformat(),
        }},
    )
    if not already:
        gained = 20
        await db.users.update_one({"id": user_id}, {"$inc": {"xp": gained}})
        user = await db.users.find_one({"id": user_id})
        await db.users.update_one({"id": user_id}, {"$set": {"level": xp_to_level(user.get("xp", 0))}})
        await bump_streak(user_id)
    return {"progress_pct": progress, "completed": list(completed)}


# ---------- Teachers directory ----------
@router.get("/teachers")
async def list_teachers():
    docs = await get_db().users.find(
        {"role": "teacher"},
        {"_id": 0, "hashed_password": 0},
    ).limit(100).to_list(100)
    return docs
