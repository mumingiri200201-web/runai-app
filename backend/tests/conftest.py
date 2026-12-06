import os
import tempfile

_db = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_db}"
os.environ["ANTHROPIC_API_KEY"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with TestClient(app) as c:
        yield c


def make_user(client, email="runner@example.com", days=(1, 3, 5, 6), goal=None):
    r = client.post("/api/auth/register", json={"email": email, "password": "supersecret1"})
    assert r.status_code == 201, r.text
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    r = client.put("/api/profile", headers=h, json={"name": "Mumin", "age": 24, "height_cm": 174, "weight_kg": 67,
                                                    "experience": "intermediate", "weekly_km": 28, "runs_per_week": 4,
                                                    "pb_5k_sec": 23 * 60 + 40, "training_days": list(days)})
    assert r.status_code == 200, r.text
    from datetime import timedelta
    from app import clock
    g = goal or {"type": "race", "distance": "HM", "race_date": (clock.today() + timedelta(days=70)).isoformat(), "target_time_sec": 6480}
    r = client.post("/api/goals", headers=h, json=g)
    assert r.status_code == 201, r.text
    return h


def gps_track(km: float, pace_sec: float, start=(37.52, 127.12), step_s=2.0, seg=0, t0=0.0):
    """Straight-line track north at a constant pace."""
    v = 1000 / pace_sec
    pts, t, d = [], t0, 0.0
    while d <= km * 1000 + v * step_s:
        pts.append({"lat": start[0] + d / 111194.93, "lng": start[1], "alt": 30.0, "t": t, "acc": 5, "seg": seg})
        t += step_s
        d += v * step_s
    return pts
