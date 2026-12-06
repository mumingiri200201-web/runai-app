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


SMOOTH_WINDOW_S = 5.0  # +/- seconds for positional smoothing
STATIONARY_SPEED_MS = 0.7  # net movement slower than this over the window = standing still (slow walking is ~1 m/s)
STATIONARY_WINDOW_S = 10.0  # +/- seconds


def _smooth(points: list[dict]) -> list[dict]:
    """Centred moving average of positions within each pause segment.

    Independent GPS jitter of a few metres adds a little spurious distance
    between every pair of fixes; averaging over +/-5 s removes most of it
    while barely cutting corners at running speeds.
    """
    out: list[dict] = []
    n = len(points)
    lo = 0
    for i, p in enumerate(points):
        seg, t = p.get("seg", 0), p["t"]
        while lo < i and (points[lo].get("seg", 0) != seg or points[lo]["t"] < t - SMOOTH_WINDOW_S):
            lo += 1
        hi = i
        while hi + 1 < n and points[hi + 1].get("seg", 0) == seg and points[hi + 1]["t"] <= t + SMOOTH_WINDOW_S:
            hi += 1
        k = min(i - lo, hi - i)  # symmetric window, so segment start/end points stay anchored
        win = points[i - k:i + k + 1]
        out.append({**p, "lat": sum(q["lat"] for q in win) / len(win), "lng": sum(q["lng"] for q in win) / len(win)})
    return out


def _stationary_flags(track: list[dict]) -> list[bool]:
    """Mark fixes where the runner is standing still.

    Standing at a crossing (or a laptop on a desk) still produces positions that wander by a few
    metres. Over a +/-10 s window those wanderings cancel out, so the *net* displacement stays tiny,
    while even slow walking moves about 1 m/s. Steps inside stationary stretches add no distance.
    """
    n = len(track)
    flags = [False] * n
    full = [False] * n
    lo = hi = 0
    for i, p in enumerate(track):
        seg, t = p.get("seg", 0), p["t"]
        lo = min(lo, i)
        while lo < i and (track[lo].get("seg", 0) != seg or track[lo]["t"] < t - STATIONARY_WINDOW_S):
            lo += 1
        hi = max(hi, i)
        while hi + 1 < n and track[hi + 1].get("seg", 0) == seg and track[hi + 1]["t"] <= t + STATIONARY_WINDOW_S:
            hi += 1
        span = track[hi]["t"] - track[lo]["t"]
        if span >= 4:
            # Compare the average position before and after this fix: averaging makes the test robust
            # to single noisy fixes, and the centres are about half the window apart in time.
            a, b = track[lo:i + 1], track[i:hi + 1]
            la, ga = sum(q["lat"] for q in a) / len(a), sum(q["lng"] for q in a) / len(a)
            lb, gb = sum(q["lat"] for q in b) / len(b), sum(q["lng"] for q in b) / len(b)
            ta, tb = sum(q["t"] for q in a) / len(a), sum(q["t"] for q in b) / len(b)
            if tb - ta >= 2:
                flags[i] = haversine_m(la, ga, lb, gb) / (tb - ta) < STATIONARY_SPEED_MS
            full[i] = len(a) >= 3 and len(b) >= 3
    # Fixes at the very start or end of a segment have a one-sided window; give them the verdict of
    # the nearest fix that has a full window in the same segment.
    for i in range(n):
        if full[i]:
            continue
        seg = track[i].get("seg", 0)
        near = [j for j in range(max(0, i - 15), min(n, i + 16)) if full[j] and track[j].get("seg", 0) == seg]
        if near:
            flags[i] = flags[min(near, key=lambda j: abs(j - i))]
    return flags


def process_points(points: list[dict], weight_kg: float | None, smooth: bool = True) -> dict:
    """points: [{lat, lng, alt?, t (seconds since start, moving clock), acc?, seg (pause segment index)}].

    The client's clock `t` stops while paused, and `seg` increments on every
    resume, so no distance is counted across a pause.
    Pipeline: accuracy filter -> spike removal -> smoothing -> stationary detection -> distance/splits.
    """
    pts = sorted((p for p in points if (p.get("acc") is None or p["acc"] <= MAX_ACCURACY_M)), key=lambda p: p["t"])
    # 1) remove spikes: a fix implying > MAX_SPEED_MS from the last kept fix is dropped
    kept: list[dict] = []
    for p in pts:
        prev = kept[-1] if kept else None
        if prev is not None and p.get("seg", 0) == prev.get("seg", 0):
            dt = p["t"] - prev["t"]
            if dt <= 0:
                continue
            if haversine_m(prev["lat"], prev["lng"], p["lat"], p["lng"]) / dt > MAX_SPEED_MS:
                continue
        kept.append(p)
    # 2) smooth positions
    track = _smooth(kept) if smooth else kept
    still = _stationary_flags(track) if smooth else [False] * len(track)
    # 3) distance, splits, speed
    dist = 0.0
    splits: list[dict] = []
    last_split_t = 0.0
    max_speed = 0.0
    window: list[tuple[float, float]] = []  # (t, cumulative distance) for a 10 s max-speed window
    prev = None
    for idx, p in enumerate(track):
        if prev is not None and p.get("seg", 0) == prev.get("seg", 0):
            dd = 0.0 if (still[idx] and still[idx - 1]) else haversine_m(prev["lat"], prev["lng"], p["lat"], p["lng"])
            dt = p["t"] - prev["t"]
            d0 = dist
            dist += dd
            while dist >= (len(splits) + 1) * 1000:
                boundary = (len(splits) + 1) * 1000
                tb = prev["t"] + (boundary - d0) / ((dist - d0) or 1) * dt
                splits.append({"km": 1, "sec": round(tb - last_split_t)})
                last_split_t = tb
            window.append((p["t"], dist))
            while window and window[0][0] < p["t"] - 10:
                window.pop(0)
            if len(window) > 1 and window[-1][0] - window[0][0] >= 5:
                max_speed = max(max_speed, (window[-1][1] - window[0][1]) / (window[-1][0] - window[0][0]) * 3.6)
        else:
            window = [(p["t"], dist)]
        prev = p

    duration = track[-1]["t"] if track else 0.0
    remaining = dist - len(splits) * 1000
    if remaining > 50:
        splits.append({"km": round(remaining / 1000, 2), "sec": round(duration - last_split_t)})

    # Elevation: smooth with a 5-point moving average to reduce GPS altitude noise.
    alts = [p.get("alt") for p in kept if p.get("alt") is not None]
    gain = 0.0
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
        "route": [[round(p["lat"], 6), round(p["lng"], 6)] for p in downsample(track, 300)],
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
