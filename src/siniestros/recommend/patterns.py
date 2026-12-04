"""Detección de patrones de siniestralidad para recomendaciones (Plan v1, Fase C)."""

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


def detect_crash_patterns(
    accidents: gpd.GeoDataFrame,
    min_crashes: int = 3,
    time_window_hours: int = 2,
    distance_m: float = 50,
    settings_obj: Settings | None = None,
) -> gpd.GeoDataFrame:
    """Detecta patrones de siniestros recurrentes en espacio-tiempo.

    Args:
        accidents: Siniestros con geometría y timestamp.
        min_crashes: Mínimo siniestros para formar un patrón.
        time_window_hours: Ventana temporal en horas.
        distance_m: Distancia espacial máxima en metros.
        settings_obj: Configuración.

    Returns:
        GeoDataFrame con patrones detectados.
    """
    s = settings_obj or _get_settings()

    # Asegurar CRS métrico
    gdf = accidents.copy()
    if gdf.crs != s.crs_metric:
        gdf = gdf.to_crs(s.crs_metric)

    # Preparar timestamp
    if "fecha_dt" in gdf.columns:
        gdf["timestamp"] = pd.to_datetime(gdf["fecha_dt"])
    elif "año" in gdf.columns and "mes" in gdf.columns and "dia" in gdf.columns and "hora" in gdf.columns:
        gdf["timestamp"] = pd.to_datetime(
            {"year": gdf["año"], "month": gdf["mes"], "day": gdf["dia"], "hour": gdf["hora"]}
        )
    else:
        raise ValueError("Se requiere columna fecha_dt o año/mes/dia/hora")

    # Ordenar por tiempo
    gdf = gdf.sort_values("timestamp").reset_index(drop=True)

    # KD-tree para búsqueda espacial eficiente
    coords = np.column_stack([gdf.geometry.x, gdf.geometry.y])
    tree = cKDTree(coords)

    patterns = []
    visited = np.zeros(len(gdf), dtype=bool)

    for i in range(len(gdf)):
        if visited[i]:
            continue

        # Buscar vecinos espaciales
        spatial_idx = tree.query_ball_point(coords[i], distance_m)

        # Filtrar por ventana temporal
        time_mask = (
            (gdf["timestamp"] >= gdf.iloc[i]["timestamp"] - pd.Timedelta(hours=time_window_hours)) &
            (gdf["timestamp"] <= gdf.iloc[i]["timestamp"] + pd.Timedelta(hours=time_window_hours))
        )
        temporal_idx = np.where(time_mask)[0]

        # Intersección
        cluster_idx = np.intersect1d(spatial_idx, temporal_idx)

        if len(cluster_idx) >= min_crashes:
            cluster = gdf.iloc[cluster_idx].copy()
            visited[cluster_idx] = True

            # Características del patrón
            pattern = {
                "pattern_id": len(patterns),
                "n_crashes": len(cluster),
                "start_time": cluster["timestamp"].min(),
                "end_time": cluster["timestamp"].max(),
                "duration_hours": (cluster["timestamp"].max() - cluster["timestamp"].min()).total_seconds() / 3600,
                "center_x": cluster.geometry.x.mean(),
                "center_y": cluster.geometry.y.mean(),
                "geometry": gpd.points_from_xy([cluster.geometry.x.mean()], [cluster.geometry.y.mean()], crs=s.crs_metric)[0],
                "tipo_dominante": cluster["tipaccid"].mode().iloc[0] if "tipaccid" in cluster.columns else None,
                "causa_dominante": cluster["causaacci"].mode().iloc[0] if "causaacci" in cluster.columns else None,
                "n_fatal": int((cluster["clase"] == "Fatal").sum()),
                "n_injured": int(cluster["totheridos"].sum()) if "totheridos" in cluster.columns else 0,
                "n_dead": int(cluster["totmuertos"].sum()) if "totmuertos" in cluster.columns else 0,
                "involucra_peaton": int(cluster["involucra_peaton"].sum()) if "involucra_peaton" in cluster.columns else 0,
                "involucra_ciclista": int(cluster["involucra_ciclista"].sum()) if "involucra_ciclista" in cluster.columns else 0,
                "involucra_moto": int(cluster["involucra_moto"].sum()) if "involucra_moto" in cluster.columns else 0,
                "severidad_promedio": cluster["indice_severidad"].mean() if "indice_severidad" in cluster.columns else 0,
            }
            patterns.append(pattern)

    return gpd.GeoDataFrame(patterns, crs=s.crs_metric)


def classify_pattern_type(pattern: pd.Series) -> str:
    """Clasifica el tipo de patrón según características."""
    if pattern["involucra_peaton"] > 0:
        return "peatonal"
    elif pattern["involucra_ciclista"] > 0:
        return "ciclista"
    elif pattern["involucra_moto"] > 0:
        return "motocicleta"
    elif pattern["n_fatal"] > 0:
        return "fatal"
    elif pattern["severidad_promedio"] > 5:
        return "alta_severidad"
    else:
        return "general"
