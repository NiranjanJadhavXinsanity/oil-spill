# vessel_tracking/ — AIS processing, trajectories, anomaly detection, correlation

The vessels side of the pipeline: load historical AIS → clean → filter by
spill → rebuild trajectories → Isolation Forest anomaly detection → evidence
correlation with the spill.

## Files

| Path | Purpose |
|------|---------|
| `data_processing/sample_ais.py` | Builds the synthetic demo AIS dataset (4 vessels, 15-min reports, 07:00–13:00 UTC) |
| `data_processing/clean_ais.py` | Load + drop invalid coords/speeds/duplicates |
| `data_processing/filter_vessels.py` | Location (radius km) + time-window filtering |
| `trajectory/trajectory.py` | Ordered `[lat, lon]` positions per vessel |
| `trajectory/vessel_path.py` | Movement features (speed/course/gaps/turns) |
| `anomaly_detection/isolation_forest.py` | Isolation Forest scoring (+ rule-based fallback for tiny samples) |
| `correlation/correlation_engine.py` | The evidence engine below |
| `utils/geo_utils.py` | Haversine distance + bearing helpers |

## Anomaly detection

Features per vessel: speed mean/std/CV, maximum speed jump, course
regularity/CV, turning count, AIS gap count.

* ≥ 5 vessels → real `sklearn.ensemble.IsolationForest`, scores normalised to
  [0, 1].
* < 5 vessels → transparent rule-based score so the demo still works.

`anomaly_score > threshold` ⇒ `is_anomalous`. An anomaly flag only says
"behaved unusually compared to the other vessels" — **never** guilt.

## Correlation engine

```
correlation_score =
    0.30 * distance_score    # closeness of path to spill centroid
  + 0.25 * time_score        # presence inside the spill time window
  + 0.30 * trajectory_score  # path passes through the spill area
  + 0.15 * behavior_score    # anomaly-detection evidence
```

These weights are **prototype design values, not validated probabilities**.

## Demo dataset

The synthetic AIS sample was engineered around the demo spill
(SPL-2026-0001, centroid 18.51N/72.87E, window 2026-01-15 08:00–12:00):

| MMSI | Vessel | Role |
|------|--------|------|
| 312345001 | MV Ocean Spirit (Cargo) | passes through the spill, slows there → primary candidate |
| 312345003 | FV Coastal Fisher (Fishing) | meanders a few km away → secondary candidate |
| 312345002 | MT Petro Pioneer (Tanker) | steady cruise ~13 km away → low correlation |
| 312345004 | SV Meridian Wind (Sailing) | far away → filtered out |