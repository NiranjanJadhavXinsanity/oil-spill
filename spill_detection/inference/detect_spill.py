"""
spill_detection/inference/detect_spill.py
=========================================
Main detection entry point used by the FastAPI backend.

Two clearly separated modes:

1. DEMO mode (default for the prototype)
   - generates (or loads) the sample SAR image
   - runs a simple "dark patch" heuristic, because oil appears as a dark
     region in SAR imagery
   - every result is labelled `source = "demo"` so it can never be mistaken
     for real AI output

2. REAL U-Net mode (used automatically once the trained model exists)
   - loads `spill_detection/models/unet_spill.pt`
   - runs real inference and labels results `source = "model"`

The demo heuristic is intentionally simple: threshold dark pixels, keep the
largest connected dark region, convert it to a geo polygon + area.
"""

import os
import sys

import numpy as np

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from spill_detection.preprocessing.preprocess import (  # noqa: E402
    DEMO_BOUNDS,
    load_image,
)
from spill_detection.model.predict import run_inference  # noqa: E402
from spill_detection.utils.mask_to_polygon import (  # noqa: E402
    largest_component,
    mask_to_geo_polygon,
)
from spill_detection.utils.area_calculator import polygon_area_km2  # noqa: E402

SAMPLE_IMAGE_DIR = os.path.join(PROJECT_ROOT, "data", "satellite", "sample")
SAMPLE_IMAGE_PATH = os.path.join(SAMPLE_IMAGE_DIR, "sample_sar.png")

# Canonical demo scenario (Arabian Sea, off the Mumbai coast). The sample AIS
# dataset is designed around these values so every demo flow line up.
DEMO_CENTROID = {"lat": 18.51, "lon": 72.87}
DEMO_TIME_WINDOW = {
    "start": "2026-01-15 08:00:00",
    "end": "2026-01-15 12:00:00",
}
DEMO_SPILL_ID = "SPL-2026-0001"


# ---------------------------------------------------------------------------
# Sample image
# ---------------------------------------------------------------------------

def generate_sample_image(path=None):
    """Synthesize a SAR-like sample image containing a dark 'oil' ellipse.

    Called automatically when the sample image is missing so the demo works
    out of the box. Also used by scripts/generate_sample_data.py.
    """
    from PIL import Image

    if path is None:
        path = SAMPLE_IMAGE_PATH

    h, w = DEMO_BOUNDS["height"], DEMO_BOUNDS["width"]
    rng = np.random.default_rng(42)

    # SAR-like speckle background
    base = rng.gamma(shape=2.0, scale=0.25, size=(h, w)).astype(np.float32)
    base = np.clip(base, 0, 1)

    # dark ellipse positioned over the demo centroid
    cy = int((DEMO_BOUNDS["lat_max"] - DEMO_CENTROID["lat"])
             / (DEMO_BOUNDS["lat_max"] - DEMO_BOUNDS["lat_min"]) * h)
    cx = int((DEMO_CENTROID["lon"] - DEMO_BOUNDS["lon_min"])
             / (DEMO_BOUNDS["lon_max"] - DEMO_BOUNDS["lon_min"]) * w)
    yy, xx = np.mgrid[0:h, 0:w]
    # semi-axes tuned so the dark region measures a plausible ~8-10 km²
    ellipse = ((xx - cx) / 13.0) ** 2 + ((yy - cy) / 5.0) ** 2 < 1.0
    base[ellipse] = base[ellipse] * 0.18

    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.fromarray((base * 255).astype(np.uint8)).save(path)
    return path


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _dark_patch_mask(image):
    """Threshold dark pixels and keep the largest connected dark region."""
    threshold = image.mean() - 1.1 * image.std()
    dark = image < threshold
    return largest_component(dark)


def _estimate_confidence(mask, image):
    """Rough confidence: how dark and how large the detected region is."""
    if not mask.any():
        return 0.0
    dark_ratio = float(image[mask].mean() / (image.mean() + 1e-9))
    size_ratio = float(mask.sum()) / mask.size
    confidence = 0.40 + 0.55 * max(0.0, min(1.0, 1.0 - dark_ratio)) + \
        0.05 * min(size_ratio * 15.0, 1.0)
    return round(max(0.0, min(0.99, confidence)), 3)


def _centroid_of_polygon(polygon):
    """Mean of polygon vertices as the incident centroid."""
    lat = sum(p[0] for p in polygon) / len(polygon)
    lon = sum(p[1] for p in polygon) / len(polygon)
    return {"lat": round(lat, 6), "lon": round(lon, 6)}


def _populate_result(base, polygon, bounds, image, area_override=None,
                     confidence_override=None):
    """Merge computed detection values into a result dict."""
    centroid = _centroid_of_polygon(polygon) if polygon else dict(DEMO_CENTROID)
    area_km2 = polygon_area_km2(polygon) if polygon else 0.0
    confidence = _confidence_for_polygon(polygon, bounds, image)

    if area_override is not None:
        area_km2 = area_override
    if confidence_override is not None:
        confidence = confidence_override

    base.update(
        {
            "spill_detected": len(polygon) >= 3,
            "confidence": confidence,
            "area_km2": round(area_km2, 3),
            "centroid": centroid,
            "polygon": polygon,
            "latitude": centroid["lat"],
            "longitude": centroid["lon"],
            "estimated_start_time": DEMO_TIME_WINDOW["start"],
            "estimated_end_time": DEMO_TIME_WINDOW["end"],
        }
    )
    return base


def _confidence_for_polygon(polygon, bounds, image):
    """Project the polygon back to pixel space and estimate confidence."""
    if not polygon or image is None:
        return 0.0
    h, w = bounds["height"], bounds["width"]
    mask = np.zeros((h, w), dtype=bool)
    for lat, lon in polygon:
        r = int((bounds["lat_max"] - lat) / (bounds["lat_max"] - bounds["lat_min"]) * h)
        c = int((lon - bounds["lon_min"]) / (bounds["lon_max"] - bounds["lon_min"]) * w)
        r = max(0, min(h - 1, r))
        c = max(0, min(w - 1, c))
        mask[r, c] = True
    return _estimate_confidence(mask, image)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def detect_demo():
    """Run detection on the sample SAR image in demo/heuristic mode.

    The sample image is deterministic (fixed seed) so results are stable.
    Any failure falls back to the canonical demo scenario - always labelled
    `source = "demo"`.
    """
    if not os.path.exists(SAMPLE_IMAGE_PATH):
        generate_sample_image()

    try:
        image = load_image(SAMPLE_IMAGE_PATH)
        mask = _dark_patch_mask(image)
        polygon = mask_to_geo_polygon(mask, DEMO_BOUNDS)
        result = _populate_result(
            {
                "spill_id": DEMO_SPILL_ID,
                "detected_at": "2026-01-15 11:42:00",
                "status": "investigating",
                "source": "demo",
                "image_path": SAMPLE_IMAGE_PATH,
            },
            polygon,
            DEMO_BOUNDS,
            image,
        )
    except Exception:
        # anything unexpected -> fall back to the canonical demo scenario
        polygon = _default_spill_polygon()
        result = _populate_result(
            {
                "spill_id": DEMO_SPILL_ID,
                "detected_at": "2026-01-15 11:42:00",
                "status": "investigating",
                "source": "demo",
                "image_path": SAMPLE_IMAGE_PATH,
            },
            polygon,
            DEMO_BOUNDS,
            None,
            area_override=8.4,
            confidence_override=0.94,
        )

    result["spill_detected"] = True
    return result


def _default_spill_polygon():
    """Stable fallback polygon for the canonical demo scenario."""
    c = DEMO_CENTROID
    return [
        [c["lat"] - 0.048, c["lon"] - 0.038],
        [c["lat"] - 0.028, c["lon"] + 0.048],
        [c["lat"] + 0.040, c["lon"] + 0.032],
        [c["lat"] + 0.050, c["lon"] - 0.028],
        [c["lat"] + 0.012, c["lon"] - 0.058],
        [c["lat"] - 0.048, c["lon"] - 0.038],
    ]


def detect_from_uploaded_image(file_bytes):
    """Detection entry point for an uploaded SAR image.

    Uses the real U-Net when the trained weights exist; otherwise runs the
    same heuristic as demo mode, labelled `source = "heuristic"`.
    """
    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp.write(file_bytes)
        tmp_path = tmp.name

    try:
        image = load_image(tmp_path)
    except Exception as exc:
        raise ValueError(f"Could not read the uploaded image: {exc}")

    bounds = DEMO_BOUNDS
    mask, used_model = run_inference(image)

    if used_model and mask is not None:
        polygon = mask_to_geo_polygon(mask, bounds)
        source = "model"
    else:
        polygon = mask_to_geo_polygon(_dark_patch_mask(image), bounds)
        source = "heuristic"

    if not polygon:
        return {
            "spill_id": "SPL-UPL",
            "spill_detected": False,
            "confidence": 0.0,
            "area_km2": 0.0,
            "centroid": dict(DEMO_CENTROID),
            "polygon": [],
            "latitude": DEMO_CENTROID["lat"],
            "longitude": DEMO_CENTROID["lon"],
            "detected_at": "2026-01-15 11:42:00",
            "estimated_start_time": DEMO_TIME_WINDOW["start"],
            "estimated_end_time": DEMO_TIME_WINDOW["end"],
            "status": "not_detected",
            "source": source,
            "image_path": tmp_path,
        }

    result = _populate_result(
        {
            "spill_id": "SPL-DET",
            "detected_at": "2026-01-15 11:42:00",
            "status": "under_review",
            "source": source,
            "image_path": tmp_path,
        },
        polygon,
        bounds,
        image,
    )
    return result


if __name__ == "__main__":
    res = detect_demo()
    print(f"spill_detected={res['spill_detected']} confidence={res['confidence']} "
          f"area={res['area_km2']} km2 centroid={res['centroid']} source={res['source']}")
    print(f"polygon points: {len(res['polygon'])}")