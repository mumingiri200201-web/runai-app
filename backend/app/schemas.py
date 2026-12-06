from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ProfileIn(BaseModel):
    name: str = Field("", max_length=80)
    age: int | None = Field(None, ge=10, le=100)
    height_cm: float | None = Field(None, ge=100, le=250)
    weight_kg: float | None = Field(None, ge=30, le=250)
    experience: Literal["beginner", "intermediate", "advanced"] = "intermediate"
    weekly_km: float = Field(15, ge=0, le=300)
    runs_per_week: int = Field(3, ge=1, le=14)
    pb_5k_sec: int | None = Field(None, ge=600, le=4 * 3600)
    pb_10k_sec: int | None = Field(None, ge=1200, le=6 * 3600)
    training_days: list[int] = Field(default_factory=lambda: [1, 3, 5, 6])
    units: Literal["km"] = "km"

    @field_validator("training_days")
    @classmethod
    def _days(cls, v: list[int]) -> list[int]:
        v = sorted(set(v))
        if not 2 <= len(v) <= 6 or any(d < 0 or d > 6 for d in v):
            raise ValueError("Choose 2–6 training days (0 = Monday … 6 = Sunday)")
        return v


class GoalIn(BaseModel):
    type: Literal["fitness", "finish", "pr", "race"]
    distance: Literal["5K", "10K", "HM", "M", "Ultra"] | None = None
    race_date: date | None = None
    target_time_sec: int | None = Field(None, ge=600, le=24 * 3600)


class GpsPoint(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    alt: float | None = None
    acc: float | None = None
    t: float = Field(ge=0, description="seconds of moving time since start")
    seg: int = Field(0, ge=0, description="increments on every resume after a pause")


class FeedbackIn(BaseModel):
    rpe: int = Field(ge=1, le=10)
    condition: Literal["Great", "Good", "Normal", "Tired", "Very tired"]
    notes: str = Field("", max_length=500)


class RunIn(BaseModel):
    workout_id: int | None = None
    started_at: datetime
    source: Literal["gps", "sim"] = "gps"
    points: list[GpsPoint] = Field(min_length=2, max_length=50000)
    feedback: FeedbackIn


class AdaptIn(BaseModel):
    reason: Literal["fatigue", "busy", "load"]
    note: str | None = Field(None, max_length=300)


class ChatIn(BaseModel):
    content: str = Field(min_length=1, max_length=2000)
