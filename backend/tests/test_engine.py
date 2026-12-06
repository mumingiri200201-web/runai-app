from datetime import date, timedelta

from app.services import training_engine as te
from app.services.run_processing import process_points, split_pattern
from tests.conftest import gps_track

PROFILE = {"experience": "intermediate", "weekly_km": 28, "pb_5k_sec": 1420, "training_days": [1, 3, 5, 6]}


def plan_for(goal, start=date(2026, 11, 16)):
    return te.generate_plan(PROFILE, goal, start)


def test_plan_structure_for_half_marathon():
    race = date(2027, 1, 24)
    p = plan_for({"type": "race", "distance": "HM", "race_date": race, "target_time_sec": 6480})
    ws = p["workouts"]
    assert ws[-1]["date"] == race and ws[-1]["type"] == "race"
    assert p["weeks"][-1]["phase"] == "race week"
    by_week = {}
    for w in ws:
        by_week.setdefault(w["week_index"], []).append(w)
    for i, wk in by_week.items():
        runs = [w for w in wk if w["type"] != "rest"]
        assert len(runs) <= 4
        longs = [w for w in runs if w["type"] == "long"]
        if p["weeks"][i]["phase"] != "race week":
            assert len(longs) == 1 and longs[0]["date"].weekday() == 6  # long run on Sunday
            assert all(w["distance_km"] <= longs[0]["distance_km"] + 0.5 for w in runs)  # nothing longer than the long run
            assert sum(1 for w in runs if w["type"] in te.QUALITY) <= 2


def test_volume_progression_is_gradual():
    p = plan_for({"type": "race", "distance": "M", "race_date": date(2027, 4, 11), "target_time_sec": 4 * 3600})
    vols = [w["target_km"] for w in p["weeks"] if w["phase"] in ("base", "build", "peak")]
    for i in range(1, len(vols)):
        assert vols[i] <= max(vols[:i]) * 1.1 + 1, (vols[:i], vols[i])  # never more than ~10% above anything done before


def test_zones_are_ordered():
    z = te.zones_from(1500, {"distance": "10K"})
    assert z["interval"][1] < z["tempo"][0] < z["steady"][0] < z["easy"][0] < z["recovery"][0]


def test_example_tempo_matches_proposal_shape():
    w = te.build_workout("tempo", 10, "build", {"distance": "M"})
    labels = [s["label"] for s in w["segments"]]
    assert labels[0] == "Warm-up" and labels[-1] == "Cool-down" and "Threshold block 2" in labels


def test_classification():
    z = te.zones_from(1500, {"distance": "10K"})
    easy = te.build_workout("easy", 8, "base", {"distance": "10K"})
    lo, hi = z["easy"]
    assert te.classify(8.1, (lo + hi) / 2, easy, z)[0] == "asplanned"
    cls, detail = te.classify(8.2, lo * 0.94, easy, z)  # proposal §14 example: right distance, too fast
    assert cls == "minor" and "faster" in detail
    assert te.classify(3, lo, easy, z)[0] == "partial"
    assert te.classify(5, 300, None, z)[0] == "unplanned"


def test_gps_processing_distance_and_splits():
    m = process_points(gps_track(5.0, 300), 70)
    assert abs(m["distance_km"] - 5.0) < 0.02
    full = [s for s in m["splits"] if s["km"] == 1]
    assert len(full) == 5 and all(abs(s["sec"] - 300) <= 2 for s in full)
    assert abs(m["avg_pace_sec"] - 300) < 3
    assert m["calories_est"] == round(70 * m["distance_km"] * 1.036)


def test_gps_spikes_and_pauses_are_ignored():
    a = gps_track(1.0, 300)
    b = gps_track(1.0, 300, start=(37.53, 127.12), seg=1, t0=a[-1]["t"] + 2)  # resumed 1 km away
    spike = dict(a[10]); spike["lat"] += 0.01; spike["t"] += 0.5
    m = process_points(a + [spike] + b, 70)
    assert abs(m["distance_km"] - 2.0) < 0.05


def test_negative_split_detected():
    splits = [{"km": 1, "sec": s} for s in (330, 325, 318, 305, 298, 290)]
    assert split_pattern(splits)["kind"] == "negative"


def test_stationary_jitter_adds_no_distance():
    """A phone (or laptop) lying still for 3 minutes with ±8 m position wander must log ~0 km."""
    import random
    from app.services.run_processing import process_points
    rnd = random.Random(1)
    pts = [{"lat": 37.52 + rnd.gauss(0, 8) / 111195, "lng": 127.12 + rnd.gauss(0, 8) / 88000, "t": float(t), "acc": 15, "seg": 0} for t in range(180)]
    assert process_points(pts, 70)["distance_km"] <= 0.05


def test_run_with_stop_at_traffic_light():
    """Running 1 km, standing 60 s with jitter, then 1 km more: the stop adds (almost) nothing."""
    import random
    from app.services.run_processing import process_points
    rnd = random.Random(2)
    pts, t, d = [], 0.0, 0.0
    for phase in ("run", "stop", "run"):
        for _ in range(300 if phase == "run" else 60):
            if phase == "run":
                d += 1000 / 300
            pts.append({"lat": 37.52 + (d + rnd.gauss(0, 3)) / 111195, "lng": 127.12 + rnd.gauss(0, 3) / 88000, "t": t, "acc": 6, "seg": 0})
            t += 1
    km = process_points(pts, 70)["distance_km"]
    assert 1.95 <= km <= 2.06, km
