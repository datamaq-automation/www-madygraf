# SPDX-License-Identifier: AGPL-3.0-or-later
"""Punto de entrada para uvicorn: `uvicorn src.infrastructure.fastapi.main:app`."""

from src.infrastructure.fastapi.app import create_app

app = create_app()
