from datetime import datetime, timedelta, timezone

from app import clock
from app.services import ai_coach
from tests.conftest import gps_track, make_user


def _today_workout(client, h):
    plan = client.get("/api/plan", headers=h).json()
    t = plan["today"]
    return plan, next((w for w in plan["workouts"] if w["date"] == t and w["type"] != "rest"), None)


def _post_run(client, h, workout_id, km, pace, rpe=4, cond="Good", started=None):
    started = started or datetime.now(timezone.utc).replace(microsecond=0)
    return client.post("/api/runs", headers=h, json={
        "workout_id": workout_id, "started_at": started.isoformat(), "source": "sim",
        "points": gps_track(km, pace), "feedback": {"rpe": rpe, "condition": cond, "notes": "felt ok"}})


def test_auth_flow(client):
    make_user(client)
    r = client.post("/api/auth/login", data={"username": "runner@example.com", "password": "supersecret1"})
    assert r.status_code == 200
    assert client.post("/api/auth/login", data={"username": "runner@example.com", "password": "wrong"}).status_code == 401
    assert client.get("/api/plan").status_code == 401


def test_plan_and_dashboard(client):
    h = make_user(client, days=[0, 1, 2, 3, 4, 5, 6][:6])
    plan = client.get("/api/plan", headers=h).json()
    assert plan["weeks"] and plan["workouts"] and "easy" in plan["zones"]
    d = client.get("/api/dashboard", headers=h).json()
    assert d["goal"]["distance"] == "HM" and d["load"]["status"]


def test_run_upload_classifies_and_analyses(client):
    h = make_user(client, days=[0, 1, 2, 3, 4, 5])
    plan, w = _today_workout(client, h)
    km = w["distance_km"] if w else 5
    pace = sum(w["target_pace"]) / 2 if w else 330
    r = _post_run(client, h, w["id"] if w else None, km, pace)
    assert r.status_code == 201, r.text
    run = r.json()
    assert abs(run["distance_km"] - km) < 0.1
    assert run["classification"] in (("asplanned", "minor") if w else ("unplanned",))
    assert run["analysis"]["source"] == "rules" and run["analysis"]["text"]
    assert len(run["splits"]) >= int(km)
    hist = client.get("/api/runs", headers=h).json()
    assert hist[0]["id"] == run["id"]
    a = client.get("/api/analytics", headers=h).json()
    assert a["totals"]["runs"] == 1 and a["records"]["longest"]["value"] == run["distance_km"]


def test_fatigue_adapts_next_quality_session(client):
    h = make_user(client, days=[0, 1, 2, 3, 4, 5])
    r = _post_run(client, h, None, 6, 330, rpe=9, cond="Very tired")
    assert r.status_code == 201
    plan = client.get("/api/plan", headers=h).json()
    adj = plan["adjustments"][0]
    assert adj["trigger"] == "fatigue"
    for c in adj["changes"]:
        w = next(x for x in plan["workouts"] if x["id"] == c["workout_id"])
        assert w["status"] == "modified" and w["type"] in ("easy", "recovery")


def test_missed_workouts_marked(client, monkeypatch):
    h = make_user(client, days=[0, 1, 2, 3, 4, 5])
    real = clock.today()
    monkeypatch.setattr(clock, "today", lambda: real + timedelta(days=4))
    plan = client.get("/api/plan", headers=h).json()
    missed = [w for w in plan["workouts"] if w["status"] == "missed"]
    assert missed and all(w["date"] < plan["today"] for w in missed)
    hist = client.get("/api/runs", headers=h).json()
    assert any(i["kind"] == "missed" for i in hist)


def test_users_cannot_see_each_others_runs(client):
    h1 = make_user(client, "a@example.com")
    h2 = make_user(client, "b@example.com")
    run = _post_run(client, h1, None, 3, 330).json()
    assert client.get(f"/api/runs/{run['id']}", headers=h2).status_code == 404


def test_busy_week_adaptation(client):
    h = make_user(client, days=[0, 1, 2, 3, 4, 5])
    r = client.post("/api/plan/adapt", headers=h, json={"reason": "busy"})
    assert r.status_code == 200 and r.json()["trigger"] == "busy"


def test_coach_fallback_and_tool_use(client, monkeypatch):
    h = make_user(client)
    r = client.post("/api/coach/messages", headers=h, json={"content": "Can I run tomorrow?"})
    assert r.status_code == 200 and "next session" in r.json()["content"]

    class Block:
        def __init__(self, **kw): self.__dict__.update(kw)

    calls = []

    class FakeMessages:
        def create(self, **kw):
            calls.append({**kw, "messages": list(kw["messages"])})
            if len(calls) == 1:
                return Block(stop_reason="tool_use", content=[Block(type="tool_use", id="t1", name="adapt_plan", input={"reason": "busy_week"})])
            return Block(stop_reason="end_turn", content=[Block(type="text", text="I've lightened this week.")])

    monkeypatch.setattr(ai_coach, "_client", lambda: Block(messages=FakeMessages()))
    r = client.post("/api/coach/messages", headers=h, json={"content": "Work is crazy this week"})
    body = r.json()
    assert body["content"] == "I've lightened this week."
    assert "RUNNER DATA" in calls[0]["messages"][-1]["content"]
    assert calls[1]["messages"][-1]["content"][0]["type"] == "tool_result"
    msgs = client.get("/api/coach/messages", headers=h).json()["messages"]
    assert [m["role"] for m in msgs] == ["user", "assistant", "user", "assistant"]


def test_proposal_scenario_missed_intervals_then_fatigue(client, monkeypatch):
    """Proposal §20: miss Tuesday's quality session, report high fatigue on Wednesday."""
    h = make_user(client, days=[1, 3, 5, 6])
    plan = client.get("/api/plan", headers=h).json()
    Q = ("interval", "tempo", "fartlek", "progression", "steady", "threshold")
    D = __import__("datetime").date
    by_date = {w["date"]: w for w in plan["workouts"]}
    # First week (from today) with quality sessions on both Tuesday and Thursday, as in the proposal's example.
    tue = next(w for w in plan["workouts"] if w["type"] in Q and w["date"] > plan["today"] and D.fromisoformat(w["date"]).weekday() == 1
               and by_date.get((D.fromisoformat(w["date"]) + timedelta(days=2)).isoformat(), {}).get("type") in Q)
    wed = __import__("datetime").date.fromisoformat(tue["date"]) + timedelta(days=1)
    monkeypatch.setattr(clock, "today", lambda: wed)
    plan = client.get("/api/plan", headers=h).json()
    assert next(w for w in plan["workouts"] if w["id"] == tue["id"])["status"] == "missed"
    started = datetime(wed.year, wed.month, wed.day, 7, 0, tzinfo=timezone.utc)
    r = _post_run(client, h, None, 5, 360, rpe=8, cond="Very tired", started=started)
    assert r.status_code == 201
    plan = client.get("/api/plan", headers=h).json()
    thu = next(w for w in plan["workouts"] if w["date"] == (wed + timedelta(days=1)).isoformat())
    sun = next(w for w in plan["workouts"] if w["date"] == (wed + timedelta(days=4)).isoformat())
    assert thu["type"] == "easy" and thu["status"] == "modified"   # quality session becomes easy
    assert sun["type"] == "long" and sun["status"] == "planned"    # long run preserved


def test_coach_answers_general_questions_without_ai(client):
    h = make_user(client)
    r = client.post("/api/coach/messages", headers=h, json={"content": "How do I deal with shin splints?"})
    assert "shin" in r.json()["content"].lower()
    r = client.post("/api/coach/messages", headers=h, json={"content": "What should I eat before a long run?"})
    assert "carbohydrate" in r.json()["content"]
    # A personal busy-week message adapts the plan through the rules engine.
    r = client.post("/api/coach/messages", headers=h, json={"content": "Work is crazy, I'm very busy this week"})
    assert r.status_code == 200 and r.json()["content"]


def test_export_runs(client):
    h = make_user(client)
    _post_run(client, h, None, 5, 330)
    r = client.get("/api/runs/export?format=csv", headers=h)
    assert r.status_code == 200 and r.text.splitlines()[0].startswith("date,") and len(r.text.splitlines()) == 2
    j = client.get("/api/runs/export?format=json", headers=h).json()
    assert len(j["runs"]) == 1 and j["runs"][0]["route"]
