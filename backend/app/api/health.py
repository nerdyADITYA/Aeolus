import importlib.util
import platform

from fastapi import APIRouter

from app import __version__
from app.config import settings
from app.core.demo import read_sites

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "version": __version__,
        "python": platform.python_version(),
        "gbm_backend": "lightgbm" if importlib.util.find_spec("lightgbm") else "unavailable",
        "site_default": {"latitude": settings.latitude, "longitude": settings.longitude},
        "data_dir": str(settings.data_dir),
        "demo": settings.demo_mode,                 # Aditya: lets the frontend show the demo notice and switch off the action buttons
    }


@router.get("/sites")
def sites() -> list[dict]:
    """Aditya: the sites the online demo offers (empty outside the multi-site demo), for the frontend's site picker."""
    return read_sites() if settings.demo_mode else []
