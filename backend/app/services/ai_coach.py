"""AI coaching layer (proposal §17–§19, §33).

The LLM receives a structured snapshot of the runner's real training data,
explains it and personalises advice. Plan changes always go through the
deterministic adaptive engine (exposed to the model as the `adapt_plan` tool).
Without an API key, a rules-based fallback produces the feedback instead.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import date, timedelta

from sqlalchemy.orm import Session

from .. import clock
from ..config import get_settings
from ..models import ChatMessage, Run, TrainingPlan, User
from . import analytics as an
from . import knowledge
from . import training_engine as te
from .adaptive import adapt
from .run_processing import split_pattern

log = logging.getLogger("runai.coach")
DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

ADAPT_TOOL = {
    "name": "adapt_plan",
    "description": ("Run RunAI's deterministic adaptive-training rules to modify the runner's upcoming workouts. "
                    "Use only when the runner reports fatigue, a busy week, or high training load and a plan change is warranted. "
                    "Returns the changes that were made."),
    "input_schema": {
        "type": "object",
        "properties": {
            "reason": {"type": "string", "enum": ["fatigue", "busy_week", "high_load"]},
            "note": {"type": "string", "description": "Short note on what the runner said"},
        },
        "required": ["reason"],
    },
}


def _client():
    s = get_settings()
    if not s.anthropic_api_key:
        return None
    try:
        import anthropic
        return anthropic.Anthropic(api_key=s.anthropic_api_key)
    except Exception:  # pragma: no cover - import/config problems fall back to rules
        log.exception("Could not create Anthropic client")
        return None


def instructions() -> str:
    t = clock.today()
    return f"""You are RunAI Coach, the AI personal running coach inside the RunAI app. You speak directly to the runner.
You are an expert running coach with broad knowledge of training, pacing, injury prevention, strength work, nutrition, hydration, recovery, gear, weather and racing, for every level from first-time runners to marathoners.
How you work:
- Answer every running question helpfully, including general ones (for example shin splints, what to eat before a long run, how to breathe, how to train for a first marathon). Give clear, practical, evidence-based advice even when the runner has logged little or no data.
- Personalise whenever the RUNNER DATA is relevant: use their age, experience, weekly volume, goal, pace zones, recent runs, effort ratings and load, and cite specific numbers (dates, distances, paces as m:ss/km, RPE). If an answer depends on information you don't have, give the general guidance first and then ask one short follow-up question.
- RunAI's deterministic training engine builds and adapts the plan. Don't invent a different plan structure; refer to scheduled workouts by day and date. Plan changes are made only through the adapt_plan tool.
- COACHING NOTES, when included, are RunAI's reviewed guidance on the topic; stay consistent with them.
- Safety: you are not a doctor. Never diagnose injuries or medical conditions. For sharp, worsening or persistent pain, swelling, dizziness, chest pain or unusual breathlessness, advise stopping and seeing a professional (urgently for chest symptoms). Race predictions are estimates, never guarantees. Do not give advice that encourages extreme dieting or training through injury.
- Style: warm, direct, practical. About 80–180 words; up to 250 for complex "how do I" questions. Plain text, short paragraphs, '- ' bullets when useful, **bold** sparingly. No headings or tables. Reply in the language the runner writes in.
Today is {t:%A %d %B %Y}."""


def run_brief(run: Run, plan: TrainingPlan | None, full: bool = False) -> dict:
    o = {"date": run.day.isoformat(), "type": run.type, "title": run.title, "distanceKm": run.distance_km,
         "time": te.fmt_dur(run.duration_sec), "avgPace": te.fmt_pace(run.avg_pace_sec) + "/km",
         "rpe": run.rpe, "condition": run.condition, "result": te.CLASS_LABELS.get(run.classification or "")}
    if run.feedback and run.feedback.notes:
        o["notes"] = run.feedback.notes
    if full:
        o["splits"] = [f"{'km' if s['km'] >= 0.999 else str(s['km']) + ' km'}: {te.fmt_pace(s['sec'] / s['km'])}" for s in run.splits]
        o["elevationGainM"] = run.elevation_gain_m
        o["pacing"] = (split_pattern(run.splits) or {}).get("text")
        o["resultDetail"] = run.class_detail
        if plan and run.workout_id:
            w = next((x for x in plan.workouts if x.id == run.workout_id), None)
            if w:
                o["prescribed"] = {"title": w.orig_title or w.title, "km": w.distance_km,
                                   "segments": [f"{s['label']} {s['km']} km @ {te.segment_pace_text(s, plan.zones)}" for s in w.segments]}
    return o


def build_context(db: Session, user: User, plan: TrainingPlan, runs: list[Run]) -> dict:
    t = clock.today()
    p, g = user.profile, plan.goal
    load = an.training_load(runs, t)
    pred = an.predictions(runs, plan, t)
    prs = an.personal_records(runs)
    weeks = []
    for k in range(5, -1, -1):
        ws = te.monday_of(t) - timedelta(days=7 * k)
        if ws < plan.start_date:
            continue
        s = an.week_stats(plan, runs, ws)
        weeks.append({"weekOf": s["week_start"], "plannedKm": s["planned_km"], "actualKm": s["actual_km"], "workoutsDone": f"{s['done']}/{s['total']}"})
    cur_phase = next((w["phase"] for w in plan.weeks if date.fromisoformat(w["start"]) <= t <= date.fromisoformat(w["start"]) + timedelta(days=6)), None)
    return {
        "runner": {"name": p.name, "age": p.age, "heightCm": p.height_cm, "weightKg": p.weight_kg, "experience": p.experience,
                   "reportedWeeklyKm": p.weekly_km, "runsPerWeek": p.runs_per_week,
                   "pb5k": te.fmt_dur(p.pb_5k_sec) if p.pb_5k_sec else None, "pb10k": te.fmt_dur(p.pb_10k_sec) if p.pb_10k_sec else None,
                   "trainingDays": [DAY_NAMES[d] for d in p.training_days]},
        "goal": {"type": g.type, "distance": te.DLABEL.get(g.distance or ""), "raceDate": g.race_date.isoformat() if g.race_date else None,
                 "daysToRace": (g.race_date - t).days if g.race_date else None,
                 "targetTime": te.fmt_dur(g.target_time_sec) if g.target_time_sec else None},
        "paceZonesPerKm": {k: te.zone_text(plan.zones, k) for k in plan.zones},
        "trainingLoad": load,
        "weeklyVolume": weeks,
        "currentPhase": cur_phase,
        "thisWeekAndNext7Days": [
            {"date": w.date.isoformat(), "day": DAY_NAMES[w.date.weekday()], "title": w.title, "type": w.type, "km": w.distance_km,
             "status": w.status, "result": te.CLASS_LABELS.get(w.classification or ""), "changedFrom": w.orig_title, "reason": w.mod_note}
            for w in plan.workouts if te.monday_of(t) <= w.date <= t + timedelta(days=7)],
        "recentRuns": [run_brief(r, plan) for r in runs[-10:]],
        "raceEstimates": {"basis": "recent runs" if pred["source"] == "runs" else "profile (not enough recent runs)",
                          "5K": te.fmt_dur(pred["5K"]), "10K": te.fmt_dur(pred["10K"]), "half": te.fmt_dur(pred["HM"]),
                          "marathonRange": f"{te.fmt_dur(pred['M'][0])}–{te.fmt_dur(pred['M'][1])}"},
        "personalRecords": {"fastestKm": te.fmt_dur(prs["k1"]["value"]) if prs["k1"] else None,
                            "best5k": te.fmt_dur(prs["k5"]["value"]) if prs["k5"] else None,
                            "best10k": te.fmt_dur(prs["k10"]["value"]) if prs["k10"] else None,
                            "longestRunKm": prs["longest"]["value"] if prs["longest"] else None},
        "recentPlanAdaptations": [{"date": a.date.isoformat(), "reason": a.reason, "changes": [f"{c['date']}: {c['from']} → {c['to']}" for c in a.changes]} for a in plan.adjustments[:3]],
        "engineRecommendations": [f"{r['category']}: {r['text']}" for r in an.recommendations(plan, runs, g, t)],
    }


def _text(resp) -> str:
    return "".join(b.text for b in resp.content if getattr(b, "type", "") == "text").strip()


def rules_feedback(run: Run, plan: TrainingPlan) -> str:
    pat = split_pattern(run.splits)
    nxt = next((w for w in plan.workouts if w.date > run.day and w.status in ("planned", "modified")), None)
    parts = [f"{te.CLASS_LABELS.get(run.classification or '', 'Run logged')}.", run.class_detail or ""]
    if pat:
        parts.append(pat["text"] + ".")
    if run.rpe:
        parts.append(f"You rated it {run.rpe}/10 and felt {(run.condition or '').lower()}.")
    if nxt:
        parts.append(f"Next up: **{nxt.title}** on {nxt.date:%a %d %b}.")
    return " ".join(p for p in parts if p)


def post_run_feedback(db: Session, user: User, plan: TrainingPlan, runs: list[Run], run: Run, adjustments: list) -> tuple[str, str]:
    """Short analysis after a run (§18). Returns (text, source)."""
    client = _client()
    if not client:
        return rules_feedback(run, plan), "rules"
    brief = run_brief(run, plan, full=True)
    if adjustments:
        brief["planAdaptationsTriggered"] = [{"reason": a.reason, "changes": [f"{c['date']}: {c['from']} → {c['to']}" for c in a.changes]} for a in adjustments]
    prompt = (f"RUNNER DATA (JSON):\n{json.dumps(build_context(db, user, plan, runs), default=str)}\n\n---\n"
              f"TASK: Write post-run feedback for the run just completed:\n{json.dumps(brief, default=str)}\n"
              "Format: first line is a short verdict sentence (e.g. \"Workout completed successfully.\"). Then 2–4 sentences: how distance and pace "
              "compared with the prescription, the pacing pattern from the splits, how the RPE/condition fits, and what to do in the next scheduled "
              "session (name it and its date). If the plan was adapted, explain why in one sentence. Under 110 words.")
    try:
        resp = client.messages.create(model=get_settings().anthropic_model, max_tokens=400, system=instructions(),
                                      messages=[{"role": "user", "content": prompt}])
        return _text(resp) or rules_feedback(run, plan), "ai"
    except Exception:
        log.exception("AI feedback failed; using rules")
        return rules_feedback(run, plan), "rules"


_BUSY = re.compile(r"\b(busy|no time|short on time|hectic|crazy week|travell?ing|lighten|cut back|less running|reduce my plan)\b", re.I)
_TIRED = re.compile(r"\b(tired|exhausted|fatigued?|drained|worn out|heavy legs|burn(ed|t)? out|need (a )?rest)\b", re.I)
_ME = re.compile(r"\b(i'?m|i am|i feel|i'?ve been|feeling|my legs|this week|today)\b", re.I)
_NEXT = re.compile(r"\b(tomorrow|today'?s (run|workout|session)|next (run|workout|session)|(can|should) i run( today)?\??$|what('?s| is) (my|the) next|what should i run)", re.I)
_GOAL = re.compile(r"\b(my goal|achieve|on track|target time|predict|race time|finish time|can i (still )?(make|hit|run))\b", re.I)
_PACE = re.compile(r"\b(what pace|my pace|pace zones?|zones|how fast should i)\b", re.I)
_PROGRESS = re.compile(r"\b(how am i doing|my progress|this week|training load|am i improving|getting fitter)\b", re.I)


def rules_chat(db: Session, user: User, plan: TrainingPlan, runs: list[Run], content: str) -> tuple[str, int]:
    """Coach replies without a language model: the runner's data plus RunAI's running knowledge base.

    Handles the common personal questions (next workout, goal, paces, progress, busy or tired weeks,
    which also adapt the plan through the rules engine) and general running questions.
    """
    t = clock.today()
    parts: list[str] = []
    changes = 0
    personal_tired = bool(_TIRED.search(content) and _ME.search(content))
    if _BUSY.search(content) or personal_tired:
        trig = "busy" if _BUSY.search(content) else "fatigue"
        adj = adapt(db, plan, trig, day=t, note=content[:200], source="coach", detail="busy week in chat" if trig == "busy" else "fatigue in chat")
        if adj and adj.changes:
            changes = len(adj.changes)
            parts.append(("I've lightened your plan for the busy days ahead:" if trig == "busy" else "I've adjusted your plan so you can recover:")
                         + "\n" + "\n".join(f"- {c['date']}: {c['from']} → {c['to']}" for c in adj.changes) + "\nYou can see the changes in the Plan tab.")
        else:
            parts.append("Your upcoming sessions are already light, so no plan change was needed. Keep the next runs easy and prioritise sleep.")
    nxt = next((w for w in plan.workouts if w.date >= t and w.status in ("planned", "modified") and w.type != "rest"), None)
    if _NEXT.search(content) and nxt:
        when = "today" if nxt.date == t else f"on {nxt.date:%A %d %b}"
        pace = f" at {te.zone_text(plan.zones, nxt.segments[0]['zone'])}/km" if nxt.segments and nxt.segments[0].get("zone") in plan.zones else ""
        recent = runs[-1] if runs else None
        tired = recent and ((recent.rpe or 0) >= 8 or recent.condition in ("Tired", "Very tired")) and (t - recent.day).days <= 1
        parts.append(f"Your next session is **{nxt.title}** ({nxt.distance_km} km){pace} {when}. {nxt.purpose or ''}".strip()
                     + (" Your last run felt very hard, so if you still feel tired, run it easy or take a rest day." if tired else ""))
    if _GOAL.search(content) and plan.goal and plan.goal.type != "fitness":
        pred = an.predictions(runs, plan, t)
        g = plan.goal
        key = {"5K": "5K", "10K": "10K", "HM": "HM"}.get(g.distance or "")
        est = pred.get(key) if key else None
        line = f"Your goal is {te.DLABEL.get(g.distance or '', g.distance)} on {g.race_date:%d %b %Y} ({(g.race_date - t).days} days away)." if g.race_date else ""
        if g.distance == "M":
            line += f" Current marathon estimate: {te.fmt_dur(pred['M'][0])}–{te.fmt_dur(pred['M'][1])}."
        elif est:
            line += f" Current estimate: {te.fmt_dur(est)}"
            if g.target_time_sec:
                gap = (est - g.target_time_sec) / g.target_time_sec
                line += f" vs target {te.fmt_dur(g.target_time_sec)}. " + ("You're on track." if gap <= 0.01 else "That's within reach with consistent training." if gap <= 0.05 else "That target is ambitious from where you are now; consistent training will tell, and we can adjust it later.")
            else:
                line += "."
        parts.append(line + (" (Estimate based on your profile until you log a few runs.)" if pred["source"] != "runs" else "") + " Predictions are estimates, not guarantees.")
    if _PACE.search(content):
        z = plan.zones
        names = [("easy", "Easy"), ("long", "Long run"), ("tempo", "Tempo"), ("interval", "Intervals")]
        parts.append("Your pace zones:\n" + "\n".join(f"- {n}: {te.zone_text(z, k)}/km" for k, n in names if k in z))
    if _PROGRESS.search(content):
        load = an.training_load(runs, t)
        s = an.week_stats(plan, runs, te.monday_of(t))
        parts.append(f"This week: {s['actual_km']} of {s['planned_km']} km, {s['done']}/{s['total']} workouts done. Last 7 days {load['acute_km']} km vs {load['chronic_km']} km/week average.")
    topics = knowledge.search(content, limit=2 if not parts else 1)
    for tp in topics:
        parts.append(tp["text"])
    if not parts:
        recs = an.recommendations(plan, runs, plan.goal, t)
        parts.append("I can help with training, pacing, injuries and pain, nutrition, hydration, recovery, shoes, weather and race preparation, as well as your own plan and runs. Could you tell me a bit more about what you'd like to know?")
        if recs:
            parts.append("Here's what I see in your training right now:\n" + "\n".join(f"- **{r['category']}:** {r['text']}" for r in recs[:3]))
    return "\n\n".join(parts), changes


def chat(db: Session, user: User, plan: TrainingPlan, runs: list[Run], content: str) -> ChatMessage:
    """Conversational coach (§19). Stores both messages and returns the reply."""
    history = list(db.query(ChatMessage).filter(ChatMessage.user_id == user.id).order_by(ChatMessage.id.desc()).limit(12))[::-1]
    db.add(ChatMessage(user_id=user.id, role="user", content=content))
    plan_changes = 0
    client = _client()
    if not client:
        reply, plan_changes = rules_chat(db, user, plan, runs, content)
    else:
        msgs = [{"role": m.role, "content": m.content} for m in history]
        while msgs and msgs[0]["role"] != "user":
            msgs.pop(0)
        ctx = json.dumps(build_context(db, user, plan, runs), default=str)
        notes = knowledge.search(content, limit=2)
        notes_txt = ("COACHING NOTES:\n" + "\n".join(f"[{n['title']}] {n['text']}" for n in notes) + "\n\n") if notes else ""
        msgs.append({"role": "user", "content": f"RUNNER DATA (JSON):\n{ctx}\n\n{notes_txt}---\nRunner's message: {content}"})
        system = instructions() + "\nIf the runner reports fatigue, a busy week or high load and a plan change is warranted, call the adapt_plan tool, then explain what changed."
        reply = ""
        try:
            for _ in range(3):
                resp = client.messages.create(model=get_settings().anthropic_model, max_tokens=900, system=system, tools=[ADAPT_TOOL], messages=msgs)
                if resp.stop_reason != "tool_use":
                    reply = _text(resp)
                    break
                msgs.append({"role": "assistant", "content": resp.content})
                results = []
                for b in resp.content:
                    if getattr(b, "type", "") != "tool_use":
                        continue
                    reason = (b.input or {}).get("reason", "fatigue")
                    trig = {"busy_week": "busy", "high_load": "load"}.get(reason, "fatigue")
                    load = an.training_load(runs, clock.today())
                    adj = adapt(db, plan, trig, day=clock.today(), note=(b.input or {}).get("note"), source="coach",
                                detail=f"{load['acute_km']} km vs {load['chronic_km']} km/week" if trig == "load" else "fatigue in chat")
                    plan_changes += len(adj.changes) if adj else 0
                    results.append({"type": "tool_result", "tool_use_id": b.id,
                                    "content": json.dumps({"reason": adj.reason if adj else None,
                                                           "changes": [f"{c['date']}: {c['from']} → {c['to']}" for c in adj.changes] if adj else []})})
                msgs.append({"role": "user", "content": results})
        except Exception:
            log.exception("AI chat failed; answering from the knowledge base")
            reply, extra = rules_chat(db, user, plan, runs, content)
            plan_changes += extra
        reply = reply or "Done — I've updated your plan. Check the Plan tab for the changes."
    msg = ChatMessage(user_id=user.id, role="assistant", content=reply, plan_changes=plan_changes)
    db.add(msg)
    db.flush()
    return msg
