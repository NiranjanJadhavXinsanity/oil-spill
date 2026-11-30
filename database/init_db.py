"""
database/init_db.py
===================
One-time database bootstrap script.

Creates the MySQL database (if missing) and all tables.

Usage:
  python -m database.init_db

Requires a running MySQL server and a valid .env file.
Re-running is safe (uses IF NOT EXISTS).
"""

import os
import sys

from dotenv import load_dotenv

# Make project root importable
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from database.database import DB_CONFIG  # noqa: E402
from database.models import SCHEMA_SQL  # noqa: E402


def main():
    print("=" * 60)
    print("SeaSpill Sentinel - Database initializer")
    print("=" * 60)

    try:
        import mysql.connector
    except ImportError:
        print("[X] mysql-connector-python is not installed.")
        print("    Run:  pip install mysql-connector-python")
        sys.exit(1)

    # 1) connect to the server (without selecting a database) to create it
    admin_config = DB_CONFIG.copy()
    admin_config.pop("database", None)

    try:
        conn = mysql.connector.connect(**admin_config)
    except Exception as exc:
        print(f"[X] Could not connect to MySQL at {DB_CONFIG['host']}:")
        print(f"    {exc}")
        print("    Check that MySQL is running and .env credentials are correct.")
        sys.exit(1)

    cur = conn.cursor()
    cur.execute(
        f"CREATE DATABASE IF NOT EXISTS `{DB_CONFIG['database']}` "
        "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
    )
    conn.commit()
    print(f"[+] Database `{DB_CONFIG['database']}` ready.")

    # 2) select the database and create every table
    cur.execute(f"USE `{DB_CONFIG['database']}`")
    for statement in SCHEMA_SQL.split(";"):
        if statement.strip():
            cur.execute(statement)
    conn.commit()
    print("[+] All tables created (or already present).")
    cur.close()
    conn.close()
    print("-" * 60)
    print("Done. You can now start the backend:")
    print("  uvicorn backend.main:app --reload --port 8000")


if __name__ == "__main__":
    main()