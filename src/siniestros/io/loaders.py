"""Carga y escritura de datos geoespaciales."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import geopandas as gpd
import pandas as pd

if TYPE_CHECKING:
    from ..settings import Settings


def _get_settings() -> Settings:
    from ..settings import settings
    return settings


def load_data(
    settings_obj: Settings | None = None,
    deduplicate: bool = True,
) -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """Carga los tres GeoPackage procesados.

    Args:
        settings_obj: Configuración opcional.
        deduplicate: Si True, elimina filas duplicadas por fecha+hora+lugar+calles
            antes de devolver los accidentes. No modifica los archivos fuente.

    Returns:
        Tupla (accidents, segments, points) como GeoDataFrames.
    """
    s = settings_obj or _get_settings()
    accidents = gpd.read_file(s.accidents_path)
    segments = gpd.read_file(s.segments_path)
    points = gpd.read_file(s.points_path)

    if deduplicate:
        from ..quality import deduplicate_accidents

        accidents, _stats = deduplicate_accidents(accidents, settings_obj=s)

    return accidents, segments, points


def load_hotspots(settings_obj: Settings | None = None) -> gpd.GeoDataFrame | None:
    """Carga la capa de hotspots Gi* si existe.

    Returns:
        GeoDataFrame o None si el archivo no existe.
    """
    s = settings_obj or _get_settings()
    path = s.hotspots_path
    if path.exists():
        return gpd.read_file(path)
    return None


def write_parquet(
    df: gpd.GeoDataFrame | pd.DataFrame,
    name: str,
    settings_obj: Settings | None = None,
) -> Path:
    """Escribe un DataFrame/GeoDataFrame a parquet en data/processed.

    Args:
        df: DataFrame a escribir.
        name: Nombre base del archivo (sin extensión).
        settings_obj: Configuración opcional.

    Returns:
        Ruta al archivo escrito.
    """
    s = settings_obj or _get_settings()
    target = s.processed_dir / f"{name}.parquet"
    target.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(target, index=False)
    return target


def read_parquet(
    name: str,
    settings_obj: Settings | None = None,
) -> gpd.GeoDataFrame | pd.DataFrame:
    """Lee un parquet desde data/processed."""
    s = settings_obj or _get_settings()
    path = s.processed_dir / f"{name}.parquet"
    return gpd.read_parquet(path) if path.suffix == ".gpkg" else pd.read_parquet(path)


def write_csv(
    df: pd.DataFrame,
    name: str,
    settings_obj: Settings | None = None,
    subdir: str = "",
) -> Path:
    """Escribe un DataFrame a CSV en reports/ o subdirectorio."""
    s = settings_obj or _get_settings()
    base = s.reports_dir if not subdir else s.reports_dir / subdir
    base.mkdir(parents=True, exist_ok=True)
    target = base / f"{name}.csv"
    df.to_csv(target, index=False, encoding="utf-8")
    return target


def write_json(
    data: dict,
    name: str,
    settings_obj: Settings | None = None,
) -> Path:
    """Escribe un diccionario a JSON en reports/."""
    import json

    s = settings_obj or _get_settings()
    s.reports_dir.mkdir(parents=True, exist_ok=True)
    target = s.reports_dir / f"{name}.json"
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def write_csv_outputs(
    df: pd.DataFrame,
    name: str,
    settings_obj: Settings | None = None,
    subdir: str = "",
) -> Path:
    """Escribe un DataFrame a CSV en outputs/ o subdirectorio."""
    s = settings_obj or _get_settings()
    base = s.outputs_dir if not subdir else s.outputs_dir / subdir
    base.mkdir(parents=True, exist_ok=True)
    target = base / f"{name}.csv"
    df.to_csv(target, index=False, encoding="utf-8")
    return target
