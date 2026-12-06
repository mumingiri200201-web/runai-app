from dataclasses import dataclass

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from . import clock
from .database import get_db
from .models import Run, TrainingPlan, User
from .security import get_current_user
from .services.adaptive import mark_missed
from .services.plans import active_plan, user_runs


@dataclass
class TrainingCtx:
    db: Session
    user: User
    plan: TrainingPlan
    runs: list[Run]


def training_ctx(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> TrainingCtx:
    """Loads the active plan + runs, and marks/adapts missed workouts first."""
    if not user.profile:
        raise HTTPException(409, "Create your runner profile first")
    plan = active_plan(db, user)
    if not plan:
        raise HTTPException(409, "Set a goal to generate your training plan")
    runs = user_runs(db, user)
    if mark_missed(db, plan, runs, clock.today()):
        db.commit()
        plan = active_plan(db, user)
    return TrainingCtx(db, user, plan, runs)
