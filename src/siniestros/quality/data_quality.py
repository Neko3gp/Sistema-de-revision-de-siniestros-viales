"""Chequeos de calidad de datos y deduplicación (Plan v1, Fase A1)."""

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


def _duplicate_event_key(accidents: pd.DataFrame) -> list[str]:
    """Clave de evento duplicado con las columnas disponibles.

    La fecha completa es obligatoria para no marcar como duplicados siniestros
    distintos que solo comparten año/hora/lugar. Se prefiere `fecha`; si no
    existe se usa `fecha_dt` y, en último instancia, año/mes/día.
    """
    if "fecha" in accidents.columns:
        date_cols = ["fecha"]
    elif "fecha_dt" in accidents.columns:
        date_cols = ["fecha_dt"]
    else:
        date_cols = [c for c in ["año", "mes", "dia"] if c in accidents.columns]

    detail_cols = [
        c
        for c in ["hora", "minutos", "latitud", "longitud", "calle1_norm", "calle2_norm"]
        if c in accidents.columns
    ]
    return date_cols + detail_cols


def check_duplicate_ids(accidents: pd.DataFrame) -> dict:
    """Verifica la unicidad real de `id_unico` (PK)."""
    if "id_unico" not in accidents.columns:
        return {"n_duplicate_ids": 0, "n_rows_with_duplicate_id": 0}
    mask = accidents.duplicated(subset=["id_unico"], keep=False)
    return {
        "n_duplicate_ids": int(accidents.loc[mask, "id_unico"].nunique()),
        "n_rows_with_duplicate_id": int(mask.sum()),
    }


def duplicate_event_stats(
    accidents: gpd.GeoDataFrame,
    settings_obj: Settings | None = None,
) -> dict:
    """Estadísticas de eventos duplicados según la clave fecha+hora+lugar+calles."""
    settings_obj or _get_settings()
    key = _duplicate_event_key(accidents)
    n_before = int(len(accidents))
    stats = {
        "key": key,
        "n_rows_before": n_before,
        "n_rows_after": n_before,
        "n_rows_to_drop": 0,
        "n_duplicate_groups": 0,
        "removed_by_year": {},
    }
    if n_before == 0 or not key:
        return stats

    ordered = accidents.sort_values("id_unico") if "id_unico" in accidents.columns else accidents
    drop_mask = ordered.duplicated(subset=key, keep="first")
    stats["n_rows_to_drop"] = int(drop_mask.sum())
    stats["n_rows_after"] = n_before - stats["n_rows_to_drop"]

    if stats["n_rows_to_drop"]:
        in_groups = ordered[ordered.duplicated(subset=key, keep=False)]
        stats["n_duplicate_groups"] = int(in_groups.groupby(key, dropna=False).ngroups)
        if "año" in ordered.columns:
            removed = ordered.loc[drop_mask, "año"]
            stats["removed_by_year"] = {
                str(int(year)): int(count)
                for year, count in removed.value_counts().sort_index().items()
            }
    return stats


def deduplicate_accidents(
    accidents: gpd.GeoDataFrame,
    settings_obj: Settings | None = None,
) -> tuple[gpd.GeoDataFrame, dict]:
    """Elimina duplicados de evento conservando la primera ocurrencia.

    Un duplicado es una fila con la misma fecha, hora, minutos, coordenadas y
    calles normalizadas que otra ya vista (mismo evento capturado dos veces con
    distinto `id_unico`). No modifica los archivos fuente.

    Returns:
        Tupla (GeoDataFrame sin duplicados, estadísticas de la deduplicación).
    """
    stats = duplicate_event_stats(accidents, settings_obj)
    if stats["n_rows_to_drop"] == 0:
        return accidents.copy(), stats

    key = stats["key"]
    ordered = accidents.sort_values("id_unico") if "id_unico" in accidents.columns else accidents
    cleaned = ordered.loc[~ordered.duplicated(subset=key, keep="first")].copy()
    return cleaned.reset_index(drop=True), stats


def detect_duplicate_accidents(
    accidents: gpd.GeoDataFrame,
    settings_obj: Settings | None = None,
) -> pd.DataFrame:
    """Detecta eventos duplicados por fecha + hora + coordenadas + calles.

    La PK (`id_unico`) se revisa por separado con `check_duplicate_ids`, porque
    es única en la fuente y no detecta el mismo evento capturado dos veces.

    Returns:
        DataFrame con todas las filas que pertenecen a un grupo duplicado.
    """
    settings_obj or _get_settings()
    key = _duplicate_event_key(accidents)
    if not key or len(accidents) == 0:
        return accidents.iloc[0:0].reset_index(drop=True)
    mask = accidents.duplicated(subset=key, keep=False)
    duplicates = accidents.loc[mask].copy()
    if "id_unico" in duplicates.columns:
        duplicates = duplicates.sort_values(key + ["id_unico"])
    return duplicates.reset_index(drop=True)


def detect_stacked_points(
    accidents: gpd.GeoDataFrame,
    distance_threshold_m: float = 1.0,
    settings_obj: Settings | None = None,
) -> gpd.GeoDataFrame:
    """Detecta puntos apilados (mismas coordenadas o distancia < umbral).

    Args:
        accidents: GeoDataFrame con geometría en CRS métrico (EPSG:32613).
        distance_threshold_m: Distancia máxima para considerar "apilados" (metros).
        settings_obj: Configuración opcional.

    Returns:
        GeoDataFrame con columna `stacked_group` (ID de grupo) y `n_stacked` (conteo).
    """
    s = settings_obj or _get_settings()

    # Asegurar CRS métrico
    gdf = accidents.copy()
    if gdf.crs != s.crs_metric:
        gdf = gdf.to_crs(s.crs_metric)

    # Buffer y dissolve para encontrar grupos superpuestos
    buffered = gdf.copy()
    buffered["geometry"] = buffered.geometry.buffer(distance_threshold_m)

    # Agrupar por intersección de buffers (aproximado: misma coordenada redondeada)
    # Método más eficiente: redondear coordenadas
    gdf["x_round"] = gdf.geometry.x.round(0)  # redondear a 1m
    gdf["y_round"] = gdf.geometry.y.round(0)

    groups = gdf.groupby(["x_round", "y_round"]).size().reset_index(name="n_stacked")
    groups = groups[groups["n_stacked"] > 1]

    if len(groups) == 0:
        gdf["stacked_group"] = -1
        gdf["n_stacked"] = 1
        return gdf.drop(columns=["x_round", "y_round"])

    # Asignar ID de grupo
    groups["stacked_group"] = range(len(groups))
    gdf = gdf.merge(groups[["x_round", "y_round", "stacked_group", "n_stacked"]],
                    on=["x_round", "y_round"], how="left")
    gdf["stacked_group"] = gdf["stacked_group"].fillna(-1).astype(int)
    gdf["n_stacked"] = gdf["n_stacked"].fillna(1).astype(int)

    return gdf.drop(columns=["x_round", "y_round"])


def check_2021_anomaly(
    accidents: gpd.GeoDataFrame,
    settings_obj: Settings | None = None,
) -> dict:
    """Analiza el salto atípico de registros en 2021.

    Returns:
        Dict con métricas y banderas de alerta.
    """
    settings_obj or _get_settings()

    yearly = accidents.groupby("año").agg(
        n=("id_unico", "count"),
        n_fatal=("clase", lambda x: (x == "Fatal").sum()),
        n_peaton=("involucra_peaton", "sum"),
        n_moto=("involucra_moto", "sum"),
    ).reset_index()

    if 2021 not in yearly["año"].values:
        return {"alert": False, "reason": "2021 no presente en datos"}

    row_2021 = yearly[yearly["año"] == 2021].iloc[0]
    row_2020 = yearly[yearly["año"] == 2020].iloc[0] if 2020 in yearly["año"].values else None
    row_2022 = yearly[yearly["año"] == 2022].iloc[0] if 2022 in yearly["año"].values else None

    pct_change_2020 = ((row_2021["n"] - row_2020["n"]) / row_2020["n"] * 100) if row_2020 is not None else None
    pct_change_2022 = ((row_2022["n"] - row_2021["n"]) / row_2021["n"] * 100) if row_2022 is not None else None

    # Alerta si cambio > 50% respecto a años adyacentes
    alert = False
    reasons = []
    if pct_change_2020 is not None and abs(pct_change_2020) > 50:
        alert = True
        reasons.append(f"Cambio 2020→2021: {pct_change_2020:.1f}%")
    if pct_change_2022 is not None and abs(pct_change_2022) > 50:
        alert = True
        reasons.append(f"Cambio 2021→2022: {pct_change_2022:.1f}%")

    return {
        "alert": alert,
        "reasons": reasons,
        "yearly_counts": yearly.set_index("año")["n"].to_dict(),
        "pct_change_2020": pct_change_2020,
        "pct_change_2022": pct_change_2022,
        "row_2021": row_2021.to_dict(),
    }


def check_coordinate_quality(
    accidents: gpd.GeoDataFrame,
    settings_obj: Settings | None = None,
) -> dict:
    """Verifica calidad de coordenadas.

    Returns:
        Dict con conteos de coordenadas nulas, fuera de rango, etc.
    """
    settings_obj or _get_settings()

    total = len(accidents)
    null_coords = accidents.geometry.isna().sum()
    null_latlon = accidents[["latitud", "longitud"]].isna().any(axis=1).sum() if "latitud" in accidents.columns else 0

    # Fuera de rango esperado para Chihuahua (aprox)
    # Chihuahua city: ~28.6 N, -106.1 W
    if "latitud" in accidents.columns and "longitud" in accidents.columns:
        out_of_bounds = (
            (accidents["latitud"] < 27) | (accidents["latitud"] > 30) |
            (accidents["longitud"] < -108) | (accidents["longitud"] > -104)
        ).sum()
    else:
        out_of_bounds = 0

    # Coordenadas (0,0) o muy cercanas
    zero_coords = 0
    if "latitud" in accidents.columns and "longitud" in accidents.columns:
        zero_coords = ((accidents["latitud"].abs() < 0.001) & (accidents["longitud"].abs() < 0.001)).sum()

    return {
        "total": total,
        "null_geometry": int(null_coords),
        "null_latlon": int(null_latlon),
        "out_of_bounds_chihuahua": int(out_of_bounds),
        "zero_coords": int(zero_coords),
        "pct_null_geometry": null_coords / total * 100 if total > 0 else 0,
        "pct_out_of_bounds": out_of_bounds / total * 100 if total > 0 else 0,
    }


def check_severity_consistency(
    accidents: gpd.GeoDataFrame,
    settings_obj: Settings | None = None,
) -> dict:
    """Verifica consistencia entre `clase` e `indice_severidad`.

    Rangos esperados por etiqueta real de `clase`:
    - "Sólo daños": 1
    - "No fatal": 3–5
    - "Fatal": 10–12

    Returns:
        Dict con inconsistencias detectadas.
    """
    expected = {
        "Sólo daños": (1, 1),
        "No fatal": (3, 5),
        "Fatal": (10, 12),
    }

    inconsistencies = []
    for clase, (sev_min, sev_max) in expected.items():
        mask = accidents["clase"] == clase
        if mask.any():
            actual = accidents.loc[mask, "indice_severidad"]
            mismatched = actual[(actual < sev_min) | (actual > sev_max)]
            if len(mismatched) > 0:
                inconsistencies.append({
                    "clase": clase,
                    "expected_severidad_range": f"{sev_min}-{sev_max}",
                    "n_mismatched": int(len(mismatched)),
                    "example_values": mismatched.unique()[:5].tolist(),
                })

    return {
        "inconsistencies": inconsistencies,
        "total_checked": len(accidents),
    }


def run_quality_checks(
    accidents: gpd.GeoDataFrame,
    segments: gpd.GeoDataFrame | None = None,
    points: gpd.GeoDataFrame | None = None,
    settings_obj: Settings | None = None,
) -> dict:
    """Ejecuta todos los chequeos de calidad y retorna reporte consolidado."""
    s = settings_obj or _get_settings()

    report = {
        "duplicates": {
            **check_duplicate_ids(accidents),
            **duplicate_event_stats(accidents, s),
        },
        "stacked_points": {
            "n_groups": 0,
            "max_stacked": 1,
        },
        "y2021_anomaly": check_2021_anomaly(accidents, s),
        "coordinate_quality": check_coordinate_quality(accidents, s),
        "severity_consistency": check_severity_consistency(accidents, s),
    }

    # Puntos apilados
    stacked = detect_stacked_points(accidents, settings_obj=s)
    n_groups = (stacked["stacked_group"] >= 0).sum()
    max_stacked = stacked["n_stacked"].max()
    report["stacked_points"]["n_groups"] = int(n_groups)
    report["stacked_points"]["max_stacked"] = int(max_stacked)
    report["stacked_points"]["pct_stacked"] = n_groups / len(accidents) * 100 if len(accidents) > 0 else 0

    # Resumen general
    report["summary"] = {
        "total_accidents": len(accidents),
        "total_segments": len(segments) if segments is not None else 0,
        "total_points": len(points) if points is not None else 0,
        "alerts": [],
    }

    # Alertas
    if report["y2021_anomaly"]["alert"]:
        report["summary"]["alerts"].append("Y2021_ANOMALY: " + "; ".join(report["y2021_anomaly"]["reasons"]))
    if report["coordinate_quality"]["pct_null_geometry"] > 1:
        report["summary"]["alerts"].append(f"HIGH_NULL_GEOMETRY: {report['coordinate_quality']['pct_null_geometry']:.1f}%")
    if report["coordinate_quality"]["pct_out_of_bounds"] > 1:
        report["summary"]["alerts"].append(f"OUT_OF_BOUNDS_COORDS: {report['coordinate_quality']['pct_out_of_bounds']:.1f}%")
    if report["severity_consistency"]["inconsistencies"]:
        report["summary"]["alerts"].append("SEVERITY_MISMATCH")
    if report["stacked_points"]["pct_stacked"] > 5:
        report["summary"]["alerts"].append(f"HIGH_STACKED_POINTS: {report['stacked_points']['pct_stacked']:.1f}%")

    return report


def export_quality_report(
    report: dict,
    output_path: Path,
    settings_obj: Settings | None = None,
) -> Path:
    """Exporta reporte de calidad a JSON."""
    import json
    settings_obj or _get_settings()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return output_path
