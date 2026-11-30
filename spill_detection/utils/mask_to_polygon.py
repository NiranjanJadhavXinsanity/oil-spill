"""
spill_detection/utils/mask_to_polygon.py
========================================
Convert a binary segmentation mask (2D numpy array) into a GeoJSON-style
polygon expressed in real latitude/longitude coordinates.

Pipeline:
  1. run length-label connected components on the dark pixels
  2. keep the largest component (the primary dark signature)
  3. extract its outline
  4. reproject pixel coordinates -> (lat, lon) using known image bounds

OpenCV is used when available; a pure-Python fallback keeps the module
dependency-light for the demo.
"""

import numpy as np


def largest_component(mask):
    """Return only the largest connected component of `mask` (2D bool).

    Implements an iterative flood-fill so no extra dependency is needed.
    """
    rows, cols = mask.shape
    visited = np.zeros_like(mask, dtype=bool)
    best = np.zeros_like(mask, dtype=bool)
    best_size = 0

    for r in range(rows):
        for c in range(cols):
            if mask[r, c] and not visited[r, c]:
                # BFS over this component
                stack = [(r, c)]
                comp = []
                visited[r, c] = True
                while stack:
                    cr, cc = stack.pop()
                    comp.append((cr, cc))
                    for dr in (-1, 0, 1):
                        for dc in (-1, 0, 1):
                            nr, nc = cr + dr, cc + dc
                            if (
                                0 <= nr < rows and 0 <= nc < cols
                                and mask[nr, nc] and not visited[nr, nc]
                            ):
                                visited[nr, nc] = True
                                stack.append((nr, nc))
                if len(comp) > best_size:
                    best_size = len(comp)
                    best.fill(False)
                    for (cr, cc) in comp:
                        best[cr, cc] = True
    return best


def mask_outline(mask):
    """Trace the outer boundary of a single-region mask.

    Returns a list of (row, col) pixel points forming a closed ring.
    For the prototype a simple "corners of the bounding box" outline suffices;
    OpenCV gives a much nicer contour when installed.
    """
    try:
        import cv2

        contours, _ = cv2.findContours(
            mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        if contours:
            # take the largest contour and simplify it
            contour = max(contours, key=lambda c: cv2.contourArea(c))
            epsilon = 0.005 * cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, epsilon, True)
            return [(int(pt[0][1]), int(pt[0][0])) for pt in approx]  # (row, col)
    except ImportError:
        pass

    # Pure-Python fallback: bounding-box ring
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return []
    r0, r1, c0, c1 = ys.min(), ys.max(), xs.min(), xs.max()
    return [(r0, c0), (r0, c1), (r1, c1), (r1, c0)]


def pixel_to_geo(point, bounds):
    """Map a (row, col) pixel to (lat, lon).

    bounds = dict(lat_min, lat_max, lon_min, lon_max, height, width)
    """
    row, col = point
    lat = bounds["lat_max"] - (row / bounds["height"]) * (
        bounds["lat_max"] - bounds["lat_min"]
    )
    lon = bounds["lon_min"] + (col / bounds["width"]) * (
        bounds["lon_max"] - bounds["lon_min"]
    )
    return (lat, lon)


def mask_to_geo_polygon(mask, bounds):
    """Return closed [(lat, lon)] polygon of the main dark region.

    Returns [] when nothing was detected.
    """
    component = largest_component(mask)
    if not component.any():
        return []
    outline = mask_outline(component)
    geo = [pixel_to_geo(pt, bounds) for pt in outline]
    # close the ring
    if geo and geo[0] != geo[-1]:
        geo.append(geo[0])
    return geo