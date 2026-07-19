"""Bonjour — French Language LMS backend."""
import os
import logging
import asyncio
import json
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import Optional

from fastapi import FastAPI, APIRouter, HTTPException, Depends, status, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

import models  # noqa: E402
from models import (
    UserRegister, UserLogin, UserPublic, UserUpdate, AuthResponse,
    Course, CourseCreate, AICourseRequest, Lesson,
    Enrollment,
    Flashcard, FlashcardCreate, FlashcardReview,
    PracticeRoom, PracticeRoomCreate,
    PrivateClass, PrivateClassRequest,
    UserStats,
    AIChatMessage, AIExerciseRequest,
)
from auth import hash_password, verify_password, create_token, get_current_user_id
from ai_service import (
    generate_course, generate_exercises, generate_flashcards_for_topic,
    conversation_partner_stream,
)
from gamification import ALL_BADGES, BADGE_MAP, xp_to_level, check_badges
from sm2 import sm2_update

# ============ Setup ============
mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ["DB_NAME"]]

app = FastAPI(title="Bonjour LMS API")
api_router = APIRouter(prefix="/api")

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("bonjour")


# ============ Helpers ============
def strip_mongo(doc: dict) -> dict:
    if doc and "_id" in doc:
        doc.pop("_id", None)
    return doc


async def get_user_doc(user_id: str) -> dict:
    doc = await db.users.find_one({"id": user_id})
    if not doc:
        raise HTTPException(status_code=404, detail="User not found")
    return strip_mongo(doc)


async def user_public(user_id: str) -> UserPublic:
    doc = await get_user_doc(user_id)
    return UserPublic(**doc)


# ============ AUTH ============
@api_router.post("/auth/register", response_model=AuthResponse)
async def register(body: UserRegister):
    existing = await db.users.find_one({"email": body.email.lower()})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    user = UserPublic(
        id=models.new_id(),
        email=body.email.lower(),
        name=body.name,
        role=body.role,
        dialect_preference=body.dialect_preference,
    )
    doc = user.model_dump()
    doc["hashed_password"] = hash_password(body.password)
    await db.users.insert_one(doc)
    token = create_token(user.id, user.email, user.role)
    return AuthResponse(token=token, user=user)


@api_router.post("/auth/login", response_model=AuthResponse)
async def login(body: UserLogin):
    doc = await db.users.find_one({"email": body.email.lower()})
    if not doc or not verify_password(body.password, doc.get("hashed_password", "")):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    doc = strip_mongo(doc)
    doc.pop("hashed_password", None)
    user = UserPublic(**doc)
    token = create_token(user.id, user.email, user.role)
    return AuthResponse(token=token, user=user)


@api_router.get("/auth/me", response_model=UserPublic)
async def me(user_id: str = Depends(get_current_user_id)):
    return await user_public(user_id)


@api_router.patch("/auth/me", response_model=UserPublic)
async def update_me(body: UserUpdate, user_id: str = Depends(get_current_user_id)):
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if updates:
        await db.users.update_one({"id": user_id}, {"$set": updates})
    return await user_public(user_id)


# ============ COURSES ============
@api_router.get("/courses")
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
    docs = await db.courses.find(query, {"_id": 0}).limit(limit).to_list(limit)
    return docs


@api_router.get("/courses/{course_id}")
async def get_course(course_id: str):
    doc = await db.courses.find_one({"id": course_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Course not found")
    return doc


@api_router.post("/courses")
async def create_course(body: CourseCreate, user_id: str = Depends(get_current_user_id)):
    user = await get_user_doc(user_id)
    if user["role"] not in ("teacher", "community"):
        raise HTTPException(status_code=403, detail="Only teachers can create courses")
    course = Course(
        teacher_id=user_id,
        teacher_name=user["name"],
        **body.model_dump(),
    )
    await db.courses.insert_one(course.model_dump())
    return course.model_dump()


@api_router.post("/courses/ai-generate")
async def ai_generate_course(body: AICourseRequest, user_id: str = Depends(get_current_user_id)):
    """Generate a full course using AI and save it as draft owned by the current user."""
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
    await db.courses.insert_one(course.model_dump())
    return course.model_dump()


@api_router.post("/courses/{course_id}/publish")
async def publish_course(course_id: str, user_id: str = Depends(get_current_user_id)):
    course = await db.courses.find_one({"id": course_id})
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    if course["teacher_id"] != user_id:
        raise HTTPException(status_code=403, detail="Not your course")
    await db.courses.update_one({"id": course_id}, {"$set": {"published": True}})
    return {"published": True}


@api_router.get("/teacher/courses")
async def teacher_courses(user_id: str = Depends(get_current_user_id)):
    docs = await db.courses.find({"teacher_id": user_id}, {"_id": 0}).to_list(200)
    return docs


# ============ ENROLLMENT ============
@api_router.post("/courses/{course_id}/enroll")
async def enroll(course_id: str, user_id: str = Depends(get_current_user_id)):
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


@api_router.get("/enrollments/my")
async def my_enrollments(user_id: str = Depends(get_current_user_id)):
    docs = await db.enrollments.find({"user_id": user_id}, {"_id": 0}).to_list(200)
    return docs


@api_router.post("/courses/{course_id}/lessons/{lesson_id}/complete")
async def complete_lesson(course_id: str, lesson_id: str, user_id: str = Depends(get_current_user_id)):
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
        # Award XP
        gained = 20
        await db.users.update_one({"id": user_id}, {"$inc": {"xp": gained}})
        user = await db.users.find_one({"id": user_id})
        new_level = xp_to_level(user.get("xp", 0))
        await db.users.update_one({"id": user_id}, {"$set": {"level": new_level}})
    return {"progress_pct": progress, "completed": list(completed)}


# ============ FLASHCARDS ============
@api_router.post("/flashcards")
async def create_flashcard(body: FlashcardCreate, user_id: str = Depends(get_current_user_id)):
    fc = Flashcard(user_id=user_id, **body.model_dump())
    await db.flashcards.insert_one(fc.model_dump())
    return fc.model_dump()


@api_router.get("/flashcards/due")
async def due_flashcards(user_id: str = Depends(get_current_user_id), limit: int = 20):
    now = datetime.now(timezone.utc).isoformat()
    docs = await db.flashcards.find(
        {"user_id": user_id, "due_date": {"$lte": now}}, {"_id": 0}
    ).limit(limit).to_list(limit)
    return docs


@api_router.get("/flashcards/all")
async def all_flashcards(user_id: str = Depends(get_current_user_id)):
    docs = await db.flashcards.find({"user_id": user_id}, {"_id": 0}).to_list(500)
    return docs


@api_router.post("/flashcards/{card_id}/review")
async def review_flashcard(card_id: str, body: FlashcardReview, user_id: str = Depends(get_current_user_id)):
    doc = await db.flashcards.find_one({"id": card_id, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Flashcard not found")
    ef, interval, reps, next_due = sm2_update(
        doc.get("ef", 2.5), doc.get("interval", 0), doc.get("repetitions", 0), body.quality
    )
    await db.flashcards.update_one(
        {"id": card_id},
        {"$set": {
            "ef": ef,
            "interval": interval,
            "repetitions": reps,
            "due_date": next_due,
            "last_reviewed": datetime.now(timezone.utc).isoformat(),
        }},
    )
    # Award small XP
    await db.users.update_one({"id": user_id}, {"$inc": {"xp": 2}})
    return {"ef": ef, "interval": interval, "repetitions": reps, "next_due": next_due}


@api_router.post("/flashcards/ai-generate")
async def ai_generate_flashcards(body: AIExerciseRequest, user_id: str = Depends(get_current_user_id)):
    """Generate AI flashcards for a topic and save them."""
    cards = await generate_flashcards_for_topic(body.topic, body.level, body.count)
    saved = []
    for c in cards:
        fc = Flashcard(
            user_id=user_id,
            front=c.get("front", ""),
            back=c.get("back", ""),
            example=c.get("example"),
        )
        await db.flashcards.insert_one(fc.model_dump())
        saved.append(fc.model_dump())
    return saved


# ============ AI EXERCISES (ad-hoc) ============
@api_router.post("/ai/exercises")
async def ai_exercises(body: AIExerciseRequest, user_id: str = Depends(get_current_user_id)):
    exercises = await generate_exercises(body.topic, body.level, body.count)
    return exercises


# ============ AI CONVERSATION PARTNER (SSE stream) ============
@api_router.post("/ai/conversation")
async def ai_conversation(body: AIChatMessage, user_id: str = Depends(get_current_user_id)):
    session_id = body.session_id or f"conv-{user_id}"

    async def gen():
        try:
            async for chunk in conversation_partner_stream(
                session_id=session_id,
                user_text=body.text,
                dialect=body.dialect,
                level=body.level,
            ):
                yield f"data: {json.dumps({'text': chunk})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"
        except Exception as e:
            logger.exception("AI conversation error")
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ============ PRACTICE (WebRTC rooms) ============
@api_router.post("/practice/rooms", response_model=PracticeRoom)
async def create_practice_room(body: PracticeRoomCreate, user_id: str = Depends(get_current_user_id)):
    user = await get_user_doc(user_id)
    room = PracticeRoom(
        host_id=user_id,
        host_name=user["name"],
        duration_min=body.duration_min,
        topic=body.topic,
        level=body.level,
        dialect=body.dialect,
    )
    await db.practice_rooms.insert_one(room.model_dump())
    return room


@api_router.get("/practice/rooms")
async def list_practice_rooms():
    docs = await db.practice_rooms.find(
        {"status": "open"}, {"_id": 0}
    ).sort("created_at", -1).limit(50).to_list(50)
    return docs


@api_router.get("/practice/rooms/{room_id}")
async def get_practice_room(room_id: str):
    doc = await db.practice_rooms.find_one({"id": room_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Room not found")
    return doc


@api_router.post("/practice/rooms/{room_id}/join")
async def join_practice_room(room_id: str, user_id: str = Depends(get_current_user_id)):
    room = await db.practice_rooms.find_one({"id": room_id})
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    if room["host_id"] == user_id:
        return strip_mongo(room)
    if room["status"] != "open" and room.get("guest_id") != user_id:
        raise HTTPException(status_code=400, detail="Room not available")
    user = await get_user_doc(user_id)
    await db.practice_rooms.update_one(
        {"id": room_id},
        {"$set": {
            "guest_id": user_id,
            "guest_name": user["name"],
            "status": "matched",
        }},
    )
    return await db.practice_rooms.find_one({"id": room_id}, {"_id": 0})


@api_router.post("/practice/rooms/{room_id}/complete")
async def complete_practice_room(room_id: str, user_id: str = Depends(get_current_user_id)):
    room = await db.practice_rooms.find_one({"id": room_id})
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    if user_id not in (room["host_id"], room.get("guest_id")):
        raise HTTPException(status_code=403, detail="Not in room")
    await db.practice_rooms.update_one(
        {"id": room_id},
        {"$set": {"status": "completed", "ended_at": datetime.now(timezone.utc).isoformat()}},
    )
    # Award XP for practice
    xp_gained = room.get("duration_min", 10)
    for uid in [room["host_id"], room.get("guest_id")]:
        if uid:
            await db.users.update_one({"id": uid}, {"$inc": {"xp": xp_gained}})
    return {"ok": True, "xp_gained": xp_gained}


# ============ PRIVATE CLASSES ============
@api_router.post("/private-classes", response_model=PrivateClass)
async def request_private_class(body: PrivateClassRequest, user_id: str = Depends(get_current_user_id)):
    learner = await get_user_doc(user_id)
    teacher = await db.users.find_one({"id": body.teacher_id})
    if not teacher or teacher.get("role") != "teacher":
        raise HTTPException(status_code=404, detail="Teacher not found")
    pc = PrivateClass(
        learner_id=user_id,
        learner_name=learner["name"],
        teacher_id=body.teacher_id,
        teacher_name=teacher["name"],
        topic=body.topic,
        requested_date=body.requested_date,
        duration_min=body.duration_min,
        notes=body.notes,
    )
    await db.private_classes.insert_one(pc.model_dump())
    return pc


@api_router.get("/private-classes/my")
async def my_private_classes(user_id: str = Depends(get_current_user_id)):
    docs = await db.private_classes.find(
        {"$or": [{"learner_id": user_id}, {"teacher_id": user_id}]},
        {"_id": 0},
    ).sort("created_at", -1).to_list(200)
    return docs


@api_router.post("/private-classes/{pc_id}/accept")
async def accept_private_class(pc_id: str, user_id: str = Depends(get_current_user_id)):
    pc = await db.private_classes.find_one({"id": pc_id})
    if not pc:
        raise HTTPException(status_code=404, detail="Not found")
    if pc["teacher_id"] != user_id:
        raise HTTPException(status_code=403, detail="Not your class")
    # Create a meeting room
    room = PracticeRoom(
        host_id=pc["teacher_id"],
        host_name=pc["teacher_name"],
        guest_id=pc["learner_id"],
        guest_name=pc["learner_name"],
        duration_min=pc.get("duration_min", 60),
        topic=pc["topic"],
        status="matched",
    )
    await db.practice_rooms.insert_one(room.model_dump())
    await db.private_classes.update_one(
        {"id": pc_id},
        {"$set": {"status": "accepted", "meeting_room_id": room.id}},
    )
    return await db.private_classes.find_one({"id": pc_id}, {"_id": 0})


@api_router.post("/private-classes/{pc_id}/decline")
async def decline_private_class(pc_id: str, user_id: str = Depends(get_current_user_id)):
    pc = await db.private_classes.find_one({"id": pc_id})
    if not pc or pc["teacher_id"] != user_id:
        raise HTTPException(status_code=403, detail="Not allowed")
    await db.private_classes.update_one({"id": pc_id}, {"$set": {"status": "declined"}})
    return {"ok": True}


# ============ TEACHERS DIRECTORY ============
@api_router.get("/teachers")
async def list_teachers():
    docs = await db.users.find(
        {"role": "teacher"},
        {"_id": 0, "hashed_password": 0},
    ).limit(100).to_list(100)
    return docs


# ============ STATS / GAMIFICATION ============
@api_router.get("/me/stats", response_model=UserStats)
async def my_stats(user_id: str = Depends(get_current_user_id)):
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


@api_router.get("/leaderboard")
async def leaderboard(limit: int = 20):
    docs = await db.users.find(
        {}, {"_id": 0, "hashed_password": 0}
    ).sort("xp", -1).limit(limit).to_list(limit)
    return docs


@api_router.get("/badges/all")
async def all_badges():
    return [b.model_dump() for b in ALL_BADGES]


# ============ WEBRTC SIGNALING (WebSocket) ============
class RoomChannel:
    def __init__(self):
        self.peers: dict[str, WebSocket] = {}

    async def add(self, peer_id: str, ws: WebSocket):
        self.peers[peer_id] = ws

    async def remove(self, peer_id: str):
        self.peers.pop(peer_id, None)

    async def broadcast(self, sender_id: str, message: dict):
        stale: list[str] = []
        for pid, ws in list(self.peers.items()):
            if pid == sender_id:
                continue
            try:
                await ws.send_json(message)
            except Exception:
                stale.append(pid)
        for pid in stale:
            self.peers.pop(pid, None)


rooms: dict[str, RoomChannel] = {}


@app.websocket("/api/ws/signal/{room_id}")
async def ws_signal(websocket: WebSocket, room_id: str, peer_id: str, name: str = ""):
    await websocket.accept()
    channel = rooms.setdefault(room_id, RoomChannel())
    await channel.add(peer_id, websocket)
    # Notify others of the new peer
    await channel.broadcast(peer_id, {"type": "peer-joined", "peer_id": peer_id, "name": name})
    # Send list of existing peers to the new peer
    existing = [pid for pid in channel.peers.keys() if pid != peer_id]
    await websocket.send_json({"type": "peers", "peers": existing})
    try:
        while True:
            msg = await websocket.receive_json()
            # Relay every message to peers (offer/answer/candidate/chat)
            msg["from"] = peer_id
            target = msg.get("to")
            if target and target in channel.peers:
                try:
                    await channel.peers[target].send_json(msg)
                except Exception:
                    pass
            else:
                await channel.broadcast(peer_id, msg)
    except WebSocketDisconnect:
        pass
    finally:
        await channel.remove(peer_id)
        await channel.broadcast(peer_id, {"type": "peer-left", "peer_id": peer_id})
        if not channel.peers:
            rooms.pop(room_id, None)


# ============ HEALTH ============
@api_router.get("/")
async def root():
    return {"service": "Bonjour LMS", "status": "ok"}


app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
