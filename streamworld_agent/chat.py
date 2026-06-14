#!/usr/bin/env python3
"""
chat.py — Prueba por consola (sin WhatsApp).

Permite interactuar con el agente directamente desde la terminal
usando un número de teléfono ficticio. Ideal para desarrollo y debug.

Uso:
    python chat.py
    python chat.py --telefono +5215551234567
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from dotenv import load_dotenv

# Cargar .env antes de importar módulos que lean la config
load_dotenv()

from app.knowledge import kb
from app.orchestrator import handle_message
from app.state import init_db_sync


BANNER = r"""
╔═══════════════════════════════════════════════════════╗
║         🎬  StreamWorld Agent — Modo Consola          ║
╠═══════════════════════════════════════════════════════╣
║  Escribe tu mensaje y presiona Enter.                 ║
║  Comandos especiales:                                 ║
║    /salir   — Terminar la conversación                ║
║    /reset   — Limpiar historial (reiniciar DB)        ║
║    /info    — Mostrar info del agente                 ║
╚═══════════════════════════════════════════════════════╝
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="StreamWorld Agent — Prueba por consola")
    parser.add_argument(
        "--telefono",
        default="+5215500000000",
        help="Número de teléfono ficticio para la sesión (default: +5215500000000)",
    )
    return parser.parse_args()


async def main() -> None:
    args = parse_args()
    telefono = args.telefono

    # Inicializar
    print("⏳ Inicializando base de datos...")
    init_db_sync()

    print("📚 Cargando base de conocimiento...")
    kb.load()

    print(BANNER)
    print(f"📱 Sesión con teléfono: {telefono}\n")

    while True:
        try:
            user_input = input("👤 Tú: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n👋 ¡Hasta luego!")
            break

        if not user_input:
            continue

        # Comandos especiales
        if user_input.lower() == "/salir":
            print("👋 ¡Hasta luego!")
            break
        elif user_input.lower() == "/reset":
            init_db_sync()
            print("🔄 Base de datos reiniciada.\n")
            continue
        elif user_input.lower() == "/info":
            print(
                "ℹ️  StreamWorld Agent v0.1.0\n"
                f"   Teléfono: {telefono}\n"
                f"   Knowledge chunks: {len(kb._chunks)}\n"
            )
            continue

        # Procesar con el orquestador
        try:
            print("⏳ Pensando...", end="", flush=True)
            response = await handle_message(telefono, user_input)
            # Limpiar "Pensando..."
            print(f"\r🤖 StreamBot: {response}\n")
        except Exception as exc:
            print(f"\r❌ Error: {exc}\n")


if __name__ == "__main__":
    asyncio.run(main())
