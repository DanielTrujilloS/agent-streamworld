"""
orchestrator.py — Ruteo + bucle de tool-calling con el LLM.

1. Clasifica la intención del usuario (router).
2. Construye el historial de mensajes.
3. Ejecuta un bucle de tool-calling hasta obtener la respuesta final.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from openai import AsyncOpenAI

from app.agents import MASTER_AGENT_PROMPT, ROUTER_PROMPT, CATEGORY_TOOL_HINTS
from app.config import get_settings
from app.schemas import TOOL_DEFINITIONS
from app.state import guardar_mensaje, obtener_historial
from app.tools import TOOL_REGISTRY

logger = logging.getLogger(__name__)
_settings = get_settings()

_client = AsyncOpenAI(api_key=_settings.openai_api_key)

# Número máximo de iteraciones de tool-calling por turno
MAX_TOOL_ROUNDS = 5


# ────────────────────────────────────────────────────────────────
# Router: clasifica la intención
# ────────────────────────────────────────────────────────────────

async def classify_intent(user_message: str) -> str:
    """Clasifica la intención del mensaje del usuario."""
    try:
        response = await _client.chat.completions.create(
            model=_settings.openai_model,
            messages=[
                {"role": "system", "content": ROUTER_PROMPT},
                {"role": "user", "content": user_message},
            ],
            max_tokens=20,
            temperature=0.0,
        )
        category = response.choices[0].message.content.strip().upper()
        # Validar que sea una categoría conocida
        if category not in CATEGORY_TOOL_HINTS:
            category = "GENERAL"
        logger.info("Intent clasificado: %s", category)
        return category
    except Exception:
        logger.exception("Error clasificando intención")
        return "GENERAL"


# ────────────────────────────────────────────────────────────────
# Bucle principal de tool-calling
# ────────────────────────────────────────────────────────────────

async def handle_message(telefono: str, user_message: str) -> str:
    """
    Punto de entrada del orquestador.

    1. Guarda el mensaje del usuario.
    2. Clasifica la intención.
    3. Ejecuta el bucle de tool-calling.
    4. Devuelve la respuesta final del asistente.
    """
    # Persistir mensaje del usuario
    await guardar_mensaje(telefono, "user", user_message)

    # Clasificar intención (informativo, no bloquea el flujo)
    intent = await classify_intent(user_message)
    logger.info("Teléfono=%s | Intent=%s | Msg=%s", telefono, intent, user_message[:80])

    # Construir historial
    historial = await obtener_historial(telefono, limite=20)
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": MASTER_AGENT_PROMPT},
        *historial,
    ]

    # Si el historial ya incluye el último mensaje del user, no duplicar
    if not historial or historial[-1].get("content") != user_message:
        messages.append({"role": "user", "content": user_message})

    # ── Bucle de tool-calling ────────────────────────────────
    for round_num in range(MAX_TOOL_ROUNDS):
        logger.debug("Tool-call round %d", round_num + 1)

        response = await _client.chat.completions.create(
            model=_settings.openai_model,
            messages=messages,
            tools=TOOL_DEFINITIONS,
            tool_choice="auto",
            temperature=0.7,
            max_tokens=1024,
        )

        choice = response.choices[0]
        assistant_msg = choice.message

        # Si no hay tool_calls, tenemos la respuesta final
        if not assistant_msg.tool_calls:
            final_text = assistant_msg.content or ""
            await guardar_mensaje(telefono, "assistant", final_text)
            return final_text

        # Agregar el mensaje del asistente con tool_calls
        messages.append(assistant_msg.model_dump())

        # Ejecutar cada tool_call
        for tool_call in assistant_msg.tool_calls:
            fn_name = tool_call.function.name
            fn_args_raw = tool_call.function.arguments

            try:
                fn_args = json.loads(fn_args_raw) if fn_args_raw else {}
            except json.JSONDecodeError:
                fn_args = {}

            logger.info("Tool call: %s(%s)", fn_name, fn_args)

            # Ejecutar la herramienta
            tool_fn = TOOL_REGISTRY.get(fn_name)
            if tool_fn:
                try:
                    result = await tool_fn(**fn_args)
                except Exception as exc:
                    logger.exception("Error ejecutando tool %s", fn_name)
                    result = json.dumps(
                        {"ok": False, "error": str(exc)}, ensure_ascii=False
                    )
            else:
                result = json.dumps(
                    {"ok": False, "error": f"Tool '{fn_name}' no encontrada."},
                    ensure_ascii=False,
                )

            # Agregar resultado de la tool al historial
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result,
                }
            )

            # Persistir en BD
            await guardar_mensaje(
                telefono, "tool", result,
                tool_call_id=tool_call.id,
                nombre_tool=fn_name,
            )

    # Si agotamos las rondas, forzar una respuesta
    logger.warning("Se agotaron las %d rondas de tool-calling", MAX_TOOL_ROUNDS)
    fallback = (
        "Disculpa, estoy teniendo dificultades para procesar tu solicitud. "
        "¿Podrías reformular tu pregunta o escribir 'hablar con agente' "
        "para que te conecte con un humano?"
    )
    await guardar_mensaje(telefono, "assistant", fallback)
    return fallback
