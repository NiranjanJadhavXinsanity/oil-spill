"""
vessel_tracking/utils/geo_utils.py
==================================
Small geospatial helpers (haversine distance, bearing) used across the
vessel-tracking and correlation modules.

Pure-math implementations so the prototype has no heavy geospatial
dependency for the parts that matter (numpy is used where matrices help).
"""

import math


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance in kilometres between two lat/lon points."""
    r_earth = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r_earth * math.asin(math.sqrt(a))


def bearing_deg(lat1, lon1, lat2, lon2):
    """Initial bearing in degrees (0-360) from point 1 to point 2."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dlambda = math.radians(lon2 - lon1)
    y = math.sin(dlambda) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlambda)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def distance_to_centroid_km(records, center_lat, center_lon):
    """Minimum distance in km from the centre for a list of position records."""
    if not records:
        return float("inf")
    return min(
        haversine_km(r["latitude"], r["longitude"], center_lat, center_lon)
        for r in records
    )


def speed_knots_to_kmh(speed_knots):
    """1 knot == 1.852 km/h."""
    return speed_knots * 1.852