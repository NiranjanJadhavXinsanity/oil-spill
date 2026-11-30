# database/ — MySQL layer

Database access for the SeaSpill Sentinel backend (MySQL via XAMPP, port 3307).

| File | Purpose |
|------|---------|
| `oil_spill_sih.sql` | **Canonical MySQL schema** (6 tables) — single source of truth, importable via XAMPP → phpMyAdmin |
| `database.py` | Single shared MySQL connection (via `mysql-connector-python`), env-driven, never raises when DB is down |
| `connection.py` | `with_cursor()` / `table_exists()` helpers for graceful demo fallback |
| `models.py` | Loads `oil_spill_sih.sql` at runtime and exposes it as `SCHEMA_SQL` |
| `queries.py` | All parameterized SQL statements (natural keys → FK resolution) |
| `init_db.py` | One-time bootstrap: creates the database + tables |

## Setup

```bash
# 1) copy the template and fill in credentials (never edit .env.example)
copy .env.example .env

# 2) create the schema (either way works)
python -m database.init_db
# or import database/oil_spill_sih.sql via XAMPP -> phpMyAdmin
```

## Environment variables

```
DB_HOST=localhost
DB_PORT=3307
DB_USER=root
DB_PASSWORD=
DB_NAME=oil_spill_sih
```

Loaded from the project root `.env` via `python-dotenv`. The local XAMPP
MySQL default port is **3307** (not 3306) and the demo root account has an
empty password — the `.env` supports both. Passwords are never hard-coded
and `.env` is git-ignored.

## Demo mode

`database.py` returns a dead-simple `Database` object that reports
`is_connected() == False` when MySQL is absent. Every service checks this and
falls back to in-memory (demo) data, so **the entire prototype runs without a
database**.

## Schema overview

The database stores **metadata, paths and processed results only** — never
the raw satellite images, AIS files or model weights (those live in `data/`
and `models/`).

- **satellite_images** — metadata of processed satellite imagery (image path, sentinel id, capture time, location)
- **oil_spills** — detection results (centroid lat/lon, area, confidence, GeoJSON polygon, status, source)
- **vessels** — static AIS registry (unique MMSI, name, type, IMO)
- **vessel_positions** — AIS position records used for correlation (per vessel, indexed by vessel+time and location)
- **correlations** — ranked **candidate vessels** for investigation (distance/time/trajectory/behavior scores, anomaly score, `candidate_status` like `potential_candidate`). It never declares a vessel responsible for a spill.
- **users** — dashboard accounts (full name, email, PBKDF2 password hash, session token, role). Sign-up stores the account here and sign-in is validated against `email` + hashed password.

Foreign keys: `oil_spills.satellite_image_id → satellite_images.id`,
`vessel_positions.vessel_id → vessels.id`,
`correlations.oil_spill_id → oil_spills.id`,
`correlations.vessel_id → vessels.id`.

Indexes cover email & auth token (users), MMSI (unique), timestamps,
latitude/longitude, satellite image ids and correlation scores. The full
canonical schema is the single `database/oil_spill_sih.sql` file.