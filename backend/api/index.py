"""Vercel serverless entry point for the InvoiceMatch API."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import db  # noqa: E402
from app.main import app  # noqa: E402

# Vercel may not run ASGI lifespan startup, so create the table at import time.
db.init_db()
