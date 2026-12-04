"""Cálculo de distancias a infraestructura clave (Plan v1, Fase C)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

if TYPE_CHECKING:
    from ..settings import Settings


def _get_settings() -> Settings:
    from ..settings import settings
    return settings


def calculate_distances_to_points(
    target_gdf: gpd.GeoDataFrame,
    reference_gdf: gpd.GeoDataFrame,
    target_col: str = "target",
    reference_col: str = "reference",
    max_distance_m: float = 5000,
) -> gpd.GeoDataFrame:
    """Calcula distancias desde cada geometría target a la referencia más cercana.

    Args:
        target_gdf: GeoDataFrame objetivo (ej. patrones, siniestros).
        reference_gdf: GeoDataFrame de referencia (ej. semáforos, escuelas, hospitales).
        target_col: Prefijo para columnas de salida.
        reference_col: Prefijo para columnas de referencia.
        max_distance_m: Distancia máxima a considerar (m).

    Returns:
        GeoDataFrame objetivo con columnas de distancia añadidas.
    """
    # Asegurar CRS métrico
    if target_gdf.crs != reference_gdf.crs:
        reference_gdf = reference_gdf.to_crs(target_gdf.crs)

    target_coords = np.column_stack([target_gdf.geometry.x, target_gdf.geometry.y])
    ref_coords = np.column_stack([reference_gdf.geometry.x, reference_gdf.geometry.y])

    # KD-tree para búsqueda eficiente
    tree = cKDTree(ref_coords)

    distances, indices = tree.query(target_coords, k=1, distance_upper_bound=max_distance_m)

    result = target_gdf.copy()
    result[f"dist_{reference_col}_m"] = distances
    result[f"nearest_{reference_col}_idx"] = indices

    # Info del punto de referencia más cercano
    valid = distances != np.inf
    if valid.any():
        nearest_refs = reference_gdf.iloc[indices[valid]].reset_index(drop=True)
        # Añadir atributos relevantes del reference
        for col in reference_gdf.columns:
            if col != "geometry":
                result.loc[valid, f"nearest_{reference_col}_{col}"] = nearest_refs[col].values

    return result


def load_infrastructure(
    infra_type: str,
    settings_obj: Settings | None = None,
) -> gpd.GeoDataFrame | None:
    """Carga infraestructura desde data/external/.

    Args:
        infra_type: Tipo de infraestructura ('semaforos', 'escuelas', 'hospitales', 'comercios').
        settings_obj: Configuración.

    Returns:
        GeoDataFrame o None si no existe.
    """
    s = settings_obj or _get_settings()
    path = s.external_dir / f"{infra_type}.gpkg"

    if path.exists():
        return gpd.read_file(path)
    return None


def calculate_all_distances(
    target_gdf: gpd.GeoDataFrame,
    settings_obj: Settings | None = None,
    infra_types: list[str] | None = None,
) -> gpd.GeoDataFrame:
    """Calcula distancias a múltiples tipos de infraestructura.

    Args:
        target_gdf: Objetivo (patrones, intersecciones, tramos).
        settings_obj: Configuración.
        infra_types: Lista de tipos a calcular. Si None, usa todos disponibles.

    Returns:
        GeoDataFrame con columnas de distancia añadidas.
    """
    if infra_types is None:
        infra_types = ["semaforos", "escuelas", "hospitales", "comercios", "paradas_transporte"]

    result = target_gdf.copy()

    for infra in infra_types:
        ref_gdf = load_infrastructure(infra, settings_obj)
        if ref_gdf is not None and len(ref_gdf) > 0:
            result = calculate_distances_to_points(
                result, ref_gdf,
                target_col="pattern",
                reference_col=infra,
            )
        else:
            # Columnas vacías si no hay datos
            result[f"dist_{infra}_m"] = np.nan
            result[f"nearest_{infra}_idx"] = -1

    return result


def distance_to_nearest_signal(
    target_gdf: gpd.GeoDataFrame,
    signals_gdf: gpd.GeoDataFrame,
) -> gpd.GeoDataFrame:
    """Wrapper específico para semáforos (compatibilidad con config/signals.yaml)."""
    return calculate_distances_to_points(
        target_gdf, signals_gdf,
        target_col="target",
        reference_col="semaforo",
        max_distance_m=2000,
    )


def classify_proximity(
    distances_m: pd.Series,
    thresholds: list[float] = None,
    labels: list[str] = None,
) -> pd.Series:
    """Clasifica distancias en categorías."""
    if labels is None:
        labels = ["muy_cerca", "cerca", "media", "lejos", "muy_lejos"]
    if thresholds is None:
        thresholds = [50, 100, 200, 500]
    return pd.cut(
        distances_m,
        bins=[-np.inf] + thresholds + [np.inf],
        labels=labels,
        right=True,
    )
