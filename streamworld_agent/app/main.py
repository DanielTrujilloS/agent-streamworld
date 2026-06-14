"""
main.py — FastAPI: /webhook (verify + receive).

Endpoints:
  GET  /webhook  → Verificación del webhook de Meta.
  POST /webhook  → Recepción de mensajes entrantes.
  GET  /health   → Health check.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse

from app.config import get_settings
from app.knowledge import kb
from app.orchestrator import handle_message
from app.state import init_db
from app.whatsapp import mark_as_read, parse_webhook, send_text_message

_settings = get_settings()

# ── Logging ──────────────────────────────────────────────────────
logging.basicConfig(
    level=getattr(logging, _settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


# ── Lifespan (startup / shutdown) ────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    """Inicialización al arrancar la app."""
    logger.info("🚀 Inicializando StreamWorld Agent...")
    await init_db()
    kb.load()
    logger.info("✅ Base de datos y conocimiento cargados.")
    yield
    logger.info("👋 Apagando StreamWorld Agent.")


# ── App FastAPI ──────────────────────────────────────────────────
app = FastAPI(
    title="StreamWorld Agent",
    description="Agente conversacional de ventas y soporte para StreamWorld (IPTV).",
    version="0.1.0",
    lifespan=lifespan,
)


# ── Health check ─────────────────────────────────────────────────
@app.get("/health")
async def health() -> dict[str, str]:
    """Endpoint de salud."""
    return {"status": "ok", "service": "streamworld-agent"}


# ── Webhook: verificación (GET) ─────────────────────────────────
@app.get("/webhook")
async def verify_webhook(
    hub_mode: str | None = Query(None, alias="hub.mode"),
    hub_verify_token: str | None = Query(None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(None, alias="hub.challenge"),
) -> PlainTextResponse:
    """
    Verificación del webhook de Meta.

    Meta envía un GET con hub.mode, hub.verify_token y hub.challenge.
    Si el token coincide, respondemos con hub.challenge.
    """
    if hub_mode == "subscribe" and hub_verify_token == _settings.wa_verify_token:
        logger.info("✅ Webhook verificado correctamente.")
        return PlainTextResponse(content=hub_challenge or "", status_code=200)

    logger.warning("❌ Verificación de webhook fallida: token=%s", hub_verify_token)
    raise HTTPException(status_code=403, detail="Token de verificación inválido.")


# ── Webhook: recepción de mensajes (POST) ───────────────────────
@app.post("/webhook")
async def receive_webhook(request: Request) -> dict[str, str]:
    """
    Recibe eventos del webhook de WhatsApp Cloud API.

    Parsea el mensaje, lo procesa con el orquestador y envía la respuesta.
    """
    try:
        payload: dict[str, Any] = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Payload inválido.")

    # Parsear mensaje entrante
    incoming = parse_webhook(payload)
    if not incoming:
        # No es un mensaje de texto — aceptar sin procesar
        return {"status": "ignored"}

    logger.info(
        "📩 Mensaje de %s (%s): %s",
        incoming.nombre,
        incoming.telefono,
        incoming.texto[:100],
    )

    # Marcar como leído (fire-and-forget)
    try:
        await mark_as_read(incoming.message_id)
    except Exception:
        pass  # No bloquear por esto

    # Procesar con el orquestador
    try:
        response_text = await handle_message(incoming.telefono, incoming.texto)
    except Exception:
        logger.exception("Error procesando mensaje de %s", incoming.telefono)
        response_text = (
            "Lo siento, estoy teniendo dificultades técnicas. "
            "Por favor intenta de nuevo en unos minutos. 🙏"
        )

    # Enviar respuesta por WhatsApp
    try:
        await send_text_message(incoming.telefono, response_text)
    except Exception:
        logger.exception("Error enviando respuesta a %s", incoming.telefono)

    return {"status": "ok"}
