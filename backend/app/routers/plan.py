from datetime import date

from fastapi import APIRouter, Depends, HTTPException

from .. import clock
from ..deps import TrainingCtx, training_ctx
from ..schemas import AdaptIn
from ..services import analytics as an
from ..services import training_engine as te
from ..services.adaptive import adapt
from ..services.plans import adjustment_out, workout_out

router = APIRouter(prefix="/api", tags=["training plan"])


@router.get("/plan")
def get_plan(ctx: TrainingCtx = Depends(training_ctx)):
    p, t = ctx.plan, clock.today()
    weeks = []
    for w in p.weeks:
        st = an.week_stats(p, ctx.runs, date.fromisoformat(w["start"]))
        weeks.append({**w, "actual_km": st["actual_km"], "done": st["done"], "total": st["total"]})
    return {
        "id": p.id, "start_date": p.start_date.isoformat(), "end_date": p.end_date.isoformat(), "today": t.isoformat(),
        "goal": {"type": p.goal.type, "distance": p.goal.distance, "distance_label": te.DLABEL.get(p.goal.distance or ""),
                 "race_date": p.goal.race_date.isoformat() if p.goal.race_date else None, "target_time_sec": p.goal.target_time_sec},
        "zones": {k: [round(v[0]), round(v[1])] for k, v in p.zones.items()},
        "weeks": weeks,
        "workouts": [workout_out(w, p.zones) for w in p.workouts],
        "adjustments": [adjustment_out(a) for a in p.adjustments[:10]],
    }


@router.get("/workouts/{workout_id}")
def get_workout(workout_id: int, ctx: TrainingCtx = Depends(training_ctx)):
    w = next((x for x in ctx.plan.workouts if x.id == workout_id), None)
    if not w:
        raise HTTPException(404, "Workout not found")
    return workout_out(w, ctx.plan.zones)


@router.post("/plan/adapt")
def adapt_plan(body: AdaptIn, ctx: TrainingCtx = Depends(training_ctx)):
    """Manually trigger the adaptive engine (e.g. 'I have a busy week')."""
    load = an.training_load(ctx.runs, clock.today())
    adj = adapt(ctx.db, ctx.plan, body.reason, day=clock.today(), note=body.note, source="user",
                detail=f"{load['acute_km']} km vs {load['chronic_km']} km/week" if body.reason == "load" else "fatigue")
    ctx.db.commit()
    return adjustment_out(adj) if adj else {"changes": []}
