"""
tools.py — Implementación de tools + STUBS de panel y pago.

Cada función recibe los parámetros definidos en schemas.py
y devuelve un string JSON que el LLM puede interpretar.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from app.knowledge import kb
from app.state import (
    obtener_cliente,
    obtener_pagos,
    registrar_pago_db,
    upsert_cliente,
)


# ────────────────────────────────────────────────────────────────
# Catálogo de planes (hardcoded — mover a BD en producción)
# ────────────────────────────────────────────────────────────────

PLANES = {
    "basico": {"nombre": "Básico", "precio": 99, "pantallas": 1, "calidad": "HD"},
    "estandar": {"nombre": "Estándar", "precio": 149, "pantallas": 2, "calidad": "Full HD"},
    "premium": {"nombre": "Premium", "precio": 199, "pantallas": 3, "calidad": "4K + HDR"},
    "familiar": {"nombre": "Familiar", "precio": 249, "pantallas": 5, "calidad": "4K + HDR"},
}


# ────────────────────────────────────────────────────────────────
# Implementaciones
# ────────────────────────────────────────────────────────────────

async def consultar_planes(**_kwargs: Any) -> str:
    """Devuelve la lista de planes disponibles."""
    return json.dumps({"planes": list(PLANES.values())}, ensure_ascii=False)


async def crear_prueba_gratuita(telefono: str, **_kwargs: Any) -> str:
    """Activa una prueba gratuita de 3 días."""
    now = datetime.now(timezone.utc)
    await upsert_cliente(
        telefono=telefono,
        plan="prueba",
        estado="prueba_gratuita",
        fecha_inicio=now.isoformat(),
        fecha_vencimiento=(now + timedelta(days=3)).isoformat(),
    )
    return json.dumps(
        {
            "ok": True,
            "mensaje": (
                f"✅ Prueba gratuita activada para {telefono}. "
                f"Tienes acceso hasta el {(now + timedelta(days=3)).strftime('%d/%m/%Y')}."
            ),
        },
        ensure_ascii=False,
    )


async def crear_panel(
    telefono: str, plan: str, nombre: str | None = None, **_kwargs: Any
) -> str:
    """
    STUB: Crea un panel de usuario.
    En producción, aquí se llamaría a la API del panel IPTV real.
    """
    now = datetime.now(timezone.utc)
    await upsert_cliente(
        telefono=telefono,
        nombre=nombre,
        plan=plan,
        estado="activo",
        fecha_inicio=now.isoformat(),
        fecha_vencimiento=(now + timedelta(days=30)).isoformat(),
    )

    # Credenciales ficticias (STUB)
    return json.dumps(
        {
            "ok": True,
            "mensaje": "Panel creado exitosamente (STUB).",
            "credenciales": {
                "usuario": f"sw_{telefono[-4:]}",
                "password": "temp1234",
                "url_panel": "https://panel.streamworld.tv",
            },
        },
        ensure_ascii=False,
    )


async def registrar_pago(
    telefono: str,
    monto: float,
    metodo: str,
    referencia: str | None = None,
    **_kwargs: Any,
) -> str:
    """
    STUB: Registra un pago.
    En producción, aquí se validaría contra la pasarela de pago.
    """
    pago_id = await registrar_pago_db(
        telefono=telefono,
        monto=monto,
        metodo=metodo,
        referencia=referencia,
    )
    return json.dumps(
        {
            "ok": True,
            "pago_id": pago_id,
            "mensaje": (
                f"💳 Pago de ${monto:.2f} MXN registrado "
                f"(método: {metodo}, ref: {referencia or 'N/A'}) — STUB."
            ),
        },
        ensure_ascii=False,
    )


async def consultar_estado_cuenta(telefono: str, **_kwargs: Any) -> str:
    """Consulta el estado de cuenta del cliente."""
    cliente = await obtener_cliente(telefono)
    if not cliente:
        return json.dumps(
            {"ok": False, "mensaje": "No se encontró una cuenta asociada a este número."},
            ensure_ascii=False,
        )

    pagos = await obtener_pagos(telefono, limite=3)
    return json.dumps(
        {
            "ok": True,
            "cliente": {
                "plan": cliente.get("plan"),
                "estado": cliente.get("estado"),
                "fecha_vencimiento": cliente.get("fecha_vencimiento"),
            },
            "pagos_recientes": pagos,
        },
        ensure_ascii=False,
    )


async def buscar_conocimiento(consulta: str, **_kwargs: Any) -> str:
    """Busca en la base de conocimiento."""
    resultados = kb.search(consulta, top_k=3)
    if not resultados:
        return json.dumps(
            {"ok": False, "mensaje": "No se encontró información relevante."},
            ensure_ascii=False,
        )
    return json.dumps({"ok": True, "resultados": resultados}, ensure_ascii=False)


async def escalar_a_humano(
    telefono: str, motivo: str, **_kwargs: Any
) -> str:
    """Escala la conversación a un agente humano."""
    # En producción: notificar a un equipo de soporte real.
    return json.dumps(
        {
            "ok": True,
            "mensaje": (
                f"🙋 Conversación escalada a un agente humano.\n"
                f"Motivo: {motivo}\n"
                f"Un agente se pondrá en contacto contigo pronto."
            ),
        },
        ensure_ascii=False,
    )


# ────────────────────────────────────────────────────────────────
# Registro: mapeo nombre → función
# ────────────────────────────────────────────────────────────────

TOOL_REGISTRY: dict[str, Any] = {
    "consultar_planes": consultar_planes,
    "crear_prueba_gratuita": crear_prueba_gratuita,
    "crear_panel": crear_panel,
    "registrar_pago": registrar_pago,
    "consultar_estado_cuenta": consultar_estado_cuenta,
    "buscar_conocimiento": buscar_conocimiento,
    "escalar_a_humano": escalar_a_humano,
}
