"""Exportación de extractos para modelado predictivo (ML)."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import geopandas as gpd

if TYPE_CHECKING:
    from ..settings import Settings


def _get_settings() -> Settings:
    from ..settings import settings
    return settings


def write_ml_extract(
    accidents: gpd.GeoDataFrame,
    segments: gpd.GeoDataFrame,
    points: gpd.GeoDataFrame,
    settings_obj: Settings | None = None,
) -> list[Path]:
    """Escribe los tres GeoDataFrames a Parquet para uso en ML.

    Args:
        accidents: Siniestros asignados.
        segments: Tramos con métricas.
        points: Puntos críticos.
        settings_obj: Configuración opcional.

    Returns:
        Lista de rutas a los archivos Parquet generados.
    """
    s = settings_obj or _get_settings()
    outputs = []
    for name, frame in {
        "siniestros_modelo": accidents,
        "tramos_modelo": segments,
        "puntos_criticos_modelo": points,
    }.items():
        target = s.processed_dir / f"{name}.parquet"
        frame.to_parquet(target, index=False)
        outputs.append(target)
    return outputs
