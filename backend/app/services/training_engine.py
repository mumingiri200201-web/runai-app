"""Deterministic training engine (proposal §9 and §33).

Pure functions with no database access, so the rules are easy to unit-test.
Paces are seconds per km. Days of the week are 0 = Monday ... 6 = Sunday.
"""
from __future__ import annotations

import math
from datetime import date, timedelta

DIST = {"5K": 5.0, "10K": 10.0, "HM": 21.0975, "M": 42.195, "Ultra": 50.0}
DLABEL = {"5K": "5K", "10K": "10K", "HM": "Half Marathon", "M": "Marathon", "Ultra": "50K Ultra"}
PEAK = {"5K": 28, "10K": 36, "HM": 46, "M": 62, "Ultra": 72}
LONG_CAP = {"5K": 12, "10K": 16, "HM": 21, "M": 32, "Ultra": 35}
QUALITY = {"tempo", "interval", "fartlek", "progression", "racepace"}
TYPE_NAMES = {
    "easy": "Easy", "recovery": "Recovery", "long": "Long run", "tempo": "Tempo", "interval": "Intervals",
    "fartlek": "Fartlek", "progression": "Progression", "racepace": "Race pace", "race": "Race", "rest": "Rest",
    "free": "Free run",
}
PURPOSE = {
    "easy": "Builds your aerobic base while letting you recover. Conversational effort — you should be able to talk in full sentences.",
    "recovery": "Promotes blood flow after hard days without adding fatigue. Keep it genuinely slow; it should feel almost too easy.",
    "long": "Develops endurance, fuel efficiency and durability for race distance. Stay relaxed and even.",
    "tempo": "Raises your lactate threshold — the pace you could hold for about an hour. Comfortably hard: a few words at a time.",
    "interval": "Improves VO2max and running economy. Hard but controlled reps with easy jog recoveries.",
    "fartlek": "Speed play that introduces faster running gently. Surges should feel quick, never all-out.",
    "progression": "Teaches pacing discipline and finishing strong on tired legs. Each third a little quicker.",
    "racepace": "Rehearses goal race pace so it feels familiar and sustainable on the day.",
    "race": "Race day. Start controlled, settle into goal pace, and save your push for the final third.",
    "rest": "Adaptation happens during rest. Sleep, eat well, and keep moving lightly if you like.",
    "free": "A run outside your schedule — logged as extra training.",
}
CLASS_LABELS = {
    "asplanned": "Completed as planned",
    "minor": "Completed with minor deviation",
    "different": "Completed significantly differently",
    "partial": "Partially completed",
    "missed": "Missed",
    "unplanned": "Unplanned run",
}


def r1(v: float) -> float:
    return round(v * 10) / 10


def r_half(v: float) -> float:
    return round(v * 2) / 2


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def mid(z: list[float]) -> float:
    return (z[0] + z[1]) / 2


def monday_of(d: date) -> date:
    return d - timedelta(days=d.weekday())


def riegel(t: float, d1: float, d2: float) -> float:
    """Riegel's endurance model: T2 = T1 * (D2/D1)^1.06."""
    return t * math.pow(d2 / d1, 1.06)


def fmt_pace(sec: float | None) -> str:
    if not sec or sec <= 0 or sec > 3600 or math.isnan(sec):
        return "–:––"
    t = round(sec)
    return f"{t // 60}:{t % 60:02d}"


def fmt_dur(sec: float | None) -> str:
    s = round(sec or 0)
    h, m, x = s // 3600, s % 3600 // 60, s % 60
    return f"{h}:{m:02d}:{x:02d}" if h else f"{m}:{x:02d}"


def estimate_5k(profile: dict) -> float:
    """Current 5K fitness in seconds from PBs, or experience + weekly volume."""
    if profile.get("pb_5k_sec"):
        return float(profile["pb_5k_sec"])
    if profile.get("pb_10k_sec"):
        return riegel(profile["pb_10k_sec"], 10, 5)
    base = {"beginner": 34 * 60, "intermediate": 27 * 60, "advanced": 22 * 60}.get(profile.get("experience", ""), 28 * 60)
    return base - clamp(((profile.get("weekly_km") or 15) - 20) * 6, -240, 240)


def zones_from(t5: float, goal: dict) -> dict[str, list[float]]:
    p = t5 / 5
    z = {
        "recovery": [p * 1.38, p * 1.5], "easy": [p * 1.22, p * 1.36], "long": [p * 1.2, p * 1.32],
        "steady": [p * 1.12, p * 1.18], "tempo": [p * 1.05, p * 1.09], "interval": [p * 0.95, p * 0.99],
        "jog": [p * 1.4, p * 1.6],
    }
    d = DIST.get(goal.get("distance") or "", 10.0)
    rp = goal["target_time_sec"] / d if goal.get("target_time_sec") else riegel(t5, 5, d) / d
    z["race"] = [rp - 3, rp + 3]
    return {k: [round(v[0], 1), round(v[1], 1)] for k, v in z.items()}


def zone_text(z: dict, k: str) -> str:
    return f"{fmt_pace(z[k][0])}–{fmt_pace(z[k][1])}"


def _seg(label: str, km: float, zone: str, **extra) -> dict:
    return {"label": label, "km": r1(km), "zone": zone, **extra}


def build_workout(wtype: str, km: float, phase: str, goal: dict) -> dict:
    """Build one workout: title, total distance, structured segments, purpose."""
    km = max(km or 0, 2)
    segs: list[dict] = []
    long_goal = goal.get("distance") in ("HM", "M", "Ultra")
    title = TYPE_NAMES[wtype]
    if wtype == "easy":
        segs.append(_seg("Easy running", km, "easy"))
        title = f"Easy {r1(km):g} km"
    elif wtype == "recovery":
        segs.append(_seg("Recovery jog", km, "recovery"))
        title = f"Recovery {r1(km):g} km"
    elif wtype == "long":
        if phase in ("build", "peak") and long_goal and km >= 10:
            f = r1(km * 0.2)
            segs += [_seg("Long-run pace", km - f, "long"), _seg("Fast finish", f, "race" if phase == "peak" else "steady")]
            title = f"Long run {r1(km):g} km · fast finish"
        else:
            segs.append(_seg("Long-run pace", km, "long"))
            title = f"Long run {r1(km):g} km"
    elif wtype == "tempo":
        wu, cd = 2.0, clamp(km * 0.15, 1, 2)
        main = max(2.0, km - wu - cd)
        segs.append(_seg("Warm-up", wu, "easy"))
        if main >= 5:
            segs += [_seg("Threshold block 1", main / 2, "tempo"), _seg("Easy recovery · 2 min", 0.3, "jog"), _seg("Threshold block 2", main / 2, "tempo")]
        else:
            segs.append(_seg("Threshold", main, "tempo"))
        segs.append(_seg("Cool-down", cd, "easy"))
        title = f"Tempo {r1(sum(s['km'] for s in segs)):g} km"
    elif wtype == "interval":
        wu, cd, rep, rec = 2.0, 1.5, (1.0 if long_goal else 0.8), 0.4
        n = int(clamp(math.floor((km - wu - cd) / (rep + rec)), 2, 10))
        segs += [_seg("Warm-up + strides", wu, "easy"), _seg(f"{n} × {int(rep * 1000)} m", n * (rep + rec), "interval", reps=n, rep=rep, rec=rec), _seg("Cool-down", cd, "easy")]
        title = f"{n} × {int(rep * 1000)} m intervals"
    elif wtype == "fartlek":
        wu, cd = 1.5, 1.0
        main = max(2.0, km - wu - cd)
        n = max(4, round(main * 1.6))
        segs += [_seg("Warm-up", wu, "easy"), _seg(f"{n} × 1 min quick / 1 min easy", main, "steady", fartlek=n), _seg("Cool-down", cd, "easy")]
        title = f"Fartlek {n} × 1 min"
    elif wtype == "progression":
        t = km / 3
        segs += [_seg("Easy third", t, "easy"), _seg("Steady third", t, "steady"), _seg("Threshold third", t, "tempo")]
        title = f"Progression {r1(km):g} km"
    elif wtype == "racepace":
        wu, cd = 2.0, 1.5
        main = max(2.0, km - wu - cd)
        segs += [_seg("Warm-up", wu, "easy"), _seg("Goal race pace", main, "race"), _seg("Cool-down", cd, "easy")]
        title = f"Race pace {r1(main):g} km"
    elif wtype == "race":
        d = DIST[goal["distance"]]
        segs.append(_seg(DLABEL[goal["distance"]], d, "race"))
        title = f"{DLABEL[goal['distance']]} — race day"
    else:
        raise ValueError(f"Unknown workout type {wtype}")
    return {"type": wtype, "title": title, "distance_km": r1(sum(s["km"] for s in segs)), "segments": segs, "purpose": PURPOSE[wtype]}


def expected_pace(segments: list[dict], z: dict) -> float | None:
    km = t = 0.0
    for s in segments:
        if s.get("reps"):
            fast, slow = s["reps"] * s["rep"], s["reps"] * s["rec"]
            t += fast * mid(z["interval"]) + slow * mid(z["jog"])
            km += fast + slow
        elif s.get("fartlek"):
            t += s["km"] * (mid(z["easy"]) + mid(z["interval"])) / 2
            km += s["km"]
        else:
            t += s["km"] * mid(z[s["zone"]])
            km += s["km"]
    return t / km if km else None


def target_range(segments: list[dict], z: dict) -> list[float]:
    if len(segments) == 1:
        return z[segments[0]["zone"]]
    e = expected_pace(segments, z) or 0
    return [e * 0.95, e * 1.05]


def segment_pace_text(s: dict, z: dict) -> str:
    if s.get("reps"):
        return f"{zone_text(z, 'interval')}/km · {int(s['rec'] * 1000)} m jog between"
    if s.get("fartlek"):
        return f"quick at ~{fmt_pace(mid(z['interval']) * 1.03)}/km, easy between"
    return f"{zone_text(z, s['zone'])}/km"


def generate_plan(profile: dict, goal: dict, start: date) -> dict:
    """Create a full plan.

    profile: experience, weekly_km, pb_5k_sec, pb_10k_sec, training_days
    goal: type, distance, race_date, target_time_sec
    Returns {t5, zones, start, end, weeks, workouts}.
    """
    t5 = estimate_5k(profile)
    z = zones_from(t5, goal)
    week0 = monday_of(start)
    race_date: date | None = goal.get("race_date") if goal.get("type") != "fitness" else None
    is_race = race_date is not None
    n_weeks = int(clamp((race_date - week0).days // 7 + 1 if is_race else 8, 1, 26))
    dk = goal.get("distance") or "10K"
    exp = profile.get("experience") or "intermediate"
    exp_f = {"beginner": 0.75, "intermediate": 1.0, "advanced": 1.25}.get(exp, 1.0)
    start_km = max(8.0, float(profile.get("weekly_km") or 10))
    peak = max(start_km * 1.1, min(start_km * 1.7, PEAK[dk] * exp_f))
    taper = (2 if n_weeks >= 12 and dk in ("M", "Ultra") else 1 if n_weeks >= 4 else 0) if is_race else 0
    build_n = n_weeks - taper

    # Weekly volume: +8%/week up to peak, every 4th week a 20% cutback, then taper.
    vols: list[float] = []
    v = start_km
    for i in range(build_n):
        if i > 0:
            v = min(peak, v * 1.08)
        vols.append(v * 0.8 if (i % 4 == 3 and i < build_n - 1) else v)
    pk = max([start_km, *vols])
    for t in range(taper):
        vols.append(pk * (0.5 if taper - t == 1 else 0.7))

    def phase_of(i: int) -> str:
        if i >= build_n:
            return "taper"
        if not is_race:
            return "base" if i < n_weeks / 2 else "build"
        if i < max(1, round(build_n * 0.35)):
            return "base"
        return "build" if i < round(build_n * 0.8) else "peak"

    days = sorted(set(profile.get("training_days") or []))
    if len(days) < 2:
        days = [1, 3, 5, 6]
    long_day = 6 if 6 in days else 5 if 5 in days else days[-1]
    others = [d for d in days if d != long_day]
    q_n = 2 if len(days) >= 4 else 1 if len(days) == 3 else 0

    def cdist(a: int, b: int) -> int:
        d = abs(a - b)
        return min(d, 7 - d)

    # Spread quality days as far as possible from the long run and each other.
    q: list[int] = []
    for _ in range(q_n):
        best, bs = None, -1
        for d in others:
            if d in q:
                continue
            s = min([cdist(d, long_day), *[cdist(d, x) for x in q]])
            if s > bs:
                best, bs = d, s
        if best is not None:
            q.append(best)
    q.sort()

    q_types = {
        "base": ["fartlek", "progression"],
        "build": ["fartlek", "tempo"] if exp == "beginner" else ["interval", "tempo"],
        "peak": ["interval", "tempo"] if dk in ("5K", "10K") else ["interval", "racepace"],
        "taper": ["racepace", "easy"],
    }

    workouts: list[dict] = []
    weeks: list[dict] = []
    for i in range(n_weeks):
        ws = week0 + timedelta(days=7 * i)
        ph = phase_of(i)
        vol = vols[i]
        race_week = is_race and 0 <= (race_date - ws).days < 7
        planned: dict[int, dict] = {}
        if race_week:
            rd = (race_date - ws).days
            sharp = False
            for d in days:
                if d < rd:
                    gap = rd - d
                    if gap >= 3 and not sharp:
                        planned[d] = build_workout("racepace", 6, ph, goal)
                        sharp = True
                    else:
                        planned[d] = build_workout("easy", 3 if gap <= 1 else 5, ph, goal)
            planned[rd] = build_workout("race", 0, ph, goal)
        else:
            ql = q_types[ph]
            # Allowed volume: the plan's target, but never >10% above the biggest week so far
            # (or above the runner's current volume in week 1).
            # A partial first week (plan starting mid-week) is judged by its full-week plan, not by the
            # few days that fall after the start date; otherwise a Sunday start would cap every later week.
            prev = [wk["plan_km"] for wk in weeks if wk["phase"] != "race week"]
            allowed = min(vol, (max(prev) if prev else start_km) * 1.10)
            if ph == "taper":  # taper from the volume actually reached, not the theoretical peak
                allowed = (max(prev) if prev else start_km) * 0.7
            # Pick the richest week structure whose minimum session sizes fit the allowed volume.
            n_q, n_sessions = 0, 2
            for nq in range(len(q), -1, -1):
                for ns in range(len(days), 1, -1):
                    if ns < nq + 1:
                        continue
                    min_total = (6 if nq else 5) + 5 * nq + 3 * (ns - 1 - nq)
                    if min_total <= allowed * 1.02:
                        n_q, n_sessions = nq, ns
                        break
                else:
                    continue
                break
            if allowed < 22:
                n_q = min(n_q, 1)
            q_week = q[:n_q]
            week_days = [long_day, *q_week]
            for _ in range(n_sessions - len(week_days)):
                cand = [d for d in days if d not in week_days]
                if not cand:
                    break
                week_days.append(max(cand, key=lambda d: min(cdist(d, x) for x in week_days)))
            n_easy = len(week_days) - 1 - len(q_week)
            # Long run ~30% of the week (a larger share when there are only a few sessions).
            long_km = clamp(max(allowed * 0.3, allowed / len(week_days) * 1.15), 6 if q_week else 5,
                            LONG_CAP[dk] * (0.85 if exp == "beginner" else 1))
            if ph == "taper":
                long_km = max(6 if q_week else 5, long_km * 0.85)
            q_km = clamp(allowed * 0.18, 5, long_km)  # a quality session is never longer than the long run
            if n_easy > 0:
                easy_km = clamp((allowed - long_km - q_km * len(q_week)) / n_easy, 3, max(4, long_km * 0.95))
            else:
                easy_km = 0
                long_km = clamp(allowed - q_km * len(q_week), 6 if q_week else 5, LONG_CAP[dk])
            planned[long_day] = build_workout("long", r_half(long_km), ph, goal)
            for k, d in enumerate(q_week):
                t = ql[k] if k < len(ql) else "easy"
                planned[d] = build_workout(t, r_half(easy_km if t == "easy" else q_km), ph, goal)
            for d in week_days:
                if d not in planned:
                    planned[d] = build_workout("easy", r_half(easy_km), ph, goal)
            for d in week_days:  # the day after a hard day becomes recovery
                if planned[d]["type"] == "easy" and ((d - 1) in q_week or d - 1 == long_day):
                    planned[d] = build_workout("recovery", r_half(max(3, easy_km * 0.8)), ph, goal)
            # Trim easy running if structured sessions overshoot the allowed volume.
            total_planned = sum(w["distance_km"] for w in planned.values())
            flex = sum(w["distance_km"] - 3 for w in planned.values() if w["type"] in ("easy", "recovery"))
            if total_planned > allowed and flex > 0:
                f = max(0.0, 1 - (total_planned - allowed) / flex)
                for d, w in list(planned.items()):
                    if w["type"] in ("easy", "recovery"):
                        planned[d] = build_workout(w["type"], r_half(3 + (w["distance_km"] - 3) * f), ph, goal)
            # Guard: the long run stays the longest run of the week.
            longest_other = max((w["distance_km"] for d, w in planned.items() if d != long_day), default=0)
            if planned[long_day]["distance_km"] < longest_other:
                planned[long_day] = build_workout("long", r_half(longest_other + 0.25), ph, goal)
        plan_km = sum(w["distance_km"] for w in planned.values() if w.get("type") != "race")
        total = 0.0
        for d in range(7):
            day = ws + timedelta(days=d)
            if is_race and day > race_date:
                continue
            if day < start:
                workouts.append({"date": day, "week_index": i, "type": "rest", "title": "Before plan start", "distance_km": 0, "segments": [], "purpose": "", "status": "rest"})
                continue
            w = planned.get(d)
            if w:
                workouts.append({"date": day, "week_index": i, **w, "status": "planned"})
                total += w["distance_km"]
            else:
                workouts.append({"date": day, "week_index": i, "type": "rest", "title": "Rest day", "distance_km": 0, "segments": [], "purpose": PURPOSE["rest"], "status": "rest"})
        weeks.append({"i": i, "start": ws.isoformat(), "phase": "race week" if race_week else ph, "target_km": r1(total), "plan_km": r1(plan_km)})
    return {"t5": t5, "zones": z, "start": week0, "end": workouts[-1]["date"], "weeks": weeks, "workouts": workouts}


def classify(distance_km: float, avg_pace: float, workout: dict | None, z: dict) -> tuple[str, str]:
    """Planned-vs-actual classification (proposal §14)."""
    if not workout:
        return "unplanned", "No workout was scheduled — logged as extra training."
    ratio = distance_km / workout["distance_km"] if workout["distance_km"] else 1
    lo, hi = target_range(workout["segments"], z)
    dev = (lo - avg_pace) / lo if avg_pace < lo else (avg_pace - hi) / hi if avg_pace > hi else 0
    direction = "faster" if avg_pace < lo else "slower"
    dd = abs(1 - ratio)
    if ratio < 0.6:
        cls = "partial"
    elif dd <= 0.1 and dev <= 0.03:
        cls = "asplanned"
    elif dd <= 0.2 and dev <= 0.08:
        cls = "minor"
    else:
        cls = "different"
    pace_part = f"{round(dev * 100)}% {direction} than" if dev > 0.005 else "within"
    detail = (f"Distance {r1(distance_km):g} of {workout['distance_km']:g} km ({round(ratio * 100)}%). "
              f"Average pace {fmt_pace(avg_pace)}/km — {pace_part} the target {fmt_pace(lo)}–{fmt_pace(hi)}/km.")
    return cls, detail
