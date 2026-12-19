"""Capa de base de datos para Appi eléctrico SPCR v2.

En producción (cuando existe DATABASE_URL o entorno de producción) usa
exclusivamente PostgreSQL vía psycopg. En desarrollo local / pruebas sin
DATABASE_URL usa SQLite local.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from werkzeug.security import check_password_hash, generate_password_hash


def is_production() -> bool:
    """Indica si la aplicación corre en entorno de producción."""
    return bool(
        os.environ.get("RAILWAY_ENVIRONMENT")
        or os.environ.get("RAILWAY_PROJECT_ID")
        or os.environ.get("NODE_ENV") == "production"
        or os.environ.get("FLASK_ENV") == "production"
        or os.environ.get("APP_ENV") == "production"
    )


def get_database_url() -> str:
    """Obtiene y normaliza DATABASE_URL para psycopg."""
    url = (os.environ.get("DATABASE_URL") or "").strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    return url


def use_postgres() -> bool:
    """Devuelve True si debe usarse PostgreSQL (DATABASE_URL o producción)."""
    if get_database_url():
        return True
    if is_production():
        raise RuntimeError(
            "DATABASE_URL es obligatorio en producción (no se permite SQLite local)."
        )
    return False


def _sqlite_path() -> str:
    env_path = (os.environ.get("SPCR_SQLITE_PATH") or "").strip()
    if env_path:
        return env_path
    return str(Path(__file__).resolve().parent / "spcr_local.db")


@contextmanager
def get_connection():
    """Entrega una conexión a PostgreSQL o SQLite según el entorno."""
    if use_postgres():
        import psycopg
        from psycopg.rows import dict_row

        conn = psycopg.connect(get_database_url(), row_factory=dict_row)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    else:
        conn = sqlite3.connect(_sqlite_path())
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def _ph() -> str:
    return "%s" if use_postgres() else "?"


def init_db() -> None:
    """Inicializa el esquema de usuarios y siembra ADMIN_EMAIL si está definido."""
    pg = use_postgres()
    with get_connection() as conn:
        cur = conn.cursor()
        if pg:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'user',
                    created_at TEXT NOT NULL
                )
                """
            )
        else:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT UNIQUE NOT NULL,
                    name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'user',
                    created_at TEXT NOT NULL
                )
                """
            )

    admin_email = (os.environ.get("ADMIN_EMAIL") or "").strip().lower()
    admin_password = os.environ.get("ADMIN_PASSWORD") or ""
    admin_name = (os.environ.get("ADMIN_NAME") or "Administrador").strip()
    if admin_email and admin_password:
        existing = get_user_by_email(admin_email)
        if not existing:
            create_user(admin_email, admin_name, admin_password, role="admin")


def _row_to_user(row: Any) -> dict[str, Any] | None:
    if not row:
        return None
    return {
        "id": row["id"],
        "email": row["email"],
        "name": row["name"],
        "role": row["role"],
        "created_at": row["created_at"],
    }


def count_users() -> int:
    """Devuelve la cantidad de usuarios registrados."""
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) AS total FROM users")
        row = cur.fetchone()
        if not row:
            return 0
        return int(row["total"])


def get_user_by_email(email: str) -> dict[str, Any] | None:
    """Busca un usuario por correo electrónico (sin exponer password_hash)."""
    clean = (email or "").strip().lower()
    if not clean:
        return None
    p = _ph()
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            f"SELECT id, email, name, role, created_at FROM users WHERE email = {p}",
            (clean,),
        )
        return _row_to_user(cur.fetchone())


def get_user_by_id(user_id: int) -> dict[str, Any] | None:
    """Busca un usuario por ID."""
    p = _ph()
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            f"SELECT id, email, name, role, created_at FROM users WHERE id = {p}",
            (user_id,),
        )
        return _row_to_user(cur.fetchone())


def create_user(
    email: str, name: str, password: str, role: str = "user"
) -> dict[str, Any]:
    """Crea un usuario nuevo con contraseña hasheada."""
    clean_email = (email or "").strip().lower()
    clean_name = (name or "").strip() or clean_email.split("@")[0]
    if not clean_email or "@" not in clean_email:
        raise ValueError("Ingrese un correo electrónico válido.")
    if len(password or "") < 6:
        raise ValueError("La contraseña debe tener al menos 6 caracteres.")
    if get_user_by_email(clean_email):
        raise ValueError("Ya existe una cuenta registrada con ese correo.")

    pw_hash = generate_password_hash(password)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    p = _ph()
    with get_connection() as conn:
        cur = conn.cursor()
        if use_postgres():
            cur.execute(
                f"""
                INSERT INTO users (email, name, password_hash, role, created_at)
                VALUES ({p}, {p}, {p}, {p}, {p})
                RETURNING id, email, name, role, created_at
                """,
                (clean_email, clean_name, pw_hash, role, now),
            )
            return _row_to_user(cur.fetchone())  # type: ignore[return-value]
        cur.execute(
            f"""
            INSERT INTO users (email, name, password_hash, role, created_at)
            VALUES ({p}, {p}, {p}, {p}, {p})
            """,
            (clean_email, clean_name, pw_hash, role, now),
        )
        user_id = cur.lastrowid
    return get_user_by_id(int(user_id))  # type: ignore[return-value]


def authenticate_user(email: str, password: str) -> dict[str, Any] | None:
    """Valida credenciales y devuelve el usuario si son correctas."""
    clean_email = (email or "").strip().lower()
    if not clean_email or not password:
        return None
    p = _ph()
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            f"SELECT id, email, name, password_hash, role, created_at FROM users WHERE email = {p}",
            (clean_email,),
        )
        row = cur.fetchone()
    if not row or not check_password_hash(row["password_hash"], password):
        return None
    return _row_to_user(row)
