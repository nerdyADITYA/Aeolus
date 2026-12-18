"""Read-only demo mode, for hosting where models cannot be trained (e.g. Render's free tier).

The site is prepared once on a normal machine and its data folder is committed as `seed/`. On startup an empty data folder is
filled from it, and every request that would change something (prepare, forecast, refresh, settings) is refused.
"""
from __future__ import annotations

import shutil

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.config import settings

_MUTATING = {"POST", "PUT", "PATCH", "DELETE"}


def seed_data_dir() -> bool:
    """Copy the prepared demo site into data_dir unless data_dir already has a database. Returns True if it copied."""
    if (settings.data_dir / "windkraft.db").exists() or not (settings.seed_dir / "windkraft.db").exists():
        return False
    shutil.copytree(settings.seed_dir, settings.data_dir, dirs_exist_ok=True)
    return True


class DemoGuardMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if settings.demo_mode and request.method in _MUTATING:
            return JSONResponse({"detail": "This online demo is read-only: it shows a precomputed site and cannot train models or run new forecasts.",
                                 "hint": "Run the project locally (see the README) to prepare your own site"}, status_code=403)
        return await call_next(request)
