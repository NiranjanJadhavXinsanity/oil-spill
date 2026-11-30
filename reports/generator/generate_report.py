"""
reports/generator/generate_report.py
====================================
Generate an evidence-based investigation report for a spill.

The report:
  * summarises the incident (location, area, confidence, time window)
  * lists every vessel analyzed
  * ranks candidate vessels with their four evidence scores
  * states clearly that candidates "require further investigation" and that
    this is evidence-based correlation, NOT a legal finding.

`build_report()` returns a plain dict (JSON-friendly) so both the FastAPI
routes and the React frontend can use it directly. `render_html()` fills the
HTML template for printing/archiving.
"""

import datetime

from vessel_tracking.correlation.correlation_engine import WEIGHTS

# wording rules (never claims responsibility)
CONCLUSION_HEADING = "Candidate vessel(s) for further investigation"
CONCLUSION_TEXT = (
    "Based on satellite-derived spill location and correlation with historical "
    "AIS data (distance proximity, temporal match, trajectory similarity and "
    "vessel behaviour), the vessels listed above show the strongest "
    "spatial-temporal correlation with the detected spill. They are candidate "
    "vessels requiring further investigation. This analysis does not establish "
    "legal responsibility."
)

REPORT_TEMPLATE_PATH = None  # resolved lazily


def _template_path():
    import os

    global REPORT_TEMPLATE_PATH
    if REPORT_TEMPLATE_PATH is None:
        REPORT_TEMPLATE_PATH = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "templates", "report_template.html",
        )
    return REPORT_TEMPLATE_PATH


def _report_counter():
    """Increment a persistent counter so every report gets a unique id."""
    import os

    counter_file = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        ".report_counter",
    )
    count = 0
    if os.path.exists(counter_file):
        try:
            count = int(open(counter_file).read().strip() or "0")
        except Exception:
            count = 0
    count += 1
    open(counter_file, "w").write(str(count))
    return count


def build_report(spill, candidates):
    """Turn a spill + ranking candidates into a report dict."""
    today = datetime.date.today()
    report_id = f"RPT-{today.year}-{_report_counter():04d}"

    centroid = spill.get("centroid") or {}
    location = (
        f"{centroid.get('lat', spill.get('latitude'))}, "
        f"{centroid.get('lon', spill.get('longitude'))}"
    )

    return {
        "report_id": report_id,
        "title": f"Oil Spill Investigation Report — {spill.get('spill_id')}",
        "spill_id": spill.get("spill_id"),
        "latitude": spill.get("latitude"),
        "longitude": spill.get("longitude"),
        "spill_centroid": centroid,
        "area_km2": spill.get("area_km2"),
        "confidence": spill.get("confidence"),
        "time_window": (
            f"{spill.get('estimated_start_time')} → {spill.get('estimated_end_time')}"
            if spill.get("estimated_start_time") and spill.get("estimated_end_time")
            else spill.get("detected_at")
        ),
        "spill_status": spill.get("status"),
        "vessels_analyzed": len(candidates),
        "weights": WEIGHTS,
        "candidates": candidates,
        "primary_candidate": candidates[0]["mmsi"] if candidates else None,
        "conclusion_heading": CONCLUSION_HEADING,
        "conclusion": CONCLUSION_TEXT,
        "generated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def render_html(report):
    """Fill the HTML template with report values. Returns an HTML string."""
    with open(_template_path(), encoding="utf-8") as fh:
        template = fh.read()

    rows = []
    for i, c in enumerate(report["candidates"] or [], start=1):
        rows.append(
            f"<tr><td>{i}</td><td>{c['mmsi']}</td>"
            f"<td>{c.get('vessel_name', 'Unknown')}</td>"
            f"<td>{c['distance_score']:.1%}</td><td>{c['time_score']:.1%}</td>"
            f"<td>{c['trajectory_score']:.1%}</td><td>{c['behavior_score']:.1%}</td>"
            f"<td><strong>{c['correlation_score']:.1%}</strong></td></tr>"
        )
    table = (
        "<table><tr><th>#</th><th>MMSI</th><th>Vessel</th><th>Distance</th>"
        "<th>Time</th><th>Trajectory</th><th>Behaviour</th><th>Correlation</th></tr>"
        + "".join(rows)
        + "</table>"
    )
    if not rows:
        table = "<p>No candidate vessels found.</p>"

    replacements = {
        "{{REPORT_TITLE}}": report["title"],
        "{{REPORT_ID}}": report["report_id"],
        "{{GENERATED_AT}}": report["generated_at"],
        "{{SPILL_ID}}": report["spill_id"],
        "{{SPILL_LOCATION}}": f"{report['latitude']}, {report['longitude']}",
        "{{SPILL_AREA}}": f"{report['area_km2']} km²",
        "{{SPILL_CONFIDENCE}}": f"{report['confidence']:.1%}",
        "{{SPILL_TIME_WINDOW}}": report["time_window"],
        "{{SPILL_STATUS}}": report["spill_status"],
        "{{VESSEL_COUNT}}": str(report["vessels_analyzed"]),
        "{{CANDIDATES_TABLE}}": table,
        "{{CONCUSION_HEADING}}": report["conclusion_heading"],
        "{{CONCLUSION_TEXT}}": report["conclusion"],
    }
    for key, value in replacements.items():
        template = template.replace(key, str(value))
    return template