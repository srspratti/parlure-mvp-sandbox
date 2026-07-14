"""Parlure core data model.

Progress events are stored xAPI-shaped (actor / verb / object / result)
so a future Learning Record Store or SCORM export has a clean source.
"""
import json
from datetime import datetime, timezone

from sqlalchemy import (Boolean, DateTime, Float, ForeignKey, Integer,
                        String, Text, UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(16), default="learner")   # learner|teacher|admin
    tier: Mapped[str] = mapped_column(String(16), default="basic")     # basic|premium|gold
    locale: Mapped[str] = mapped_column(String(8), default="fr-CA")
    # Law 25: explicit, revocable, timestamped consents (JSON dict).
    consent_flags: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    def consents(self) -> dict:
        return json.loads(self.consent_flags or "{}")


class Course(Base):
    __tablename__ = "courses"
    id: Mapped[int] = mapped_column(primary_key=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="draft")   # draft|published
    language_variant: Mapped[str] = mapped_column(String(8), default="fr-CA")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    teacher: Mapped["User"] = relationship()
    modules: Mapped[list["Module"]] = relationship(
        back_populates="course", order_by="Module.order_index",
        cascade="all, delete-orphan")


class Module(Base):
    __tablename__ = "modules"
    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    order_index: Mapped[int] = mapped_column(Integer, default=0)
    title: Mapped[str] = mapped_column(String(200))
    mandatory: Mapped[bool] = mapped_column(Boolean, default=True)
    est_minutes: Mapped[int] = mapped_column(Integer, default=15)

    course: Mapped["Course"] = relationship(back_populates="modules")
    lessons: Mapped[list["Lesson"]] = relationship(
        back_populates="module", order_by="Lesson.order_index",
        cascade="all, delete-orphan")
    prereqs: Mapped[list["ModulePrereq"]] = relationship(
        foreign_keys="ModulePrereq.module_id", cascade="all, delete-orphan")


class ModulePrereq(Base):
    """`module_id` unlocks only after `requires_module_id` is complete
    (all lessons done; quiz lessons passed at >= min_quiz_score)."""
    __tablename__ = "module_prereqs"
    id: Mapped[int] = mapped_column(primary_key=True)
    module_id: Mapped[int] = mapped_column(ForeignKey("modules.id"))
    requires_module_id: Mapped[int] = mapped_column(ForeignKey("modules.id"))
    min_quiz_score: Mapped[int] = mapped_column(Integer, default=70)


class Lesson(Base):
    __tablename__ = "lessons"
    id: Mapped[int] = mapped_column(primary_key=True)
    module_id: Mapped[int] = mapped_column(ForeignKey("modules.id"))
    order_index: Mapped[int] = mapped_column(Integer, default=0)
    title: Mapped[str] = mapped_column(String(200))
    # text | audio | video | quiz | speaking | h5p
    type: Mapped[str] = mapped_column(String(16), default="text")
    est_minutes: Mapped[int] = mapped_column(Integer, default=5)
    content_json: Mapped[str] = mapped_column(Text, default="{}")
    ai_generated: Mapped[bool] = mapped_column(Boolean, default=False)

    module: Mapped["Module"] = relationship(back_populates="lessons")

    def content(self) -> dict:
        return json.loads(self.content_json or "{}")


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("user_id", "course_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ProgressEvent(Base):
    """xAPI-shaped statement: (actor) user_id (verb) on (object) lesson_id."""
    __tablename__ = "progress_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id"), index=True)
    verb: Mapped[str] = mapped_column(String(24))          # completed | scored | attempted
    score: Mapped[float | None] = mapped_column(Float, nullable=True)  # 0..100 for quizzes
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class VoiceThread(Base):
    __tablename__ = "voice_threads"
    id: Mapped[int] = mapped_column(primary_key=True)
    learner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    title: Mapped[str] = mapped_column(String(200), default="Pratique orale")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    messages: Mapped[list["VoiceMessage"]] = relationship(
        back_populates="thread", order_by="VoiceMessage.created_at",
        cascade="all, delete-orphan")


class VoiceMessage(Base):
    __tablename__ = "voice_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    thread_id: Mapped[int] = mapped_column(ForeignKey("voice_threads.id"))
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    media_path: Mapped[str] = mapped_column(String(500))
    duration_s: Mapped[int] = mapped_column(Integer, default=0)
    text_note: Mapped[str] = mapped_column(Text, default="")
    transcript: Mapped[str | None] = mapped_column(Text, nullable=True)   # STT hook
    ai_notes: Mapped[str | None] = mapped_column(Text, nullable=True)     # teacher-only draft
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    thread: Mapped["VoiceThread"] = relationship(back_populates="messages")


class Question(Base):
    __tablename__ = "questions"
    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), index=True)
    learner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    text: Mapped[str] = mapped_column(Text)
    # pending -> answered ; deflected = resolved by an existing answer
    status: Mapped[str] = mapped_column(String(16), default="pending")
    deflected_by_id: Mapped[int | None] = mapped_column(ForeignKey("questions.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    answer: Mapped["Answer | None"] = relationship(
        back_populates="question", uselist=False,
        foreign_keys="Answer.question_id", cascade="all, delete-orphan")
    learner: Mapped["User"] = relationship(foreign_keys=[learner_id])


class Answer(Base):
    __tablename__ = "answers"
    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id"))
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    text: Mapped[str] = mapped_column(Text)
    is_private: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    question: Mapped["Question"] = relationship(back_populates="answer")


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    type: Mapped[str] = mapped_column(String(32))    # new_content|reply|answered|live_class|reminder
    message: Mapped[str] = mapped_column(String(400))
    link: Mapped[str] = mapped_column(String(300), default="")
    read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class LiveClassRequest(Base):
    __tablename__ = "live_class_requests"
    id: Mapped[int] = mapped_column(primary_key=True)
    learner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    topic: Mapped[str] = mapped_column(String(300))
    preferred_times: Mapped[str] = mapped_column(String(300), default="")
    status: Mapped[str] = mapped_column(String(16), default="requested")  # requested|scheduled|done|declined
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    meeting_url: Mapped[str] = mapped_column(String(400), default="")     # Daily/Zoom room
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    learner: Mapped["User"] = relationship(foreign_keys=[learner_id])


class BuildJob(Base):
    """AI Course Builder pipeline state. Teacher gates are explicit statuses:
    outline_draft -> (teacher approves) -> generated -> (teacher publishes) -> published
    """
    __tablename__ = "build_jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    course_id: Mapped[int | None] = mapped_column(ForeignKey("courses.id"), nullable=True)
    filename: Mapped[str] = mapped_column(String(300))
    instructions: Mapped[str] = mapped_column(Text, default="")
    source_text: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(24), default="outline_draft")
    outline_json: Mapped[str] = mapped_column(Text, default="{}")
    modality_report_json: Mapped[str] = mapped_column(Text, default="[]")
    error: Mapped[str] = mapped_column(Text, default="")
    used_ai: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    def outline(self) -> dict:
        return json.loads(self.outline_json or "{}")
