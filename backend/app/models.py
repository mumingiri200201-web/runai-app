"""Database models — follows the data architecture in proposal §30."""
from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base, JSONType


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    profile: Mapped[RunnerProfile | None] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")
    goals: Mapped[list[Goal]] = relationship(back_populates="user", cascade="all, delete-orphan")
    runs: Mapped[list[Run]] = relationship(back_populates="user", cascade="all, delete-orphan")


class RunnerProfile(Base):
    __tablename__ = "runner_profiles"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    name: Mapped[str] = mapped_column(String(80), default="")
    age: Mapped[int | None] = mapped_column(Integer)
    height_cm: Mapped[float | None] = mapped_column(Float)
    weight_kg: Mapped[float | None] = mapped_column(Float)
    experience: Mapped[str] = mapped_column(String(20), default="intermediate")
    weekly_km: Mapped[float] = mapped_column(Float, default=15)
    runs_per_week: Mapped[int] = mapped_column(Integer, default=3)
    pb_5k_sec: Mapped[int | None] = mapped_column(Integer)
    pb_10k_sec: Mapped[int | None] = mapped_column(Integer)
    training_days: Mapped[list] = mapped_column(JSONType, default=lambda: [1, 3, 5, 6])  # 0 = Monday
    units: Mapped[str] = mapped_column(String(5), default="km")

    user: Mapped[User] = relationship(back_populates="profile")


class Goal(Base):
    __tablename__ = "goals"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    type: Mapped[str] = mapped_column(String(20))  # fitness | finish | pr | race
    distance: Mapped[str | None] = mapped_column(String(10))  # 5K | 10K | HM | M | Ultra
    race_date: Mapped[date | None] = mapped_column(Date)
    target_time_sec: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active | archived
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped[User] = relationship(back_populates="goals")


class TrainingPlan(Base):
    __tablename__ = "training_plans"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey("goals.id", ondelete="CASCADE"))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="active")
    t5_sec: Mapped[float] = mapped_column(Float)  # estimated 5K fitness used to set zones
    zones: Mapped[dict] = mapped_column(JSONType)
    weeks: Mapped[list] = mapped_column(JSONType)  # [{i, start, phase, target_km}]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    goal: Mapped[Goal] = relationship()
    workouts: Mapped[list[Workout]] = relationship(back_populates="plan", cascade="all, delete-orphan", order_by="Workout.date")
    adjustments: Mapped[list[PlanAdjustment]] = relationship(back_populates="plan", cascade="all, delete-orphan", order_by="PlanAdjustment.id.desc()")


class Workout(Base):
    __tablename__ = "workouts"
    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("training_plans.id", ondelete="CASCADE"), index=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    week_index: Mapped[int] = mapped_column(Integer)
    type: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(120))
    distance_km: Mapped[float] = mapped_column(Float, default=0)
    segments: Mapped[list] = mapped_column(JSONType, default=list)
    purpose: Mapped[str] = mapped_column(Text, default="")
    # planned | done | missed | modified | rest
    status: Mapped[str] = mapped_column(String(20), default="planned")
    classification: Mapped[str | None] = mapped_column(String(20))
    run_id: Mapped[int | None] = mapped_column(ForeignKey("runs.id", ondelete="SET NULL", use_alter=True))
    orig_title: Mapped[str | None] = mapped_column(String(120))
    mod_note: Mapped[str | None] = mapped_column(Text)

    plan: Mapped[TrainingPlan] = relationship(back_populates="workouts")


class Run(Base):
    __tablename__ = "runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    workout_id: Mapped[int | None] = mapped_column(ForeignKey("workouts.id", ondelete="SET NULL"))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ended_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    day: Mapped[date] = mapped_column(Date, index=True)
    duration_sec: Mapped[float] = mapped_column(Float)
    distance_km: Mapped[float] = mapped_column(Float)
    avg_pace_sec: Mapped[float] = mapped_column(Float)
    avg_speed_kmh: Mapped[float] = mapped_column(Float)
    max_speed_kmh: Mapped[float] = mapped_column(Float)
    route: Mapped[list] = mapped_column(JSONType, default=list)  # [[lat, lng], ...] (downsampled)
    elevation: Mapped[list] = mapped_column(JSONType, default=list)
    elevation_gain_m: Mapped[float] = mapped_column(Float, default=0)
    splits: Mapped[list] = mapped_column(JSONType, default=list)  # [{km, sec}]
    calories_est: Mapped[int] = mapped_column(Integer, default=0)  # estimated, not measured
    source: Mapped[str] = mapped_column(String(10), default="gps")  # gps | sim
    type: Mapped[str] = mapped_column(String(20), default="free")
    title: Mapped[str] = mapped_column(String(120), default="Free run")
    classification: Mapped[str | None] = mapped_column(String(20))
    class_detail: Mapped[str | None] = mapped_column(Text)
    prs: Mapped[list] = mapped_column(JSONType, default=list)

    user: Mapped[User] = relationship(back_populates="runs")
    feedback: Mapped[UserFeedback | None] = relationship(back_populates="run", uselist=False, cascade="all, delete-orphan")
    analysis: Mapped[AIAnalysis | None] = relationship(back_populates="run", uselist=False, cascade="all, delete-orphan")

    @property
    def rpe(self) -> int | None:
        return self.feedback.rpe if self.feedback else None

    @property
    def condition(self) -> str | None:
        return self.feedback.condition if self.feedback else None


class UserFeedback(Base):
    __tablename__ = "user_feedback"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), unique=True)
    rpe: Mapped[int] = mapped_column(Integer)  # 1-10
    condition: Mapped[str] = mapped_column(String(20))  # Great | Good | Normal | Tired | Very tired
    notes: Mapped[str] = mapped_column(Text, default="")

    run: Mapped[Run] = relationship(back_populates="feedback")


class AIAnalysis(Base):
    __tablename__ = "ai_analyses"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), unique=True)
    analysis: Mapped[str] = mapped_column(Text)
    recommendations: Mapped[list] = mapped_column(JSONType, default=list)
    adjustment_ids: Mapped[list] = mapped_column(JSONType, default=list)
    source: Mapped[str] = mapped_column(String(10), default="ai")  # ai | rules
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    run: Mapped[Run] = relationship(back_populates="analysis")


class PlanAdjustment(Base):
    __tablename__ = "plan_adjustments"
    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("training_plans.id", ondelete="CASCADE"), index=True)
    date: Mapped[date] = mapped_column(Date)
    trigger: Mapped[str] = mapped_column(String(20))  # fatigue | load | missed | busy
    reason: Mapped[str] = mapped_column(Text)
    changes: Mapped[list] = mapped_column(JSONType, default=list)
    source: Mapped[str] = mapped_column(String(20), default="engine")  # engine | coach
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    plan: Mapped[TrainingPlan] = relationship(back_populates="adjustments")


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # pr | plan | missed | reminder
    text: Mapped[str] = mapped_column(Text)
    read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(10))  # user | assistant
    content: Mapped[str] = mapped_column(Text)
    plan_changes: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
