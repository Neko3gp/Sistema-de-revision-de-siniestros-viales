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


def detect_duplicate_accidents(
    accidents: gpd.GeoDataFrame,
    settings_obj: Settings | None = None,
) -> pd.DataFrame:
    """Detecta posibles duplicados en siniestros.

    Criterios:
    - Mismo `id_unico` (PK)
    - Mismas coordenadas + mismo año + misma hora + misma calle1/calle2

    Returns:
        DataFrame con filas duplicadas (incluyendo la primera ocurrencia).
    """
    settings_obj or _get_settings()

    # Duplicados exactos por PK
    dup_pk = accidents[accidents.duplicated(subset=["id_unico"], keep=False)]

    # Duplicados por coordenadas + tiempo + calles (geocodificación apilada potencial)
    coords_cols = ["latitud", "longitud", "año", "hora", "minutos", "calle1_norm", "calle2_norm"]
    available = [c for c in coords_cols if c in accidents.columns]
    dup_geo = pd.DataFrame()
    if len(available) >= 4:
        dup_geo = accidents[accidents.duplicated(subset=available, keep=False)]

    # Combinar
    dup_all = pd.concat([dup_pk, dup_geo]).drop_duplicates(subset=["id_unico"])
    return dup_all.sort_values("id_unico").reset_index(drop=True)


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

    Returns:
        Dict con inconsistencias detectadas.
    """
    # Mapeo esperado
    expected = {
        "Fatal": 10,
        "Lesionados": 5,  # o 2 para leves, pero no distinguimos aquí
        "Solo daños": 1,
    }

    inconsistencies = []
    for clase, expected_sev in expected.items():
        mask = accidents["clase"] == clase
        if mask.any():
            actual = accidents.loc[mask, "indice_severidad"]
            # Permitir pequeña tolerancia
            mismatched = actual[(actual - expected_sev).abs() > 0.5]
            if len(mismatched) > 0:
                inconsistencies.append({
                    "clase": clase,
                    "expected_severidad": expected_sev,
                    "n_mismatched": len(mismatched),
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
            "n_duplicates_pk": int(detect_duplicate_accidents(accidents, s)["id_unico"].nunique()),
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
