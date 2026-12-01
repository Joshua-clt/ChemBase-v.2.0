import atexit
import base64
import hashlib
import hmac
import json
import mimetypes
import os
import re
import secrets
import sqlite3
import string
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from typing import Any

try:
    import psycopg  # type: ignore[import-not-found]
    from psycopg.rows import dict_row  # type: ignore[import-not-found]
except ImportError:
    psycopg = None
    dict_row = None

from chem_data import (
    BASE_COLS,
    FAST_DENSITY_MAP,
    LABO_FILES_DIR,
    clean_val,
    get_known_density,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "chimie_db.sqlite")


def _normalize_db_url(raw_url: str) -> str:
    url = clean_val(raw_url)
    if url.startswith("postgres://"):
        return "postgresql://" + url[len("postgres://"):]
    return url


DATABASE_URL = _normalize_db_url(os.environ.get("DATABASE_URL", ""))
IS_POSTGRES = bool(DATABASE_URL)

PBKDF2_ITERATIONS = 120_000
MAX_AUTH_FAILS = 5
LOCKOUT_SECONDS = 60
SYNC_DEBOUNCE_SECONDS = 3.0

_AUTH_ATTEMPTS: dict[str, dict[str, Any]] = {}
_SYNC_LOCK = threading.Lock()
_SYNC_TIMER_LOCK = threading.Lock()
_SYNC_TIMER: threading.Timer | None = None

GITHUB_SYNC_STATUS: dict[str, Any] = {
    "configured": (not IS_POSTGRES) and bool(os.environ.get("GITHUB_TOKEN") and os.environ.get("GITHUB_REPO")),
    "repo": os.environ.get("GITHUB_REPO", ""),
    "last_sync": "PostgreSQL actif (synchro GitHub inutile)" if IS_POSTGRES else "Aucune synchronisation sur cette session",
    "last_ok": True if IS_POSTGRES else None,
    "pending": False,
    "message": (
        "Base PostgreSQL cloud connectée (persistance native)."
        if IS_POSTGRES
        else (
            "Prêt pour la sauvegarde asynchrone sur GitHub."
            if (os.environ.get("GITHUB_TOKEN") and os.environ.get("GITHUB_REPO"))
            else "Mode SQLite local uniquement."
        )
    ),
}

# Catalogue de démarrage optionnel lors de la création d'un nouveau laboratoire
STARTER_SYNTHESES: list[dict[str, str]] = [
    {
        "Produit final": "Acétate de benzyle",
        "Réaction 1": "Substitution nucléophile acyle",
        "Réaction 2": "",
        "Réactifs 1": "Alcool Benzylique",
        "Réactifs 2": "Anhydride Acétique",
        "Réactifs 3": "Acétate De Sodium",
        "Réactifs 4": "",
        "Rendement": "~85%",
        "Conditions opératoires": "Milieu basique ou catalytique, 20-50°C",
        "Commentaire": "Odeur florale puissante (jasmin).",
        "Numéro CAS": "140-11-4",
        "Formule brute & masse": "C9H10O2 (150.17 g/mol)",
        "État physique": "Liquide incolore",
        "Pictogrammes danger": "SGH07",
        "Rareté & Coût": "Abordable, très courant",
        "Conditions de stockage": "Température ambiante",
        "SMILES": "CC(=O)OCc1ccccc1",
    },
    {
        "Produit final": "Butanoate d'éthyle",
        "Réaction 1": "Estérification de Fischer",
        "Réaction 2": "",
        "Réactifs 1": "Acide Butanoïque",
        "Réactifs 2": "Éthanol",
        "Réactifs 3": "Résine Amberlyst-15",
        "Réactifs 4": "",
        "Rendement": "~90%",
        "Conditions opératoires": "Reflux en présence de résine acide, 2h",
        "Commentaire": "Classique des estérifications industrielles.",
        "Numéro CAS": "105-54-4",
        "Formule brute & masse": "C6H12O2 (116.16 g/mol)",
        "État physique": "Liquide incolore, odeur fruitée (ananas)",
        "Pictogrammes danger": "SGH02",
        "Rareté & Coût": "Très économique, bas coût",
        "Conditions de stockage": "Armoire à inflammables, température ambiante",
        "SMILES": "CCCC(=O)OCC",
    },
    {
        "Produit final": "Salicylate de méthyle",
        "Réaction 1": "Estérification de Fischer",
        "Réaction 2": "",
        "Réactifs 1": "Acide Salicylique",
        "Réactifs 2": "Méthanol",
        "Réactifs 3": "Acide p-Toluènesulfonique",
        "Réactifs 4": "",
        "Rendement": "~90%",
        "Conditions opératoires": "Reflux avec catalyseur acide, 4h",
        "Commentaire": "Utilisé en pharmacie (liniments) et arômes.",
        "Numéro CAS": "119-36-8",
        "Formule brute & masse": "C8H8O3 (152.15 g/mol)",
        "État physique": "Liquide incolore à jaune",
        "Pictogrammes danger": "SGH07",
        "Rareté & Coût": "Très économique",
        "Conditions de stockage": "Température ambiante",
        "SMILES": "COC(=O)c1ccccc1O",
    },
    {
        "Produit final": "Cinnamaldéhyde",
        "Réaction 1": "Condensation aldolique",
        "Réaction 2": "",
        "Réactifs 1": "Benzaldéhyde",
        "Réactifs 2": "Acétaldéhyde",
        "Réactifs 3": "Hydroxyde de Sodium (NaOH)",
        "Réactifs 4": "",
        "Rendement": "~85%",
        "Conditions opératoires": "Condensation aldolique en milieu basique",
        "Commentaire": "Composant principal de l'huile essentielle de cannelle.",
        "Numéro CAS": "104-55-2",
        "Formule brute & masse": "C9H8O (132.16 g/mol)",
        "État physique": "Liquide jaune",
        "Pictogrammes danger": "SGH07",
        "Rareté & Coût": "Économique, très courant",
        "Conditions de stockage": "+4°C, flacon hermétique",
        "SMILES": "O=CC=Cc1ccccc1",
    },
]

LAB_ROLE_TO_LEGACY = {
    "owner": "superadmin",
    "admin": "admin",
    "member": "chercheur",
    "viewer": "lecteur",
}
LEGACY_TO_LAB_ROLE = {
    "superadmin": "owner",
    "owner": "owner",
    "admin": "admin",
    "chercheur": "member",
    "member": "member",
    "lecteur": "viewer",
    "viewer": "viewer",
}


def get_db_engine_name() -> str:
    return "PostgreSQL" if IS_POSTGRES else "SQLite"


def generate_invite_code() -> str:
    digits = "".join(secrets.choice(string.digits) for _ in range(4))
    letters = "".join(secrets.choice(string.ascii_uppercase) for _ in range(2))
    return f"LAB-{digits}-{letters}"


def generate_api_key() -> str:
    return f"cb_{secrets.token_urlsafe(24)}"


def _is_integrity_error(exc: Exception) -> bool:
    if isinstance(exc, sqlite3.IntegrityError):
        return True
    if psycopg is not None and isinstance(exc, psycopg.IntegrityError):
        return True
    return False


# ------------------------------------------------------------------
# ADAPTATEUR UNIFIÉ SQLITE / POSTGRESQL
# ------------------------------------------------------------------
class _DBCursor:
    def __init__(self, raw_cursor: Any, is_pg: bool):
        self._cur = raw_cursor
        self._is_pg = is_pg

    def fetchone(self) -> dict[str, Any] | None:
        row = self._cur.fetchone()
        if row is None:
            return None
        return dict(row)

    def fetchall(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self._cur.fetchall()]

    @property
    def lastrowid(self) -> int:
        return int(getattr(self._cur, "lastrowid", 0) or 0)


class _DBConn:
    def __init__(self, raw_conn: Any, is_pg: bool, sync: bool = True):
        self._conn = raw_conn
        self.is_pg = is_pg
        self._sync = sync

    def _adapt_sql(self, sql: str) -> str:
        return sql.replace("?", "%s") if self.is_pg else sql

    def execute(self, sql: str, params: tuple[Any, ...] | list[Any] = ()) -> _DBCursor:
        q = self._adapt_sql(sql)
        cur = self._conn.cursor()
        cur.execute(q, tuple(params) if params else ())
        return _DBCursor(cur, self.is_pg)

    def executemany(self, sql: str, seq_params: list[tuple[Any, ...]]) -> None:
        q = self._adapt_sql(sql)
        cur = self._conn.cursor()
        cur.executemany(q, seq_params)

    def insert_returning_id(self, sql: str, params: tuple[Any, ...] | list[Any] = ()) -> int:
        if self.is_pg:
            row = self.execute(f"{sql} RETURNING id", params).fetchone()
            return int(row["id"]) if row and row.get("id") is not None else 0
        cur = self.execute(sql, params)
        return int(cur.lastrowid or 0)

    def commit(self) -> None:
        self._conn.commit()
        if (not self.is_pg) and self._sync:
            schedule_github_sync()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "_DBConn":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        try:
            if exc_type is not None:
                self.rollback()
        finally:
            self.close()


def get_connection(sync: bool = True) -> _DBConn:
    if IS_POSTGRES:
        if psycopg is None or dict_row is None:
            raise RuntimeError("Le paquet 'psycopg[binary]' est requis lorsque DATABASE_URL est défini.")
        raw = psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=10)  # type: ignore[arg-type]
        return _DBConn(raw, is_pg=True, sync=False)
    raw = sqlite3.connect(DB_FILE, timeout=15)
    raw.row_factory = sqlite3.Row
    return _DBConn(raw, is_pg=False, sync=sync)


# ------------------------------------------------------------------
# MOTS DE PASSE & ANTI-BRUTEFORCE
# ------------------------------------------------------------------
def hash_password(plain_password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        plain_password.encode("utf-8"),
        bytes.fromhex(salt),
        PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${dk.hex()}"


def verify_password(plain_password: str, stored_value: str) -> bool:
    if not stored_value:
        return False
    if stored_value.startswith("pbkdf2_sha256$"):
        try:
            _algo, iters_s, salt_hex, hash_hex = stored_value.split("$", 3)
            dk = hashlib.pbkdf2_hmac(
                "sha256",
                plain_password.encode("utf-8"),
                bytes.fromhex(salt_hex),
                int(iters_s),
            )
            return hmac.compare_digest(dk.hex(), hash_hex)
        except Exception:
            return False
    return hmac.compare_digest(plain_password, stored_value)


def _check_rate_limit(bucket: str) -> int:
    rec = _AUTH_ATTEMPTS.get(bucket)
    if not rec:
        return 0
    now = time.time()
    locked_until = float(rec.get("locked_until", 0.0))
    if now < locked_until:
        return int(locked_until - now) + 1
    if locked_until > 0 and now >= locked_until:
        _AUTH_ATTEMPTS.pop(bucket, None)
    return 0


def _record_auth_fail(bucket: str) -> int:
    now = time.time()
    rec = _AUTH_ATTEMPTS.get(bucket) or {"fails": 0, "locked_until": 0.0}
    rec["fails"] = int(rec.get("fails", 0)) + 1
    if rec["fails"] >= MAX_AUTH_FAILS:
        rec["locked_until"] = now + LOCKOUT_SECONDS
        rec["fails"] = 0
        _AUTH_ATTEMPTS[bucket] = rec
        return LOCKOUT_SECONDS
    _AUTH_ATTEMPTS[bucket] = rec
    return 0


def _clear_auth_fail(bucket: str):
    _AUTH_ATTEMPTS.pop(bucket, None)


# ------------------------------------------------------------------
# SAUVEGARDE SQLITE & SYNCHRO GITHUB (MODE SQLITE UNIQUEMENT)
# ------------------------------------------------------------------
def get_github_sync_status() -> dict[str, Any]:
    if IS_POSTGRES:
        return {
            "configured": False,
            "repo": "",
            "last_sync": "PostgreSQL actif",
            "last_ok": True,
            "pending": False,
            "message": "Base PostgreSQL cloud connectée (persistance native, sans synchro GitHub).",
        }
    GITHUB_SYNC_STATUS["configured"] = bool(os.environ.get("GITHUB_TOKEN") and os.environ.get("GITHUB_REPO"))
    GITHUB_SYNC_STATUS["repo"] = os.environ.get("GITHUB_REPO", "")
    return dict(GITHUB_SYNC_STATUS)


def get_db_backup_bytes() -> bytes:
    if IS_POSTGRES or not os.path.exists(DB_FILE):
        return b""
    with open(DB_FILE, "rb") as f:
        return f.read()


def sync_db_to_github():
    if IS_POSTGRES:
        return
    token = os.environ.get("GITHUB_TOKEN")
    repo = os.environ.get("GITHUB_REPO")
    if not token or not repo or not os.path.exists(DB_FILE):
        GITHUB_SYNC_STATUS["configured"] = False
        GITHUB_SYNC_STATUS["pending"] = False
        return
    GITHUB_SYNC_STATUS["configured"] = True
    GITHUB_SYNC_STATUS["repo"] = repo

    with _SYNC_LOCK:
        try:
            url = f"https://api.github.com/repos/{repo}/contents/chimie_db.sqlite"
            headers = {
                "Authorization": f"token {token}",
                "Accept": "application/vnd.github.v3+json",
                "User-Agent": "ChemBase-v3",
                "Content-Type": "application/json",
            }
            sha = None
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=8) as r:
                    sha = json.loads(r.read().decode("utf-8")).get("sha")
            except urllib.error.HTTPError as e:
                if e.code != 404:
                    GITHUB_SYNC_STATUS["last_ok"] = False
                    GITHUB_SYNC_STATUS["pending"] = False
                    GITHUB_SYNC_STATUS["message"] = f"Erreur HTTP {e.code} lors de la lecture GitHub."
                    return
            with open(DB_FILE, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("utf-8")
            payload: dict[str, Any] = {
                "message": f"Auto-save DB ({datetime.now().strftime('%Y-%m-%d %H:%M:%S')})",
                "content": b64,
            }
            if sha:
                payload["sha"] = sha
            urllib.request.urlopen(
                urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="PUT"),
                timeout=15,
            )
            GITHUB_SYNC_STATUS["last_sync"] = datetime.now().strftime("%d/%m/%Y à %H:%M:%S")
            GITHUB_SYNC_STATUS["last_ok"] = True
            GITHUB_SYNC_STATUS["pending"] = False
            GITHUB_SYNC_STATUS["message"] = "Base SQLite synchronisée sur GitHub (arrière-plan)."
        except Exception as ex:
            GITHUB_SYNC_STATUS["last_ok"] = False
            GITHUB_SYNC_STATUS["pending"] = False
            GITHUB_SYNC_STATUS["message"] = f"Échec synchro GitHub : {ex}"


def _run_background_sync():
    global _SYNC_TIMER
    with _SYNC_TIMER_LOCK:
        _SYNC_TIMER = None
    sync_db_to_github()


def schedule_github_sync():
    global _SYNC_TIMER
    if IS_POSTGRES:
        return
    token = os.environ.get("GITHUB_TOKEN")
    repo = os.environ.get("GITHUB_REPO")
    if not token or not repo or not os.path.exists(DB_FILE):
        GITHUB_SYNC_STATUS["configured"] = False
        return
    with _SYNC_TIMER_LOCK:
        if _SYNC_TIMER is not None:
            _SYNC_TIMER.cancel()
        GITHUB_SYNC_STATUS["configured"] = True
        GITHUB_SYNC_STATUS["repo"] = repo
        GITHUB_SYNC_STATUS["pending"] = True
        GITHUB_SYNC_STATUS["message"] = "Modifications en file d'attente (envoi GitHub sous 3 s)..."
        t = threading.Timer(SYNC_DEBOUNCE_SECONDS, _run_background_sync)
        t.daemon = True
        t.start()
        _SYNC_TIMER = t


def _flush_sync_on_exit():
    global _SYNC_TIMER
    if IS_POSTGRES:
        return
    should_flush = False
    with _SYNC_TIMER_LOCK:
        if _SYNC_TIMER is not None:
            _SYNC_TIMER.cancel()
            _SYNC_TIMER = None
            should_flush = True
    if should_flush:
        sync_db_to_github()


atexit.register(_flush_sync_on_exit)


# ------------------------------------------------------------------
# HELPERS SCHÉMA & RÉSOLUTION DU LABORATOIRE ACTIF
# ------------------------------------------------------------------
def _resolve_lab_id(conn: _DBConn, lab_id: int | None) -> int:
    if lab_id is not None and int(lab_id) > 0:
        return int(lab_id)
    row = conn.execute("SELECT id FROM labs ORDER BY id ASC LIMIT 1").fetchone()
    return int(row["id"]) if row else 1


def get_default_lab_id() -> int:
    with get_connection(sync=False) as conn:
        return _resolve_lab_id(conn, None)


def _table_columns_sqlite(conn: _DBConn, table: str) -> set[str]:
    rows = conn.execute(f'PRAGMA table_info("{table}")').fetchall()
    return {str(r["name"]) for r in rows}


def _ensure_column(conn: _DBConn, table: str, col_name: str, col_def: str) -> None:
    if conn.is_pg:
        conn.execute(f'ALTER TABLE "{table}" ADD COLUMN IF NOT EXISTS "{col_name}" {col_def}')
    else:
        cols = _table_columns_sqlite(conn, table)
        if col_name not in cols:
            conn.execute(f'ALTER TABLE "{table}" ADD COLUMN "{col_name}" {col_def}')


def _migrate_sqlite_unique_tables(conn: _DBConn) -> None:
    """Migre les anciennes tables SQLite (inventory, favorites) vers des clés uniques par (lab_id, ...)."""
    if conn.is_pg:
        return

    inv_cols = _table_columns_sqlite(conn, "inventory")
    if inv_cols and "lab_id" not in inv_cols:
        conn.execute("ALTER TABLE inventory RENAME TO _inventory_legacy")
        conn.execute(
            "CREATE TABLE inventory ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "lab_id INTEGER NOT NULL DEFAULT 1, "
            "nom_substance TEXT NOT NULL, "
            "categorie TEXT, quantite REAL, unite TEXT, seuil_alerte REAL, "
            "emplacement TEXT, derniere_maj TEXT, densite REAL DEFAULT 1.0, "
            "UNIQUE(lab_id, nom_substance))"
        )
        conn.execute(
            "INSERT INTO inventory (id, lab_id, nom_substance, categorie, quantite, unite, seuil_alerte, emplacement, derniere_maj, densite) "
            "SELECT id, 1, nom_substance, categorie, quantite, unite, seuil_alerte, emplacement, derniere_maj, COALESCE(densite, 1.0) "
            "FROM _inventory_legacy"
        )
        conn.execute("DROP TABLE _inventory_legacy")

    fav_cols = _table_columns_sqlite(conn, "favorites")
    if fav_cols and "lab_id" not in fav_cols:
        conn.execute("ALTER TABLE favorites RENAME TO _favorites_legacy")
        conn.execute(
            "CREATE TABLE favorites ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "lab_id INTEGER NOT NULL DEFAULT 1, "
            "username TEXT NOT NULL, "
            "product_name TEXT NOT NULL, "
            "UNIQUE(lab_id, username, product_name))"
        )
        conn.execute(
            "INSERT INTO favorites (id, lab_id, username, product_name) "
            "SELECT id, 1, username, product_name FROM _favorites_legacy"
        )
        conn.execute("DROP TABLE _favorites_legacy")


def _safe_count(conn: _DBConn, query: str, params: tuple[Any, ...] = ()) -> int:
    try:
        row = conn.execute(query, params).fetchone()
        return int(row["cnt"]) if row and row.get("cnt") is not None else 0
    except Exception:
        return 0


def _log_activity_conn(
    conn: _DBConn,
    username: str,
    category: str,
    action: str,
    details: str = "",
    role: str = "",
    lab_id: int | None = None,
):
    lid = _resolve_lab_id(conn, lab_id)
    uname = clean_val(username) or "système"
    r_val = clean_val(role)
    if not r_val and uname != "système":
        urow = conn.execute("SELECT id, role FROM users WHERE LOWER(username) = ?", (uname.lower(),)).fetchone()
        if urow:
            mrow = conn.execute(
                "SELECT role FROM lab_memberships WHERE lab_id = ? AND user_id = ?",
                (lid, int(urow["id"])),
            ).fetchone()
            r_val = LAB_ROLE_TO_LEGACY.get(str(mrow["role"]), str(mrow["role"])) if mrow else clean_val(urow["role"])
    conn.execute(
        "INSERT INTO activity_logs (lab_id, timestamp, username, role, category, action, details) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            lid,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            uname,
            r_val or "chercheur",
            category.upper(),
            action,
            details,
        ),
    )


def log_activity(
    username: str,
    category: str,
    action: str,
    details: str = "",
    role: str = "",
    lab_id: int | None = None,
):
    with get_connection(sync=False) as conn:
        _log_activity_conn(conn, username, category, action, details, role, lab_id=lab_id)
        conn.commit()


def get_activity_logs(
    username_filter: str = "",
    category_filter: str = "",
    limit: int = 120,
    lab_id: int | None = None,
) -> list[dict[str, Any]]:
    with get_connection(sync=False) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        clauses: list[str] = ["lab_id = ?"]
        params: list[Any] = [lid]
        if clean_val(username_filter) and username_filter != "Tous":
            clauses.append("LOWER(username) = ?")
            params.append(clean_val(username_filter).lower())
        if clean_val(category_filter) and category_filter != "Toutes":
            clauses.append("UPPER(category) = ?")
            params.append(clean_val(category_filter).upper())
        params.append(int(limit))
        return conn.execute(
            f"SELECT * FROM activity_logs WHERE {' AND '.join(clauses)} ORDER BY id DESC LIMIT ?",
            tuple(params),
        ).fetchall()


def get_activity_usernames(lab_id: int | None = None) -> list[str]:
    with get_connection(sync=False) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        rows = conn.execute(
            "SELECT DISTINCT username FROM activity_logs WHERE lab_id = ? AND TRIM(COALESCE(username, '')) != '' ORDER BY username ASC",
            (lid,),
        ).fetchall()
        return [str(r["username"]) for r in rows]


def sync_inventory_with_syntheses(conn: _DBConn, lab_id: int | None = None):
    lid = _resolve_lab_id(conn, lab_id)
    rows = conn.execute("SELECT * FROM syntheses WHERE lab_id = ?", (lid,)).fetchall()
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")
    cas_by_prod: dict[str, str] = {}

    for r in rows:
        p_name = clean_val(r.get("Produit final"))
        cas_p = clean_val(r.get("Numéro CAS"))
        if p_name:
            cas_by_prod[p_name.lower()] = cas_p.lower()
            unite_p = "mL" if "liquide" in clean_val(r.get("État physique")).lower() else "g"
            loc_p = clean_val(r.get("Conditions de stockage")) or "Armoire ventilée"
            dens_p = get_known_density(cas_p, get_known_density(p_name, 0.95))
            conn.execute(
                "INSERT INTO inventory (lab_id, nom_substance, categorie, quantite, unite, seuil_alerte, emplacement, derniere_maj, densite) "
                "VALUES (?, ?, 'Produit synthétisé', 50.0, ?, 15.0, ?, ?, ?) "
                "ON CONFLICT(lab_id, nom_substance) DO NOTHING",
                (lid, p_name, unite_p, loc_p, now_s, dens_p),
            )
        for i in range(1, 5):
            rea_name = clean_val(r.get(f"Réactifs {i}"))
            if rea_name:
                dens_r = get_known_density(rea_name, 1.0)
                conn.execute(
                    "INSERT INTO inventory (lab_id, nom_substance, categorie, quantite, unite, seuil_alerte, emplacement, derniere_maj, densite) "
                    "VALUES (?, ?, 'Réactif / Matière 1ère', 250.0, 'g', 50.0, 'Magasin réactifs', ?, ?) "
                    "ON CONFLICT(lab_id, nom_substance) DO NOTHING",
                    (lid, rea_name, now_s, dens_r),
                )

    for row in conn.execute("SELECT id, nom_substance, densite FROM inventory WHERE lab_id = ?", (lid,)).fetchall():
        r_id, sub_n, cur_d = int(row["id"]), row["nom_substance"], row["densite"]
        if cur_d is None or float(cur_d) in (1.0, 0.95):
            sub_l = str(sub_n).strip().lower()
            real_d = FAST_DENSITY_MAP.get(cas_by_prod.get(sub_l, "")) or FAST_DENSITY_MAP.get(sub_l)
            if real_d and float(real_d) != float(cur_d or 1.0):
                conn.execute("UPDATE inventory SET densite = ? WHERE id = ? AND lab_id = ?", (float(real_d), r_id, lid))


def init_db():
    pk = "SERIAL PRIMARY KEY" if IS_POSTGRES else "INTEGER PRIMARY KEY AUTOINCREMENT"
    blob_t = "BYTEA" if IS_POSTGRES else "BLOB"
    cols_sql = ", ".join([f'"{c}" TEXT' for c in BASE_COLS])

    with get_connection(sync=False) as conn:
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS users ("
            f"id {pk}, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL, "
            f"role TEXT DEFAULT 'chercheur', warnings INTEGER DEFAULT 0, "
            f"warning_acknowledged INTEGER DEFAULT 1, is_root INTEGER DEFAULT 0, created_at TEXT)"
        )
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS labs ("
            f"id {pk}, name TEXT NOT NULL, invite_code TEXT UNIQUE NOT NULL, "
            f"registration_open INTEGER DEFAULT 1, api_key TEXT UNIQUE NOT NULL, "
            f"created_by INTEGER, created_at TEXT)"
        )
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS lab_memberships ("
            f"id {pk}, lab_id INTEGER NOT NULL, user_id INTEGER NOT NULL, "
            f"role TEXT NOT NULL DEFAULT 'member', warnings INTEGER DEFAULT 0, "
            f"warning_acknowledged INTEGER DEFAULT 1, joined_at TEXT, "
            f"UNIQUE(lab_id, user_id))"
        )
        conn.execute(
            f'CREATE TABLE IF NOT EXISTS syntheses ('
            f'id {pk}, lab_id INTEGER NOT NULL DEFAULT 1, {cols_sql}, '
            f'"SMILES" TEXT DEFAULT \'\', "Image_Path" TEXT, "Molecule_Image_Path" TEXT)'
        )
        conn.execute(
            f'CREATE TABLE IF NOT EXISTS syntheses_pending ('
            f'id {pk}, lab_id INTEGER NOT NULL DEFAULT 1, {cols_sql}, '
            f'"SMILES" TEXT DEFAULT \'\', "Temp_Image_Path" TEXT, "Temp_Molecule_Image_Path" TEXT)'
        )
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS admin_audit_logs ("
            f"id {pk}, lab_id INTEGER NOT NULL DEFAULT 1, timestamp TEXT, admin_username TEXT, "
            f"action_type TEXT, product_name TEXT, full_details TEXT, payload_json TEXT, reverted INTEGER DEFAULT 0)"
        )
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS search_logs ("
            f"id {pk}, lab_id INTEGER NOT NULL DEFAULT 1, timestamp TEXT, query_text TEXT, "
            f"filter_produit TEXT, filter_reaction TEXT, filter_reactif TEXT, results_count INTEGER)"
        )
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS password_resets ("
            f"id {pk}, lab_id INTEGER NOT NULL DEFAULT 1, username TEXT, requested_at TEXT, status TEXT DEFAULT 'pending')"
        )
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS favorites ("
            f"id {pk}, lab_id INTEGER NOT NULL DEFAULT 1, username TEXT NOT NULL, product_name TEXT NOT NULL, "
            f"UNIQUE(lab_id, username, product_name))"
        )
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS lab_notebook ("
            f"id {pk}, lab_id INTEGER NOT NULL DEFAULT 1, date_essai TEXT, operateur TEXT, produit_cible TEXT, "
            f"quantites_engagees TEXT, masse_theorique REAL, masse_obtenue REAL, rendement_reel REAL, "
            f"rendement_theorique TEXT, statut TEXT, observations TEXT, attachment_path TEXT, "
            f"attachment_name TEXT, attachment_mime TEXT, attachment_data {blob_t})"
        )
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS inventory ("
            f"id {pk}, lab_id INTEGER NOT NULL DEFAULT 1, nom_substance TEXT NOT NULL, categorie TEXT, "
            f"quantite REAL, unite TEXT, seuil_alerte REAL, emplacement TEXT, derniere_maj TEXT, "
            f"densite REAL DEFAULT 1.0, UNIQUE(lab_id, nom_substance))"
        )
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS stock_alerts ("
            f"id {pk}, lab_id INTEGER NOT NULL DEFAULT 1, timestamp TEXT, nom_substance TEXT, "
            f"alert_level TEXT, quantite REAL, unite TEXT, seuil REAL, is_read INTEGER DEFAULT 0)"
        )
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS stock_movements ("
            f"id {pk}, lab_id INTEGER NOT NULL DEFAULT 1, timestamp TEXT, nom_substance TEXT, "
            f"delta REAL, unite TEXT, quantite_apres REAL, operateur TEXT, motif TEXT)"
        )
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS activity_logs ("
            f"id {pk}, lab_id INTEGER NOT NULL DEFAULT 1, timestamp TEXT, username TEXT, role TEXT, "
            f"category TEXT, action TEXT, details TEXT)"
        )
        conn.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT)")

        # Migration douce des anciennes bases SQLite existantes
        _migrate_sqlite_unique_tables(conn)
        for tbl in (
            "syntheses", "syntheses_pending", "admin_audit_logs", "search_logs",
            "password_resets", "lab_notebook", "stock_alerts", "stock_movements", "activity_logs",
        ):
            _ensure_column(conn, tbl, "lab_id", "INTEGER NOT NULL DEFAULT 1")

        _ensure_column(conn, "syntheses", "SMILES", "TEXT DEFAULT ''")
        _ensure_column(conn, "syntheses_pending", "SMILES", "TEXT DEFAULT ''")
        _ensure_column(conn, "users", "created_at", "TEXT")
        _ensure_column(conn, "lab_notebook", "attachment_path", "TEXT")
        _ensure_column(conn, "lab_notebook", "attachment_name", "TEXT")
        _ensure_column(conn, "lab_notebook", "attachment_mime", "TEXT")
        _ensure_column(conn, "lab_notebook", "attachment_data", blob_t)
        _ensure_column(conn, "inventory", "densite", "REAL DEFAULT 1.0")
        _ensure_column(conn, "admin_audit_logs", "payload_json", "TEXT")
        _ensure_column(conn, "admin_audit_logs", "reverted", "INTEGER DEFAULT 0")

        # Hachage de sécurité pour d'éventuels anciens mots de passe en clair
        for urow in conn.execute("SELECT id, password FROM users").fetchall():
            pwd = str(urow.get("password") or "")
            if pwd and not pwd.startswith("pbkdf2_sha256$"):
                conn.execute("UPDATE users SET password = ? WHERE id = ?", (hash_password(pwd), int(urow["id"])))

        # Migration d'une base existante vers un premier espace laboratoire #1
        labs_cnt = _safe_count(conn, "SELECT COUNT(*) AS cnt FROM labs")
        users_cnt = _safe_count(conn, "SELECT COUNT(*) AS cnt FROM users")
        syn_cnt = _safe_count(conn, "SELECT COUNT(*) AS cnt FROM syntheses")

        if labs_cnt == 0 and (users_cnt > 0 or syn_cnt > 0):
            s_rows = conn.execute(
                "SELECT key, value FROM app_settings WHERE key IN ('lab_access_code', 'registration_open', 'chemstudio_api_key')"
            ).fetchall()
            s_map = {str(r["key"]): str(r["value"]) for r in s_rows}
            init_code = clean_val(s_map.get("lab_access_code")) or generate_invite_code()
            init_open = 1 if s_map.get("registration_open", "1") == "1" else 0
            init_api = clean_val(s_map.get("chemstudio_api_key")) or generate_api_key()
            now_s = datetime.now().strftime("%Y-%m-%d %H:%M")

            first_owner = conn.execute(
                "SELECT id FROM users ORDER BY is_root DESC, CASE role WHEN 'superadmin' THEN 0 WHEN 'admin' THEN 1 ELSE 2 END, id ASC LIMIT 1"
            ).fetchone()
            owner_id = int(first_owner["id"]) if first_owner else None

            lab1_id = conn.insert_returning_id(
                "INSERT INTO labs (name, invite_code, registration_open, api_key, created_by, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                ("Laboratoire Principal", init_code, init_open, init_api, owner_id, now_s),
            )

            for u in conn.execute("SELECT id, role, is_root, warnings, warning_acknowledged FROM users").fetchall():
                u_role = clean_val(u.get("role")).lower()
                m_role = "owner" if (int(u.get("is_root") or 0) == 1 or u_role == "superadmin") else ("admin" if u_role == "admin" else "member")
                conn.execute(
                    "INSERT INTO lab_memberships (lab_id, user_id, role, warnings, warning_acknowledged, joined_at) "
                    "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(lab_id, user_id) DO NOTHING",
                    (
                        lab1_id,
                        int(u["id"]),
                        m_role,
                        int(u.get("warnings") or 0),
                        int(u["warning_acknowledged"]) if u.get("warning_acknowledged") is not None else 1,
                        now_s,
                    ),
                )

            sync_inventory_with_syntheses(conn, lab_id=lab1_id)

        conn.commit()


# ------------------------------------------------------------------
# GESTION MULTI-LABORATOIRES (CRÉATION, INVITATION, RÔLES, MEMBRES)
# ------------------------------------------------------------------
def _seed_starter_catalog_for_lab(conn: _DBConn, lab_id: int) -> None:
    cols_str = ", ".join([f'"{c}"' for c in BASE_COLS])
    placeholders = ", ".join(["?"] * (len(BASE_COLS) + 2))
    for item in STARTER_SYNTHESES:
        vals = [lab_id] + [item.get(c, "") for c in BASE_COLS] + [item.get("SMILES", "")]
        conn.execute(
            f'INSERT INTO syntheses (lab_id, {cols_str}, "SMILES") VALUES ({placeholders})',
            tuple(vals),
        )
    sync_inventory_with_syntheses(conn, lab_id=lab_id)


def create_lab(
    name: str,
    owner_user_id: int,
    seed_starter_catalog: bool = False,
) -> tuple[bool, str, dict[str, Any] | None]:
    lab_name = clean_val(name)
    if len(lab_name) < 2 or len(lab_name) > 64:
        return False, "Le nom du laboratoire doit contenir entre 2 et 64 caractères.", None

    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")
    with get_connection(sync=True) as conn:
        owner = conn.execute("SELECT id, username FROM users WHERE id = ?", (int(owner_user_id),)).fetchone()
        if not owner:
            return False, "Compte utilisateur introuvable.", None

        invite_code = generate_invite_code()
        for _ in range(10):
            if not conn.execute("SELECT 1 FROM labs WHERE UPPER(invite_code) = ?", (invite_code.upper(),)).fetchone():
                break
            invite_code = generate_invite_code()

        api_key = generate_api_key()
        lab_id = conn.insert_returning_id(
            "INSERT INTO labs (name, invite_code, registration_open, api_key, created_by, created_at) "
            "VALUES (?, ?, 1, ?, ?, ?)",
            (lab_name, invite_code, api_key, int(owner_user_id), now_s),
        )
        conn.execute(
            "INSERT INTO lab_memberships (lab_id, user_id, role, warnings, warning_acknowledged, joined_at) "
            "VALUES (?, ?, 'owner', 0, 1, ?)",
            (lab_id, int(owner_user_id), now_s),
        )
        if seed_starter_catalog:
            _seed_starter_catalog_for_lab(conn, lab_id)
        _log_activity_conn(
            conn,
            str(owner["username"]),
            "ADMIN",
            f"Création du laboratoire : {lab_name}",
            "Espace initialisé avec le catalogue d'exemple" if seed_starter_catalog else "Espace vierge créé",
            role="superadmin",
            lab_id=lab_id,
        )
        conn.commit()
        return True, f"Laboratoire « {lab_name} » créé (code d'invitation : {invite_code}).", {
            "id": lab_id,
            "name": lab_name,
            "invite_code": invite_code,
            "registration_open": True,
            "api_key": api_key,
            "role": "owner",
        }


def join_lab_by_code(user_id: int, invite_code: str) -> tuple[bool, str, dict[str, Any] | None]:
    code_clean = clean_val(invite_code)
    if not code_clean:
        return False, "Saisissez un code d'invitation de laboratoire.", None

    bucket = f"join:{int(user_id)}"
    wait_s = _check_rate_limit(bucket)
    if wait_s > 0:
        return False, f"Trop de codes erronés. Réessayez dans {wait_s} s.", None

    with get_connection(sync=True) as conn:
        user = conn.execute("SELECT id, username FROM users WHERE id = ?", (int(user_id),)).fetchone()
        if not user:
            return False, "Compte utilisateur introuvable.", None

        lab = conn.execute(
            "SELECT * FROM labs WHERE UPPER(invite_code) = ?",
            (code_clean.upper(),),
        ).fetchone()
        if not lab:
            locked = _record_auth_fail(bucket)
            if locked > 0:
                return False, f"Code d'invitation introuvable. Pause de {locked} s.", None
            return False, "Aucun laboratoire trouvé avec ce code d'invitation.", None

        if int(lab.get("registration_open") or 0) != 1:
            return False, f"Les invitations sont actuellement fermées pour « {lab['name']} ».", None

        _clear_auth_fail(bucket)
        lid = int(lab["id"])
        existing = conn.execute(
            "SELECT role FROM lab_memberships WHERE lab_id = ? AND user_id = ?",
            (lid, int(user_id)),
        ).fetchone()
        if existing:
            return True, f"Vous êtes déjà membre de « {lab['name']} ».", {
                "id": lid,
                "name": str(lab["name"]),
                "invite_code": str(lab["invite_code"]),
                "registration_open": True,
                "role": str(existing["role"]),
            }

        conn.execute(
            "INSERT INTO lab_memberships (lab_id, user_id, role, warnings, warning_acknowledged, joined_at) "
            "VALUES (?, ?, 'member', 0, 1, ?)",
            (lid, int(user_id), datetime.now().strftime("%Y-%m-%d %H:%M")),
        )
        _log_activity_conn(
            conn,
            str(user["username"]),
            "INSCRIPTION",
            f"Arrivée dans {lab['name']}",
            "Rejoint via code d'invitation",
            role="chercheur",
            lab_id=lid,
        )
        conn.commit()
        return True, f"Bienvenue dans le laboratoire « {lab['name']} » !", {
            "id": lid,
            "name": str(lab["name"]),
            "invite_code": str(lab["invite_code"]),
            "registration_open": True,
            "role": "member",
        }


def get_user_labs(user_id: int) -> list[dict[str, Any]]:
    with get_connection(sync=False) as conn:
        rows = conn.execute(
            "SELECT l.id, l.name, l.invite_code, l.registration_open, l.created_at, "
            "m.role AS lab_role, m.warnings, m.warning_acknowledged "
            "FROM labs l INNER JOIN lab_memberships m ON m.lab_id = l.id "
            "WHERE m.user_id = ? ORDER BY l.name ASC",
            (int(user_id),),
        ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            l_role = str(r.get("lab_role") or "member")
            out.append({
                "id": int(r["id"]),
                "name": str(r["name"]),
                "invite_code": str(r["invite_code"]),
                "registration_open": int(r.get("registration_open") or 0) == 1,
                "created_at": clean_val(r.get("created_at")),
                "lab_role": l_role,
                "role": LAB_ROLE_TO_LEGACY.get(l_role, "chercheur"),
                "warnings": int(r.get("warnings") or 0),
                "warning_acknowledged": int(r["warning_acknowledged"]) if r.get("warning_acknowledged") is not None else 1,
            })
        return out


def get_lab_by_id(lab_id: int) -> dict[str, Any] | None:
    with get_connection(sync=False) as conn:
        row = conn.execute("SELECT * FROM labs WHERE id = ?", (int(lab_id),)).fetchone()
        if not row:
            return None
        return {
            "id": int(row["id"]),
            "name": str(row["name"]),
            "invite_code": str(row["invite_code"]),
            "registration_open": int(row.get("registration_open") or 0) == 1,
            "api_key": str(row["api_key"]),
            "created_by": row.get("created_by"),
            "created_at": clean_val(row.get("created_at")),
        }


def get_lab_by_api_key(api_key: str) -> dict[str, Any] | None:
    k = clean_val(api_key)
    if not k:
        return None
    env_key = clean_val(os.environ.get("CHEMSTUDIO_API_KEY"))
    with get_connection(sync=False) as conn:
        row = conn.execute("SELECT * FROM labs WHERE api_key = ?", (k,)).fetchone()
        if row:
            return {
                "id": int(row["id"]),
                "name": str(row["name"]),
                "invite_code": str(row["invite_code"]),
                "registration_open": int(row.get("registration_open") or 0) == 1,
                "api_key": str(row["api_key"]),
            }
        if env_key and hmac.compare_digest(k, env_key):
            first = conn.execute("SELECT * FROM labs ORDER BY id ASC LIMIT 1").fetchone()
            if first:
                return {
                    "id": int(first["id"]),
                    "name": str(first["name"]),
                    "invite_code": str(first["invite_code"]),
                    "registration_open": int(first.get("registration_open") or 0) == 1,
                    "api_key": env_key,
                }
        return None


def get_membership(user_id: int, lab_id: int) -> dict[str, Any] | None:
    with get_connection(sync=False) as conn:
        row = conn.execute(
            "SELECT * FROM lab_memberships WHERE user_id = ? AND lab_id = ?",
            (int(user_id), int(lab_id)),
        ).fetchone()
        return dict(row) if row else None


def get_lab_members(lab_id: int) -> list[dict[str, Any]]:
    with get_connection(sync=False) as conn:
        rows = conn.execute(
            "SELECT u.id, u.username, m.role AS lab_role, m.warnings, m.warning_acknowledged, m.joined_at "
            "FROM lab_memberships m INNER JOIN users u ON u.id = m.user_id "
            "WHERE m.lab_id = ? "
            "ORDER BY CASE m.role WHEN 'owner' THEN 0 WHEN 'admin' THEN 1 WHEN 'member' THEN 2 ELSE 3 END, u.username ASC",
            (int(lab_id),),
        ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            l_role = str(r.get("lab_role") or "member")
            out.append({
                "id": int(r["id"]),
                "username": str(r["username"]),
                "lab_role": l_role,
                "role": LAB_ROLE_TO_LEGACY.get(l_role, "chercheur"),
                "warnings": int(r.get("warnings") or 0),
                "warning_acknowledged": int(r["warning_acknowledged"]) if r.get("warning_acknowledged") is not None else 1,
                "is_root": l_role == "owner",
                "joined_at": clean_val(r.get("joined_at")),
            })
        return out


def update_lab_settings(
    lab_id: int,
    new_name: str,
    new_code: str,
    is_open: bool,
    actor_username: str,
) -> tuple[bool, str]:
    n_clean = clean_val(new_name)
    c_clean = clean_val(new_code)
    if len(n_clean) < 2 or len(n_clean) > 64:
        return False, "Le nom du laboratoire doit contenir entre 2 et 64 caractères."
    if len(c_clean) < 4:
        return False, "Le code d'invitation doit contenir au moins 4 caractères."
    with get_connection(sync=True) as conn:
        conflict = conn.execute(
            "SELECT id FROM labs WHERE UPPER(invite_code) = ? AND id != ?",
            (c_clean.upper(), int(lab_id)),
        ).fetchone()
        if conflict:
            return False, "Ce code d'invitation est déjà utilisé par un autre laboratoire."
        conn.execute(
            "UPDATE labs SET name = ?, invite_code = ?, registration_open = ? WHERE id = ?",
            (n_clean, c_clean, 1 if is_open else 0, int(lab_id)),
        )
        _log_activity_conn(
            conn,
            actor_username,
            "ADMIN",
            "Paramètres du laboratoire mis à jour",
            f"Nom : {n_clean} · Invitations {'ouvertes' if is_open else 'fermées'}",
            lab_id=lab_id,
        )
        conn.commit()
    return True, "Paramètres du laboratoire enregistrés."


def regenerate_lab_invite_code(lab_id: int, actor_username: str) -> tuple[bool, str, str]:
    with get_connection(sync=True) as conn:
        code = generate_invite_code()
        for _ in range(10):
            if not conn.execute("SELECT 1 FROM labs WHERE UPPER(invite_code) = ?", (code.upper(),)).fetchone():
                break
            code = generate_invite_code()
        conn.execute("UPDATE labs SET invite_code = ? WHERE id = ?", (code, int(lab_id)))
        _log_activity_conn(
            conn,
            actor_username,
            "ADMIN",
            "Code d'invitation régénéré",
            "Ancien code immédiatement invalidé",
            lab_id=lab_id,
        )
        conn.commit()
    return True, f"Nouveau code d'invitation : {code}", code


def update_lab_member_role(
    lab_id: int,
    target_user_id: int,
    new_role: str,
    actor_username: str,
) -> tuple[bool, str]:
    norm_role = LEGACY_TO_LAB_ROLE.get(clean_val(new_role).lower(), "member")
    with get_connection(sync=True) as conn:
        row = conn.execute(
            "SELECT m.role, u.username FROM lab_memberships m INNER JOIN users u ON u.id = m.user_id "
            "WHERE m.lab_id = ? AND m.user_id = ?",
            (int(lab_id), int(target_user_id)),
        ).fetchone()
        if not row:
            return False, "Membre introuvable dans ce laboratoire."
        if str(row["role"]) == "owner" and norm_role != "owner":
            owners_cnt = _safe_count(
                conn,
                "SELECT COUNT(*) AS cnt FROM lab_memberships WHERE lab_id = ? AND role = 'owner'",
                (int(lab_id),),
            )
            if owners_cnt <= 1:
                return False, "Impossible de rétrograder le dernier Fondateur (owner) du laboratoire."
        conn.execute(
            "UPDATE lab_memberships SET role = ? WHERE lab_id = ? AND user_id = ?",
            (norm_role, int(lab_id), int(target_user_id)),
        )
        _log_activity_conn(
            conn,
            actor_username,
            "ADMIN",
            f"Rôle modifié : {row['username']}",
            f"{row['role']} → {norm_role}",
            lab_id=lab_id,
        )
        conn.commit()
        return True, f"Rôle de « {row['username']} » mis à jour ({norm_role})."


def remove_lab_member(lab_id: int, target_user_id: int, actor_username: str) -> tuple[bool, str]:
    with get_connection(sync=True) as conn:
        row = conn.execute(
            "SELECT m.role, u.username FROM lab_memberships m INNER JOIN users u ON u.id = m.user_id "
            "WHERE m.lab_id = ? AND m.user_id = ?",
            (int(lab_id), int(target_user_id)),
        ).fetchone()
        if not row:
            return False, "Membre introuvable dans ce laboratoire."
        if str(row["role"]) == "owner":
            owners_cnt = _safe_count(
                conn,
                "SELECT COUNT(*) AS cnt FROM lab_memberships WHERE lab_id = ? AND role = 'owner'",
                (int(lab_id),),
            )
            if owners_cnt <= 1:
                return False, "Impossible de retirer le dernier Fondateur du laboratoire."
        conn.execute(
            "DELETE FROM lab_memberships WHERE lab_id = ? AND user_id = ?",
            (int(lab_id), int(target_user_id)),
        )
        _log_activity_conn(
            conn,
            actor_username,
            "ADMIN",
            f"Membre retiré : {row['username']}",
            "Accès à ce laboratoire révoqué",
            lab_id=lab_id,
        )
        conn.commit()
        return True, f"« {row['username']} » a été retiré de ce laboratoire."


# ------------------------------------------------------------------
# PARAMÈTRES SYSTÈME PAR LABO (CODE LABO & CLÉ API CHEMSTUDIO)
# ------------------------------------------------------------------
def get_lab_registration_settings(lab_id: int | None = None) -> dict[str, Any]:
    with get_connection(sync=False) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        row = conn.execute("SELECT name, invite_code, registration_open FROM labs WHERE id = ?", (lid,)).fetchone()
        if row:
            return {
                "name": str(row["name"]),
                "code": str(row["invite_code"]),
                "open": int(row.get("registration_open") or 0) == 1,
            }
        return {"name": "Laboratoire", "code": "", "open": True}


def update_lab_registration_settings(
    new_code: str,
    is_open: bool,
    actor_username: str,
    lab_id: int | None = None,
) -> tuple[bool, str]:
    code_clean = clean_val(new_code)
    if len(code_clean) < 4:
        return False, "Le Code Laboratoire doit contenir au moins 4 caractères."
    with get_connection(sync=True) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        conflict = conn.execute(
            "SELECT id FROM labs WHERE UPPER(invite_code) = ? AND id != ?",
            (code_clean.upper(), lid),
        ).fetchone()
        if conflict:
            return False, "Ce code est déjà utilisé par un autre laboratoire."
        conn.execute(
            "UPDATE labs SET invite_code = ?, registration_open = ? WHERE id = ?",
            (code_clean, 1 if is_open else 0, lid),
        )
        _log_activity_conn(
            conn,
            actor_username,
            "ADMIN",
            "Code Laboratoire mis à jour",
            f"Inscriptions {'ouvertes' if is_open else 'fermées'} (code modifié)",
            lab_id=lid,
        )
        conn.commit()
    return True, f"Paramètres d'inscription enregistrés ({'ouvertes' if is_open else 'fermées'})."


def get_api_key(lab_id: int | None = None) -> tuple[str, bool]:
    """Retourne (api_key, from_env) pour le laboratoire actif."""
    with get_connection(sync=False) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        row = conn.execute("SELECT api_key FROM labs WHERE id = ?", (lid,)).fetchone()
        if row and clean_val(row.get("api_key")):
            return clean_val(row["api_key"]), False
    env_key = clean_val(os.environ.get("CHEMSTUDIO_API_KEY"))
    if env_key:
        return env_key, True
    new_key = generate_api_key()
    with get_connection(sync=True) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        conn.execute("UPDATE labs SET api_key = ? WHERE id = ?", (new_key, lid))
        conn.commit()
    return new_key, False


def rotate_api_key(actor_username: str, lab_id: int | None = None) -> tuple[bool, str]:
    new_key = generate_api_key()
    with get_connection(sync=True) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        conn.execute("UPDATE labs SET api_key = ? WHERE id = ?", (new_key, lid))
        _log_activity_conn(
            conn,
            actor_username,
            "ADMIN",
            "Clé API ChemStudio régénérée",
            "Ancienne clé immédiatement révoquée",
            lab_id=lid,
        )
        conn.commit()
    return True, "Nouvelle clé API générée pour ce laboratoire (l'ancienne clé ne fonctionne plus)."


def read_db_status(lab_id: int | None = None) -> dict[str, Any]:
    if (not IS_POSTGRES) and not os.path.exists(DB_FILE):
        return {
            "connected": False, "engine": get_db_engine_name(),
            "molecules": 0, "inventory": 0, "low_stock": 0,
            "labo": 0, "pending": 0, "alerts": 0, "resets": 0,
        }
    try:
        with get_connection(sync=False) as conn:
            lid = _resolve_lab_id(conn, lab_id)
            return {
                "connected": True,
                "engine": get_db_engine_name(),
                "molecules": _safe_count(conn, "SELECT COUNT(*) AS cnt FROM syntheses WHERE lab_id = ?", (lid,)),
                "inventory": _safe_count(conn, "SELECT COUNT(*) AS cnt FROM inventory WHERE lab_id = ?", (lid,)),
                "low_stock": _safe_count(conn, "SELECT COUNT(*) AS cnt FROM inventory WHERE lab_id = ? AND quantite <= seuil_alerte", (lid,)),
                "labo": _safe_count(conn, "SELECT COUNT(*) AS cnt FROM lab_notebook WHERE lab_id = ?", (lid,)),
                "pending": _safe_count(conn, "SELECT COUNT(*) AS cnt FROM syntheses_pending WHERE lab_id = ?", (lid,)),
                "alerts": _safe_count(conn, "SELECT COUNT(*) AS cnt FROM stock_alerts WHERE lab_id = ? AND is_read = 0", (lid,)),
                "resets": _safe_count(conn, "SELECT COUNT(*) AS cnt FROM password_resets WHERE lab_id = ? AND status = 'pending'", (lid,)),
            }
    except Exception:
        return {
            "connected": False, "engine": get_db_engine_name(),
            "molecules": 0, "inventory": 0, "low_stock": 0,
            "labo": 0, "pending": 0, "alerts": 0, "resets": 0,
        }


# ------------------------------------------------------------------
# CATALOGUE & FAVORIS (ISOLÉS PAR LAB_ID)
# ------------------------------------------------------------------
def get_all_syntheses(lab_id: int | None = None) -> list[dict[str, Any]]:
    with get_connection(sync=False) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        return conn.execute(
            'SELECT * FROM syntheses WHERE lab_id = ? ORDER BY "Produit final" ASC',
            (lid,),
        ).fetchall()


def get_favorites(username: str, lab_id: int | None = None) -> set[str]:
    with get_connection(sync=False) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        rows = conn.execute(
            "SELECT product_name FROM favorites WHERE lab_id = ? AND username = ?",
            (lid, username),
        ).fetchall()
        return {str(r["product_name"]) for r in rows}


def toggle_favorite(username: str, product_name: str, lab_id: int | None = None) -> bool:
    with get_connection(sync=True) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        exists = conn.execute(
            "SELECT 1 FROM favorites WHERE lab_id = ? AND username = ? AND product_name = ?",
            (lid, username, product_name),
        ).fetchone()
        if exists:
            conn.execute(
                "DELETE FROM favorites WHERE lab_id = ? AND username = ? AND product_name = ?",
                (lid, username, product_name),
            )
            conn.commit()
            return False
        conn.execute(
            "INSERT INTO favorites (lab_id, username, product_name) VALUES (?, ?, ?) "
            "ON CONFLICT(lab_id, username, product_name) DO NOTHING",
            (lid, username, product_name),
        )
        conn.commit()
        return True


def log_search(
    query_text: str,
    f_prod: str,
    f_rx: str,
    f_rea: str,
    results_count: int,
    lab_id: int | None = None,
):
    q = clean_val(query_text)
    if not q:
        return
    with get_connection(sync=False) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        last = conn.execute(
            "SELECT query_text FROM search_logs WHERE lab_id = ? ORDER BY id DESC LIMIT 1",
            (lid,),
        ).fetchone()
        if last and clean_val(last["query_text"]).lower() == q.lower():
            return
        conn.execute(
            "INSERT INTO search_logs (lab_id, timestamp, query_text, filter_produit, filter_reaction, filter_reactif, results_count) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (lid, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), q, f_prod, f_rx, f_rea, results_count),
        )
        conn.commit()


def insert_pending_synthese(
    values_16: list[str],
    author_username: str = "chercheur",
    lab_id: int | None = None,
    smiles: str = "",
):
    cols_str = ", ".join([f'"{c}"' for c in BASE_COLS])
    prod_name = clean_val(values_16[0]) if values_16 else "Nouvelle fiche"
    with get_connection(sync=True) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        vals = [lid] + [clean_val(values_16[i]) if i < len(values_16) else "" for i in range(len(BASE_COLS))] + [clean_val(smiles)]
        conn.execute(
            f'INSERT INTO syntheses_pending (lab_id, {cols_str}, "SMILES") VALUES ({", ".join(["?"] * len(vals))})',
            tuple(vals),
        )
        _log_activity_conn(
            conn,
            author_username,
            "PROPOSITION",
            f"Proposition de fiche : {prod_name}",
            f"Envoyée en file de modération (CAS : {clean_val(values_16[10]) if len(values_16) > 10 else 'N/A'})",
            lab_id=lid,
        )
        conn.commit()


def insert_direct_synthese(
    values_16: list[str],
    admin_username: str,
    lab_id: int | None = None,
    smiles: str = "",
) -> int:
    cols_str = ", ".join([f'"{c}"' for c in BASE_COLS])
    snap = {c: clean_val(values_16[idx]) if idx < len(values_16) else "" for idx, c in enumerate(BASE_COLS)}
    snap_smi = clean_val(smiles)
    prod_name = snap["Produit final"] or "Sans nom"
    with get_connection(sync=True) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        vals = [lid] + [snap[c] for c in BASE_COLS] + [snap_smi]
        new_id = conn.insert_returning_id(
            f'INSERT INTO syntheses (lab_id, {cols_str}, "SMILES") VALUES ({", ".join(["?"] * len(vals))})',
            tuple(vals),
        )
        sync_inventory_with_syntheses(conn, lab_id=lid)
        payload = json.dumps({"synth_id": new_id, "snapshot": snap, "smiles": snap_smi}, ensure_ascii=False)
        conn.execute(
            "INSERT INTO admin_audit_logs (lab_id, timestamp, admin_username, action_type, product_name, full_details, payload_json, reverted) "
            "VALUES (?, ?, ?, 'VALIDATION', ?, ?, ?, 0)",
            (
                lid,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                admin_username,
                prod_name,
                f"Publication directe (CAS : {snap['Numéro CAS'] or 'N/A'})",
                payload,
            ),
        )
        _log_activity_conn(
            conn,
            admin_username,
            "CATALOGUE",
            f"Publication directe : {prod_name}",
            f"Fiche ajoutée au catalogue (CAS : {snap['Numéro CAS'] or 'N/A'})",
            lab_id=lid,
        )
        conn.commit()
        return new_id


# ------------------------------------------------------------------
# INVENTAIRE, MOUVEMENTS & ALERTES STOCK (ISOLÉS PAR LAB_ID)
# ------------------------------------------------------------------
def get_inventory_map(lab_id: int | None = None) -> dict[str, tuple[float, str, float, float]]:
    with get_connection(sync=False) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        rows = conn.execute(
            "SELECT nom_substance, quantite, unite, seuil_alerte, densite FROM inventory WHERE lab_id = ?",
            (lid,),
        ).fetchall()
        return {
            str(r["nom_substance"]).strip().lower(): (
                float(r["quantite"] or 0.0),
                clean_val(r["unite"]) or "g",
                float(r["seuil_alerte"] or 0.0),
                float(r["densite"] or 1.0),
            )
            for r in rows
        }


def get_all_inventory(lab_id: int | None = None) -> list[dict[str, Any]]:
    with get_connection(sync=False) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        return conn.execute(
            "SELECT * FROM inventory WHERE lab_id = ? "
            "ORDER BY CASE WHEN quantite <= 0 THEN 0 WHEN quantite <= seuil_alerte THEN 1 ELSE 2 END, nom_substance ASC",
            (lid,),
        ).fetchall()


def _maybe_create_stock_alert(conn: _DBConn, lab_id: int, nom: str, qty: float, unite: str, seuil: float):
    if qty <= seuil:
        level = "RUPTURE" if qty <= 0 else "SEUIL CRITIQUE"
        conn.execute(
            "INSERT INTO stock_alerts (lab_id, timestamp, nom_substance, alert_level, quantite, unite, seuil, is_read) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, 0)",
            (lab_id, datetime.now().strftime("%Y-%m-%d %H:%M"), nom, level, round(qty, 2), unite, round(seuil, 2)),
        )


def _record_stock_movement(
    conn: _DBConn,
    lab_id: int,
    nom: str,
    delta: float,
    unite: str,
    qty_after: float,
    operator: str = "chercheur",
    motif: str = "Ajustement manuel",
):
    op_clean = clean_val(operator) or "chercheur"
    motif_clean = clean_val(motif) or "Ajustement manuel"
    d_round = round(float(delta), 2)
    q_round = round(float(qty_after), 2)
    conn.execute(
        "INSERT INTO stock_movements (lab_id, timestamp, nom_substance, delta, unite, quantite_apres, operateur, motif) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (lab_id, datetime.now().strftime("%Y-%m-%d %H:%M"), nom, d_round, unite, q_round, op_clean, motif_clean),
    )
    sign = f"+{d_round:g}" if d_round >= 0 else f"{d_round:g}"
    _log_activity_conn(
        conn,
        op_clean,
        "STOCK",
        f"{nom} ({sign} {unite})",
        f"{motif_clean} · nouveau solde : {q_round:g} {unite}",
        lab_id=lab_id,
    )


def get_stock_movements(nom_substance: str = "", limit: int = 40, lab_id: int | None = None) -> list[dict[str, Any]]:
    with get_connection(sync=False) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        if clean_val(nom_substance):
            return conn.execute(
                "SELECT * FROM stock_movements WHERE lab_id = ? AND LOWER(nom_substance) = ? ORDER BY id DESC LIMIT ?",
                (lid, clean_val(nom_substance).lower(), int(limit)),
            ).fetchall()
        return conn.execute(
            "SELECT * FROM stock_movements WHERE lab_id = ? ORDER BY id DESC LIMIT ?",
            (lid, int(limit)),
        ).fetchall()


def upsert_inventory_item(
    nom: str,
    categorie: str,
    quantite: float,
    unite: str,
    seuil: float,
    emplacement: str,
    densite: float,
    item_id: int | None = None,
    operator: str = "chercheur",
    lab_id: int | None = None,
):
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")
    qty_clean = max(0.0, round(float(quantite), 2))
    seuil_clean = max(0.0, round(float(seuil), 2))
    dens_clean = max(0.1, round(float(densite or 1.0), 3))
    with get_connection(sync=True) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        prev_qty = 0.0
        if item_id is not None:
            old = conn.execute("SELECT quantite FROM inventory WHERE id = ? AND lab_id = ?", (int(item_id), lid)).fetchone()
            prev_qty = float(old["quantite"] or 0.0) if old else 0.0
            conn.execute(
                "UPDATE inventory SET nom_substance=?, categorie=?, quantite=?, unite=?, seuil_alerte=?, emplacement=?, derniere_maj=?, densite=? "
                "WHERE id=? AND lab_id=?",
                (nom.strip(), categorie, qty_clean, unite, seuil_clean, emplacement.strip(), now_s, dens_clean, int(item_id), lid),
            )
            delta = qty_clean - prev_qty
            if abs(delta) >= 0.01:
                _record_stock_movement(conn, lid, nom.strip(), delta, unite, qty_clean, operator, "Édition fiche inventaire")
        else:
            existing = conn.execute(
                "SELECT quantite FROM inventory WHERE lab_id = ? AND LOWER(nom_substance) = ?",
                (lid, nom.strip().lower()),
            ).fetchone()
            prev_qty = float(existing["quantite"] or 0.0) if existing else 0.0
            conn.execute(
                "INSERT INTO inventory (lab_id, nom_substance, categorie, quantite, unite, seuil_alerte, emplacement, derniere_maj, densite) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(lab_id, nom_substance) DO UPDATE SET categorie=excluded.categorie, quantite=excluded.quantite, "
                "unite=excluded.unite, seuil_alerte=excluded.seuil_alerte, emplacement=excluded.emplacement, "
                "derniere_maj=excluded.derniere_maj, densite=excluded.densite",
                (lid, nom.strip(), categorie, qty_clean, unite, seuil_clean, emplacement.strip(), now_s, dens_clean),
            )
            _record_stock_movement(
                conn,
                lid,
                nom.strip(),
                qty_clean - prev_qty,
                unite,
                qty_clean,
                operator,
                "Création référence" if not existing else "Mise à jour référence",
            )
        _maybe_create_stock_alert(conn, lid, nom.strip(), qty_clean, unite, seuil_clean)
        conn.commit()


def adjust_inventory_quantity(
    item_id: int,
    delta: float,
    operator: str = "chercheur",
    motif: str = "Ajustement rapide",
    lab_id: int | None = None,
):
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")
    with get_connection(sync=True) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        row = conn.execute(
            "SELECT nom_substance, quantite, unite, seuil_alerte FROM inventory WHERE id = ? AND lab_id = ?",
            (int(item_id), lid),
        ).fetchone()
        if not row:
            return
        old_qty = float(row["quantite"] or 0.0)
        new_qty = max(0.0, round(old_qty + float(delta), 2))
        real_delta = round(new_qty - old_qty, 2)
        unit = str(row["unite"] or "g")
        conn.execute(
            "UPDATE inventory SET quantite = ?, derniere_maj = ? WHERE id = ? AND lab_id = ?",
            (new_qty, now_s, int(item_id), lid),
        )
        if abs(real_delta) >= 0.01:
            _record_stock_movement(conn, lid, str(row["nom_substance"]), real_delta, unit, new_qty, operator, motif)
        _maybe_create_stock_alert(conn, lid, str(row["nom_substance"]), new_qty, unit, float(row["seuil_alerte"] or 0.0))
        conn.commit()


def quick_stock_movement(
    nom_substance: str,
    amount: float,
    input_unit: str,
    is_addition: bool,
    operator: str = "chercheur",
    motif: str = "",
    lab_id: int | None = None,
) -> tuple[bool, str]:
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")
    with get_connection(sync=True) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        row = conn.execute(
            "SELECT id, nom_substance, quantite, unite, seuil_alerte, densite FROM inventory WHERE lab_id = ? AND LOWER(nom_substance) = ?",
            (lid, clean_val(nom_substance).lower()),
        ).fetchone()
        if not row:
            return False, "Substance introuvable dans l'inventaire."
        stock_unit = clean_val(row["unite"]) or "g"
        dens = float(row["densite"] or 1.0)
        amt = abs(float(amount))

        u_in = clean_val(input_unit).lower()
        u_st = stock_unit.lower()
        converted = amt
        if u_in == "g" and u_st == "ml" and dens > 0:
            converted = amt / dens
        elif u_in == "ml" and u_st == "g":
            converted = amt * dens
        elif (u_in == "g" and u_st == "kg") or (u_in == "ml" and u_st == "l"):
            converted = amt / 1000.0
        elif u_in == "g" and u_st == "l" and dens > 0:
            converted = (amt / dens) / 1000.0
        elif u_in == "ml" and u_st == "kg":
            converted = (amt * dens) / 1000.0

        old_qty = float(row["quantite"] or 0.0)
        delta = converted if is_addition else -converted
        new_qty = max(0.0, round(old_qty + delta, 2))
        real_delta = round(new_qty - old_qty, 2)
        conn.execute(
            "UPDATE inventory SET quantite = ?, derniere_maj = ? WHERE id = ? AND lab_id = ?",
            (new_qty, now_s, int(row["id"]), lid),
        )
        default_motif = "Réapprovisionnement paillasse" if is_addition else "Prélèvement paillasse"
        _record_stock_movement(conn, lid, str(row["nom_substance"]), real_delta, stock_unit, new_qty, operator, motif or default_motif)
        _maybe_create_stock_alert(conn, lid, str(row["nom_substance"]), new_qty, stock_unit, float(row["seuil_alerte"] or 0.0))
        conn.commit()
        verb = "Ajouté" if is_addition else "Prélevé"
        return True, f"{verb} {converted:.2f} {stock_unit} sur « {row['nom_substance']} » (nouveau stock : {new_qty:g} {stock_unit})."


def deduct_inventory_by_name(
    nom_substance: str,
    amount_g: float,
    operator: str = "chercheur",
    motif: str = "Calculateur stœchiométrique",
    lab_id: int | None = None,
) -> bool:
    ok, _msg = quick_stock_movement(nom_substance, amount_g, "g", is_addition=False, operator=operator, motif=motif, lab_id=lab_id)
    return ok


def delete_inventory_item(item_id: int, operator: str = "chercheur", lab_id: int | None = None):
    with get_connection(sync=True) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        row = conn.execute("SELECT nom_substance FROM inventory WHERE id = ? AND lab_id = ?", (int(item_id), lid)).fetchone()
        conn.execute("DELETE FROM inventory WHERE id = ? AND lab_id = ?", (int(item_id), lid))
        if row:
            _log_activity_conn(conn, operator, "STOCK", f"Suppression référence : {row['nom_substance']}", "Retirée de l'inventaire", lab_id=lid)
        conn.commit()


# ------------------------------------------------------------------
# CAHIER DE LABORATOIRE & PIÈCES JOINTES (ISOLÉS PAR LAB_ID)
# ------------------------------------------------------------------
def get_all_labo_entries(lab_id: int | None = None) -> list[dict[str, Any]]:
    with get_connection(sync=False) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        return conn.execute(
            "SELECT id, lab_id, date_essai, operateur, produit_cible, quantites_engagees, "
            "masse_theorique, masse_obtenue, rendement_reel, rendement_theorique, "
            "statut, observations, attachment_path, attachment_name, attachment_mime, "
            "CASE WHEN attachment_data IS NOT NULL THEN 1 ELSE 0 END AS has_blob "
            "FROM lab_notebook WHERE lab_id = ? ORDER BY id DESC",
            (lid,),
        ).fetchall()


def get_labo_attachment(entry_id: int, lab_id: int | None = None) -> tuple[str, str, bytes] | None:
    with get_connection(sync=False) as conn:
        if lab_id is not None:
            row = conn.execute(
                "SELECT attachment_name, attachment_mime, attachment_data, attachment_path FROM lab_notebook WHERE id = ? AND lab_id = ?",
                (int(entry_id), int(lab_id)),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT attachment_name, attachment_mime, attachment_data, attachment_path FROM lab_notebook WHERE id = ?",
                (int(entry_id),),
            ).fetchone()
    if not row:
        return None
    blob = row.get("attachment_data")
    if blob:
        fname = clean_val(row.get("attachment_name")) or f"piece_jointe_{entry_id}"
        mime = clean_val(row.get("attachment_mime")) or mimetypes.guess_type(fname)[0] or "application/octet-stream"
        return fname, mime, bytes(blob)
    legacy_path = clean_val(row.get("attachment_path"))
    if legacy_path:
        disk_path = os.path.join(LABO_FILES_DIR, os.path.basename(legacy_path))
        if os.path.exists(disk_path):
            with open(disk_path, "rb") as f:
                raw = f.read()
            fname = os.path.basename(disk_path)
            mime = mimetypes.guess_type(fname)[0] or "application/octet-stream"
            return fname, mime, raw
    return None


def insert_labo_entry(
    date_essai: str,
    operateur: str,
    produit_cible: str,
    quantites_engagees: str,
    masse_theorique: float,
    masse_obtenue: float,
    rendement_reel: float,
    rendement_theorique: str,
    statut: str,
    observations: str,
    attachment_path: str = "",
    attachment_name: str = "",
    attachment_mime: str = "",
    attachment_data: bytes | None = None,
    lab_id: int | None = None,
):
    with get_connection(sync=True) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        conn.execute(
            "INSERT INTO lab_notebook (lab_id, date_essai, operateur, produit_cible, quantites_engagees, masse_theorique, "
            "masse_obtenue, rendement_reel, rendement_theorique, statut, observations, attachment_path, "
            "attachment_name, attachment_mime, attachment_data) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                lid, date_essai, operateur, produit_cible, quantites_engagees,
                round(float(masse_theorique), 2), round(float(masse_obtenue), 2),
                round(float(rendement_reel), 1), rendement_theorique, statut, observations,
                attachment_path, attachment_name, attachment_mime,
                bytes(attachment_data) if attachment_data else None,
            ),
        )
        _log_activity_conn(
            conn,
            operateur,
            "LABO",
            f"Essai archivé : {produit_cible}",
            f"Rendement {round(float(rendement_reel), 1)} % ({round(float(masse_obtenue), 2)} g / {round(float(masse_theorique), 2)} g) · {statut}",
            lab_id=lid,
        )
        conn.commit()


def delete_labo_entry(entry_id: int, actor_username: str = "", lab_id: int | None = None):
    with get_connection(sync=True) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        row = conn.execute(
            "SELECT produit_cible, operateur FROM lab_notebook WHERE id = ? AND lab_id = ?",
            (int(entry_id), lid),
        ).fetchone()
        conn.execute("DELETE FROM lab_notebook WHERE id = ? AND lab_id = ?", (int(entry_id), lid))
        if row:
            _log_activity_conn(
                conn,
                actor_username or clean_val(row["operateur"]),
                "LABO",
                f"Essai supprimé : {row['produit_cible']}",
                f"Essai #{entry_id} (auteur initial : {row['operateur']})",
                lab_id=lid,
            )
        conn.commit()


# ------------------------------------------------------------------
# UTILISATEURS, INSCRIPTION LIBRE & AUTHENTIFICATION
# ------------------------------------------------------------------
def _row_to_user_dict(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "username": str(row["username"]),
        "role": str(row.get("role") or "chercheur"),
        "warnings": int(row.get("warnings") or 0),
        "warning_acknowledged": int(row["warning_acknowledged"]) if row.get("warning_acknowledged") is not None else 1,
        "is_root": int(row.get("is_root") or 0) == 1,
    }


def authenticate_user_checked(username: str, password: str) -> tuple[dict[str, Any] | None, str]:
    u_clean = clean_val(username)
    if not u_clean or not password:
        return None, "Saisissez votre identifiant et votre mot de passe."
    bucket = f"login:{u_clean.lower()}"
    wait_s = _check_rate_limit(bucket)
    if wait_s > 0:
        return None, f"Trop de tentatives échouées. Réessayez dans {wait_s} s."

    with get_connection(sync=False) as conn:
        row = conn.execute(
            "SELECT id, username, password, role, warnings, warning_acknowledged, is_root FROM users WHERE LOWER(username) = ?",
            (u_clean.lower(),),
        ).fetchone()
        if not row or not verify_password(password, str(row.get("password") or "")):
            locked = _record_auth_fail(bucket)
            if locked > 0:
                return None, f"Identifiants incorrects. Compte temporairement bloqué ({locked} s)."
            return None, "Identifiant ou mot de passe incorrect."

        _clear_auth_fail(bucket)
        user_d = _row_to_user_dict(row)
        first_m = conn.execute(
            "SELECT lab_id, role FROM lab_memberships WHERE user_id = ? ORDER BY id ASC LIMIT 1",
            (user_d["id"],),
        ).fetchone()
        if first_m:
            _log_activity_conn(
                conn,
                user_d["username"],
                "CONNEXION",
                "Connexion à ChemBase",
                f"Rôle : {LAB_ROLE_TO_LEGACY.get(str(first_m['role']), str(first_m['role']))}",
                role=LAB_ROLE_TO_LEGACY.get(str(first_m["role"]), "chercheur"),
                lab_id=int(first_m["lab_id"]),
            )
            conn.commit()
        return user_d, "Connexion réussie."


def authenticate_user(username: str, password: str) -> dict[str, Any] | None:
    user, _msg = authenticate_user_checked(username, password)
    return user


def register_user_account(username: str, password: str) -> tuple[bool, str, dict[str, Any] | None]:
    """Inscription libre (Identifiant + Mot de passe) sans code labo obligatoire."""
    u_clean = clean_val(username)
    if len(u_clean) < 3 or len(u_clean) > 32 or not re.fullmatch(r"[A-Za-z0-9._-]+", u_clean):
        return False, "Identifiant invalide (3 à 32 caractères : lettres, chiffres, ., _ ou -).", None
    if len(password or "") < 6:
        return False, "Le mot de passe doit contenir au moins 6 caractères.", None

    with get_connection(sync=True) as conn:
        existing = conn.execute("SELECT 1 FROM users WHERE LOWER(username) = ?", (u_clean.lower(),)).fetchone()
        if existing:
            return False, "Cet identifiant est déjà utilisé.", None
        new_id = conn.insert_returning_id(
            "INSERT INTO users (username, password, role, warnings, warning_acknowledged, is_root, created_at) "
            "VALUES (?, ?, 'chercheur', 0, 1, 0, ?)",
            (u_clean, hash_password(password), datetime.now().strftime("%Y-%m-%d %H:%M")),
        )
        conn.commit()
        return True, f"Compte « {u_clean} » créé ! Créez ou rejoignez maintenant un laboratoire.", {
            "id": new_id,
            "username": u_clean,
            "role": "chercheur",
            "warnings": 0,
            "warning_acknowledged": 1,
            "is_root": False,
        }


def register_researcher(username: str, password: str, access_code: str) -> tuple[bool, str, dict[str, Any] | None]:
    """Inscription directe dans un labo via son code d'invitation (rétrocompatibilité)."""
    bucket = "register:global"
    wait_s = _check_rate_limit(bucket)
    if wait_s > 0:
        return False, f"Trop de tentatives avec un mauvais code. Réessayez dans {wait_s} s.", None

    code_clean = clean_val(access_code)
    with get_connection(sync=False) as conn:
        lab = conn.execute("SELECT * FROM labs WHERE UPPER(invite_code) = ?", (code_clean.upper(),)).fetchone()
    if not lab:
        locked = _record_auth_fail(bucket)
        if locked > 0:
            return False, f"Code Laboratoire incorrect. Inscriptions en pause ({locked} s).", None
        return False, "Code Laboratoire incorrect.", None
    if int(lab.get("registration_open") or 0) != 1:
        return False, "Les nouvelles inscriptions sont actuellement fermées pour ce laboratoire.", None

    _clear_auth_fail(bucket)
    ok, msg, new_user = register_user_account(username, password)
    if not ok or not new_user:
        return False, msg, None
    ok_j, _msg_j, _lab_d = join_lab_by_code(int(new_user["id"]), code_clean)
    if not ok_j:
        return False, "Compte créé mais impossible de rejoindre le laboratoire.", new_user
    return True, f"Bienvenue {new_user['username']} dans « {lab['name']} » !", new_user


def change_own_password(user_id: int, current_password: str, new_password: str, lab_id: int | None = None) -> tuple[bool, str]:
    if len(new_password or "") < 6:
        return False, "Le nouveau mot de passe doit contenir au moins 6 caractères."
    with get_connection(sync=True) as conn:
        row = conn.execute("SELECT id, username, password, role FROM users WHERE id = ?", (int(user_id),)).fetchone()
        if not row:
            return False, "Compte introuvable."
        if not verify_password(current_password or "", str(row["password"])):
            return False, "Votre mot de passe actuel est incorrect."
        conn.execute("UPDATE users SET password = ? WHERE id = ?", (hash_password(new_password), int(user_id)))
        if lab_id is not None:
            _log_activity_conn(conn, str(row["username"]), "COMPTE", "Mot de passe modifié", "Changement autonome", lab_id=lab_id)
        conn.commit()
        return True, "Votre mot de passe a été mis à jour avec succès."


def get_user_by_username(username: str) -> dict[str, Any] | None:
    if not clean_val(username):
        return None
    with get_connection(sync=False) as conn:
        row = conn.execute(
            "SELECT id, username, role, warnings, warning_acknowledged, is_root FROM users WHERE LOWER(username) = ?",
            (clean_val(username).lower(),),
        ).fetchone()
        return _row_to_user_dict(row) if row else None


def acknowledge_user_warnings(username: str, lab_id: int | None = None):
    with get_connection(sync=True) as conn:
        conn.execute("UPDATE users SET warning_acknowledged = 1 WHERE LOWER(username) = ?", (clean_val(username).lower(),))
        urow = conn.execute("SELECT id FROM users WHERE LOWER(username) = ?", (clean_val(username).lower(),)).fetchone()
        if urow:
            lid = _resolve_lab_id(conn, lab_id)
            conn.execute(
                "UPDATE lab_memberships SET warning_acknowledged = 1 WHERE lab_id = ? AND user_id = ?",
                (lid, int(urow["id"])),
            )
        conn.commit()


def get_all_users(lab_id: int | None = None) -> list[dict[str, Any]]:
    with get_connection(sync=False) as conn:
        lid = _resolve_lab_id(conn, lab_id)
    return get_lab_members(lid)


def create_user(
    username: str,
    password: str,
    role: str = "chercheur",
    actor_username: str = "superadmin",
    lab_id: int | None = None,
) -> bool:
    u_clean = clean_val(username)
    if not u_clean or not password:
        return False
    lab_role = LEGACY_TO_LAB_ROLE.get(clean_val(role).lower(), "member")
    legacy_role = LAB_ROLE_TO_LEGACY.get(lab_role, "chercheur")
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")
    try:
        with get_connection(sync=True) as conn:
            lid = _resolve_lab_id(conn, lab_id)
            uid = conn.insert_returning_id(
                "INSERT INTO users (username, password, role, warnings, warning_acknowledged, is_root, created_at) "
                "VALUES (?, ?, ?, 0, 1, 0, ?)",
                (u_clean, hash_password(password), legacy_role, now_s),
            )
            conn.execute(
                "INSERT INTO lab_memberships (lab_id, user_id, role, warnings, warning_acknowledged, joined_at) "
                "VALUES (?, ?, ?, 0, 1, ?)",
                (lid, uid, lab_role, now_s),
            )
            _log_activity_conn(conn, actor_username, "ADMIN", f"Création compte : {u_clean}", f"Rôle attribué : {lab_role}", lab_id=lid)
            conn.commit()
            return True
    except Exception as exc:
        if _is_integrity_error(exc):
            return False
        raise


def update_user_account(
    target_user_id: int,
    new_username: str,
    new_password: str,
    new_role: str,
    confirm_super_pwd: str = "",
    actor_username: str = "superadmin",
    actor_is_root: bool = False,
    lab_id: int | None = None,
) -> tuple[bool, str]:
    lab_role = LEGACY_TO_LAB_ROLE.get(clean_val(new_role).lower(), "member")
    legacy_role = LAB_ROLE_TO_LEGACY.get(lab_role, "chercheur")
    with get_connection(sync=True) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        target = conn.execute("SELECT * FROM users WHERE id = ?", (int(target_user_id),)).fetchone()
        if not target:
            return False, "Compte introuvable."
        mem = conn.execute(
            "SELECT role FROM lab_memberships WHERE lab_id = ? AND user_id = ?",
            (lid, int(target_user_id)),
        ).fetchone()
        cur_lab_role = str(mem["role"]) if mem else "member"

        if cur_lab_role == "owner" and lab_role != "owner":
            owners_cnt = _safe_count(
                conn,
                "SELECT COUNT(*) AS cnt FROM lab_memberships WHERE lab_id = ? AND role = 'owner'",
                (lid,),
            )
            if owners_cnt <= 1:
                return False, "Impossible de rétrograder le dernier Fondateur du laboratoire."

        final_user = clean_val(new_username) or str(target["username"])
        final_pwd = hash_password(new_password) if new_password else str(target["password"])
        try:
            conn.execute(
                "UPDATE users SET username = ?, password = ?, role = ? WHERE id = ?",
                (final_user, final_pwd, legacy_role, int(target_user_id)),
            )
        except Exception as exc:
            if _is_integrity_error(exc):
                return False, "Cet identifiant est déjà utilisé."
            raise

        conn.execute(
            "UPDATE lab_memberships SET role = ? WHERE lab_id = ? AND user_id = ?",
            (lab_role, lid, int(target_user_id)),
        )
        details_txt = f"Compte {target['username']} ({cur_lab_role}) -> {final_user} ({lab_role})"
        conn.execute(
            "INSERT INTO admin_audit_logs (lab_id, timestamp, admin_username, action_type, product_name, full_details, payload_json, reverted) "
            "VALUES (?, ?, ?, 'COMPTE_MODIF', ?, ?, '', 1)",
            (lid, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), actor_username, final_user, details_txt),
        )
        _log_activity_conn(conn, actor_username, "ADMIN", f"Compte modifié : {final_user}", details_txt, lab_id=lid)
        conn.commit()
        return True, f"Compte « {final_user} » mis à jour ({lab_role})."


def delete_user_account(
    target_user_id: int,
    confirm_super_pwd: str = "",
    actor_username: str = "superadmin",
    actor_is_root: bool = False,
    lab_id: int | None = None,
) -> tuple[bool, str]:
    with get_connection(sync=False) as conn:
        lid = _resolve_lab_id(conn, lab_id)
    return remove_lab_member(lid, target_user_id, actor_username=actor_username)


def request_password_reset(username: str) -> tuple[bool, str]:
    u = clean_val(username)
    if not u:
        return False, "Saisissez votre identifiant."
    with get_connection(sync=True) as conn:
        row = conn.execute("SELECT id, username FROM users WHERE LOWER(username) = ?", (u.lower(),)).fetchone()
        if not row:
            return False, "Aucun compte trouvé avec cet identifiant."
        real_u = str(row["username"])
        mem = conn.execute("SELECT lab_id FROM lab_memberships WHERE user_id = ? ORDER BY id ASC LIMIT 1", (int(row["id"]),)).fetchone()
        lid = int(mem["lab_id"]) if mem else _resolve_lab_id(conn, None)
        existing = conn.execute(
            "SELECT id FROM password_resets WHERE lab_id = ? AND LOWER(username) = ? AND status = 'pending'",
            (lid, real_u.lower()),
        ).fetchone()
        if existing:
            return True, "Une demande est déjà en attente auprès du responsable du laboratoire."
        conn.execute(
            "INSERT INTO password_resets (lab_id, username, requested_at, status) VALUES (?, ?, ?, 'pending')",
            (lid, real_u, datetime.now().strftime("%Y-%m-%d %H:%M")),
        )
        _log_activity_conn(conn, real_u, "COMPTE", "Demande de réinitialisation MDP", "Transmise au responsable", lab_id=lid)
        conn.commit()
        return True, "Demande transmise au responsable de votre laboratoire."


def get_pending_password_resets(lab_id: int | None = None) -> list[dict[str, Any]]:
    with get_connection(sync=False) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        return conn.execute(
            "SELECT * FROM password_resets WHERE lab_id = ? AND status = 'pending' ORDER BY id DESC",
            (lid,),
        ).fetchall()


def resolve_password_reset(
    reset_id: int,
    new_password: str,
    superadmin_username: str,
    lab_id: int | None = None,
) -> tuple[bool, str]:
    if not new_password or len(new_password.strip()) < 6:
        return False, "Le nouveau mot de passe doit faire au moins 6 caractères."
    with get_connection(sync=True) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        req = conn.execute("SELECT * FROM password_resets WHERE id = ? AND lab_id = ?", (int(reset_id), lid)).fetchone()
        if not req:
            return False, "Demande introuvable."
        conn.execute(
            "UPDATE users SET password = ? WHERE LOWER(username) = ?",
            (hash_password(new_password.strip()), str(req["username"]).lower()),
        )
        conn.execute("UPDATE password_resets SET status = 'resolved' WHERE id = ? AND lab_id = ?", (int(reset_id), lid))
        conn.execute(
            "INSERT INTO admin_audit_logs (lab_id, timestamp, admin_username, action_type, product_name, full_details, payload_json, reverted) "
            "VALUES (?, ?, ?, 'RESET_MDP', ?, ?, '', 1)",
            (lid, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), superadmin_username, req["username"], "Réinitialisation du mot de passe suite à demande utilisateur"),
        )
        _log_activity_conn(conn, superadmin_username, "ADMIN", f"MDP réinitialisé : {req['username']}", "Suite à demande de récupération", lab_id=lid)
        conn.commit()
        return True, f"Nouveau mot de passe défini pour « {req['username']} »."


def dismiss_password_reset(reset_id: int, lab_id: int | None = None):
    with get_connection(sync=True) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        conn.execute("UPDATE password_resets SET status = 'dismissed' WHERE id = ? AND lab_id = ?", (int(reset_id), lid))
        conn.commit()


# ------------------------------------------------------------------
# MODÉRATION, ÉDITION CATALOGUE, AUDIT & VETO (ISOLÉS PAR LAB_ID)
# ------------------------------------------------------------------
def _row_to_snapshot(row_dict: dict[str, Any]) -> dict[str, str]:
    return {c: clean_val(row_dict.get(c)) for c in BASE_COLS}


def get_audit_logs(limit: int = 80, lab_id: int | None = None) -> list[dict[str, Any]]:
    with get_connection(sync=False) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        return conn.execute(
            "SELECT * FROM admin_audit_logs WHERE lab_id = ? ORDER BY id DESC LIMIT ?",
            (lid, int(limit)),
        ).fetchall()


def get_pending_syntheses(lab_id: int | None = None) -> list[dict[str, Any]]:
    with get_connection(sync=False) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        return conn.execute(
            "SELECT * FROM syntheses_pending WHERE lab_id = ? ORDER BY id DESC",
            (lid,),
        ).fetchall()


def approve_pending_synthese(pending_id: int, admin_username: str, lab_id: int | None = None) -> str:
    cols_str = ", ".join([f'"{c}"' for c in BASE_COLS])
    with get_connection(sync=True) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        row = conn.execute(
            "SELECT * FROM syntheses_pending WHERE id = ? AND lab_id = ?",
            (int(pending_id), lid),
        ).fetchone()
        if not row:
            return ""
        snap = _row_to_snapshot(row)
        smi = clean_val(row.get("SMILES"))
        prod = snap["Produit final"] or "Sans nom"
        vals = [lid] + [snap[c] for c in BASE_COLS] + [smi]
        new_id = conn.insert_returning_id(
            f'INSERT INTO syntheses (lab_id, {cols_str}, "SMILES") VALUES ({", ".join(["?"] * len(vals))})',
            tuple(vals),
        )
        conn.execute("DELETE FROM syntheses_pending WHERE id = ? AND lab_id = ?", (int(pending_id), lid))
        sync_inventory_with_syntheses(conn, lab_id=lid)
        payload = json.dumps({"synth_id": new_id, "snapshot": snap, "smiles": smi}, ensure_ascii=False)
        conn.execute(
            "INSERT INTO admin_audit_logs (lab_id, timestamp, admin_username, action_type, product_name, full_details, payload_json, reverted) "
            "VALUES (?, ?, ?, 'VALIDATION', ?, ?, ?, 0)",
            (lid, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), admin_username, prod, f"Validation fiche proposée #{pending_id} (CAS: {snap['Numéro CAS']})", payload),
        )
        _log_activity_conn(conn, admin_username, "CATALOGUE", f"Fiche validée : {prod}", f"Proposition #{pending_id} publiée", lab_id=lid)
        conn.commit()
        return prod


def reject_pending_synthese(pending_id: int, admin_username: str, lab_id: int | None = None) -> str:
    with get_connection(sync=True) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        row = conn.execute(
            "SELECT * FROM syntheses_pending WHERE id = ? AND lab_id = ?",
            (int(pending_id), lid),
        ).fetchone()
        if not row:
            return ""
        snap = _row_to_snapshot(row)
        smi = clean_val(row.get("SMILES"))
        prod = snap["Produit final"] or f"#{pending_id}"
        conn.execute("DELETE FROM syntheses_pending WHERE id = ? AND lab_id = ?", (int(pending_id), lid))
        payload = json.dumps({"snapshot": snap, "smiles": smi}, ensure_ascii=False)
        conn.execute(
            "INSERT INTO admin_audit_logs (lab_id, timestamp, admin_username, action_type, product_name, full_details, payload_json, reverted) "
            "VALUES (?, ?, ?, 'REJET', ?, ?, ?, 0)",
            (lid, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), admin_username, prod, f"Rejet de la proposition #{pending_id}", payload),
        )
        _log_activity_conn(conn, admin_username, "CATALOGUE", f"Proposition rejetée : {prod}", f"Proposition #{pending_id}", lab_id=lid)
        conn.commit()
        return prod


def update_synthese_by_id(
    synth_id: int,
    new_data: dict[str, Any],
    admin_username: str,
    lab_id: int | None = None,
) -> str:
    with get_connection(sync=True) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        row = conn.execute("SELECT * FROM syntheses WHERE id = ? AND lab_id = ?", (int(synth_id), lid)).fetchone()
        if not row:
            return ""
        before_snap = _row_to_snapshot(row)
        after_snap = {c: clean_val(new_data.get(c, before_snap[c])) for c in BASE_COLS}
        smi_val = clean_val(new_data.get("SMILES", row.get("SMILES")))
        set_sql = ", ".join([f'"{c}" = ?' for c in BASE_COLS]) + ', "SMILES" = ?'
        vals = [after_snap[c] for c in BASE_COLS] + [smi_val, int(synth_id), lid]
        conn.execute(f"UPDATE syntheses SET {set_sql} WHERE id = ? AND lab_id = ?", tuple(vals))
        sync_inventory_with_syntheses(conn, lab_id=lid)
        changed_cols = [c for c in BASE_COLS if before_snap[c] != after_snap[c]]
        details = f"Champs modifiés : {', '.join(changed_cols) if changed_cols else 'aucun'}"
        payload = json.dumps({"synth_id": int(synth_id), "before": before_snap, "after": after_snap}, ensure_ascii=False)
        conn.execute(
            "INSERT INTO admin_audit_logs (lab_id, timestamp, admin_username, action_type, product_name, full_details, payload_json, reverted) "
            "VALUES (?, ?, ?, 'MODIFICATION', ?, ?, ?, 0)",
            (lid, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), admin_username, after_snap["Produit final"] or f"#{synth_id}", details, payload),
        )
        _log_activity_conn(conn, admin_username, "CATALOGUE", f"Fiche modifiée : {after_snap['Produit final']}", details, lab_id=lid)
        conn.commit()
        return after_snap["Produit final"]


def delete_synthese_by_id(synth_id: int, admin_username: str, lab_id: int | None = None) -> str:
    with get_connection(sync=True) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        row = conn.execute("SELECT * FROM syntheses WHERE id = ? AND lab_id = ?", (int(synth_id), lid)).fetchone()
        if not row:
            return ""
        snap = _row_to_snapshot(row)
        smi = clean_val(row.get("SMILES"))
        prod = snap["Produit final"] or f"#{synth_id}"
        conn.execute("DELETE FROM syntheses WHERE id = ? AND lab_id = ?", (int(synth_id), lid))
        payload = json.dumps({"snapshot": snap, "smiles": smi}, ensure_ascii=False)
        conn.execute(
            "INSERT INTO admin_audit_logs (lab_id, timestamp, admin_username, action_type, product_name, full_details, payload_json, reverted) "
            "VALUES (?, ?, ?, 'SUPPRESSION', ?, ?, ?, 0)",
            (lid, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), admin_username, prod, f"Suppression de la fiche #{synth_id} du catalogue", payload),
        )
        _log_activity_conn(conn, admin_username, "CATALOGUE", f"Fiche supprimée : {prod}", f"Fiche #{synth_id}", lab_id=lid)
        conn.commit()
        return prod


def veto_audit_action(
    log_id: int,
    superadmin_username: str,
    send_warning: bool = False,
    lab_id: int | None = None,
) -> tuple[bool, str]:
    cols_str = ", ".join([f'"{c}"' for c in BASE_COLS])
    with get_connection(sync=True) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        log = conn.execute("SELECT * FROM admin_audit_logs WHERE id = ? AND lab_id = ?", (int(log_id), lid)).fetchone()
        if not log:
            return False, "Entrée d'audit introuvable."
        if int(log.get("reverted") or 0) == 1:
            return False, "Cette décision a déjà été annulée."
        raw_payload = clean_val(log.get("payload_json"))
        if not raw_payload:
            return False, "Ancienne entrée sans instantané de sauvegarde (non réversible automatiquement)."

        data = json.loads(raw_payload)
        act = clean_val(log.get("action_type")).upper()
        prod = clean_val(log.get("product_name"))
        smi = clean_val(data.get("smiles"))

        if act == "VALIDATION":
            snap = data.get("snapshot", {})
            sid = data.get("synth_id")
            if sid:
                conn.execute("DELETE FROM syntheses WHERE id = ? AND lab_id = ?", (int(sid), lid))
            else:
                conn.execute('DELETE FROM syntheses WHERE "Produit final" = ? AND lab_id = ?', (prod, lid))
            vals = [lid] + [snap.get(c, "") for c in BASE_COLS] + [smi]
            conn.execute(f'INSERT INTO syntheses_pending (lab_id, {cols_str}, "SMILES") VALUES ({", ".join(["?"] * len(vals))})', tuple(vals))
            msg = f"Veto appliqué : « {prod} » retirée du catalogue et replacée en modération."

        elif act == "REJET":
            snap = data.get("snapshot", {})
            vals = [lid] + [snap.get(c, "") for c in BASE_COLS] + [smi]
            conn.execute(f'INSERT INTO syntheses_pending (lab_id, {cols_str}, "SMILES") VALUES ({", ".join(["?"] * len(vals))})', tuple(vals))
            msg = f"Veto appliqué : la proposition rejetée « {prod} » a été restaurée en modération."

        elif act == "SUPPRESSION":
            snap = data.get("snapshot", {})
            vals = [lid] + [snap.get(c, "") for c in BASE_COLS] + [smi]
            conn.execute(f'INSERT INTO syntheses (lab_id, {cols_str}, "SMILES") VALUES ({", ".join(["?"] * len(vals))})', tuple(vals))
            sync_inventory_with_syntheses(conn, lab_id=lid)
            msg = f"Veto appliqué : la fiche supprimée « {prod} » a été restaurée dans le catalogue."

        elif act == "MODIFICATION":
            before = data.get("before", {})
            sid = data.get("synth_id")
            set_sql = ", ".join([f'"{c}" = ?' for c in BASE_COLS])
            vals = [before.get(c, "") for c in BASE_COLS]
            if sid:
                conn.execute(f"UPDATE syntheses SET {set_sql} WHERE id = ? AND lab_id = ?", tuple(vals + [int(sid), lid]))
            else:
                conn.execute(f'UPDATE syntheses SET {set_sql} WHERE "Produit final" = ? AND lab_id = ?', tuple(vals + [prod, lid]))
            msg = f"Veto appliqué : les modifications sur « {prod} » ont été annulées."
        else:
            return False, f"Action « {act} » non réversible."

        conn.execute("UPDATE admin_audit_logs SET reverted = 1 WHERE id = ? AND lab_id = ?", (int(log_id), lid))

        warn_note = ""
        target_admin = clean_val(log.get("admin_username"))
        if send_warning and target_admin and target_admin.lower() != superadmin_username.lower():
            urow = conn.execute("SELECT id FROM users WHERE LOWER(username) = ?", (target_admin.lower(),)).fetchone()
            if urow:
                conn.execute(
                    "UPDATE lab_memberships SET warnings = COALESCE(warnings, 0) + 1, warning_acknowledged = 0 "
                    "WHERE lab_id = ? AND user_id = ?",
                    (lid, int(urow["id"])),
                )
            conn.execute(
                "UPDATE users SET warnings = COALESCE(warnings, 0) + 1, warning_acknowledged = 0 WHERE LOWER(username) = ?",
                (target_admin.lower(),),
            )
            warn_note = f" (+ avertissement envoyé à {target_admin})"

        conn.execute(
            "INSERT INTO admin_audit_logs (lab_id, timestamp, admin_username, action_type, product_name, full_details, payload_json, reverted) "
            "VALUES (?, ?, ?, 'VETO', ?, ?, '', 1)",
            (lid, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), superadmin_username, prod, f"Annulation de {act} #{log_id} ({target_admin}){warn_note}"),
        )
        _log_activity_conn(conn, superadmin_username, "ADMIN", f"Veto appliqué sur {prod}", f"Annulation de {act} #{log_id}{warn_note}", lab_id=lid)
        conn.commit()
        return True, msg + warn_note


def get_stock_alerts(unread_only: bool = False, lab_id: int | None = None) -> list[dict[str, Any]]:
    with get_connection(sync=False) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        if unread_only:
            return conn.execute(
                "SELECT * FROM stock_alerts WHERE lab_id = ? AND is_read = 0 ORDER BY id DESC",
                (lid,),
            ).fetchall()
        return conn.execute(
            "SELECT * FROM stock_alerts WHERE lab_id = ? ORDER BY id DESC LIMIT 60",
            (lid,),
        ).fetchall()


def mark_all_alerts_read(lab_id: int | None = None):
    with get_connection(sync=True) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        conn.execute("UPDATE stock_alerts SET is_read = 1 WHERE lab_id = ? AND is_read = 0", (lid,))
        conn.commit()


def get_zero_result_searches(limit: int = 30, lab_id: int | None = None) -> list[dict[str, Any]]:
    with get_connection(sync=False) as conn:
        lid = _resolve_lab_id(conn, lab_id)
        return conn.execute(
            "SELECT timestamp, query_text, filter_reaction, filter_reactif FROM search_logs "
            "WHERE lab_id = ? AND results_count = 0 AND TRIM(COALESCE(query_text, '')) != '' ORDER BY id DESC LIMIT ?",
            (lid, int(limit)),
        ).fetchall()