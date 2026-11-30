"""
vessel_tracking/anomaly_detection/isolation_forest.py
=====================================================
Vessel behaviour anomaly detection with scikit-learn's Isolation Forest.

Features used (from vessel_path.extract_path_features):
  speed variation, course variation, sudden speed changes, unusual movement
  (turning), AIS gaps.

Design for the prototype:
  * when we have >= 5 vessels, fit an IsolationForest and normalise its
    decision scores to [0, 1] per run
  * with fewer vessels (common on tiny sample sets) fall back to a
    transparent rule-based score so the demo still produces sensible output

IMPORTANT: an anomaly score is NOT proof of guilt. It simply says the vessel
behaved unusually relative to the other vessels analysed.
"""

import numpy as np

from ..trajectory.vessel_path import extract_path_features

# features that feed the model (all numeric)
FEATURE_NAMES = [
    "speed_mean",
    "speed_cv",
    "max_speed_jump",
    "course_regularity",
    "course_cv",
    "turning_count",
    "ais_gap_count",
]


def build_feature_matrix(vessels):
    """Return (feature_matrix, features_dict_list, mmsi_list)."""
    matrix, feat_list, mmsi_list = [], [], []
    for vessel in vessels:
        features = extract_path_features(vessel.get("records", []))
        if features is None:
            continue
        matrix.append([features[name] for name in FEATURE_NAMES])
        feat_list.append(features)
        mmsi_list.append(vessel["mmsi"])
    return np.array(matrix, dtype=float), feat_list, mmsi_list


def _scale_01(values):
    """Min-max scale to [0, 1] (handles the flat case)."""
    arr = np.asarray(values, dtype=float)
    lo, hi = arr.min(), arr.max()
    if hi - lo < 1e-9:
        return np.zeros_like(arr)
    return (arr - lo) / (hi - lo)


def _rule_based_scores(features_list):
    """Rule-based 0..1 anomaly score (prototype fallback for tiny datasets)."""
    scores = []
    for feats in features_list:
        score = 0.0
        score += min(feats["speed_cv"] * 2.0, 0.35)          # speed variability
        score += min(feats["max_speed_jump"] / 12.0, 0.3)    # sudden speed change
        score += min(feats["course_regularity"] / 60.0, 0.25)  # course instability
        score += min(feats["ais_gap_count"] * 0.05, 0.1)     # gaps
        scores.append(min(score, 1.0))
    return np.array(scores)


def detect_anomalies(vessels, contamination=0.3, random_state=42):
    """Score every vessel for behaviour anomaly.

    Returns a list of dicts:
        { mmsi, anomaly_score (0..1), is_anomalous (bool), features {...} }
    sorted by score, highest first.
    """
    matrix, feat_list, mmsi_list = build_feature_matrix(vessels)
    if not mmsi_list:
        return []

    if matrix.shape[0] >= 5:
        # real model path: IsolationForest + normalised decision scores
        from sklearn.ensemble import IsolationForest

        model = IsolationForest(
            contamination=contamination,
            random_state=random_state,
        )
        # -1 = anomaly,  1 = inlier
        raw_scores = model.fit_predict(matrix)
        # decision_function: lower = more anomalous
        decision = model.decision_function(matrix)
        # map decision to 0..1 where HIGHER = more anomalous
        scores = 1.0 - _scale_01(decision)
        # nudge actual inlier/outlier labels into the score
        scores = np.where(raw_scores == -1, scores, scores * 0.55)
    else:
        scores = _rule_based_scores(feat_list)

    results = []
    threshold = max(0.6, float(np.mean(scores) + 0.15 * np.std(scores)))
    for mmsi, feats, score in zip(mmsi_list, feat_list, scores):
        results.append(
            {
                "mmsi": mmsi,
                "anomaly_score": round(float(np.clip(score, 0, 1)), 3),
                "is_anomalous": bool(score >= threshold),
                "features": feats,
            }
        )
    results.sort(key=lambda r: r["anomaly_score"], reverse=True)
    return results