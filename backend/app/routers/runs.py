from datetime import date, timedelta

import csv
import io

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from .. import clock
from ..deps import TrainingCtx, training_ctx
from ..models import AIAnalysis, Notification, Run, UserFeedback
from ..schemas import RunIn
from ..services import ai_coach
from ..services import analytics as an
from ..services import training_engine as te
from ..services.adaptive import adapt
from ..services.plans import adjustment_out, workout_out
from ..services.run_processing import process_points, split_pattern

router = APIRouter(prefix="/api/runs", tags=["runs"])
PR_NAMES = {"k1": "fastest kilometre", "k5": "5K", "k10": "10K", "longest": "longest run"}


def run_out(r: Run, ctx: TrainingCtx, full: bool = True) -> dict:
    o = {
        "id": r.id, "workout_id": r.workout_id, "date": r.day.isoformat(), "started_at": r.started_at.isoformat(),
        "ended_at": r.ended_at.isoformat(), "type": r.type, "title": r.title, "distance_km": r.distance_km,
        "duration_sec": round(r.duration_sec), "avg_pace_sec": round(r.avg_pace_sec, 1), "classification": r.classification,
        "classification_label": te.CLASS_LABELS.get(r.classification or ""), "rpe": r.rpe, "condition": r.condition,
    }
    if full:
        w = next((x for x in ctx.plan.workouts if x.id == r.workout_id), None) if r.workout_id else None
        o.update({
            "avg_speed_kmh": r.avg_speed_kmh, "max_speed_kmh": r.max_speed_kmh, "route": r.route, "elevation": r.elevation,
            "elevation_gain_m": r.elevation_gain_m, "splits": r.splits, "calories_est": r.calories_est, "source": r.source,
            "class_detail": r.class_detail, "prs": r.prs, "notes": r.feedback.notes if r.feedback else "",
            "pacing": split_pattern(r.splits),
            "analysis": {"text": r.analysis.analysis, "source": r.analysis.source,
                         "adjustments": [adjustment_out(a) for a in ctx.plan.adjustments if a.id in (r.analysis.adjustment_ids or [])]}
            if r.analysis else None,
            "workout": workout_out(w, ctx.plan.zones) if w else None,
        })
    return o


@router.post("", status_code=201)
def create_run(body: RunIn, ctx: TrainingCtx = Depends(training_ctx)):
    db, plan, user = ctx.db, ctx.plan, ctx.user
    m = process_points([p.model_dump() for p in body.points], user.profile.weight_kg)
    if m["distance_km"] < 0.1:
        raise HTTPException(422, "Run too short to save (under 100 m)")
    w = None
    if body.workout_id:
        w = next((x for x in plan.workouts if x.id == body.workout_id), None)
        if not w:
            raise HTTPException(404, "Workout not in your active plan")
    started = body.started_at
    run = Run(user_id=user.id, workout_id=w.id if w else None, started_at=started,
              ended_at=started + timedelta(seconds=m["duration_sec"]), day=started.date(), source=body.source,
              type=w.type if w else "free", title=w.title if w else "Free run",
              **{k: m[k] for k in ("duration_sec", "distance_km", "avg_pace_sec", "avg_speed_kmh", "max_speed_kmh", "route", "elevation", "elevation_gain_m", "splits", "calories_est")})
    run.feedback = UserFeedback(**body.feedback.model_dump())
    wd = {"distance_km": w.distance_km, "segments": w.segments} if w else None
    run.classification, run.class_detail = te.classify(run.distance_km, run.avg_pace_sec, wd, plan.zones)
    db.add(run)
    db.flush()
    if w:
        w.status, w.run_id, w.classification = "done", run.id, run.classification

    # Personal records (§22)
    before = an.personal_records(ctx.runs)
    runs = [*ctx.runs, run]
    after = an.personal_records(runs)
    prs = [PR_NAMES[k] for k in PR_NAMES if after[k] and after[k]["run_id"] == run.id and before[k]]
    run.prs = prs
    for n in prs:
        db.add(Notification(user_id=user.id, kind="pr", text=f"New personal record: {n}!"))

    # Adaptive training (§20) — rules decide.
    adjs = []
    fb = body.feedback
    easyish = run.type in ("easy", "recovery", "long", "free")
    if fb.condition == "Very tired" or (fb.condition == "Tired" and fb.rpe >= 7) or (easyish and fb.rpe >= 8):
        a = adapt(db, plan, "fatigue", day=run.day, detail=f'RPE {fb.rpe}/10 and feeling "{fb.condition.lower()}"')
        if a:
            adjs.append(a)
    load = an.training_load(runs, clock.today())
    if not adjs and load["acwr"] and load["acwr"] > 1.45:
        a = adapt(db, plan, "load", day=run.day, detail=f"{load['acute_km']} km vs {load['chronic_km']} km/week")
        if a:
            adjs.append(a)
    db.flush()

    # AI layer (§18) — explains.
    text, source = ai_coach.post_run_feedback(db, user, plan, runs, run, adjs)
    run.analysis = AIAnalysis(analysis=text, source=source, adjustment_ids=[a.id for a in adjs],
                              recommendations=an.recommendations(plan, runs, plan.goal, clock.today()))
    db.commit()
    db.refresh(plan)
    return run_out(run, TrainingCtx(db, user, plan, runs))


@router.get("")
def list_runs(ctx: TrainingCtx = Depends(training_ctx), type: str | None = None, date_from: date | None = Query(None, alias="from"),
              date_to: date | None = Query(None, alias="to"), min_km: float | None = None, include_missed: bool = True):
    q = "quality"
    runs = [r for r in ctx.runs
            if (not type or (r.type in te.QUALITY if type == q else r.type == type))
            and (not date_from or r.day >= date_from) and (not date_to or r.day <= date_to)
            and (min_km is None or r.distance_km >= min_km)]
    items = [{"kind": "run", **run_out(r, ctx, full=False)} for r in runs]
    if include_missed and min_km is None:
        for w in ctx.plan.workouts:
            if w.status == "missed" and (not type or (w.type in te.QUALITY if type == q else w.type == type)) \
                    and (not date_from or w.date >= date_from) and (not date_to or w.date <= date_to):
                items.append({"kind": "missed", "workout_id": w.id, "date": w.date.isoformat(), "type": w.type, "title": w.title, "distance_km": w.distance_km})
    items.sort(key=lambda x: x.get("started_at") or x["date"], reverse=True)
    return items


def _get(ctx: TrainingCtx, run_id: int) -> Run:
    r = next((x for x in ctx.runs if x.id == run_id), None)
    if not r:
        raise HTTPException(404, "Run not found")
    return r


@router.get("/export")
def export_runs(ctx: TrainingCtx = Depends(training_ctx), format: str = Query("csv", pattern="^(csv|json)$")):
    """Download all of the runner's runs (for their own records or for research data collection)."""
    rows = []
    for r in sorted(ctx.runs, key=lambda x: x.started_at):
        fb = r.feedback
        rows.append({
            "date": r.day.isoformat(), "started_at": r.started_at.isoformat(), "title": r.title, "type": r.type, "source": r.source,
            "distance_km": r.distance_km, "duration_sec": round(r.duration_sec), "avg_pace_per_km": te.fmt_pace(r.avg_pace_sec),
            "avg_speed_kmh": r.avg_speed_kmh, "max_speed_kmh": r.max_speed_kmh, "elevation_gain_m": r.elevation_gain_m,
            "calories_estimated": r.calories_est, "rpe": fb.rpe if fb else None, "condition": fb.condition if fb else None,
            "notes": fb.notes if fb else None, "result": te.CLASS_LABELS.get(r.classification or ""),
            "splits": "; ".join(f"{s['km']} km {s['sec']} s" for s in r.splits),
        })
    if format == "json":
        full = [{**row, "route": r.route, "elevation": r.elevation, "splits": r.splits} for row, r in zip(rows, sorted(ctx.runs, key=lambda x: x.started_at))]
        import json
        return Response(json.dumps({"runs": full}, default=str), media_type="application/json",
                        headers={"Content-Disposition": "attachment; filename=runai-runs.json"})
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()) if rows else ["date"])
    w.writeheader()
    w.writerows(rows)
    return Response(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=runai-runs.csv"})


@router.get("/{run_id}")
def get_run(run_id: int, ctx: TrainingCtx = Depends(training_ctx)):
    return run_out(_get(ctx, run_id), ctx)


@router.post("/{run_id}/analysis")
def regenerate_analysis(run_id: int, ctx: TrainingCtx = Depends(training_ctx)):
    r = _get(ctx, run_id)
    text, source = ai_coach.post_run_feedback(ctx.db, ctx.user, ctx.plan, ctx.runs, r, [])
    if r.analysis:
        r.analysis.analysis, r.analysis.source = text, source
    else:
        r.analysis = AIAnalysis(analysis=text, source=source)
    ctx.db.commit()
    return run_out(r, ctx)


@router.delete("/{run_id}", status_code=204)
def delete_run(run_id: int, ctx: TrainingCtx = Depends(training_ctx)):
    r = _get(ctx, run_id)
    for w in ctx.plan.workouts:
        if w.run_id == r.id:
            w.run_id, w.classification = None, None
            w.status = "missed" if w.date < clock.today() else "planned"
    ctx.db.delete(r)
    ctx.db.commit()
