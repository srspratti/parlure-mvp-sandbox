"""Pydantic models for the Bonjour LMS platform."""
from datetime import datetime, timezone
from typing import Optional, List, Literal
from pydantic import BaseModel, Field, ConfigDict, EmailStr
import uuid


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id() -> str:
    return str(uuid.uuid4())


# ============ USER ============
Role = Literal["learner", "teacher", "community"]
Dialect = Literal["quebec", "european", "both"]
Level = Literal["A1", "A2", "B1", "B2", "C1", "C2"]


class UserPublic(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    email: str
    name: str
    role: Role
    dialect_preference: Dialect = "both"
    xp: int = 0
    streak: int = 0
    level: Level = "A1"
    bio: Optional[str] = None
    avatar_url: Optional[str] = None
    last_active_date: Optional[str] = None  # YYYY-MM-DD, used for streak
    hourly_rate: Optional[float] = None  # USD/hour for teachers (private classes)
    created_at: str = Field(default_factory=now_iso)


class UserDoc(UserPublic):
    hashed_password: str


class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    name: str = Field(min_length=1)
    role: Role = "learner"
    dialect_preference: Dialect = "both"


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserUpdate(BaseModel):
    name: Optional[str] = None
    bio: Optional[str] = None
    dialect_preference: Optional[Dialect] = None
    level: Optional[Level] = None
    hourly_rate: Optional[float] = None


class AuthResponse(BaseModel):
    token: str
    user: UserPublic


# ============ COURSE ============
class Exercise(BaseModel):
    id: str = Field(default_factory=new_id)
    kind: Literal["mcq", "fill_blank", "match", "translate", "listen", "speak"]
    prompt: str
    options: Optional[List[str]] = None
    answer: str
    explanation: Optional[str] = None


class Lesson(BaseModel):
    id: str = Field(default_factory=new_id)
    title: str
    summary: str = ""
    content_md: str = ""  # Markdown content
    vocabulary: List[dict] = Field(default_factory=list)  # [{"fr": "...", "en": "...", "example": "..."}]
    exercises: List[Exercise] = Field(default_factory=list)
    duration_min: int = 15


class Course(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=new_id)
    teacher_id: str
    teacher_name: str = ""
    title: str
    description: str
    dialect: Dialect = "both"
    level: Level = "A1"
    topics: List[str] = Field(default_factory=list)
    schedule: Optional[str] = None
    lessons: List[Lesson] = Field(default_factory=list)
    is_ai_generated: bool = False
    is_scorm: bool = False
    scorm_url: Optional[str] = None
    cover_url: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    published: bool = True
    enrolled_count: int = 0
    rating: float = 0.0
    created_at: str = Field(default_factory=now_iso)


class CourseCreate(BaseModel):
    title: str
    description: str
    dialect: Dialect = "both"
    level: Level = "A1"
    topics: List[str] = Field(default_factory=list)
    schedule: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    cover_url: Optional[str] = None


class AICourseRequest(BaseModel):
    title: str
    description: Optional[str] = None
    dialect: Dialect = "both"
    level: Level = "A1"
    topics: List[str]
    lessons_count: int = 5


class CourseUpdate(BaseModel):
    """Teacher can edit any subset of these on their course."""
    title: Optional[str] = None
    description: Optional[str] = None
    dialect: Optional[Dialect] = None
    level: Optional[Level] = None
    topics: Optional[List[str]] = None
    tags: Optional[List[str]] = None
    cover_url: Optional[str] = None
    schedule: Optional[str] = None
    published: Optional[bool] = None


class LessonCreate(BaseModel):
    title: str
    summary: str = ""
    content_md: str = ""
    vocabulary: List[dict] = Field(default_factory=list)
    exercises: List[Exercise] = Field(default_factory=list)
    duration_min: int = 15


class LessonUpdate(BaseModel):
    title: Optional[str] = None
    summary: Optional[str] = None
    content_md: Optional[str] = None
    vocabulary: Optional[List[dict]] = None
    exercises: Optional[List[Exercise]] = None
    duration_min: Optional[int] = None


class LessonReorder(BaseModel):
    lesson_ids: List[str]  # new order of lesson ids


# ============ SCORM ============
class ScormTracking(BaseModel):
    """SCORM 1.2 + 2004 CMI subset persisted on Commit/Finish."""
    # SCORM 1.2
    lesson_status: Optional[str] = None
    score_raw: Optional[float] = None
    score_max: Optional[float] = None
    score_min: Optional[float] = None
    session_time: Optional[str] = None
    total_time: Optional[str] = None
    location: Optional[str] = None
    suspend_data: Optional[str] = None
    # SCORM 2004
    completion_status: Optional[str] = None  # completed | incomplete | not attempted | unknown
    success_status: Optional[str] = None  # passed | failed | unknown
    score_scaled: Optional[float] = None  # -1.0 .. 1.0


# ============ ENROLLMENT ============
class Enrollment(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=new_id)
    user_id: str
    course_id: str
    course_title: str = ""
    current_lesson_index: int = 0
    completed_lessons: List[str] = Field(default_factory=list)
    progress_pct: float = 0.0
    xp_earned: int = 0
    enrolled_at: str = Field(default_factory=now_iso)
    last_active: str = Field(default_factory=now_iso)


# ============ FLASHCARD (SM-2) ============
class Flashcard(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=new_id)
    user_id: str
    course_id: Optional[str] = None
    front: str
    back: str
    example: Optional[str] = None
    ef: float = 2.5
    interval: int = 0
    repetitions: int = 0
    due_date: str = Field(default_factory=now_iso)
    last_reviewed: Optional[str] = None
    created_at: str = Field(default_factory=now_iso)


class FlashcardCreate(BaseModel):
    front: str
    back: str
    example: Optional[str] = None
    course_id: Optional[str] = None


class FlashcardReview(BaseModel):
    quality: int = Field(ge=0, le=5)  # 0=again, 3=hard, 4=good, 5=easy


# ============ PRACTICE / WEBRTC ============
class PracticeRoom(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=new_id)
    host_id: str
    host_name: str
    guest_id: Optional[str] = None
    guest_name: Optional[str] = None
    duration_min: int = 10
    topic: Optional[str] = None
    level: Level = "A1"
    dialect: Dialect = "both"
    status: Literal["open", "matched", "in_call", "completed", "cancelled"] = "open"
    created_at: str = Field(default_factory=now_iso)
    started_at: Optional[str] = None
    ended_at: Optional[str] = None


class PracticeRoomCreate(BaseModel):
    duration_min: int = 10
    topic: Optional[str] = None
    level: Level = "A1"
    dialect: Dialect = "both"


# ============ PRIVATE CLASS ============
class PrivateClass(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=new_id)
    learner_id: str
    learner_name: str
    teacher_id: str
    teacher_name: str
    topic: str
    requested_date: str
    duration_min: int = 60
    price: float = 0.0
    status: Literal["requested", "accepted", "declined", "completed", "cancelled"] = "requested"
    meeting_room_id: Optional[str] = None
    notes: Optional[str] = None
    created_at: str = Field(default_factory=now_iso)


class PrivateClassRequest(BaseModel):
    teacher_id: str
    topic: str
    requested_date: str
    duration_min: int = 60
    notes: Optional[str] = None


# ============ GAMIFICATION ============
class Badge(BaseModel):
    id: str
    name: str
    description: str
    icon: str  # lucide icon name
    criteria: str


class UserBadge(BaseModel):
    model_config = ConfigDict(extra="ignore")
    user_id: str
    badge_id: str
    earned_at: str = Field(default_factory=now_iso)


class UserStats(BaseModel):
    xp: int = 0
    streak: int = 0
    level: Level = "A1"
    total_lessons_completed: int = 0
    total_practice_minutes: int = 0
    total_flashcards_reviewed: int = 0
    badges: List[Badge] = Field(default_factory=list)


# ============ AI ============
class AIChatMessage(BaseModel):
    text: str
    session_id: Optional[str] = None
    dialect: Dialect = "both"
    level: Level = "A1"


class AIExerciseRequest(BaseModel):
    topic: str
    level: Level = "A1"
    count: int = 5
