"""
vessel_tracking/data_processing/clean_ais.py
============================================
Load and clean historical AIS records:

  * load from CSV (or generate the demo sample when missing)
  * drop rows with missing / out-of-range coordinates
  * drop rows with nonsensical speeds
  * remove duplicate (mmsi, timestamp) records
  * sort by vessel then time

The public entry point is `load_cleaned_ais(path=None)` -> pandas DataFrame
consisting of clean records ready for filtering and trajectory building.
"""

import os

import pandas as pd

from .sample_ais import SAMPLE_AIS_PATH, ensure_sample_ais_csv

REQUIRED_COLUMNS = ["mmsi", "timestamp", "latitude", "longitude", "speed"]


def load_ais_raw(path=None):
    """Read AIS records from a CSV file into a pandas DataFrame."""
    if path is None:
        # generate the demo sample on first use so the prototype works anywhere
        path = ensure_sample_ais_csv(SAMPLE_AIS_PATH)

    if not os.path.exists(path):
        raise FileNotFoundError(f"AIS data file not found: {path}")

    df = pd.read_csv(path)
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(
            f"AIS file is missing required columns: {missing}. "
            f"Expected at least: {REQUIRED_COLUMNS}"
        )
    return df


def clean_records(df):
    """Return a cleaned copy of the AIS DataFrame."""
    df = df.copy()

    # coordinates must exist and be within valid ranges
    df = df[df["latitude"].notna() & df["longitude"].notna()]
    df = df[(df["latitude"].between(-90, 90)) & (df["longitude"].between(-180, 180))]

    # speed cannot be negative (0 = stop signal is allowed)
    if "speed" in df.columns:
        df = df[df["speed"].notna() & (df["speed"] >= 0)]

    # normalise timestamps
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    df = df[df["timestamp"].notna()]

    # drop duplicate reports from the same vessel at the same time
    df = df.drop_duplicates(subset=["mmsi", "timestamp"], keep="first")

    # fill missing optional columns with sensible defaults
    for col, default in [("course", 0.0), ("heading", 0.0), ("vessel_name", ""), ("vessel_type", "")]:
        if col not in df.columns:
            df[col] = default
        else:
            df[col] = df[col].fillna(default)

    return df.sort_values(["mmsi", "timestamp"]).reset_index(drop=True)


def load_cleaned_ais(path=None):
    """One-shot: load + clean AIS records."""
    return clean_records(load_ais_raw(path))