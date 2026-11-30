"""
database/queries.py
===================
All parameterized SQL statements used by the backend services.

Keeping SQL in one place (instead of scattering it through services) makes the
code easy to maintain and review. Every function accepts a `db` instance so it
can be called normally or swapped for a mock in tests.

The application uses human-friendly natural keys (`spill_code` like
SPL-2026-0001, `mmsi`) while the schema uses integer foreign keys
(oil_spills.id, vessels.id). These functions resolve one to the other so the
foreign-key relationships stay valid.
"""

import json
import os

from .connection import with_cursor

# ---------------------------------------------------------------------------
# Satellite images
# ---------------------------------------------------------------------------

INSERT_SATELLITE_IMAGE = """
INSERT INTO satellite_images
  (image_name, sentinel_id, capture_time, latitude, longitude, image_path)
VALUES (%s, %s, %s, %s, %s, %s)
"""

SELECT_SAT_BY_PATH = "SELECT id FROM satellite_images WHERE image_path = %s"


def insert_satellite_image(db, spill: dict):
    """Store metadata for the satellite image a spill was detected on.

    Reuses the existing row when the same image_path was seen before so the
    demo detection does not create duplicate metadata every run.
    """
    image_path = spill.get("image_path")
    image_name = spill.get("image_name") or (
        os.path.basename(image_path) if image_path else "satellite_image"
    )

    if image_path:
        rows = db.execute(SELECT_SAT_BY_PATH, (image_path,))
        if rows:
            return rows[0]["id"]

    return db.execute_insert(
        INSERT_SATELLITE_IMAGE,
        (
            image_name,
            spill.get("sentinel_id"),
            spill.get("capture_time") or spill.get("detected_at"),
            spill.get("latitude"),
            spill.get("longitude"),
            image_path,
        ),
    )


# ---------------------------------------------------------------------------
# Oil spills
# ---------------------------------------------------------------------------

INSERT_OIL_SPILL = """
INSERT INTO oil_spills
  (spill_code, satellite_image_id, detection_time, latitude, longitude,
   spill_area, confidence, spill_polygon, status, source)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON DUPLICATE KEY UPDATE
  satellite_image_id = VALUES(satellite_image_id),
  detection_time = VALUES(detection_time),
  latitude = VALUES(latitude),
  longitude = VALUES(longitude),
  spill_area = VALUES(spill_area),
  confidence = VALUES(confidence),
  spill_polygon = VALUES(spill_polygon),
  status = VALUES(status),
  source = VALUES(source)
"""

SELECT_SPILL = """
SELECT o.*, s.image_name, s.image_path, s.capture_time AS satellite_capture_time
FROM oil_spills o
LEFT JOIN satellite_images s ON o.satellite_image_id = s.id
WHERE o.spill_code = %s
"""

SELECT_ALL_SPILLS = """
SELECT o.*, s.image_name, s.image_path, s.capture_time AS satellite_capture_time
FROM oil_spills o
LEFT JOIN satellite_images s ON o.satellite_image_id = s.id
ORDER BY o.detection_time DESC, o.created_at DESC
"""

SELECT_SPILL_ID = "SELECT id FROM oil_spills WHERE spill_code = %s"


def persist_detection(db, spill: dict):
    """Persist a single detection: satellite metadata + oil spill row."""
    satellite_image_id = insert_satellite_image(db, spill)
    return insert_oil_spill(db, spill, satellite_image_id)


def insert_oil_spill(db, spill: dict, satellite_image_id=None):
    """Upsert a detection result (row keyed by the unique spill_code)."""
    return db.execute_insert(
        INSERT_OIL_SPILL,
        (
            spill["spill_id"],
            satellite_image_id,
            spill.get("detected_at"),
            spill.get("latitude"),
            spill.get("longitude"),
            spill.get("area_km2"),
            spill.get("confidence"),
            json.dumps(spill.get("polygon") or []),
            spill.get("status", "under_review"),
            spill.get("source", "demo"),
        ),
    )


def get_spill(db, spill_code: str):
    rows = db.execute(SELECT_SPILL, (spill_code,))
    return rows[0] if rows else None


def get_all_spills(db):
    return db.execute(SELECT_ALL_SPILLS)


def get_oil_spill_id(db, spill_code: str):
    rows = db.execute(SELECT_SPILL_ID, (spill_code,))
    return rows[0]["id"] if rows else None


# ---------------------------------------------------------------------------
# Vessels
# ---------------------------------------------------------------------------

INSERT_VESSEL = """
INSERT INTO vessels (mmsi, vessel_name, vessel_type, imo_number)
VALUES (%s, %s, %s, %s)
ON DUPLICATE KEY UPDATE
  vessel_name = VALUES(vessel_name),
  vessel_type = VALUES(vessel_type),
  imo_number = VALUES(imo_number)
"""

SELECT_VESSEL_ID = "SELECT id FROM vessels WHERE mmsi = %s"
SELECT_ALL_VESSELS = "SELECT * FROM vessels ORDER BY vessel_name"

INSERT_POSITION = """
INSERT INTO vessel_positions
  (vessel_id, timestamp, latitude, longitude, speed, course, heading)
VALUES (%s, %s, %s, %s, %s, %s, %s)
"""

SELECT_POSITIONS_FOR_VESSEL = """
SELECT timestamp, latitude, longitude, speed, course, heading
FROM vessel_positions
WHERE vessel_id = %s
ORDER BY timestamp ASC
"""


def upsert_vessel(db, mmsi, name=None, vessel_type=None, imo_number=None):
    """Insert (or update) a vessel and return its integer id."""
    if mmsi is None:
        return None
    db.execute_insert(INSERT_VESSEL, (mmsi, name, vessel_type, imo_number))
    rows = db.execute(SELECT_VESSEL_ID, (mmsi,))
    return rows[0]["id"] if rows else None


def get_all_vessels(db):
    return db.execute(SELECT_ALL_VESSELS)


def insert_position(db, vessel_id, record: dict):
    """Persist one AIS position record for a vessel."""
    return db.execute_insert(
        INSERT_POSITION,
        (
            vessel_id,
            record.get("timestamp"),
            record.get("latitude"),
            record.get("longitude"),
            record.get("speed"),
            record.get("course"),
            record.get("heading"),
        ),
    )


def get_positions_for_vessel(db, vessel_id: int):
    return db.execute(SELECT_POSITIONS_FOR_VESSEL, (vessel_id,))


# ---------------------------------------------------------------------------
# Correlations
# ---------------------------------------------------------------------------

INSERT_CORRELATION = """
INSERT INTO correlations
  (oil_spill_id, vessel_id, distance_score, time_score, trajectory_score,
   behavior_score, correlation_score, anomaly_score, candidate_status)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
ON DUPLICATE KEY UPDATE
  distance_score = VALUES(distance_score),
  time_score = VALUES(time_score),
  trajectory_score = VALUES(trajectory_score),
  behavior_score = VALUES(behavior_score),
  correlation_score = VALUES(correlation_score),
  anomaly_score = VALUES(anomaly_score),
  candidate_status = VALUES(candidate_status)
"""

SELECT_CORRELATIONS_FOR_SPILL = """
SELECT c.*, v.mmsi, v.vessel_name, v.vessel_type
FROM correlations c
JOIN vessels v ON c.vessel_id = v.id
JOIN oil_spills o ON c.oil_spill_id = o.id
WHERE o.spill_code = %s
ORDER BY c.correlation_score DESC
"""


def candidate_status(correlation_score):
    """Map a correlation score to an investigation-priority status.

    Scores only rank which vessels should be investigated first; they never
    establish responsibility for a spill.
    """
    if correlation_score is None:
        return "potential_candidate"
    if correlation_score >= 0.7:
        return "high_priority"
    if correlation_score >= 0.4:
        return "potential_candidate"
    return "low_priority"


def insert_correlation(db, spill_code: str, row: dict):
    """Persist one candidate-vessel correlation row for a spill."""
    oil_spill_id = get_oil_spill_id(db, spill_code)
    if oil_spill_id is None:
        return None

    vessel_id = upsert_vessel(
        db,
        row["mmsi"],
        row.get("vessel_name"),
        row.get("vessel_type"),
    )
    if vessel_id is None:
        return None

    return db.execute_insert(
        INSERT_CORRELATION,
        (
            oil_spill_id,
            vessel_id,
            row.get("distance_score"),
            row.get("time_score"),
            row.get("trajectory_score"),
            row.get("behavior_score"),
            row.get("correlation_score"),
            row.get("anomaly_score"),
            candidate_status(row.get("correlation_score")),
        ),
    )


def get_correlations_for_spill(db, spill_code: str):
    return db.execute(SELECT_CORRELATIONS_FOR_SPILL, (spill_code,))


# ---------------------------------------------------------------------------
# Reports (per-user history)
# ---------------------------------------------------------------------------

INSERT_REPORT = """
INSERT INTO reports (user_id, report_name, report_type, file_path, generated_at)
VALUES (%s, %s, %s, %s, %s)
"""

SELECT_REPORTS_BY_USER = """
SELECT * FROM reports
WHERE user_id = %s
ORDER BY generated_at DESC, id DESC
"""

SELECT_REPORT_BY_ID = "SELECT * FROM reports WHERE id = %s"

UPDATE_REPORT_DOWNLOAD = """
UPDATE reports SET last_downloaded_at = %s WHERE id = %s
"""


def insert_report(db, user_id: int, report_name: str, report_type: str,
                  file_path: str, generated_at: str):
    """Persist a generated report for a user; returns row id (or None)."""
    return db.execute_insert(
        INSERT_REPORT, (user_id, report_name, report_type, file_path, generated_at)
    )


def get_reports_by_user(db, user_id: int):
    """Fetch a user's reports newest first."""
    return db.execute(SELECT_REPORTS_BY_USER, (user_id,))


def get_report_by_id(db, report_id: int):
    """Fetch one report row by its integer id (None when missing)."""
    rows = db.execute(SELECT_REPORT_BY_ID, (report_id,))
    return rows[0] if rows else None


def set_report_downloaded(db, report_id: int, last_downloaded_at: str):
    """Record the last download timestamp for a report."""
    return db.execute_insert(UPDATE_REPORT_DOWNLOAD, (last_downloaded_at, report_id))


def list_correlations(db, limit: int = 50):
    """Recent correlation rows across all spills (unused directly by the API)."""
    return db.execute(
        "SELECT c.*, v.mmsi, o.spill_code "
        "FROM correlations c "
        "JOIN vessels v ON c.vessel_id = v.id "
        "JOIN oil_spills o ON c.oil_spill_id = o.id "
        "ORDER BY c.created_at DESC LIMIT %s",
        (limit,),
    )


# ---------------------------------------------------------------------------
# Users (dashboard accounts)
# ---------------------------------------------------------------------------

INSERT_USER = """
INSERT INTO users (full_name, email, password_hash)
VALUES (%s, %s, %s)
"""

SELECT_USER_BY_EMAIL = """
SELECT *
FROM users WHERE email = %s
"""

SELECT_USER_BY_TOKEN = """
SELECT id, full_name, email, role, created_at
FROM users WHERE auth_token = %s
"""

UPDATE_USER_TOKEN = """
UPDATE users SET auth_token = %s, token_created_at = %s WHERE id = %s
"""

CLEAR_USER_TOKEN = "UPDATE users SET auth_token = NULL, token_created_at = NULL WHERE id = %s"


def insert_user(db, full_name: str, email: str, password_hash: str):
    """Create a new user account. Returns the new id or None on conflict."""
    return db.execute_insert(INSERT_USER, (full_name, email, password_hash))


def get_user_by_email(db, email: str):
    rows = db.execute(SELECT_USER_BY_EMAIL, (email,))
    return rows[0] if rows else None


def get_user_by_token(db, token: str):
    rows = db.execute(SELECT_USER_BY_TOKEN, (token,))
    return rows[0] if rows else None


def set_user_token(db, user_id: int, token, token_created_at):
    return db.execute_insert(UPDATE_USER_TOKEN, (token, token_created_at, user_id))


def clear_user_token(db, user_id: int):
    return db.execute_insert(CLEAR_USER_TOKEN, (user_id,))