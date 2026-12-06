"""Entrypoint shim for platforms that expect backend/main.py."""

from app.main import app

__all__ = ["app"]
