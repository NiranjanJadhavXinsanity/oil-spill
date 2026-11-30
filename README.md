# SeaSpill Sentinel — SIH 2026 Prototype

> **Leveraging satellite imagery to determine oil spills at sea, correlated
> with AIS data to identify the vessel responsible for the spill.**

A modular, beginner-friendly web application that demonstrates the complete
workflow: **SAR satellite image → U-Net oil-spill segmentation → spill
location/area/confidence → AIS vessel filtering → trajectory reconstruction →
Isolation Forest anomaly detection → evidence-based correlation → interactive
dashboard → investigation report.**

---

## Scientific honesty note

This system identifies **candidate vessels for further investigation** using
spatial proximity, temporal correlation, trajectory similarity and vessel
behaviour. It **cannot and does not** claim to prove which vessel caused a
spill. All demo outputs are clearly labelled (`demo` / `heuristic` /
`model`) so synthetic results are never presented as real AI output.

---

## Quick start (demo, no database required)

```bash
# 1) backend
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
#   -> http://localhost:8000/docs  (API docs)
#   -> runs in DEMO mode automatically if MySQL is not reachable

# 2) frontend (new terminal)
cd dashboard/frontend
npm install
npm run dev
#   -> http://localhost:5173
```

Then run the demo on the dashboard:

1. **Oil Spill Detection** → *Run Demo Investigation* (returns a labelled demo
   spill with polygon, centroid, area, confidence).
2. **Vessel Tracking** → select the spill → *Find Candidate Vessels*.
3. **Correlation Analysis** → *Run Correlation Analysis*.
4. **Reports** → *Generate Report*.

---

## Optional: MySQL persistence

1. Copy `.env.example` → `.env` and set your MySQL credentials
   (XAMPP default: port `3307`, `root` with empty password).
2. `python -m database.init_db` (creates database + 6 tables).
3. Or import `database/oil_spill_sih.sql` via XAMPP → phpMyAdmin → Import.
4. Restart the backend. It reports `"mode": "live"` on `/api/health`.

When MySQL is unreachable everything still works in demo mode. The database
stores only metadata + processed results (no images, AIS files or model
weights — those stay in `data/` and `models/`).

---

## Optional: real U-Net inference

The demo uses a transparent "dark patch" heuristic and is clearly labelled.

To use the real model:
1. `pip install torch torchvision`
2. Train on your labelled imagery or drop your weights at
   `spill_detection/models/unet_spill.pt`
3. Uploaded images are then processed with real inference (`source: "model"`).

---

## Project structure

```
oil-spill/
├── dashboard/frontend/   React 18 + Vite + Leaflet dashboard
├── database/             MySQL connection, DDL, queries, init script
├── spill_detection/      U-Net model, preprocessing, inference (demo+real)
├── vessel_tracking/      AIS cleaning/filtering, trajectories, Isolation
│                         Forest, correlation engine
├── reports/              investigation report generator + HTML template
├── backend/              FastAPI (routes, services, schemas, main)
├── data/                 sample satellite image + sample AIS CSV
├── docs/                 architecture, research, methodology notes
├── scripts/              sample-data generator
├── requirements.txt
└── .env.example          copy to .env with real credentials
```

Each folder has its own `README.md` explaining how it works.

---

## API overview

| Method | Endpoint | Purpose |
|--------|----------|---------|
| POST   | `/api/spills/detect` | Detect spill from uploaded SAR image |
| POST   | `/api/spills/detect/demo` | Instant demo detection |
| GET    | `/api/spills` | List spills |
| GET    | `/api/spills/{spill_id}` | One spill |
| GET    | `/api/vessels` | All vessels + trajectories |
| POST   | `/api/vessels/analyze` | Filter + trajectory + anomaly for a spill |
| GET    | `/api/vessels/{mmsi}` | One vessel |
| GET    | `/api/vessels/nearby` | Vessels near lat/lon |
| GET    | `/api/vessels/{mmsi}/trajectory` | Trajectory + AIS records |
| POST   | `/api/correlation/analyze` | Rank candidates for a spill |
| GET    | `/api/correlation/{spill_id}` | Stored or fresh correlation |
| POST   | `/api/reports/generate` | Generate investigation report |
| GET    | `/api/reports` | List reports |
| GET    | `/api/health` | Backend health + mode |
| GET    | `/api/stats` | Dashboard summary numbers |

---

## Correlation weights (prototype design values)

| Evidence     | Weight | What it measures |
|--------------|--------|------------------|
| Distance     | 30%    | Closeness of vessel path to spill centroid |
| Time         | 25%    | Vessel presence inside the spill time window |
| Trajectory   | 30%    | Path passes through the spill area |
| Behaviour    | 15%    | Anomaly detection evidence |

These are **not** scientifically validated probabilities.