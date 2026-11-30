"""
spill_detection/utils/area_calculator.py
========================================
Calculate the area of a geographic polygon.

Prototype accuracy is fine for an SIH demo: we convert lon/lat to a local
metric grid (equirectangular approximation around the polygon centroid) and
apply the shoelace formula in km².
"""

import math


def _to_metric(points, ref_lat):
    """Convert [(lat, lon)] to [(x_m, y_m)] using an equirectangular projection."""
    # metres per degree at the reference latitude
    km_per_deg_lat = 111.32
    km_per_deg_lon = 111.32 * math.cos(math.radians(ref_lat))

    metric = []
    for lat, lon in points:
        x = (lon - points[0][1]) * km_per_deg_lon * 1000.0
        y = (lat - points[0][0]) * km_per_deg_lat * 1000.0
        metric.append((x, y))
    return metric


def shoelace_area(points):
    """Shoelace formula over points [(x, y)] -> area in m²."""
    n = len(points)
    if n < 3:
        return 0.0
    area = 0.0
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    return abs(area) / 2.0


def polygon_area_km2(points):
    """Area of a [(lat, lon)] polygon in km²."""
    if not points or len(points) < 3:
        return 0.0
    ref_lat = sum(p[0] for p in points) / len(points)
    metric = _to_metric(points, ref_lat)
    area_m2 = shoelace_area(metric)
    return area_m2 / 1_000_000.0


def pixel_area_km2(fraction: float, bounds_km2: float) -> float:
    """Area (km²) of dark pixel fraction within a scene of known size."""
    return fraction * bounds_km2