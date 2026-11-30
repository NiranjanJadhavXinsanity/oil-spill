# Architecture

## End-to-end data flow (what the demo runs)

```
Sentinel-1 SAR image
   │  (data/satellite/sample/sample_sar.png or an upload)
   ▼
Preprocessing  (spill_detection/preprocessing/preprocess.py)
   ▼
Segmentation    - real U-Net when weights exist (source="model")
                - labelled heuristic "dark patch" demo otherwise
   ▼
Oil spill mask → polygon + centroid + area + confidence
   ▼
(spill stored: in-memory registry + MySQL when available)
   ▼
AIS historical records (data/ais/sample/sample_ais.csv)
   ▼
Clean → filter by location (15 km radius) + time window
   ▼
Vessel trajectories (ordered [lat, lon] per vessel)
   ▼
Isolation Forest anomaly detection (speed/course/gaps/turns)
   ▼
Correlation engine: 0.30·distance + 0.25·time + 0.30·trajectory + 0.15·behavior
   ▼
Candidate vessel ranking (evidence-based, not proof)
   ▼
React + Leaflet dashboard + investigation report
```

## Component diagram

```
┌────────────────────────────┐          ┌─────────────────────────┐
│  React + Leaflet (5173)     │  /api    │  FastAPI backend (8000)  │
│  dashboard/frontend         │ ───────▶ │  backend/main.py         │
│  pages · components · api.js│  JSON    │  routes/ → services/     │
└────────────────────────────┘          └───────────┬─────────────┘
                                                    │
                              ┌─────────────────────┼──────────────────┐
                              ▼                     ▼                  ▼
                     ┌────────────────┐    ┌────────────────┐  ┌──────────────┐
                     │ spill_detection│    │ vessel_tracking│  │   database/  │
                     │ (U-Net + demo) │    │ (AIS + IF +    │  │  (MySQL,     │
                     │                │    │  correlation)  │  │   optional)  │
                     └────────────────┘    └────────────────┘  └──────────────┘
```

## Module boundaries (kept intentional)

| Concern | Lives in |
|---------|----------|
| HTTP + validation | `backend/routes/` |
| Business orchestration | `backend/services/` |
| Satellite segmentation | `spill_detection/` |
| Vessel / AIS logic | `vessel_tracking/` |
| Report generation | `reports/` |
| SQL / storage | `database/` |
| UI | `dashboard/frontend/` |

Nothing in `database/` imports AI/ML code; nothing in `spill_detection/`
imports FastAPI or MySQL. This keeps the project easy for a student team to
maintain and extend.