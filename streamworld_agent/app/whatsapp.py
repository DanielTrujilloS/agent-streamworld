"""
whatsapp.py — Cloud API: enviar + parsear webhook.

Maneja la comunicación con la API de WhatsApp Cloud (Meta):
- Parsear los webhooks entrantes para extraer mensajes.
- Enviar mensajes de texto y respuestas.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)
_settings = get_settings()

WA_API_URL = f"https://graph.facebook.com/v21.0/{_settings.wa_phone_number_id}/messages"


# ────────────────────────────────────────────────────────────────
# Modelo de mensaje entrante
# ────────────────────────────────────────────────────────────────

@dataclass
class IncomingMessage:
    """Mensaje de WhatsApp parseado."""
    telefono: str       # número con código de país (ej: "521234567890")
    nombre: str         # nombre del contacto
    texto: str          # texto del mensaje
    message_id: str     # ID del mensaje original
    timestamp: str      # timestamp Unix


# ────────────────────────────────────────────────────────────────
# Parsear el webhook
# ────────────────────────────────────────────────────────────────

def parse_webhook(payload: dict[str, Any]) -> IncomingMessage | None:
    """
    Extrae el primer mensaje de texto del payload del webhook.

    Retorna None si el payload no contiene un mensaje de texto válido.
    """
    try:
        entry = payload.get("entry", [])
        if not entry:
            return None

        changes = entry[0].get("changes", [])
        if not changes:
            return None

        value = changes[0].get("value", {})
        messages = value.get("messages", [])
        if not messages:
            return None

        msg = messages[0]

        # Solo procesamos mensajes de texto por ahora
        if msg.get("type") != "text":
            logger.info("Tipo de mensaje no soportado: %s", msg.get("type"))
            return None

        contacts = value.get("contacts", [{}])
        contact_name = contacts[0].get("profile", {}).get("name", "Cliente")

        return IncomingMessage(
            telefono=msg["from"],
            nombre=contact_name,
            texto=msg["text"]["body"],
            message_id=msg["id"],
            timestamp=msg.get("timestamp", ""),
        )

    except (KeyError, IndexError, TypeError):
        logger.exception("Error parseando webhook de WhatsApp")
        return None


# ────────────────────────────────────────────────────────────────
# Enviar mensajes
# ────────────────────────────────────────────────────────────────

async def send_text_message(to: str, text: str) -> dict[str, Any]:
    """
    Envía un mensaje de texto por WhatsApp Cloud API.

    Args:
        to: Número de teléfono del destinatario (con código de país).
        text: Texto del mensaje a enviar.

    Returns:
        Respuesta de la API como dict.
    """
    headers = {
        "Authorization": f"Bearer {_settings.wa_access_token}",
        "Content-Type": "application/json",
    }

    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": to,
        "type": "text",
        "text": {"preview_url": False, "body": text},
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(WA_API_URL, json=payload, headers=headers)

        if response.status_code != 200:
            logger.error(
                "Error enviando mensaje a %s: %s %s",
                to,
                response.status_code,
                response.text,
            )
            response.raise_for_status()

        result = response.json()
        logger.info("Mensaje enviado a %s (id: %s)", to, result.get("messages", [{}])[0].get("id"))
        return result


async def mark_as_read(message_id: str) -> None:
    """Marca un mensaje como leído en WhatsApp."""
    headers = {
        "Authorization": f"Bearer {_settings.wa_access_token}",
        "Content-Type": "application/json",
    }

    payload = {
        "messaging_product": "whatsapp",
        "status": "read",
        "message_id": message_id,
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(WA_API_URL, json=payload, headers=headers)
    except Exception:
        logger.exception("Error marcando mensaje como leído: %s", message_id)
