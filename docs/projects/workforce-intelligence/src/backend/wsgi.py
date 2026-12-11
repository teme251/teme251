"""WSGI entry point for production servers (Gunicorn).

Gunicorn imports the module-level ``app`` object:

    gunicorn --config src/backend/gunicorn.conf.py src.backend.wsgi:app

The Flask application factory work is done at import time in
``src.backend.app``. This thin module re-exports that configured ``app``.
"""

from .app import app  # noqa: F401

__all__ = ["app"]
