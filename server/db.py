import csv
import os
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
IS_VERCEL = bool(os.getenv("VERCEL"))
DEFAULT_DATA = Path("/tmp/macromate_data") if IS_VERCEL else (ROOT / "data")
DATA = Path(os.getenv("RASA_DATA", DEFAULT_DATA)).resolve()
PG = os.getenv("DATABASE_URL", "")
HOSTED = (
    os.getenv("RASA_HOSTED") == "1"
    or os.getenv("RENDER") == "true"
    or bool(os.getenv("RAILWAY_ENVIRONMENT"))
    or IS_VERCEL
)
if HOSTED:
    url = urlsplit(PG)
    if url.scheme not in {"postgresql", "postgres"} or not url.hostname:
        raise RuntimeError("Atur DATABASE_URL PostgreSQL pada konfigurasi hosting.")
    if parse_qs(url.query).get("sslmode", [""])[0] not in {"require", "verify-ca", "verify-full"}:
        # Railway internal network (*.railway.internal) uses private networking; external URLs require SSL.
        if not (url.hostname and url.hostname.endswith(".railway.internal")):
            raise RuntimeError("Gunakan koneksi PostgreSQL dengan SSL pada hosting.")
    if not os.getenv("JWT_SECRET"):
        raise RuntimeError("Atur JWT_SECRET persisten pada konfigurasi hosting.")
DATA.mkdir(parents=True, exist_ok=True)

_pool = None
_pool_lock = threading.Lock()


def uid():
    return str(uuid4())


def _get_pool():
    global _pool
    if _pool is not None:
        return _pool
    with _pool_lock:
        if _pool is not None:
            return _pool
        try:
            from psycopg.rows import dict_row
            from psycopg_pool import ConnectionPool

            _pool = ConnectionPool(
                conninfo=PG,
                min_size=int(os.getenv("PG_POOL_MIN", "0" if IS_VERCEL else "1")),
                max_size=int(os.getenv("PG_POOL_MAX", "4" if IS_VERCEL else "10")),
                timeout=15.0,
                max_lifetime=300.0,
                max_idle=120.0,
                check=ConnectionPool.check_connection,
                kwargs={
                    "row_factory": dict_row,
                    "keepalives": 1,
                    "keepalives_idle": 30,
                    "keepalives_interval": 10,
                    "keepalives_count": 5,
                },
            )
            return _pool
        except ImportError:
            return None


def close_pool():
    global _pool
    with _pool_lock:
        if _pool is not None:
            _pool.close()
            _pool = None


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
        pool = _get_pool()
        if pool is not None:
            with pool.connection() as conn:
                try:
                    yield Connection(conn)
                    conn.commit()
                except BaseException:
                    conn.rollback()
                    raise
            return
        import psycopg
        from psycopg.rows import dict_row

        conn = psycopg.connect(PG, row_factory=dict_row)
    else:
        conn = sqlite3.connect(DATA / "rasa.db", timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
    try:
        yield Connection(conn)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


_MICROS_MIGRATED = False
_V53_MIGRATED = False
_V54_MIGRATED = False
_V55_MIGRATED = False


def _ensure_v55_schema(c):
    global _V55_MIGRATED
    if _V55_MIGRATED:
        return
    c.run(
        """CREATE TABLE IF NOT EXISTS wearable_connections(
            user_id TEXT NOT NULL,
            provider TEXT NOT NULL,
            external_user_id TEXT,
            display_label TEXT NOT NULL DEFAULT '',
            access_token TEXT NOT NULL,
            refresh_token TEXT NOT NULL DEFAULT '',
            expires_at INTEGER NOT NULL DEFAULT 0,
            scope TEXT NOT NULL DEFAULT '',
            last_sync_at TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(user_id, provider)
        )"""
    )
    _V55_MIGRATED = True


def _ensure_v54_schema(c):
    global _V54_MIGRATED
    if _V54_MIGRATED:
        return
    c.run(
        """CREATE TABLE IF NOT EXISTS activity_logs(
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            logged_date TEXT NOT NULL,
            source TEXT NOT NULL DEFAULT 'manual',
            external_id TEXT,
            activity_type TEXT NOT NULL,
            duration_min REAL NOT NULL DEFAULT 0,
            intensity_label TEXT NOT NULL DEFAULT 'Sedang',
            distance_km REAL,
            active_kcal REAL NOT NULL DEFAULT 0,
            avg_pace TEXT,
            avg_hr REAL,
            cadence_avg REAL,
            added_weight_kg REAL DEFAULT 0,
            notes TEXT NOT NULL DEFAULT '',
            exercises_json TEXT NOT NULL DEFAULT '[]',
            stridelab_score REAL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )"""
    )
    c.run("CREATE INDEX IF NOT EXISTS idx_activity_user_date ON activity_logs(user_id, logged_date)")
    c.run(
        """CREATE TABLE IF NOT EXISTS daily_wearable_metrics(
            user_id TEXT NOT NULL,
            logged_date TEXT NOT NULL,
            steps INTEGER,
            steps_source TEXT,
            recovery_pct REAL,
            strain REAL,
            hrv_ms REAL,
            sleep_pct REAL,
            sleep_hours REAL,
            resting_hr REAL,
            source TEXT NOT NULL DEFAULT 'stridelab',
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(user_id, logged_date)
        )"""
    )
    _V54_MIGRATED = True

_V53_COOKED_FOODS = (
    # id, name, source, source_ref, kcal, carbs, prot, fat, fiber, sugar, sodium, mg, k, ca, fe, vitd, vitc, vitb12
    ("ID-TAHU-BK", "Tahu bumbu kuning", "tkpi_kemenkes", "ID-TAHU-BK", 128.0, 3.2, 9.8, 8.6, 0.5, 1.2, 340.0, 32.0, 145.0, 130.0, 1.7, 0.0, 1.5, 0.0),
    ("ID-TAHU-TM", "Tahu tumis", "tkpi_kemenkes", "ID-TAHU-TM", 122.0, 3.0, 9.6, 8.0, 0.4, 1.0, 310.0, 30.0, 138.0, 128.0, 1.6, 0.0, 1.0, 0.0),
    ("ID-TAHU-BL", "Tahu balado", "tkpi_kemenkes", "ID-TAHU-BL", 145.0, 5.2, 9.2, 9.8, 0.8, 2.8, 420.0, 30.0, 165.0, 125.0, 1.7, 0.0, 8.0, 0.0),
    ("ID-TAHU-BC", "Tahu bacem", "tkpi_kemenkes", "ID-TAHU-BC", 158.0, 11.5, 9.5, 8.2, 0.4, 8.2, 410.0, 32.0, 155.0, 130.0, 1.8, 0.0, 0.5, 0.0),
    ("ID-TAHU-SM", "Tahu semur", "tkpi_kemenkes", "ID-TAHU-SM", 138.0, 7.8, 9.4, 7.8, 0.4, 5.2, 390.0, 30.0, 150.0, 128.0, 1.7, 0.0, 0.5, 0.0),
    ("ID-PUYUH-RB", "Telur puyuh rebus", "usda", "ID-PUYUH-RB", 158.0, 0.4, 13.1, 11.1, 0.0, 0.4, 141.0, 13.0, 132.0, 64.0, 3.65, 1.4, 0.0, 1.58),
    ("ID-PUYUH-BM", "Telur puyuh bumbu kuning", "tkpi_kemenkes", "ID-PUYUH-BM", 178.0, 2.4, 12.6, 13.2, 0.2, 1.1, 360.0, 14.0, 148.0, 66.0, 3.5, 1.4, 1.5, 1.5),
    ("ID-SAWI-TM", "Tumis sawi hijau", "tkpi_kemenkes", "ID-SAWI-TM", 52.0, 3.8, 2.3, 3.2, 2.1, 1.0, 260.0, 22.0, 260.0, 105.0, 1.8, 0.0, 32.0, 0.0),
    ("ID-PAKCOY-TM", "Tumis pakcoy", "tkpi_kemenkes", "ID-PAKCOY-TM", 48.0, 3.2, 2.1, 3.0, 1.8, 1.1, 250.0, 19.0, 252.0, 105.0, 0.9, 0.0, 36.0, 0.0),
    ("ID-KANGKUNG-TM", "Tumis kangkung", "tkpi_kemenkes", "ID-KANGKUNG-TM", 64.0, 4.5, 2.8, 4.1, 2.4, 1.2, 320.0, 58.0, 312.0, 78.0, 2.1, 0.0, 30.0, 0.0),
    ("ID-TEMPE-OR", "Tempe orek", "tkpi_kemenkes", "ID-TEMPE-OR", 225.0, 16.5, 14.8, 11.2, 4.2, 7.5, 420.0, 76.0, 380.0, 110.0, 2.6, 0.0, 1.0, 0.1),
    ("ID-TEMPE-BC", "Tempe bacem", "tkpi_kemenkes", "ID-TEMPE-BC", 212.0, 14.2, 15.1, 10.4, 4.0, 6.8, 390.0, 78.0, 390.0, 112.0, 2.7, 0.0, 0.5, 0.1),
)


def _ensure_v53_schema(c):
    global _V53_MIGRATED
    if _V53_MIGRATED:
        return
    c.run(
        """CREATE TABLE IF NOT EXISTS scan_feedback(
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            ai_item_name TEXT NOT NULL,
            ai_cooking_method TEXT NOT NULL DEFAULT '',
            corrected_name TEXT NOT NULL,
            ai_weight_g REAL,
            corrected_weight_g REAL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )"""
    )
    for r in _V53_COOKED_FOODS:
        c.run(
            """INSERT INTO foods(
                id,name,source,source_ref,calories,carbs_g,protein_g,fat_g,fiber_g,
                sugar_g,sodium_mg,magnesium_mg,potassium_mg,calcium_mg,iron_mg,
                vitamin_d_mcg,vitamin_c_mg,vitamin_b12_mcg
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(id) DO NOTHING""",
            r,
        )
    _V53_MIGRATED = True


def _ensure_micro_columns(c):
    global _MICROS_MIGRATED
    if _MICROS_MIGRATED:
        return
    from .micronutrients import MICRO_FIELDS
    for table in ("foods", "meal_log_items"):
        if PG:
            for col in MICRO_FIELDS:
                c.run(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {col} REAL")
        else:
            existing = {col["name"] for col in c.all(f"PRAGMA table_info({table})")}
            for col in MICRO_FIELDS:
                if col not in existing:
                    c.run(f"ALTER TABLE {table} ADD COLUMN {col} REAL")
    _MICROS_MIGRATED = True


def init():
    # Fast path on Vercel serverless: skip heavy seeding/dedupe if Neon DB is already initialized.
    if IS_VERCEL and PG:
        try:
            with db(not (_MICROS_MIGRATED and _V53_MIGRATED and _V54_MIGRATED and _V55_MIGRATED)) as c:
                row = c.one("SELECT COUNT(*) AS n FROM foods")
                if row and int(row["n"]) >= 100:
                    _ensure_micro_columns(c)
                    _ensure_v53_schema(c)
                    _ensure_v54_schema(c)
                    _ensure_v55_schema(c)
                    return
        except Exception:
            pass
    with db(True) as c:
        for statement in (ROOT / "db/schema.sql").read_text().split(";"):
            if statement.strip():
                c.run(statement)
        if PG:
            c.run("ALTER TABLE users ADD COLUMN IF NOT EXISTS display_name TEXT NOT NULL DEFAULT ''")
        elif "display_name" not in {col["name"] for col in c.all("PRAGMA table_info(users)")}:
            c.run("ALTER TABLE users ADD COLUMN display_name TEXT NOT NULL DEFAULT ''")
        if PG:
            c.run("ALTER TABLE user_biometrics ADD COLUMN IF NOT EXISTS target_weight_kg REAL CHECK(target_weight_kg BETWEEN 25 AND 300)")
        elif "target_weight_kg" not in {col["name"] for col in c.all("PRAGMA table_info(user_biometrics)")}:
            c.run("ALTER TABLE user_biometrics ADD COLUMN target_weight_kg REAL CHECK(target_weight_kg BETWEEN 25 AND 300)")
        # Existing installations keep their accounts and meal history.
        for table, constraint in (
            ("foods", "fiber_g BETWEEN 0 AND 100"),
            ("meal_log_items", "fiber_g >= 0"),
        ):
            if PG:
                c.run(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS fiber_g REAL CHECK({constraint})")
            elif "fiber_g" not in {col["name"] for col in c.all(f"PRAGMA table_info({table})")}:
                c.run(f"ALTER TABLE {table} ADD COLUMN fiber_g REAL CHECK({constraint})")
        _ensure_micro_columns(c)
        _ensure_v53_schema(c)
        _ensure_v54_schema(c)
        _ensure_v55_schema(c)

        # Optional PostgreSQL trigram index for faster typo-tolerant food search.
        if PG:
            try:
                c.run("SAVEPOINT trgm_idx")
                c.run("CREATE EXTENSION IF NOT EXISTS pg_trgm")
                c.run("CREATE INDEX IF NOT EXISTS food_name_trgm ON foods USING gin (lower(name) gin_trgm_ops)")
                c.run("RELEASE SAVEPOINT trgm_idx")
            except Exception:
                c.run("ROLLBACK TO SAVEPOINT trgm_idx")

        fields = ("id", "name", "source", "source_ref", "calories", "carbs_g", "protein_g", "fat_g")
        with (ROOT / "db/foods.csv").open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                values = tuple(row[k] for k in fields) + (row.get("fiber_g") or None,)
                c.run(
                    """INSERT INTO foods(id,name,source,source_ref,calories,carbs_g,protein_g,fat_g,fiber_g)
                       VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET fiber_g=excluded.fiber_g
                       WHERE foods.source=excluded.source AND foods.source_ref=excluded.source_ref
                       AND foods.created_by_user_id IS NULL AND foods.fiber_g IS NULL
                       AND excluded.fiber_g IS NOT NULL""",
                    values,
                )
        c.run(
            """UPDATE meal_log_items SET fiber_g=weight_g/100.0 * (
                  SELECT f.fiber_g FROM foods f WHERE f.id=meal_log_items.food_id)
               WHERE fiber_g IS NULL AND EXISTS (
                  SELECT 1 FROM foods f WHERE f.id=meal_log_items.food_id
                  AND f.source=meal_log_items.data_source_label AND f.fiber_g IS NOT NULL)"""
        )
        from .catalog import deduplicate_foods
        deduplicate_foods(c)
