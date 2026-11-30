"""
vessel_tracking/trajectory/vessel_path.py
==========================================
Derive movement features from a vessel's AIS records.

These features feed the Isolation Forest anomaly detector:
  * speed_mean, speed_std, speed_cv
  * max_speed_jump        (biggest speed change between two reports)
  * course_regularity      (mean absolute course change between reports)
  * course_cv
  * turning_count          (number of strong turns)
  * ais_gap_count          (number of large time gaps between reports)

All values are scalar numeric features with no timestamps, exactly what a
tabular anomaly detector expects.
"""

from ..utils.geo_utils import bearing_deg, haversine_km

TURN_THRESHOLD_DEG = 45       # a "strong turn"
GAP_THRESHOLD_MIN = 20        # AIS silence longer than this counts as a gap


def extract_path_features(records):
    """Compute behavioural features from an ordered list of AIS records."""
    n = len(records)
    if n == 0:
        return None
    if n == 1:
        return {
            "speed_mean": float(records[0].get("speed", 0.0)),
            "speed_std": 0.0,
            "speed_cv": 0.0,
            "max_speed_jump": 0.0,
            "course_regularity": 0.0,
            "course_cv": 0.0,
            "turning_count": 0,
            "ais_gap_count": 0,
            "record_count": 1,
        }

    speeds = [float(r.get("speed", 0.0)) for r in records]
    speed_jumps = [abs(speeds[i] - speeds[i - 1]) for i in range(1, n)]
    max_jump = max(speed_jumps)

    course_changes = []
    turns = 0
    for i in range(1, n):
        course = float(records[i].get("course", 0.0))
        prev = float(records[i - 1].get("course", 0.0))
        # shortest angular difference
        diff = abs((course - prev + 540) % 360 - 180)
        course_changes.append(diff)
        if diff > TURN_THRESHOLD_DEG:
            turns += 1

    gaps = 0
    for i in range(1, n):
        dt = records[i]["timestamp"] - records[i - 1]["timestamp"]
        gap_min = dt.total_seconds() / 60.0
        if gap_min > GAP_THRESHOLD_MIN:
            gaps += 1

    mean_speed = sum(speeds) / n
    std_speed = (sum((s - mean_speed) ** 2 for s in speeds) / n) ** 0.5

    mean_course_change = sum(course_changes) / len(course_changes)
    cv_course = (sum((c - mean_course_change) ** 2 for c in course_changes) / len(course_changes)) ** 0.5

    return {
        "speed_mean": round(mean_speed, 3),
        "speed_std": round(std_speed, 3),
        "speed_cv": round(std_speed / (mean_speed + 1e-6), 3),
        "max_speed_jump": round(max_jump, 3),
        "course_regularity": round(mean_course_change, 3),
        "course_cv": round(cv_course, 3),
        "turning_count": turns,
        "ais_gap_count": gaps,
        "record_count": n,
    }


def vessel_path_length_km(records):
    """Path length in km across the records of one vessel."""
    total = 0.0
    for i in range(1, len(records)):
        a = records[i - 1]
        b = records[i]
        total += haversine_km(a["latitude"], a["longitude"], b["latitude"], b["longitude"])
    return round(total, 3)