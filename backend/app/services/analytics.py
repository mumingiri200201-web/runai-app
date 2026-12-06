"""Performance analytics, training load, predictions, records, recommendations
(proposal §15, §16, §21, §22, §29)."""
from __future__ import annotations

from datetime import date, timedelta

from ..models import Run, TrainingPlan
from .training_engine import DIST, DLABEL, QUALITY, fmt_dur, monday_of, r1, riegel, zone_text


def km_between(runs: list[Run], a: date, b: date) -> float:
    return sum(r.distance_km for r in runs if a <= r.day <= b)


def training_load(runs: list[Run], today: date) -> dict:
    """Acute (7-day) vs chronic (28-day weekly average) load ratio."""
    acute = km_between(runs, today - timedelta(days=6), today)
    chronic = km_between(runs, today - timedelta(days=27), today) / 4
    acwr = acute / chronic if chronic > 3 else None
    status, tone = "Building baseline", "info"
    if acwr is not None:
        if acwr < 0.8:
            status, tone = "Low load", "info"
        elif acwr <= 1.3:
            status, tone = "Optimal", "good"
        elif acwr <= 1.5:
            status, tone = "High load", "warn"
        else:
            status, tone = "Overreaching", "bad"
    return {"acute_km": r1(acute), "chronic_km": r1(chronic), "acwr": round(acwr, 2) if acwr is not None else None, "status": status, "tone": tone}


def week_stats(plan: TrainingPlan, runs: list[Run], ws: date) -> dict:
    we = ws + timedelta(days=6)
    wk = [w for w in plan.workouts if ws <= w.date <= we and w.type != "rest"]
    return {
        "week_start": ws.isoformat(),
        "planned_km": r1(sum(w.distance_km for w in wk)),
        "actual_km": r1(km_between(runs, ws, we)),
        "total": len(wk),
        "done": sum(1 for w in wk if w.status == "done"),
        "missed": sum(1 for w in wk if w.status == "missed"),
    }


def best_window(splits: list[dict], n: int) -> float | None:
    full = [s["sec"] for s in splits if s["km"] >= 0.999]
    if len(full) < n:
        return None
    return min(sum(full[i:i + n]) for i in range(len(full) - n + 1))


def fitness_5k(runs: list[Run], plan: TrainingPlan, today: date) -> dict:
    best = None
    for r in runs:
        if r.distance_km < 3 or (today - r.day).days > 56:
            continue
        e = riegel(r.duration_sec, r.distance_km, 5)
        bw = best_window(r.splits, 5)
        if bw:
            e = min(e, bw)
        best = e if best is None else min(best, e)
    if best is None:
        return {"t5": plan.t5_sec, "source": "profile"}
    return {"t5": min(best, plan.t5_sec * 1.04), "source": "runs"}


def predictions(runs: list[Run], plan: TrainingPlan, today: date) -> dict:
    f = fitness_5k(runs, plan, today)
    t5 = f["t5"]
    m = riegel(t5, 5, DIST["M"])
    return {
        "source": f["source"], "5K": round(t5), "10K": round(riegel(t5, 5, 10)), "HM": round(riegel(t5, 5, DIST["HM"])),
        "M": [round(m * 1.02), round(m * 1.08)], "Ultra": round(riegel(t5, 5, 50) * 1.1),
    }


def personal_records(runs: list[Run]) -> dict:
    pr: dict = {"k1": None, "k5": None, "k10": None, "longest": None}
    for r in runs:
        for s in r.splits:
            if s["km"] >= 0.999 and (pr["k1"] is None or s["sec"] < pr["k1"]["value"]):
                pr["k1"] = {"value": s["sec"], "run_id": r.id, "date": r.day.isoformat()}
        for key, n in (("k5", 5), ("k10", 10)):
            w = best_window(r.splits, n)
            if w and (pr[key] is None or w < pr[key]["value"]):
                pr[key] = {"value": w, "run_id": r.id, "date": r.day.isoformat()}
        if pr["longest"] is None or r.distance_km > pr["longest"]["value"]:
            pr["longest"] = {"value": r.distance_km, "run_id": r.id, "date": r.day.isoformat()}
    return pr


def completion_streak(plan: TrainingPlan, runs: list[Run], today: date) -> int:
    n = 0
    ws = monday_of(today) - timedelta(days=7)
    while ws >= plan.start_date:
        s = week_stats(plan, runs, ws)
        if s["total"] and s["done"] / s["total"] >= 0.75:
            n += 1
            ws -= timedelta(days=7)
        else:
            break
    return n


def recommendations(plan: TrainingPlan, runs: list[Run], goal, today: date) -> list[dict]:
    """Rules-based recommendation engine. The AI layer explains these; it doesn't replace them."""
    out: list[dict] = []
    z = plan.zones
    rs = sorted(runs, key=lambda r: r.started_at)
    load = training_load(runs, today)
    if load["acwr"] and load["acwr"] > 1.3:
        out.append({"category": "Training", "tone": "warn", "text": f"Your last 7 days ({load['acute_km']} km) are {round((load['acwr'] - 1) * 100)}% above your 4-week average of {load['chronic_km']} km/week. Keep the next few days easy before adding intensity."})
    elif load["acwr"]:
        out.append({"category": "Training", "tone": load["tone"], "text": f"Training load is {load['status'].lower()}: {load['acute_km']} km in the last 7 days against a {load['chronic_km']} km/week average."})

    easy = [r for r in rs if r.type in ("easy", "recovery")][-5:]
    fast = sum(1 for r in easy if r.avg_pace_sec < z[r.type][0] - 4)
    if len(easy) >= 3 and fast >= 2:
        out.append({"category": "Pacing", "tone": "warn", "text": f"{fast} of your last {len(easy)} easy runs were faster than your easy range ({zone_text(z, 'easy')}/km). Slowing down helps you arrive fresh for quality sessions."})
    elif len(easy) >= 3:
        out.append({"category": "Pacing", "tone": "good", "text": f"Your easy runs are staying in the easy range ({zone_text(z, 'easy')}/km) — exactly what builds endurance."})

    streak = completion_streak(plan, runs, today)
    wk = week_stats(plan, runs, monday_of(today))
    if streak >= 2:
        out.append({"category": "Consistency", "tone": "good", "text": f"You've completed {streak} consecutive weeks of planned training."})
    elif wk["missed"] >= 2:
        out.append({"category": "Consistency", "tone": "warn", "text": f"{wk['missed']} sessions missed this week. Don't chase them — just hit the next planned run."})

    if goal.type != "fitness" and goal.distance and goal.target_time_sec:
        p = predictions(runs, plan, today)
        est = sum(p["M"]) / 2 if goal.distance == "M" else p[goal.distance]
        gap = (est - goal.target_time_sec) / goal.target_time_sec
        label, tt = DLABEL[goal.distance], fmt_dur(goal.target_time_sec)
        if gap <= 0.01:
            out.append({"category": "Goal", "tone": "good", "text": f"Your recent running suggests {fmt_dur(est)} for the {label} — your {tt} target looks achievable right now."})
        elif gap <= 0.06:
            out.append({"category": "Goal", "tone": "info", "text": f"Estimated {label}: {fmt_dur(est)}. Your {tt} target is within reach, but needs more endurance development."})
        else:
            out.append({"category": "Goal", "tone": "warn", "text": f"Estimated {label}: {fmt_dur(est)}, {round(gap * 100)}% off your {tt} target. Ambitious — consider reviewing the goal as the race nears."})

    rp = [r for r in rs if r.rpe and r.type in ("easy", "recovery", "long")]
    if len(rp) >= 6:
        a = sum(r.rpe for r in rp[-6:-3]) / 3
        b = sum(r.rpe for r in rp[-3:]) / 3
        if b - a >= 1.3:
            out.append({"category": "Recovery", "tone": "warn", "text": f"Your reported effort on easy runs has risen from {a:.1f} to {b:.1f}/10. Consider prioritising sleep and an extra easy day."})
    if rs and rs[-1].condition == "Very tired":
        out.append({"category": "Recovery", "tone": "warn", "text": "You felt very tired on your last run. Recovery comes first today."})
    return out


def weekly_series(plan: TrainingPlan, runs: list[Run], today: date, n: int = 8) -> list[dict]:
    cur = monday_of(today)
    out = []
    for k in range(n - 1, -1, -1):
        ws = cur - timedelta(days=7 * k)
        planned = next((w["target_km"] for w in plan.weeks if w["start"] == ws.isoformat()), None)
        out.append({"week_start": ws.isoformat(), "planned_km": planned, "actual_km": r1(km_between(runs, ws, ws + timedelta(days=6)))})
    return out


def pace_trend(runs: list[Run], n: int = 12) -> list[dict]:
    rs = sorted([r for r in runs if r.type in ("easy", "recovery", "long")], key=lambda r: r.started_at)[-n:]
    return [{"date": r.day.isoformat(), "run_id": r.id, "type": r.type, "distance_km": r.distance_km, "avg_pace_sec": round(r.avg_pace_sec, 1)} for r in rs]


def is_quality(t: str) -> bool:
    return t in QUALITY
