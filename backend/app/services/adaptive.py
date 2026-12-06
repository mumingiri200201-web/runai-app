"""Adaptive training system (proposal §20).

Rules decide what changes; the AI layer only explains the change.
"""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy.orm import Session

from ..models import Notification, PlanAdjustment, Run, TrainingPlan, Workout
from .training_engine import QUALITY, build_workout, r1, r_half


def _phase(plan: TrainingPlan, w: Workout) -> str:
    try:
        return plan.weeks[w.week_index]["phase"]
    except (IndexError, KeyError, TypeError):
        return "build"


def _goal_dict(plan: TrainingPlan) -> dict:
    g = plan.goal
    return {"type": g.type, "distance": g.distance, "race_date": g.race_date, "target_time_sec": g.target_time_sec}


def _upcoming(plan: TrainingPlan, from_day: date, days: int, pred=None) -> list[Workout]:
    return [w for w in plan.workouts
            if from_day < w.date <= from_day + timedelta(days=days)
            and w.status in ("planned", "modified") and (pred is None or pred(w))]


def _rewrite(plan: TrainingPlan, w: Workout, wtype: str, km: float, note: str) -> dict:
    before = w.title
    nw = build_workout(wtype, r_half(max(3, km)), _phase(plan, w), _goal_dict(plan))
    w.orig_title = w.orig_title or before
    w.type, w.title, w.distance_km, w.segments, w.purpose = nw["type"], nw["title"], nw["distance_km"], nw["segments"], nw["purpose"]
    w.status, w.mod_note = "modified", note
    return {"workout_id": w.id, "date": w.date.isoformat(), "from": before, "to": w.title}


def recompute_week_targets(plan: TrainingPlan) -> None:
    weeks = [dict(wk) for wk in plan.weeks]
    for wk in weeks:
        wk["target_km"] = r1(sum(w.distance_km for w in plan.workouts if w.week_index == wk["i"] and w.type != "rest"))
    plan.weeks = weeks  # reassign so SQLAlchemy sees the JSON change


def adapt(db: Session, plan: TrainingPlan, trigger: str, *, day: date, detail: str = "",
          workout: Workout | None = None, runs: list[Run] | None = None, note: str | None = None,
          source: str = "engine") -> PlanAdjustment | None:
    changes: list[dict] = []
    reason = ""
    if trigger == "fatigue":
        q = next(iter(_upcoming(plan, day, 3, lambda w: w.type in QUALITY)), None)
        if q:
            changes.append(_rewrite(plan, q, "easy", q.distance_km * 0.7, "Converted to easy running after high fatigue was reported."))
        n = next(iter(_upcoming(plan, day, 1, lambda w: w.type == "easy" and w is not q)), None)
        if n:
            changes.append(_rewrite(plan, n, "recovery", n.distance_km * 0.8, "Shortened to a recovery run."))
        reason = (f"You reported {detail or 'high fatigue'}. Recovery is prioritised: "
                  f"{'the next quality session becomes easy running' if q else 'no hard session is close, so intensity stays low'} and the long run is preserved.")
    elif trigger == "load":
        q = next(iter(_upcoming(plan, day, 4, lambda w: w.type in QUALITY)), None)
        if q:
            changes.append(_rewrite(plan, q, "easy", q.distance_km * 0.75, "Converted to easy: recent training load is elevated."))
        reason = f"Your last 7 days ({detail}) are well above your 4-week average. Intensity is reduced until load settles."
    elif trigger == "missed" and workout is not None:
        if workout.type == "long":
            recent = [r.distance_km for r in (runs or []) if (day - r.day).days <= 14]
            longest = max(recent, default=0)
            nl = next(iter(_upcoming(plan, day, 10, lambda w: w.type == "long")), None)
            if nl and longest > 0 and nl.distance_km > longest + 3:
                changes.append(_rewrite(plan, nl, "long", longest + 2, "Capped so it does not jump far beyond your recent longest run."))
            reason = (f"The missed long run ({workout.date:%a %d %b}) is not made up — squeezing it into the week adds risk. "
                      + ("Your next long run is capped to rebuild gradually." if changes else "Your next long run stays as planned."))
        elif workout.type in QUALITY:
            reason = f"The missed {workout.title} ({workout.date:%a %d %b}) is not rescheduled. Stacking hard sessions raises fatigue, so the rest of the week stays as planned."
        else:
            return None  # missed easy mileage isn't worth an adjustment
    elif trigger == "busy":
        week_end = day - timedelta(days=day.weekday()) + timedelta(days=6)
        rest = [w for w in plan.workouts if day <= w.date <= week_end and w.status in ("planned", "modified") and w.type not in ("rest", "race")]
        qs = 0
        for w in rest:
            if w.type in QUALITY:
                qs += 1
                if qs > 1:
                    changes.append(_rewrite(plan, w, "easy", w.distance_km * 0.7, "Busy week: second quality session swapped for easy running."))
                    continue
            changes.append(_rewrite(plan, w, w.type, w.distance_km * (0.85 if w.type == "long" else 0.75), "Reduced for a busy week."))
        reason = "Busy week: the remaining sessions are shortened by about 25%, keeping one quality session and the long run."
    else:
        return None
    if note:
        reason += f" ({note})"
    adj = PlanAdjustment(plan_id=plan.id, date=day, trigger=trigger, reason=reason, changes=changes, source=source)
    db.add(adj)
    if changes:
        db.add(Notification(user_id=plan.user_id, kind="plan", text=f"Plan adapted — {len(changes)} workout{'s' if len(changes) > 1 else ''} changed"))
    recompute_week_targets(plan)
    db.flush()
    return adj


def mark_missed(db: Session, plan: TrainingPlan, runs: list[Run], today: date) -> list[Workout]:
    """Mark past unfinished workouts as missed and adapt for the recent ones."""
    missed = []
    for w in plan.workouts:
        if w.date < today and w.status in ("planned", "modified") and not w.run_id:
            w.status, w.classification = "missed", "missed"
            missed.append(w)
    for w in missed:
        if (today - w.date).days <= 3:
            adapt(db, plan, "missed", day=today, workout=w, runs=runs)
    if missed:
        db.flush()
    return missed
