from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import clock
from ..database import get_db
from ..models import Goal, RunnerProfile, User
from ..schemas import GoalIn, ProfileIn
from ..security import get_current_user
from ..services.plans import active_goal, active_plan, create_plan

router = APIRouter(prefix="/api", tags=["profile & goals"])


def _profile_out(p: RunnerProfile) -> dict:
    return {k: getattr(p, k) for k in ("name", "age", "height_cm", "weight_kg", "experience", "weekly_km", "runs_per_week", "pb_5k_sec", "pb_10k_sec", "training_days", "units")}


def _goal_out(g: Goal | None) -> dict | None:
    if not g:
        return None
    return {"id": g.id, "type": g.type, "distance": g.distance, "race_date": g.race_date.isoformat() if g.race_date else None,
            "target_time_sec": g.target_time_sec, "status": g.status}


@router.get("/profile")
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.profile:
        raise HTTPException(404, "No profile yet")
    return {"profile": _profile_out(user.profile), "goal": _goal_out(active_goal(db, user))}


@router.put("/profile")
def put_profile(body: ProfileIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.profile:
        for k, v in body.model_dump().items():
            setattr(user.profile, k, v)
    else:
        user.profile = RunnerProfile(**body.model_dump())
    db.commit()
    return _profile_out(user.profile)


@router.post("/goals", status_code=201)
def set_goal(body: GoalIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Set a new goal and (re)generate the plan from today. Completed runs are kept."""
    if not user.profile:
        raise HTTPException(409, "Create your runner profile first")
    t = clock.today()
    if body.type != "fitness":
        if not body.distance or not body.race_date:
            raise HTTPException(422, "Race goals need a distance and race date")
        if (body.race_date - t).days < 7:
            raise HTTPException(422, "Choose a race date at least a week away")
        if body.type == "race" and not body.target_time_sec:
            raise HTTPException(422, "A target-time goal needs a target time")
    data = body.model_dump()
    if body.type == "fitness":
        data.update(distance=None, race_date=None, target_time_sec=None)
    prev_plan = active_plan(db, user)
    for g in user.goals:
        if g.status == "active":
            g.status = "archived"
    goal = Goal(user_id=user.id, **data)
    db.add(goal)
    db.flush()
    plan = create_plan(db, user, goal, t, previous=prev_plan)
    db.commit()
    return {"goal": _goal_out(goal), "plan_id": plan.id, "weeks": len(plan.weeks)}
