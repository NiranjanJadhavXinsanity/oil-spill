"""
database/connection.py
======================
Small convenience helpers on top of database.py.

`with_cursor` is the simplest way for services to run a query without worrying
about whether MySQL is actually available: when it isn't, the block is simply
skipped and `None` is produced.

Usage example:
  rows = with_cursor(lambda cur: cur.execute("SELECT * FROM spills"))
  # rows is None when MySQL is unavailable
"""

from .database import get_database


def db():
    """Return the shared Database instance."""
    return get_database()


def with_cursor(callback):
    """Run `callback(db)` only when MySQL is connected.

    Returns None when MySQL is unavailable so callers can cleanly
    fall back to demo mode.
    """
    database = get_database()
    if not database.is_connected():
        return None
    try:
        return callback(database)
    except Exception:
        return None


def table_exists(table: str) -> bool:
    """Check whether a table exists (False in demo mode)."""
    database = get_database()
    if not database.is_connected():
        return False
    return database.table_exists(table)