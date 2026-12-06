"""Glue between the pure training engine and the database."""
from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..models import Goal, Run, RunnerProfile, TrainingPlan, User, Workout
from . import training_engine as te


def profile_dict(p: RunnerProfile) -> dict:
    return {"experience": p.experience, "weekly_km": p.weekly_km, "pb_5k_sec": p.pb_5k_sec,
            "pb_10k_sec": p.pb_10k_sec, "training_days": p.training_days}


def goal_dict(g: Goal) -> dict:
    return {"type": g.type, "distance": g.distance, "race_date": g.race_date, "target_time_sec": g.target_time_sec}


def active_goal(db: Session, user: User) -> Goal | None:
    return db.scalar(select(Goal).where(Goal.user_id == user.id, Goal.status == "active").order_by(Goal.id.desc()))


def active_plan(db: Session, user: User) -> TrainingPlan | None:
    return db.scalar(
        select(TrainingPlan)
        .where(TrainingPlan.user_id == user.id, TrainingPlan.status == "active")
        .options(selectinload(TrainingPlan.workouts), selectinload(TrainingPlan.adjustments), selectinload(TrainingPlan.goal))
        .order_by(TrainingPlan.id.desc())
    )


def user_runs(db: Session, user: User) -> list[Run]:
    return list(db.scalars(select(Run).where(Run.user_id == user.id).options(selectinload(Run.feedback), selectinload(Run.analysis)).order_by(Run.started_at)))


def create_plan(db: Session, user: User, goal: Goal, start: date, previous: TrainingPlan | None = None) -> TrainingPlan:
    """Generate and store a plan. Completed workouts before `start` are carried over from `previous`."""
    gen = te.generate_plan(profile_dict(user.profile), goal_dict(goal), start)
    plan = TrainingPlan(user_id=user.id, goal_id=goal.id, start_date=gen["start"], end_date=gen["end"],
                        t5_sec=gen["t5"], zones=gen["zones"], weeks=gen["weeks"], status="active")
    db.add(plan)
    db.flush()
    done_by_date = {}
    if previous:
        done_by_date = {w.date: w for w in previous.workouts if w.status == "done" and w.date < start}
    carried = []
    for w in gen["workouts"]:
        old = done_by_date.get(w["date"])
        if old:
            w = {**w, "type": old.type, "title": old.title, "distance_km": old.distance_km, "segments": old.segments,
                 "purpose": old.purpose, "status": "done"}
        wk = Workout(plan_id=plan.id, **w)
        if old:
            wk.run_id, wk.classification = old.run_id, old.classification
            carried.append(wk)
        db.add(wk)
    db.flush()
    for wk in carried:
        run = db.get(Run, wk.run_id) if wk.run_id else None
        if run:
            run.workout_id = wk.id
    if previous:
        previous.status = "archived"
        for w in previous.workouts:
            if w.run_id:
                w.run_id = None  # the run now belongs to the new plan's workout
    db.flush()
    db.refresh(plan)
    return plan


def workout_out(w: Workout, zones: dict) -> dict:
    tr = te.target_range(w.segments, zones) if w.segments else None
    return {
        "id": w.id, "date": w.date.isoformat(), "week_index": w.week_index, "type": w.type, "title": w.title,
        "distance_km": w.distance_km, "purpose": w.purpose, "status": w.status, "classification": w.classification,
        "classification_label": te.CLASS_LABELS.get(w.classification or ""), "run_id": w.run_id,
        "orig_title": w.orig_title, "mod_note": w.mod_note,
        "target_pace": [round(tr[0]), round(tr[1])] if tr else None,
        "est_duration_sec": round(w.distance_km * (te.expected_pace(w.segments, zones) or 0)) if w.segments else 0,
        "segments": [{**s, "pace_text": te.segment_pace_text(s, zones)} for s in w.segments],
    }


def adjustment_out(a) -> dict:
    return {"id": a.id, "date": a.date.isoformat(), "trigger": a.trigger, "reason": a.reason, "changes": a.changes, "source": a.source}
