from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import select

from .. import clock
from ..deps import TrainingCtx, training_ctx
from ..models import ChatMessage, Notification
from ..schemas import ChatIn
from ..services import ai_coach
from ..services import analytics as an
from ..services import training_engine as te
from ..services.plans import adjustment_out, workout_out

router = APIRouter(prefix="/api", tags=["dashboard, analytics & coach"])


@router.get("/dashboard")
def dashboard(ctx: TrainingCtx = Depends(training_ctx)):
    """Progress dashboard (§28): everything the Today screen needs in one call."""
    t, p, runs, g = clock.today(), ctx.plan, ctx.runs, ctx.plan.goal
    today_w = next((w for w in p.workouts if w.date == t), None)
    nxt = next((w for w in p.workouts if w.date > t and w.status in ("planned", "modified")), None)
    prs = an.personal_records(runs)
    notes = ctx.db.scalars(select(Notification).where(Notification.user_id == ctx.user.id, Notification.read.is_(False)).order_by(Notification.id.desc()).limit(5))
    span = max(1, (p.end_date - p.start_date).days)
    return {
        "today": t.isoformat(), "name": ctx.user.profile.name,
        "goal": {"type": g.type, "distance": g.distance, "distance_label": te.DLABEL.get(g.distance or ""),
                 "race_date": g.race_date.isoformat() if g.race_date else None, "target_time_sec": g.target_time_sec,
                 "days_to_race": (g.race_date - t).days if g.race_date else None},
        "plan": {"weeks": len(p.weeks), "progress": round(min(1, max(0, (t - p.start_date).days / span)), 3),
                 "week_number": min(len(p.weeks), (t - p.start_date).days // 7 + 1)},
        "today_workout": workout_out(today_w, p.zones) if today_w else None,
        "next_workout": workout_out(nxt, p.zones) if nxt else None,
        "week": an.week_stats(p, runs, te.monday_of(t)),
        "predictions": an.predictions(runs, p, t),
        "longest_run": prs["longest"],
        "load": an.training_load(runs, t),
        "recommendations": an.recommendations(p, runs, g, t),
        "notifications": [{"id": n.id, "kind": n.kind, "text": n.text, "created_at": n.created_at.isoformat()} for n in notes],
        "latest_adjustment": adjustment_out(p.adjustments[0]) if p.adjustments else None,
    }


@router.get("/analytics")
def analytics(ctx: TrainingCtx = Depends(training_ctx)):
    """Performance analytics (§15, §16, §21, §22)."""
    t, p, runs = clock.today(), ctx.plan, ctx.runs
    weeks_since = max(1, min(8, (t - p.start_date).days // 7 + 1))
    past = [w for w in p.workouts if w.type != "rest" and w.date <= t and w.status != "planned"]
    month = an.km_between(runs, t - timedelta(days=29), t)
    return {
        "totals": {"last_30_days_km": te.r1(month), "runs": len(runs),
                   "avg_week_km": te.r1(an.km_between(runs, te.monday_of(t) - timedelta(days=7 * (weeks_since - 1)), t) / weeks_since),
                   "completion": round(sum(1 for w in past if w.status == "done") / len(past), 3) if past else 0,
                   "completed": sum(1 for w in past if w.status == "done"), "scheduled": len(past),
                   "streak_weeks": an.completion_streak(p, runs, t)},
        "weekly": an.weekly_series(p, runs, t),
        "pace_trend": an.pace_trend(runs),
        "easy_zone": [round(x) for x in p.zones["easy"]],
        "load": an.training_load(runs, t),
        "predictions": an.predictions(runs, p, t),
        "records": an.personal_records(runs),
    }


@router.post("/notifications/read", status_code=204)
def read_notifications(ctx: TrainingCtx = Depends(training_ctx)):
    for n in ctx.db.scalars(select(Notification).where(Notification.user_id == ctx.user.id, Notification.read.is_(False))):
        n.read = True
    ctx.db.commit()


def _msg(m: ChatMessage) -> dict:
    return {"id": m.id, "role": m.role, "content": m.content, "plan_changes": m.plan_changes, "created_at": m.created_at.isoformat()}


@router.get("/coach/messages")
def coach_messages(ctx: TrainingCtx = Depends(training_ctx)):
    ms = ctx.db.scalars(select(ChatMessage).where(ChatMessage.user_id == ctx.user.id).order_by(ChatMessage.id.desc()).limit(50))
    return {"ai_enabled": ai_coach._client() is not None, "messages": [_msg(m) for m in list(ms)[::-1]]}


@router.post("/coach/messages")
def coach_send(body: ChatIn, ctx: TrainingCtx = Depends(training_ctx)):
    reply = ai_coach.chat(ctx.db, ctx.user, ctx.plan, ctx.runs, body.content.strip())
    ctx.db.commit()
    return _msg(reply)


@router.delete("/coach/messages", status_code=204)
def coach_clear(ctx: TrainingCtx = Depends(training_ctx)):
    for m in ctx.db.scalars(select(ChatMessage).where(ChatMessage.user_id == ctx.user.id)):
        ctx.db.delete(m)
    ctx.db.commit()
