"""Automatic run data collection (proposal §11–§13, §25).

The phone sends raw GPS fixes; the server computes distance, pace, splits,
speed, elevation and estimated calories so the numbers are consistent.
"""
from __future__ import annotations

import math

MAX_ACCURACY_M = 35  # drop fixes worse than this
MAX_SPEED_MS = 12.0  # ~43 km/h; anything faster between two fixes is a GPS spike


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371000.0
    k = math.pi / 180
    dlat, dlng = (lat2 - lat1) * k, (lng2 - lng1) * k
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1 * k) * math.cos(lat2 * k) * math.sin(dlng / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def downsample(items: list, n: int) -> list:
    if len(items) <= n:
        return list(items)
    return [items[round(i * (len(items) - 1) / (n - 1))] for i in range(n)]


def process_points(points: list[dict], weight_kg: float | None) -> dict:
    """points: [{lat, lng, alt?, t (seconds since start, moving clock), acc?, seg (pause segment index)}].

    The client's clock `t` stops while paused, and `seg` increments on every
    resume, so no distance is counted across a pause.
    """
    pts = [p for p in points if (p.get("acc") is None or p["acc"] <= MAX_ACCURACY_M)]
    pts.sort(key=lambda p: p["t"])
    dist = 0.0
    splits: list[dict] = []
    last_split_t = 0.0
    max_speed = 0.0
    gain = 0.0
    prev = None
    kept: list[dict] = []
    for p in pts:
        if prev is not None and p.get("seg", 0) == prev.get("seg", 0):
            dd = haversine_m(prev["lat"], prev["lng"], p["lat"], p["lng"])
            dt = p["t"] - prev["t"]
            if dt > 0 and dd / dt > MAX_SPEED_MS:
                continue  # GPS spike: skip this fix
            d0 = dist
            dist += dd
            if dt > 0:
                max_speed = max(max_speed, dd / dt * 3.6)
            while dist >= (len(splits) + 1) * 1000:
                boundary = (len(splits) + 1) * 1000
                tb = prev["t"] + (boundary - d0) / ((dist - d0) or 1) * dt
                splits.append({"km": 1, "sec": round(tb - last_split_t)})
                last_split_t = tb
        kept.append(p)
        prev = p

    duration = kept[-1]["t"] if kept else 0.0
    remaining = dist - len(splits) * 1000
    if remaining > 50:
        splits.append({"km": round(remaining / 1000, 2), "sec": round(duration - last_split_t)})

    # Elevation: smooth with a 5-point moving average to reduce GPS altitude noise.
    alts = [p.get("alt") for p in kept if p.get("alt") is not None]
    if len(alts) >= 5:
        sm = [sum(alts[max(0, i - 2): i + 3]) / len(alts[max(0, i - 2): i + 3]) for i in range(len(alts))]
        gain = sum(max(0.0, sm[i] - sm[i - 1]) for i in range(1, len(sm)))
    else:
        sm = alts

    km = dist / 1000
    return {
        "distance_km": round(km, 2),
        "duration_sec": round(duration),
        "avg_pace_sec": duration / km if km > 0 else 0,
        "avg_speed_kmh": round(km / (duration / 3600), 1) if duration > 0 else 0,
        "max_speed_kmh": round(max_speed, 1),
        "splits": splits,
        "route": [[round(p["lat"], 6), round(p["lng"], 6)] for p in downsample(kept, 300)],
        "elevation": [round(a) for a in downsample(sm, 100)],
        "elevation_gain_m": round(gain),
        # Estimate: ~1.036 kcal per kg per km. Shown to users as an estimate.
        "calories_est": round((weight_kg or 70) * km * 1.036),
    }


def split_pattern(splits: list[dict]) -> dict | None:
    full = [s for s in splits if s["km"] >= 0.999]
    if len(full) < 3:
        return None
    h = len(full) // 2
    a = sum(s["sec"] for s in full[:h]) / h
    b = sum(s["sec"] for s in full[-h:]) / h
    d = (b - a) / a
    if d < -0.02:
        return {"kind": "negative", "text": f"Negative split — second half {round(-d * 100)}% faster than the first"}
    if d > 0.03:
        return {"kind": "positive", "text": f"Positive split — pace faded {round(d * 100)}% in the second half"}
    return {"kind": "even", "text": "Even pacing from start to finish"}
