"""Compatibilidad: re-exporta constantes desde siniestros.settings.

Este archivo se mantiene para no romper imports existentes.
Nuevo código debe usar: from siniestros.settings import settings
"""

from siniestros.settings import settings

CRS_METRICO = settings.crs_metric
CRS_WEB = settings.crs_web
ETIQUETAS = settings.labels.get("risk", ["Bajo", "Medio", "Alto", "Muy alto", "Crítico"])
PERIODOS = settings.periods
TOP_PUNTOS_CRITICOS = settings.top_n.get("puntos_criticos", 75)

# Rutas (deprecated: usar settings.paths o settings.accidents_path, etc.)
BASE_DIR = settings.root
RAW_DIR = settings.raw_dir
PROCESSED_DIR = settings.processed_dir
REPORTS_DIR = settings.reports_dir

ACCIDENTS_PATH = settings.accidents_path
SEGMENTS_PATH = settings.segments_path
POINTS_PATH = settings.points_path
