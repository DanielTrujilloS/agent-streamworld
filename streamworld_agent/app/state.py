"""
state.py — Estado persistente (SQLite; cambiar a Postgres en prod).

Almacena conversaciones, clientes y pagos en SQLite usando aiosqlite
directamente (sin ORM pesado). En producción se puede migrar a
PostgreSQL cambiando DATABASE_URL y el driver.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import aiosqlite

from app.config import get_settings

_settings = get_settings()

# Extraer path del SQLite desde el DATABASE_URL
_DB_PATH: str = _settings.database_url.replace("sqlite+aiosqlite:///", "").replace(
    "sqlite:///", ""
)


# ────────────────────────────────────────────────────────────────
# Inicialización del esquema
# ────────────────────────────────────────────────────────────────

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS conversaciones (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    telefono        TEXT    NOT NULL,
    rol             TEXT    NOT NULL CHECK(rol IN ('user','assistant','system','tool')),
    contenido       TEXT    NOT NULL,
    tool_call_id    TEXT,
    nombre_tool     TEXT,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_conv_telefono ON conversaciones(telefono);

CREATE TABLE IF NOT EXISTS clientes (
    telefono        TEXT    PRIMARY KEY,
    nombre          TEXT,
    plan            TEXT,
    estado          TEXT    NOT NULL DEFAULT 'activo',
    fecha_inicio    TEXT,
    fecha_vencimiento TEXT,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS pagos (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    telefono        TEXT    NOT NULL,
    monto           REAL    NOT NULL,
    metodo          TEXT    NOT NULL,
    referencia      TEXT,
    estado          TEXT    NOT NULL DEFAULT 'pendiente',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_pagos_telefono ON pagos(telefono);
"""


async def init_db() -> None:
    """Crea las tablas si no existen."""
    Path(_DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(_DB_PATH) as db:
        await db.executescript(_SCHEMA_SQL)
        await db.commit()


def init_db_sync() -> None:
    """Versión síncrona para scripts de prueba."""
    Path(_DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(_DB_PATH) as conn:
        conn.executescript(_SCHEMA_SQL)
        conn.commit()


# ────────────────────────────────────────────────────────────────
# Historial de conversación
# ────────────────────────────────────────────────────────────────

async def guardar_mensaje(
    telefono: str,
    rol: str,
    contenido: str,
    tool_call_id: str | None = None,
    nombre_tool: str | None = None,
) -> None:
    """Persiste un mensaje en el historial de la conversación."""
    async with aiosqlite.connect(_DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO conversaciones (telefono, rol, contenido, tool_call_id, nombre_tool)
            VALUES (?, ?, ?, ?, ?)
            """,
            (telefono, rol, contenido, tool_call_id, nombre_tool),
        )
        await db.commit()


async def obtener_historial(telefono: str, limite: int = 20) -> list[dict[str, Any]]:
    """Devuelve los últimos N mensajes del historial en formato OpenAI."""
    async with aiosqlite.connect(_DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """
            SELECT rol, contenido, tool_call_id, nombre_tool
            FROM conversaciones
            WHERE telefono = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (telefono, limite),
        )
        rows = await cursor.fetchall()

    # Invertir para orden cronológico
    mensajes: list[dict[str, Any]] = []
    for row in reversed(rows):
        msg: dict[str, Any] = {"role": row["rol"], "content": row["contenido"]}
        if row["tool_call_id"]:
            msg["tool_call_id"] = row["tool_call_id"]
        if row["nombre_tool"]:
            msg["name"] = row["nombre_tool"]
        mensajes.append(msg)

    return mensajes


# ────────────────────────────────────────────────────────────────
# Clientes
# ────────────────────────────────────────────────────────────────

async def upsert_cliente(
    telefono: str,
    nombre: str | None = None,
    plan: str | None = None,
    estado: str = "activo",
    fecha_inicio: str | None = None,
    fecha_vencimiento: str | None = None,
) -> None:
    """Crea o actualiza un cliente."""
    now = datetime.now(timezone.utc).isoformat()
    async with aiosqlite.connect(_DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO clientes (telefono, nombre, plan, estado, fecha_inicio, fecha_vencimiento, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(telefono) DO UPDATE SET
                nombre = COALESCE(excluded.nombre, clientes.nombre),
                plan = COALESCE(excluded.plan, clientes.plan),
                estado = excluded.estado,
                fecha_inicio = COALESCE(excluded.fecha_inicio, clientes.fecha_inicio),
                fecha_vencimiento = COALESCE(excluded.fecha_vencimiento, clientes.fecha_vencimiento),
                updated_at = excluded.updated_at
            """,
            (telefono, nombre, plan, estado, fecha_inicio, fecha_vencimiento, now),
        )
        await db.commit()


async def obtener_cliente(telefono: str) -> dict[str, Any] | None:
    """Devuelve los datos de un cliente o None si no existe."""
    async with aiosqlite.connect(_DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM clientes WHERE telefono = ?", (telefono,)
        )
        row = await cursor.fetchone()
        return dict(row) if row else None


# ────────────────────────────────────────────────────────────────
# Pagos
# ────────────────────────────────────────────────────────────────

async def registrar_pago_db(
    telefono: str,
    monto: float,
    metodo: str,
    referencia: str | None = None,
) -> int:
    """Inserta un pago y devuelve el id generado."""
    async with aiosqlite.connect(_DB_PATH) as db:
        cursor = await db.execute(
            """
            INSERT INTO pagos (telefono, monto, metodo, referencia)
            VALUES (?, ?, ?, ?)
            """,
            (telefono, monto, metodo, referencia),
        )
        await db.commit()
        return cursor.lastrowid  # type: ignore[return-value]


async def obtener_pagos(telefono: str, limite: int = 5) -> list[dict[str, Any]]:
    """Devuelve los pagos recientes de un cliente."""
    async with aiosqlite.connect(_DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """
            SELECT * FROM pagos
            WHERE telefono = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (telefono, limite),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]
