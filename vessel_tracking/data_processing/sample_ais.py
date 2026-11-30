"""
vessel_tracking/data_processing/sample_ais.py
=============================================
Builds the small synthetic AIS dataset used by the SIH demo.

The dataset is designed around the canonical demo spill
(SPL-2026-0001, centroid 18.51N / 72.87E, window 08:00-12:00 on 2026-01-15):

  * MV Ocean Spirit   - cargo ship that passes right through the spill
                        location, slows down there, then speeds away
                        (the intended "candidate vessel")
  * FV Coastal Fisher - fishing vessel that meanders a few km away
  * MT Petro Pioneer  - tanker cruising steadily ~13 km away
  * SV Meridian Wind  - sailing vessel far from the incident

Records run 07:00 -> 13:00 UTC at 15 minute intervals per vessel.

This is clearly SYNTHETIC data for demonstrating the workflow, not real AIS.
"""

import csv
import math
import os

from datetime import datetime, timedelta

# number of minutes from 07:00 for the start of the dataset
SCENARIO_START = datetime(2026, 1, 15, 7, 0, 0)
MINUTES, STEP = 0, 15  # record every 15 minutes for 6 hours
END_MINUTES = 360

SAMPLE_AIS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data", "ais", "sample",
)
SAMPLE_AIS_PATH = os.path.join(SAMPLE_AIS_DIR, "sample_ais.csv")

# ---------------------------------------------------------------------------
# Scenario definition
# ---------------------------------------------------------------------------

VESSELS_META = {
    "312345001": {"vessel_name": "MV Ocean Spirit", "vessel_type": "Cargo"},
    "312345002": {"vessel_name": "MT Petro Pioneer", "vessel_type": "Tanker"},
    "312345003": {"vessel_name": "FV Coastal Fisher", "vessel_type": "Fishing"},
    "312345004": {"vessel_name": "SV Meridian Wind", "vessel_type": "Sailing"},
}

# waypoints: (minutes_from_start, lat, lon, speed_kn)
SCENARIO = [
    {
        "mmsi": "312345001",
        "waypoints": [
            (0, 18.400, 72.720, 12.0),
            (60, 18.400, 72.780, 12.0),
            (120, 18.460, 72.820, 12.0),
            (165, 18.485, 72.860, 6.0),    # slows down
            (195, 18.506, 72.873, 4.0),    # slow pass right at the spill
            (225, 18.530, 72.890, 11.0),   # speeds back up
            (300, 18.580, 72.970, 12.0),
            (360, 18.600, 73.050, 12.0),
        ],
        "wobble_near_spill": True,  # extra course wobble around the spill
    },
    {
        "mmsi": "312345003",
        "waypoints": [
            (0, 18.420, 72.880, 5.0),
            (90, 18.450, 72.850, 6.0),
            (150, 18.470, 72.880, 5.0),
            (210, 18.455, 72.900, 4.0),
            (270, 18.470, 72.895, 6.0),
            (360, 18.440, 72.920, 5.0),
        ],
    },
    {
        "mmsi": "312345002",
        "waypoints": [
            (0, 18.615, 72.700, 14.0),
            (120, 18.600, 72.830, 14.0),
            (240, 18.590, 72.960, 14.0),
            (360, 18.580, 73.100, 14.0),
        ],
    },
    {
        "mmsi": "312345004",
        "waypoints": [
            (0, 18.750, 73.000, 6.0),
            (180, 18.720, 73.060, 6.0),
            (360, 18.700, 73.120, 6.0),
        ],
    },
]


# ---------------------------------------------------------------------------
# Interpolation helpers
# ---------------------------------------------------------------------------

def _bearing_between(p1, p2):
    """Bearing between two (lat, lon) waypoints in degrees."""
    lat1, lon1 = p1[1], p1[2]
    lat2, lon2 = p2[1], p2[2]
    return bearing(lat1, lon1, lat2, lon2)


def bearing(lat1, lon1, lat2, lon2):
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dlambda = math.radians(lon2 - lon1)
    y = math.sin(dlambda) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlambda)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def _interpolate(waypoints, t):
    """Linear interpolation of (lat, lon, speed) at minute `t`."""
    if t <= waypoints[0][0]:
        return waypoints[0][1], waypoints[0][2], waypoints[0][3]
    if t >= waypoints[-1][0]:
        return waypoints[-1][1], waypoints[-1][2], waypoints[-1][3]

    for i in range(len(waypoints) - 1):
        t1, lat1, lon1, s1 = waypoints[i]
        t2, lat2, lon2, s2 = waypoints[i + 1]
        if t1 <= t <= t2:
            frac = (t - t1) / max(1, (t2 - t1))
            lat = lat1 + (lat2 - lat1) * frac
            lon = lon1 + (lon2 - lon1) * frac
            speed = s1 + (s2 - s1) * frac
            return lat, lon, speed
    return waypoints[-1][1], waypoints[-1][2], waypoints[-1][3]


def _course_at(waypoints, t, wobble_near_spill=False, mmsi=""):
    """Bearing (deg) along the path at minute `t`, plus wobble noise."""
    t1, t2 = waypoints[0][0], waypoints[-1][0]
    frac = (t - t1) / max(1, (t2 - t1))
    idx = min(len(waypoints) - 2, int(frac * len(waypoints)))
    idx = max(0, min(idx, len(waypoints) - 2))
    course = _bearing_between(waypoints[idx], waypoints[idx + 1])

    # deterministic pseudo-noise so the sample is reproducible
    seed = int(mmsi[-3:]) / 10.0
    wobble = 4 * math.sin(2 * math.pi * t / 55.0 + seed)

    # vessels passing near the spill wobble much harder (suspicious behaviour)
    if wobble_near_spill and 150 <= t <= 240:
        wobble = 22 * math.sin(2 * math.pi * t / 20.0 + seed)

    return round((course + wobble) % 360, 2)


# ---------------------------------------------------------------------------
# Builder / writer
# ---------------------------------------------------------------------------

def build_demo_records():
    """Return a list of dict rows for the full demo AIS dataset."""
    rows = []
    for vessel in SCENARIO:
        mmsi = vessel["mmsi"]
        meta = VESSELS_META[mmsi]
        for t in range(0, END_MINUTES + 1, STEP):
            lat, lon, speed = _interpolate(vessel["waypoints"], t)
            course = _course_at(
                vessel["waypoints"], t,
                wobble_near_spill=vessel.get("wobble_near_spill", False),
                mmsi=mmsi,
            )
            timestamp = SCENARIO_START + timedelta(minutes=t)
            rows.append(
                {
                    "mmsi": mmsi,
                    "vessel_name": meta["vessel_name"],
                    "vessel_type": meta["vessel_type"],
                    "timestamp": timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                    "latitude": round(lat, 6),
                    "longitude": round(lon, 6),
                    "speed": round(speed, 2),
                    "course": course,
                    "heading": round((course + 2.0) % 360, 2),
                }
            )
    return rows


def ensure_sample_ais_csv(path=None):
    """Write the sample AIS CSV if it does not exist yet. Returns its path."""
    if path is None:
        path = SAMPLE_AIS_PATH
    if os.path.exists(path):
        return path

    os.makedirs(os.path.dirname(path), exist_ok=True)
    fieldnames = ["mmsi", "vessel_name", "vessel_type", "timestamp",
                  "latitude", "longitude", "speed", "course", "heading"]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in build_demo_records():
            writer.writerow(row)
    return path


if __name__ == "__main__":
    path = ensure_sample_ais_csv()
    records = build_demo_records()
    print(f"Wrote {len(records)} records to {path}")
    mmsi_counts = {}
    for r in records:
        mmsi_counts[r["mmsi"]] = mmsi_counts.get(r["mmsi"], 0) + 1
    print(f"Per-vessel record counts: {mmsi_counts}")