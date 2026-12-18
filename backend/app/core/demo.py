"""Read-only demo mode, for hosting where models cannot be trained (e.g. Render's free tier).

The site is prepared once on a normal machine and its data folder is committed as `seed/`. On startup an empty data folder is
filled from it, and every request that would change something (prepare, forecast, refresh, settings) is refused.
"""
from __future__ import annotations

import json
import shutil
from contextvars import ContextVar

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.config import settings

_MUTATING = {"POST", "PUT", "PATCH", "DELETE"}

# Aditya: the demo holds several prepared sites (seed/sites.json + seed/sites/<slug>/{windkraft.db,site/}). The slug of the site a request
# asks for (?site=<slug>) lives here so db/session.py and core/artifacts.py can find that site's files without passing it through 46 call
# sites. None = the single-site layout used locally.
current_slug: ContextVar[str | None] = ContextVar("current_slug", default=None)


def read_sites() -> list[dict]:
    """The demo's site list (slug, name, latitude, longitude), default first; empty when the demo is not multi-site."""
    p = settings.data_dir / "sites.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def seed_data_dir() -> bool:
    """Copy the prepared demo sites into data_dir unless it already has them. Returns True if it copied."""
    if (settings.data_dir / "sites.json").exists() or not (settings.seed_dir / "sites.json").exists():
        return False
    shutil.copytree(settings.seed_dir, settings.data_dir, dirs_exist_ok=True)
    return True


class DemoGuardMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if settings.demo_mode and request.method in _MUTATING:
            return JSONResponse({"detail": "This online demo is read-only: it shows a precomputed site and cannot train models or run new forecasts.",
                                 "hint": "Run the project locally (see the README) to prepare your own site"}, status_code=403)
        if settings.demo_mode and (sites := read_sites()):
            slugs = [s["slug"] for s in sites]
            wanted = request.query_params.get("site")
            current_slug.set(wanted if wanted in slugs else slugs[0])      # only listed slugs are used, so no path can be injected
        return await call_next(request)
