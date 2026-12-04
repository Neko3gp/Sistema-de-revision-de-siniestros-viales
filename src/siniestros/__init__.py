"""Sistema de revisión de siniestros viales — Chihuahua."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("siniestros")
except PackageNotFoundError:
    __version__ = "0.1.0-dev"

# Configuración global
from .settings import Settings, settings  # noqa: F401

__all__ = ["__version__", "settings", "Settings"]
