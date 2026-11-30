"""
vessel_tracking/data_processing/filter_vessels.py
==================================================
Filter cleaned AIS records against a spill:

  1. location filter - keep only positions within `radius_km` of the spill
  2. time filter     - keep only positions inside the spill time window
                       (padded by `buffer_minutes` to avoid edge effects)

After filtering, vessels with no remaining records are dropped.

Implementation note: per-vessel filtering is vectorised with numpy for
clarity and speed, without pulling in a heavy geospatial library.
"""

import numpy as np
import pandas as pd

from ..utils.geo_utils import haversine_km

DEFAULT_RADIUS_KM = 15.0
DEFAULT_BUFFER_MINUTES = 30


def _distances_km(lats, lons, center_lat, center_lon):
    """Vectorised haversine distance (km) from the spill centre."""
    # approximate using small-angle planar formula which is accurate
    # enough for prototype-scale filtering (<< 1 degree spans)
    r_earth = 6371.0
    lat_km = (lats - center_lat) * 111.32
    lon_km = (lons - center_lon) * 111.32 * np.cos(np.radians(center_lat))
    return np.sqrt(lat_km ** 2 + lon_km ** 2)


def filter_by_location_and_time(df, spill, radius_km=DEFAULT_RADIUS_KM,
                                buffer_minutes=DEFAULT_BUFFER_MINUTES):
    """Return the records that are close to `spill` in place and time.

    `spill` needs: centroid.{lat,lon} (or latitude/longitude) and
    estimated_start_time / estimated_end_time.
    """
    center_lat = (spill.get("centroid") or {}).get("lat") or spill.get("latitude")
    center_lon = (spill.get("centroid") or {}).get("lon") or spill.get("longitude")
    if center_lat is None or center_lon is None:
        raise ValueError("Spill has no centroid to filter against.")

    df = df.copy()

    # 1) spatial filter
    dist = _distances_km(
        df["latitude"].to_numpy(dtype=float),
        df["longitude"].to_numpy(dtype=float),
        float(center_lat),
        float(center_lon),
    )
    df = df[dist <= radius_km].copy()

    # 2) temporal filter (pad the window a little)
    start = pd.Timestamp(spill.get("estimated_start_time"))
    end = pd.Timestamp(spill.get("estimated_end_time"))
    if pd.notna(start) and pd.notna(end):
        start -= pd.Timedelta(minutes=buffer_minutes)
        end += pd.Timedelta(minutes=buffer_minutes)
        df = df[(df["timestamp"] >= start) & (df["timestamp"] <= end)].copy()

    return df.reset_index(drop=True)


def group_by_vessel(df):
    """Group filtered records by MMSI -> [record dicts] and vessel metadata."""
    vessels = []
    for mmsi, group in df.groupby("mmsi", sort=True):
        group = group.sort_values("timestamp")
        records = [
            {
                "mmsi": mmsi,
                "timestamp": row.timestamp,
                "latitude": float(row.latitude),
                "longitude": float(row.longitude),
                "speed": float(row.speed),
                "course": float(row.course),
                "heading": float(row.heading),
            }
            for _, row in group.iterrows()
        ]
        name = str(group.iloc[0]["vessel_name"]) if "vessel_name" in group.columns else ""
        vtype = str(group.iloc[0]["vessel_type"]) if "vessel_type" in group.columns else ""
        vessels.append(
            {
                "mmsi": str(mmsi),
                "vessel_name": name,
                "vessel_type": vtype,
                "records": records,
            }
        )
    return vessels