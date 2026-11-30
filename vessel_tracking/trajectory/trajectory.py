"""
vessel_tracking/trajectory/trajectory.py
=========================================
Rebuild simplified vessel trajectories from cleaned, filtered AIS records.

A trajectory here is just an ordered list of (lat, lon) positions (plus the
timestamp/speed info) for one vessel. These are what the Leaflet map draws.
"""


def build_vessel_trajectory(vessel):
    """Return the trajectory of a single vessel dict.

    `vessel` must contain `records`: [ {timestamp, latitude, longitude, ...} ]
    ordered by time (the grouping helpers already sort them).

    Returns:
        {
          "mmsi": ...,
          "positions": [[lat, lon], ...],        # for Leaflet polylines
          "records": [...],                       # full records for evidence
        }
    """
    records = sorted(vessel.get("records", []), key=lambda r: r["timestamp"])
    positions = [[r["latitude"], r["longitude"]] for r in records]
    return {
        "mmsi": vessel["mmsi"],
        "vessel_name": vessel.get("vessel_name", ""),
        "vessel_type": vessel.get("vessel_type", ""),
        "positions": positions,
        "records": records,
    }


def build_trajectories(vessels):
    """Build trajectories for a list of vessel dicts."""
    return [build_vessel_trajectory(vessel) for vessel in vessels]


def trajectory_length_km(positions):
    """Approximate total path length (km) using the haversine formula."""
    from ..utils.geo_utils import haversine_km

    total = 0.0
    for i in range(1, len(positions)):
        total += haversine_km(
            positions[i - 1][0], positions[i - 1][1],
            positions[i][0], positions[i][1],
        )
    return total