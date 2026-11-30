"""
database/database.py
====================
Manages the single MySQL connection for the whole backend.

Everything here is defensive: if MySQL is not reachable (or not installed)
the application continues in DEMO MODE instead of crashing. This is important
because the SIH prototype must run on any judge machine, even without a
database.

Environment variables used (loaded from the project root `.env` file):
  DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME

Usage example:
  db = get_database()
  db.execute("SELECT 1")          # -> list of dicts or [] on failure
  db.table_exists("spills")       # -> bool
"""

import os

from dotenv import load_dotenv

# Load variables from the .env file located in the project root.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

# Public flag used by the rest of the app to decide demo vs live behaviour.
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", 3306)),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "oil_spill_sih"),
}


class Database:
    """Thin wrapper around a mysql.connector connection.

    Every method returns empty/default values instead of raising so that the
    rest of the prototype can always degrade gracefully to demo mode.
    """

    def __init__(self, config):
        self._config = config
        self._connection = None
        self._connected = False
        self._error = None
        self._connect()

    # ---- connection handling -------------------------------------------------

    def _connect(self):
        """Try to open a MySQL connection. Never raises."""
        try:
            import mysql.connector  # imported lazily so the app works without it

            self._connection = mysql.connector.connect(**self._config)
            self._connected = True
            self._error = None
        except Exception as exc:  # MySQL absent / not running / bad credentials
            self._connected = False
            self._error = str(exc)

    def is_connected(self) -> bool:
        """True when a live MySQL connection exists."""
        # lazily reconnect if the connection died
        if self._connected and self._connection is not None:
            try:
                self._connection.ping(reconnect=True, attempts=1)
                return True
            except Exception:
                self._connected = False
        return self._connected

    def connection_error(self):
        """Human-readable reason MySQL is unavailable (or None)."""
        return self._error

    # ---- helpers --------------------------------------------------------------

    def _cursor(self):
        if not self.is_connected():
            return None
        return self._connection.cursor(dictionary=True)

    def execute(self, sql: str, params: tuple = ()):
        """Run a SELECT query and return a list of dicts ([] on failure)."""
        cur = self._cursor()
        if cur is None:
            return []
        try:
            cur.execute(sql, params)
            rows = cur.fetchall()
            cur.close()
            return rows
        except Exception:
            try:
                cur.close()
            except Exception:
                pass
            return []

    def execute_insert(self, sql: str, params: tuple = ()):
        """Run an INSERT/UPDATE; returns lastrowid or None on failure."""
        cur = self._cursor()
        if cur is None:
            return None
        try:
            cur.execute(sql, params)
            self._connection.commit()
            last_id = cur.lastrowid
            cur.close()
            return last_id
        except Exception:
            try:
                self._connection.rollback()
                cur.close()
            except Exception:
                pass
            return None

    def table_exists(self, table_name: str) -> bool:
        """True when the given table exists in the configured database."""
        rows = self.execute(
            "SELECT COUNT(*) AS n FROM information_schema.tables "
            "WHERE table_schema = %s AND table_name = %s",
            (self._config["database"], table_name),
        )
        return bool(rows) and rows[0]["n"] > 0


# Single shared instance created once when the module is imported.
_database = None


def get_database() -> Database:
    """Return the shared Database instance (created lazily)."""
    global _database
    if _database is None:
        _database = Database(DB_CONFIG)
    return _database