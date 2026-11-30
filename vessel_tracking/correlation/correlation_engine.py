"""
vessel_tracking/correlation/correlation_engine.py
=================================================
Evidence-based correlation between an oil spill and nearby vessels.

The engine combines four independent pieces of evidence:

    distance   30%   how close the vessel came to the spill centroid
    time       25%   whether the closeness happened inside the time window
    trajectory 30%   whether the vessel path passes through the spill area
    behaviour  15%   anomaly-detection evidence (unusual movement)

A weighted sum produces a single correlation score per vessel.

ENGINEERING LIMITATION (must be shown in the UI):
These weights are PROTOTYPE DESIGN VALUES chosen for the demo, not
scientifically validated probabilities. The output identifies only
"candidate vessels for further investigation" -- never a confirmed culprit.
"""

import math

from ..utils.geo_utils import haversine_km

# weightings for the four evidence channels
WEIGHTS = {
    "distance": 0.30,
    "time": 0.25,
    "trajectory": 0.30,
    "behavior": 0.15,
}

# radius around the spill used for "vessel was in the area" logic
INVESTIGATION_RADIUS_KM = 15.0


def distance_score(vessel_records, centroid_lat, centroid_lon):
    """0..1 - closer to the centroid is better."""
    if not vessel_records:
        return 0.0
    min_km = min(
        haversine_km(r["latitude"], r["longitude"], centroid_lat, centroid_lon)
        for r in vessel_records
    )
    return round(max(0.0, 1.0 - min_km / 30.0), 3)


def time_score(vessel_records, spill):
    """0..1 - was the vessel close to the spill during the spill window?"""
    if not vessel_records:
        return 0.0
    start = _as_ts(spill.get("estimated_start_time"))
    end = _as_ts(spill.get("estimated_end_time"))

    closest_in_window = float("inf")
    in_records = 0
    for r in vessel_records:
        ts = _as_ts(r.get("timestamp"))
        if start and end and start <= ts <= end:
            d = haversine_km(r["latitude"], r["longitude"],
                             spill["latitude"], spill["longitude"])
            closest_in_window = min(closest_in_window, d)
            in_records += 1

    if closest_in_window == float("inf"):
        return 0.0

    temporal_proximity = math.exp(-closest_in_window / 16.0)
    overlap = min(1.0, in_records / max(1, len(vessel_records)))
    return round(temporal_proximity * (0.6 + 0.4 * overlap), 3)


def trajectory_score(vessel_records, centroid_lat, centroid_lon):
    """0..1 - does the vessel path run through the spill area?

    Uses the closest approach distance with a soft exponential, blended with
    a linear falloff so distant vessels clearly score lower.
    """
    if not vessel_records:
        return 0.0
    min_km = min(
        haversine_km(r["latitude"], r["longitude"], centroid_lat, centroid_lon)
        for r in vessel_records
    )
    exponential = math.exp(-min_km / 5.0)
    linear = max(0.0, 1.0 - min_km / 25.0)
    return round(0.5 * exponential + 0.5 * linear, 3)


def behavior_score(anomaly_score):
    """0..1 - anomaly evidence, mapped gently so it never overpowers others."""
    if anomaly_score is None:
        return 0.3
    return round(max(0.3, min(1.0, 0.3 + 0.7 * anomaly_score)), 3)


def _as_ts(value):
    """Convert a str/None to a pandas-friendly Timestamp (None when invalid)."""
    if value is None:
        return None
    import pandas as pd
    try:
        return pd.Timestamp(value)
    except Exception:
        return None


def _spill_center(spill):
    """Pull lat/lon out of the various spill shapes the engine may receive."""
    centroid = spill.get("centroid") or {}
    lat = centroid.get("lat") or spill.get("latitude")
    lon = centroid.get("lon") or spill.get("longitude")
    if lat is None or lon is None:
        raise ValueError("Spill missing coordinates.")
    return float(lat), float(lon)


def compute_correlations(spill, vessels, anomalies=None):
    """Rank vessels against a spill.

    Args:
        spill:    spill dict (needs lat/lon + time window)
        vessels:  list of vessel dicts each carrying `records`
        anomalies: optional list of {mmsi, anomaly_score, is_anomalous}

    Returns:
        [ {mmsi, vessel_name, distance_score, time_score, trajectory_score,
           behavior_score, correlation_score, is_anomalous, ...}, ... ]
        sorted by correlation_score descending.
    """
    lat, lon = _spill_center(spill)
    anomaly_map = {a["mmsi"]: a for a in (anomalies or [])}

    candidates = []
    for vessel in vessels:
        records = vessel.get("records", [])
        mmsi = vessel["mmsi"]
        anomaly = anomaly_map.get(mmsi, {})

        d_score = distance_score(records, lat, lon)
        t_score = time_score(records, spill)
        tr_score = trajectory_score(records, lat, lon)
        b_score = behavior_score(anomaly.get("anomaly_score"))

        corr = (
            WEIGHTS["distance"] * d_score
            + WEIGHTS["time"] * t_score
            + WEIGHTS["trajectory"] * tr_score
            + WEIGHTS["behavior"] * b_score
        )

        candidates.append(
            {
                "mmsi": mmsi,
                "vessel_name": vessel.get("vessel_name", ""),
                "vessel_type": vessel.get("vessel_type", ""),
                "distance_score": d_score,
                "time_score": t_score,
                "trajectory_score": tr_score,
                "behavior_score": b_score,
                "correlation_score": round(min(corr, 1.0), 3),
                "is_anomalous": bool(anomaly.get("is_anomalous", False)),
                "anomaly_score": anomaly.get("anomaly_score"),
                "positions": [[r["latitude"], r["longitude"]] for r in records],
                "ais_points": len(records),
            }
        )

    candidates.sort(key=lambda c: c["correlation_score"], reverse=True)
    return candidates