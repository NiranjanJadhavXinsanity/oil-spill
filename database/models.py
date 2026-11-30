"""
database/models.py
==================
SQL table definitions (DDL) for the SeaSpill Sentinel schema.

The canonical SQL lives in `database/oil_spill_sih.sql`; this module simply
loads that file at runtime and exposes it as `SCHEMA_SQL` for `init_db.py`.
Keeping a single .sql source makes the schema easy to review and import
through phpMyAdmin (XAMPP -> phpMyAdmin -> Import -> database/oil_spill_sih.sql).

Tables:
  users             - dashboard login accounts (hashed passwords only)
  satellite_images  - metadata of processed satellite imagery
  oil_spills        - detected oil spills
  vessels           - static vessel registry (name / type per MMSI)
  vessel_positions  - AIS position records used for correlation
  correlations      - candidate-vessel correlation per spill + vessel
"""

import os

_SCHEMA_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "oil_spill_sih.sql"
)


def _load_schema_sql() -> str:
    """Read oil_spill_sih.sql from disk (raises if missing)."""
    if os.path.exists(_SCHEMA_PATH):
        with open(_SCHEMA_PATH, encoding="utf-8") as fh:
            return fh.read()
    raise FileNotFoundError(
        f"Missing schema file: {_SCHEMA_PATH}. "
        "Restore database/oil_spill_sih.sql to initialise the database."
    )


SCHEMA_SQL = _load_schema_sql()