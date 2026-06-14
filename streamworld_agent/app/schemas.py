"""
schemas.py — Contratos JSON de las tools (fuente de verdad).

Cada tool se define con el formato function-calling de OpenAI.
Este módulo es la única fuente de verdad para los parámetros
y descripciones de cada tool disponible.
"""

from __future__ import annotations

# ────────────────────────────────────────────────────────────────
# Definición de tools en formato OpenAI function-calling
# ────────────────────────────────────────────────────────────────

TOOL_DEFINITIONS: list[dict] = [
    # ── Consulta de planes ───────────────────────────────────────
    {
        "type": "function",
        "function": {
            "name": "consultar_planes",
            "description": (
                "Devuelve la lista de planes disponibles con precio, "
                "número de pantallas y calidad de video."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    # ── Crear prueba gratuita ────────────────────────────────────
    {
        "type": "function",
        "function": {
            "name": "crear_prueba_gratuita",
            "description": (
                "Activa una prueba gratuita de 3 días para el usuario. "
                "Requiere el número de WhatsApp."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "telefono": {
                        "type": "string",
                        "description": "Número de WhatsApp del cliente (con código de país).",
                    },
                },
                "required": ["telefono"],
            },
        },
    },
    # ── Crear panel de usuario (STUB) ────────────────────────────
    {
        "type": "function",
        "function": {
            "name": "crear_panel",
            "description": (
                "Crea un panel / cuenta de usuario en la plataforma de IPTV. "
                "STUB: en producción se conectará a la API del panel real."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "telefono": {
                        "type": "string",
                        "description": "Número de WhatsApp del cliente.",
                    },
                    "nombre": {
                        "type": "string",
                        "description": "Nombre completo del cliente.",
                    },
                    "plan": {
                        "type": "string",
                        "enum": ["basico", "estandar", "premium", "familiar"],
                        "description": "Plan elegido por el cliente.",
                    },
                },
                "required": ["telefono", "plan"],
            },
        },
    },
    # ── Registrar pago (STUB) ────────────────────────────────────
    {
        "type": "function",
        "function": {
            "name": "registrar_pago",
            "description": (
                "Registra un pago realizado por el cliente. "
                "STUB: en producción se conectará a la pasarela de pago."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "telefono": {
                        "type": "string",
                        "description": "Número de WhatsApp del cliente.",
                    },
                    "monto": {
                        "type": "number",
                        "description": "Monto del pago en MXN.",
                    },
                    "metodo": {
                        "type": "string",
                        "enum": ["transferencia", "tarjeta", "oxxo", "paypal"],
                        "description": "Método de pago utilizado.",
                    },
                    "referencia": {
                        "type": "string",
                        "description": "Referencia o comprobante del pago.",
                    },
                },
                "required": ["telefono", "monto", "metodo"],
            },
        },
    },
    # ── Consultar estado de cuenta ───────────────────────────────
    {
        "type": "function",
        "function": {
            "name": "consultar_estado_cuenta",
            "description": (
                "Consulta el estado de la cuenta de un cliente: "
                "plan activo, fecha de vencimiento, pagos recientes."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "telefono": {
                        "type": "string",
                        "description": "Número de WhatsApp del cliente.",
                    },
                },
                "required": ["telefono"],
            },
        },
    },
    # ── Buscar en base de conocimiento ───────────────────────────
    {
        "type": "function",
        "function": {
            "name": "buscar_conocimiento",
            "description": (
                "Busca información relevante en la base de conocimiento "
                "(objeciones, instalación, contenido, planes)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "consulta": {
                        "type": "string",
                        "description": "Texto de búsqueda en la base de conocimiento.",
                    },
                },
                "required": ["consulta"],
            },
        },
    },
    # ── Escalar a humano ─────────────────────────────────────────
    {
        "type": "function",
        "function": {
            "name": "escalar_a_humano",
            "description": (
                "Escala la conversación a un agente humano cuando el bot "
                "no puede resolver la consulta del cliente."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "telefono": {
                        "type": "string",
                        "description": "Número de WhatsApp del cliente.",
                    },
                    "motivo": {
                        "type": "string",
                        "description": "Motivo de la escalación.",
                    },
                },
                "required": ["telefono", "motivo"],
            },
        },
    },
]


def get_tool_names() -> list[str]:
    """Devuelve los nombres de todas las tools registradas."""
    return [t["function"]["name"] for t in TOOL_DEFINITIONS]
