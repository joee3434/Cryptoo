import sqlite3
from datetime import datetime
from pathlib import Path

# Keep the default database beside this application module, regardless of the
# process working directory. Tests and callers may still override DB_NAME.
DB_NAME = str(Path(__file__).resolve().parent / "cryptoo_history.db")


def _connect():
    con = sqlite3.connect(DB_NAME)
    con.execute("PRAGMA journal_mode=WAL")
    return con


def init_db():
    with _connect() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS operations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                algorithm TEXT NOT NULL,
                operation TEXT NOT NULL,
                input_text TEXT NOT NULL,
                output_text TEXT NOT NULL,
                created_at TEXT NOT NULL,
                elapsed_ms REAL NOT NULL
            )
        """)


def add_record(algorithm, operation, input_text, output_text, elapsed_ms):
    with _connect() as con:
        con.execute(
            """INSERT INTO operations
            (algorithm, operation, input_text, output_text, created_at, elapsed_ms)
            VALUES (?, ?, ?, ?, ?, ?)""",
            (algorithm, operation, input_text, output_text,
             datetime.now().strftime("%Y-%m-%d %H:%M:%S"), elapsed_ms),
        )


def get_history(limit=20):
    with _connect() as con:
        return con.execute(
            """SELECT id, algorithm, operation, input_text, output_text, created_at, elapsed_ms
            FROM operations ORDER BY id DESC LIMIT ?""", (limit,)
        ).fetchall()


def clear_history():
    with _connect() as con:
        con.execute("DELETE FROM operations")


# ---------------------------------------------------------------------------
# Read-only query helpers used by the dashboard (additive; the functions above
# are unchanged). All of them read the existing `operations` table.
# ---------------------------------------------------------------------------

def count_operations():
    with _connect() as con:
        return con.execute("SELECT COUNT(*) FROM operations").fetchone()[0]


def operations_by_algorithm():
    """[(algorithm, count), ...] ordered by count descending."""
    with _connect() as con:
        return con.execute(
            "SELECT algorithm, COUNT(*) AS n FROM operations "
            "GROUP BY algorithm ORDER BY n DESC, algorithm ASC"
        ).fetchall()


def operations_by_type():
    """[(operation, count), ...]"""
    with _connect() as con:
        return con.execute(
            "SELECT operation, COUNT(*) FROM operations GROUP BY operation"
        ).fetchall()


def operations_per_day(days=30):
    """[(day 'YYYY-MM-DD', algorithm, count), ...] for the last `days` days."""
    with _connect() as con:
        return con.execute(
            "SELECT date(created_at) AS d, algorithm, COUNT(*) FROM operations "
            "WHERE date(created_at) >= date('now', 'localtime', ?) "
            "GROUP BY d, algorithm ORDER BY d ASC",
            (f"-{int(days) - 1} days",),
        ).fetchall()


def average_elapsed_ms():
    with _connect() as con:
        row = con.execute("SELECT AVG(elapsed_ms) FROM operations").fetchone()
        return row[0] if row and row[0] is not None else None


def recent_elapsed(limit=40):
    """Execution times (ms) of the latest operations, oldest first."""
    with _connect() as con:
        rows = con.execute(
            "SELECT elapsed_ms FROM operations ORDER BY id DESC LIMIT ?", (int(limit),)
        ).fetchall()
    return [r[0] for r in reversed(rows)]


def distinct_algorithms():
    with _connect() as con:
        return [r[0] for r in con.execute(
            "SELECT DISTINCT algorithm FROM operations ORDER BY algorithm")]


def search_history(query="", algorithm=None, operation=None, limit=300):
    """Filtered history. Same row shape as get_history()."""
    sql = ("SELECT id, algorithm, operation, input_text, output_text, created_at, elapsed_ms "
           "FROM operations WHERE 1=1")
    args = []
    if algorithm:
        sql += " AND algorithm = ?"
        args.append(algorithm)
    if operation:
        sql += " AND operation = ?"
        args.append(operation)
    if query:
        like = f"%{query}%"
        sql += " AND (input_text LIKE ? OR output_text LIKE ? OR algorithm LIKE ?)"
        args += [like, like, like]
    sql += " ORDER BY id DESC LIMIT ?"
    args.append(int(limit))
    with _connect() as con:
        return con.execute(sql, args).fetchall()
