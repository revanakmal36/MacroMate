import csv
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.getenv("RASA_DATA", ROOT / "data")).resolve()
PG = os.getenv("DATABASE_URL", "")
HOSTED = os.getenv("RASA_HOSTED") == "1" or os.getenv("RENDER") == "true"
if HOSTED:
    url = urlsplit(PG)
    if url.scheme not in {"postgresql", "postgres"} or not url.hostname:
        raise RuntimeError("Atur DATABASE_URL PostgreSQL pada konfigurasi hosting.")
    if parse_qs(url.query).get("sslmode", [""])[0] not in {"require","verify-ca","verify-full"}:
        raise RuntimeError("Gunakan koneksi PostgreSQL dengan SSL pada hosting.")
    if not os.getenv("JWT_SECRET"):
        raise RuntimeError("Atur JWT_SECRET persisten pada konfigurasi hosting.")
DATA.mkdir(parents=True, exist_ok=True)


def uid():
    return str(uuid4())


class Connection:
    def __init__(self, conn):
        self.conn = conn

    def run(self, sql, args=()):
        return self.conn.execute(sql.replace("?", "%s") if PG else sql, args)

    def one(self, sql, args=()):
        row = self.run(sql, args).fetchone()
        return dict(row) if row else None

    def all(self, sql, args=()):
        return [dict(row) for row in self.run(sql, args).fetchall()]

    def lock_user(self, user):
        if PG:
            self.run("SELECT id FROM users WHERE id=? FOR UPDATE", (user,))


@contextmanager
def db(write=False):
    if PG:
        import psycopg
        from psycopg.rows import dict_row
        conn = psycopg.connect(PG, row_factory=dict_row)
    else:
        conn = sqlite3.connect(DATA / "rasa.db", timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
    try:
        yield Connection(conn)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def init():
    with db(True) as c:
        for statement in (ROOT / "db/schema.sql").read_text().split(";"):
            if statement.strip():
                c.run(statement)
        if PG:
            c.run("ALTER TABLE users ADD COLUMN IF NOT EXISTS display_name TEXT NOT NULL DEFAULT ''")
        elif "display_name" not in {col["name"] for col in c.all("PRAGMA table_info(users)")}:
            c.run("ALTER TABLE users ADD COLUMN display_name TEXT NOT NULL DEFAULT ''")
        # Existing installations keep their accounts and meal history.
        for table, constraint in (("foods", "fiber_g BETWEEN 0 AND 100"),
                                  ("meal_log_items", "fiber_g >= 0")):
            if PG:
                c.run(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS fiber_g REAL CHECK({constraint})")
            elif "fiber_g" not in {col["name"] for col in c.all(f"PRAGMA table_info({table})")}:
                c.run(f"ALTER TABLE {table} ADD COLUMN fiber_g REAL CHECK({constraint})")

        fields = ("id", "name", "source", "source_ref", "calories", "carbs_g", "protein_g", "fat_g")
        with (ROOT / "db/foods.csv").open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                values = tuple(row[k] for k in fields) + (row.get("fiber_g") or None,)
                c.run("""INSERT INTO foods(id,name,source,source_ref,calories,carbs_g,protein_g,fat_g,fiber_g)
                         VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET fiber_g=excluded.fiber_g
                         WHERE foods.source=excluded.source AND foods.source_ref=excluded.source_ref
                         AND foods.created_by_user_id IS NULL AND foods.fiber_g IS NULL
                         AND excluded.fiber_g IS NOT NULL""", values)
        c.run("""UPDATE meal_log_items SET fiber_g=weight_g/100.0 * (
                    SELECT f.fiber_g FROM foods f WHERE f.id=meal_log_items.food_id)
                 WHERE fiber_g IS NULL AND EXISTS (
                    SELECT 1 FROM foods f WHERE f.id=meal_log_items.food_id
                    AND f.source=meal_log_items.data_source_label AND f.fiber_g IS NOT NULL)""")
