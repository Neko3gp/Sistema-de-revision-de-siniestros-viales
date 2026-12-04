"""Cálculo de hotspots Gi* (Getis-Ord) — Plan v1, Fase A2."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

import geopandas as gpd
import numpy as np
from esda.getisord import G_Local
from libpysal.weights import Queen

if TYPE_CHECKING:
    from ..settings import Settings


logger = logging.getLogger(__name__)


def _get_settings() -> Settings:
    from ..settings import settings
    return settings


def create_fishnet_grid(
    bounds: tuple[float, float, float, float],
    cell_size_m: float = 500,
    crs: str = "EPSG:32613",
) -> gpd.GeoDataFrame:
    """Crea una malla rectangular regular (fishnet) que cubre el bounding box.

    Args:
        bounds: (xmin, ymin, xmax, ymax) en CRS métrico.
        cell_size_m: Tamaño de celda en metros.
        crs: CRS de la malla.

    Returns:
        GeoDataFrame con geometría rectangular e índices de fila/columna.
    """
    from shapely.geometry import box

    xmin, ymin, xmax, ymax = bounds

    # Expandir ligeramente
    buffer = cell_size_m
    xmin -= buffer
    ymin -= buffer
    xmax += buffer
    ymax += buffer

    cols = int(np.ceil((xmax - xmin) / cell_size_m)) + 1
    rows = int(np.ceil((ymax - ymin) / cell_size_m)) + 1

    polygons = []
    row_idx = []
    col_idx = []

    for row in range(rows):
        for col in range(cols):
            x1 = xmin + col * cell_size_m
            y1 = ymin + row * cell_size_m
            x2 = x1 + cell_size_m
            y2 = y1 + cell_size_m
            polygons.append(box(x1, y1, x2, y2))
            row_idx.append(row)
            col_idx.append(col)

    gdf = gpd.GeoDataFrame(
        {"row": row_idx, "col": col_idx},
        geometry=polygons,
        crs=crs,
    )

    # Filtrar solo celdas que intersectan el bounds original
    original_bounds = box(xmin + buffer, ymin + buffer, xmax - buffer, ymax - buffer)
    gdf = gdf[gdf.intersects(original_bounds)].reset_index(drop=True)

    return gdf


def assign_accidents_to_grid(
    accidents: gpd.GeoDataFrame,
    grid: gpd.GeoDataFrame,
    value_column: str = "indice_severidad",
) -> gpd.GeoDataFrame:
    """Asigna siniestros a celdas de la malla y agrega valores.

    Args:
        accidents: GeoDataFrame con siniestros (CRS métrico).
        grid: Malla rectangular.
        value_column: Columna a agregar (suma).

    Returns:
        Grid con columnas agregadas: `n_accidents`, `sum_value`, `mean_value`.
    """
    # Asegurar mismo CRS
    if accidents.crs != grid.crs:
        accidents = accidents.to_crs(grid.crs)

    # Join espacial
    joined = gpd.sjoin(accidents, grid[["geometry"]], how="inner", predicate="within")

    # Agregar por celda (índice de grid)
    agg = joined.groupby("index_right").agg(
        n_accidents=("index_right", "size"),
        sum_value=(value_column, "sum"),
        mean_value=(value_column, "mean"),
    ).reset_index()

    # Merge de vuelta al grid
    grid = grid.merge(agg, left_index=True, right_on="index_right", how="left")
    grid = grid.drop(columns=["index_right"])

    # Rellenar NaN
    grid["n_accidents"] = grid["n_accidents"].fillna(0).astype(int)
    grid["sum_value"] = grid["sum_value"].fillna(0)
    grid["mean_value"] = grid["mean_value"].fillna(0)

    return grid


def calculate_gi_star(
    grid: gpd.GeoDataFrame,
    value_column: str = "sum_value",
    permutations: int = 999,
    significance_level: float = 0.05,
) -> gpd.GeoDataFrame:
    """Calcula Getis-Ord Gi* local para cada celda con datos.

    Solo procesa celdas que tienen al menos un accidente y al menos un vecino.

    Args:
        grid: Malla con columna de valores.
        value_column: Columna con valores a analizar.
        permutations: Número de permutaciones para p-valor.
        significance_level: Nivel de significancia (0.05 = 95%, 0.01 = 99%).

    Returns:
        Grid con columnas Gi*: `gi_z`, `gi_p`, `gi_p_fdr`, `conf_level`, `gi_category`.
    """
    # Filtrar celdas con datos (n_accidents > 0)
    data_mask = grid["n_accidents"] > 0
    if data_mask.sum() < 10:
        logger.warning("Muy pocas celdas con datos (%d). Gi* no confiable.", data_mask.sum())
        grid["gi_z"] = np.nan
        grid["gi_p"] = np.nan
        grid["gi_p_fdr"] = np.nan
        grid["conf_level"] = 0
        grid["gi_category"] = "No significativo"
        return grid

    # Índices de celdas con datos
    data_indices = np.where(data_mask)[0]
    subgrid = grid.iloc[data_indices].copy().reset_index(drop=True)

    # Crear matriz de pesos Queen solo para celdas con datos
    w = Queen.from_dataframe(subgrid)
    w.transform = "r"

    # Verificar que cada celda tiene al menos un vecino
    neighbor_counts = np.array([len(w.neighbors[i]) for i in range(len(subgrid))])
    has_neighbors = neighbor_counts > 0

    if not has_neighbors.all():
        logger.warning("%d celdas sin vecinos, se excluyen.", (~has_neighbors).sum())
        # Mapear índices de subgrid -> data_indices
        neighbor_mask = has_neighbors.values if hasattr(has_neighbors, 'values') else has_neighbors
        final_indices = data_indices[neighbor_mask]
        subgrid = subgrid[neighbor_mask].copy().reset_index(drop=True)
        w = Queen.from_dataframe(subgrid)
        w.transform = "r"
    else:
        final_indices = data_indices

    if len(subgrid) < 10:
        logger.warning("Muy pocas celdas válidas para Gi* (%d).", len(subgrid))
        grid["gi_z"] = np.nan
        grid["gi_p"] = np.nan
        grid["gi_p_fdr"] = np.nan
        grid["conf_level"] = 0
        grid["gi_category"] = "No significativo"
        return grid

    # Valores para Gi*
    y = subgrid["sum_value"].values

    # Calcular Gi* local
    g_local = G_Local(y, w, transform="r", permutations=permutations)

    # Añadir resultados al subgrid
    subgrid["gi_z"] = g_local.Zs
    subgrid["gi_p"] = g_local.p_sim

    # FDR correction (Benjamini-Hochberg)
    from statsmodels.stats.multitest import multipletests
    _, p_fdr, _, _ = multipletests(subgrid["gi_p"].fillna(1), alpha=significance_level, method="fdr_bh")
    subgrid["gi_p_fdr"] = p_fdr

    # Nivel de confianza
    subgrid["conf_level"] = 0
    subgrid.loc[subgrid["gi_p_fdr"] < 0.01, "conf_level"] = 99
    subgrid.loc[(subgrid["gi_p_fdr"] >= 0.01) & (subgrid["gi_p_fdr"] < 0.05), "conf_level"] = 95

    # Clasificar Gi* (valores Z)
    subgrid["gi_category"] = "No significativo"
    subgrid.loc[(subgrid["conf_level"] == 95) & (subgrid["gi_z"] > 0), "gi_category"] = "Hotspot 95%"
    subgrid.loc[(subgrid["conf_level"] == 99) & (subgrid["gi_z"] > 0), "gi_category"] = "Hotspot 99%"
    subgrid.loc[(subgrid["conf_level"] == 95) & (subgrid["gi_z"] < 0), "gi_category"] = "Coldspot 95%"
    subgrid.loc[(subgrid["conf_level"] == 99) & (subgrid["gi_z"] < 0), "gi_category"] = "Coldspot 99%"

    # Merge de vuelta al grid original
    result = grid.copy()
    result["gi_z"] = np.nan
    result["gi_p"] = np.nan
    result["gi_p_fdr"] = np.nan
    result["conf_level"] = 0
    result["gi_category"] = "No significativo"

    # Asignar resultados a índices válidos finales
    for i, orig_idx in enumerate(final_indices):
        result.loc[orig_idx, "gi_z"] = subgrid.iloc[i]["gi_z"]
        result.loc[orig_idx, "gi_p"] = subgrid.iloc[i]["gi_p"]
        result.loc[orig_idx, "gi_p_fdr"] = subgrid.iloc[i]["gi_p_fdr"]
        result.loc[orig_idx, "conf_level"] = subgrid.iloc[i]["conf_level"]
        result.loc[orig_idx, "gi_category"] = subgrid.iloc[i]["gi_category"]

    return result


def calculate_gi_star_by_period(
    accidents: gpd.GeoDataFrame,
    periods: dict[str, list[int]],
    cell_size_m: float = 500,
    value_column: str = "indice_severidad",
    permutations: int = 999,
    settings_obj: Settings | None = None,
) -> gpd.GeoDataFrame:
    """Calcula Gi* para múltiples periodos usando una malla común.

    Args:
        accidents: Siniestros con columna `año`.
        periods: Dict {nombre_periodo: [año_inicio, año_fin]}.
        cell_size_m: Tamaño de celda de la malla.
        value_column: Columna de valor para Gi*.
        permutations: Permutaciones para p-valor.
        settings_obj: Configuración opcional.

    Returns:
        Grid con columnas Gi* por periodo.
    """
    s = settings_obj or _get_settings()

    # Crear malla base común para todos los periodos
    bounds = accidents.total_bounds
    grid = create_fishnet_grid(bounds, cell_size_m=cell_size_m, crs=s.crs_metric)

    # Para cada periodo
    for period_name, (year_start, year_end) in periods.items():
        # Filtrar siniestros del periodo
        period_accidents = accidents[
            (accidents["año"] >= year_start) & (accidents["año"] <= year_end)
        ].copy()

        if len(period_accidents) == 0:
            logger.warning("Periodo %s sin siniestros.", period_name)
            continue

        # Asignar a malla (usar copia de la malla base para evitar modificar la original)
        base_grid = grid[["geometry"]].copy()
        grid_period = assign_accidents_to_grid(period_accidents, base_grid, value_column)

        # Calcular Gi*
        grid_period = calculate_gi_star(
            grid_period,
            value_column="sum_value",
            permutations=permutations,
        )

        # Renombrar columnas
        suffix = f"_{period_name}"
        gi_cols = {
            "gi_z": f"gi_z{suffix}",
            "gi_p": f"gi_p{suffix}",
            "gi_p_fdr": f"gi_p_fdr{suffix}",
            "conf_level": f"conf{suffix}",
            "gi_category": f"gi_category{suffix}",
            "n_accidents": f"n{suffix}",
            "sum_value": f"sev{suffix}",
        }
        grid_period = grid_period.rename(columns=gi_cols)

        # Mantener solo columnas Gi* + n + sev (sin geometry para evitar duplicados)
        keep_cols = list(gi_cols.values())
        grid = grid.merge(grid_period[keep_cols], left_index=True, right_index=True, how="left")

    return grid


def generate_hotspots_layer(
    accidents: gpd.GeoDataFrame,
    settings_obj: Settings | None = None,
    output_path: Path | None = None,
    cell_size_m: float = 500,
    permutations: int = 999,
) -> gpd.GeoDataFrame:
    """Genera la capa completa de hotspots Gi* y la guarda.

    Args:
        accidents: Siniestros asignados.
        settings_obj: Configuración.
        output_path: Ruta de salida .gpkg.
        cell_size_m: Tamaño de celda (metros).
        permutations: Permutaciones para significancia.

    Returns:
        GeoDataFrame con hotspots Gi* por periodo.
    """
    s = settings_obj or _get_settings()

    if output_path is None:
        output_path = s.hotspots_path

    output_path.parent.mkdir(parents=True, exist_ok=True)

    periods = s.periods  # {"all": [2019, 2024], "recent": [2022, 2024]}

    logger.info("Generando hotspots Gi* para %d periodos...", len(periods))
    logger.info("  Tamaño celda: %dm", cell_size_m)
    logger.info("  Permutaciones: %d", permutations)

    # Calcular Gi* por periodo
    hotspots = calculate_gi_star_by_period(
        accidents=accidents,
        periods=periods,
        cell_size_m=cell_size_m,
        value_column="indice_severidad",
        permutations=permutations,
        settings_obj=s,
    )

    # Añadir metadatos
    hotspots.attrs["cell_size_m"] = cell_size_m
    hotspots.attrs["permutations"] = permutations
    hotspots.attrs["periods"] = periods
    hotspots.attrs["value_column"] = "indice_severidad"
    hotspots.attrs["crs"] = s.crs_metric

    # Guardar
    hotspots.to_file(output_path, driver="GPKG")
    logger.info("Hotspots guardados en: %s (%d celdas)", output_path, len(hotspots))

    # Estadísticas
    for period_name in periods:
        conf_col = f"conf_{period_name}"
        if conf_col in hotspots.columns:
            n_99 = (hotspots[conf_col] == 99).sum()
            n_95 = (hotspots[conf_col] == 95).sum()
            logger.info("  %s: %d celdas 99%%, %d celdas 95%%", period_name, n_99, n_95)

    return hotspots


def load_hotspots(settings_obj: Settings | None = None) -> gpd.GeoDataFrame | None:
    """Carga hotspots Gi* si existe."""
    s = settings_obj or _get_settings()
    path = s.hotspots_path
    if path.exists():
        return gpd.read_file(path)
    return None
