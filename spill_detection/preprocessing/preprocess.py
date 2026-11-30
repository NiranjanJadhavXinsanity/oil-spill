"""
spill_detection/preprocessing/preprocess.py
===========================================
Load and normalise satellite imagery (SAR / optical) for the U-Net pipeline.

Steps:
  1. read the file into a single-channel (grayscale) image
  2. resize to the model input size (default 256x256)
  3. normalise pixel values to [0, 1]
  4. (optional) feature-wise standardisation to [-1, 1] for the U-Net

`bounds` helpers compute the geographic footprint of an image when the
dataset provides lat/lon extents — used to turn mask pixels into coordinates.
"""

import os

import numpy as np
from PIL import Image

# Model input size used by the U-Net in this project.
MODEL_INPUT_SIZE = (256, 256)

# Sentinel-1 scenario footprint used by the demo sample image.
DEMO_BOUNDS = {
    "lat_min": 18.30,
    "lat_max": 18.72,
    "lon_min": 72.55,
    "lon_max": 73.20,
    "height": 256,
    "width": 256,
}


def load_image(path: str, size=MODEL_INPUT_SIZE):
    """Load an image file as a float32 2D array in [0, 1]."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"Image not found: {path}")
    with Image.open(path) as img:
        if img.mode != "L":
            img = img.convert("L")
        img = img.resize(size, Image.BILINEAR)
    arr = np.asarray(img, dtype=np.float32)
    return normalise(arr)


def normalise(array):
    """Scale a 2D image to [0, 1]. Handles flat images gracefully."""
    arr = array.astype(np.float32)
    lo, hi = arr.min(), arr.max()
    if hi - lo < 1e-6:
        return np.zeros_like(arr)
    return (arr - lo) / (hi - lo)


def to_model_input(array):
    """Add channel + batch dims and standardise to ~[-1, 1].

    Returns a tensor shaped (1, 1, H, W) ready for the U-Net.
    """
    arr = (array - 0.5) * 2.0  # [0,1] -> [-1,1]
    return arr[np.newaxis, np.newaxis, ...]


def image_bounds(width_px: int, height_px: int, lat_center: float, lon_center: float,
                 span_deg: float = 0.42):
    """Build image-to-geo bounds around a centre point (demo helper)."""
    return {
        "lat_min": lat_center - span_deg / 2,
        "lat_max": lat_center + span_deg / 2,
        "lon_min": lon_center - span_deg / 2,
        "lon_max": lon_center + span_deg / 2,
        "height": int(height_px),
        "width": int(width_px),
    }