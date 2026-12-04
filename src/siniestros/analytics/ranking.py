"""Cálculo de rankings de priorización (intersecciones, tramos, vialidades, zonas)."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import geopandas as gpd
import pandas as pd

if TYPE_CHECKING:
    from ..settings import Settings


def _get_settings() -> Settings:
    from ..settings import settings
    return settings


def _safe_text(value: object) -> str:
    """Normaliza texto: NaN -> '', colapsa espacios."""
    if pd.isna(value):
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def _relative_index(series: pd.Series) -> pd.Series:
    """Índice relativo 0-100 (min-max)."""
    values = pd.to_numeric(series, errors="coerce").fillna(0)
    if values.max() == values.min():
        return pd.Series(0.0, index=values.index)
    return (values - values.min()) / (values.max() - values.min()) * 100


def _scoring_weights(settings_obj: Settings | None = None) -> dict:
    """Obtiene pesos de priorización desde scoring.yaml."""
    s = settings_obj or _get_settings()
    return s.scoring


def intersection_ranking(
    accidents: gpd.GeoDataFrame,
    settings_obj: Settings | None = None,
) -> pd.DataFrame:
    """Ranking de intersecciones (cruces) por severidad y siniestros."""
    weights = _scoring_weights(settings_obj).get("intersection", {})
    w_sin = weights.get("siniestros", 0.55)
    w_sev = weights.get("severidad", 0.30)
    w_vul = weights.get("vulnerables", 0.15)

    data = accidents.copy()
    data["calle1_norm"] = data["calle1_norm"].map(_safe_text)
    data["calle2_norm"] = data["calle2_norm"].map(_safe_text)
    data = data[data["calle2_norm"] != ""].copy()
    data["cruce"] = data.apply(
        lambda row: " / ".join(sorted((row["calle1_norm"], row["calle2_norm"]))),
        axis=1,
    )
    result = (
        data.groupby("cruce", as_index=False)
        .agg(
            siniestros=("id_unico", "count"),
            severidad=("indice_severidad", "sum"),
            fatales=("clase", lambda s: (s == "Fatal").sum()),
            muertos=("totmuertos", "sum"),
            heridos=("totheridos", "sum"),
            peatones=("involucra_peaton", "sum"),
            motocicletas=("involucra_moto", "sum"),
            geometry=("geometry", lambda values: values.union_all().centroid),
        )
    )
    result["indice_prioridad"] = (
        w_sin * _relative_index(result["siniestros"])
        + w_sev * _relative_index(result["severidad"])
        + w_vul * _relative_index(result["peatones"] + result["motocicletas"])
    ).round(2)
    return result.sort_values(["severidad", "siniestros"], ascending=False).reset_index(drop=True)


def segment_ranking(
    segments: gpd.GeoDataFrame,
    settings_obj: Settings | None = None,
) -> pd.DataFrame:
    """Ranking de tramos viales por severidad y siniestros."""
    weights = _scoring_weights(settings_obj).get("segment", {})
    w_sin = weights.get("siniestros", 0.60)
    w_sev = weights.get("severidad", 0.25)
    w_sev_km = weights.get("severidad_km", 0.15)

    result = segments.copy()
    result["indice_prioridad"] = (
        w_sin * _relative_index(result["n_todos"])
        + w_sev * _relative_index(result["sev_todos"])
        + w_sev_km * _relative_index(result["sev_km_todos"])
    ).round(2)
    return result.sort_values(["sev_todos", "n_todos"], ascending=False).reset_index(drop=True)


def road_ranking(
    segments: gpd.GeoDataFrame,
    settings_obj: Settings | None = None,
) -> pd.DataFrame:
    """Ranking de vialidades (agregado por nombre canónico)."""
    weights = _scoring_weights(settings_obj).get("road", {})
    w_sin = weights.get("siniestros", 0.55)
    w_sev = weights.get("severidad", 0.30)
    w_vul = weights.get("vulnerables", 0.15)

    columns = [
        "vialidad_canon",
        "n_todos",
        "sev_todos",
        "fatales_todos",
        "muertos_todos",
        "heridos_todos",
        "longitud_m",
        "n_peaton",
        "n_moto",
    ]
    data = segments[[c for c in columns if c in segments.columns]].copy()
    data["vialidad_canon"] = data["vialidad_canon"].map(_safe_text)
    data = data[data["vialidad_canon"] != ""]
    result = data.groupby("vialidad_canon", as_index=False).sum(numeric_only=True)
    result["indice_prioridad"] = (
        w_sin * _relative_index(result["n_todos"])
        + w_sev * _relative_index(result["sev_todos"])
        + w_vul * _relative_index(result["n_peaton"] + result["n_moto"])
    ).round(2)
    return result.sort_values(["sev_todos", "n_todos"], ascending=False).reset_index(drop=True)


def zone_ranking(
    points: gpd.GeoDataFrame,
    settings_obj: Settings | None = None,
) -> pd.DataFrame:
    """Ranking de zonas calientes (puntos críticos / clusters)."""
    weights = _scoring_weights(settings_obj).get("zone", {})
    w_sin = weights.get("siniestros", 0.55)
    w_sev = weights.get("severidad", 0.30)
    w_vul = weights.get("vulnerables", 0.15)

    result = points.copy()
    result["indice_prioridad"] = (
        w_sin * _relative_index(result["n_siniestros"])
        + w_sev * _relative_index(result["severidad"])
        + w_vul * _relative_index(result["n_peaton_ciclista"])
    ).round(2)
    return result.sort_values(["severidad", "n_siniestros"], ascending=False).reset_index(drop=True)


def top_rows(frame: pd.DataFrame, limit: int = 50) -> pd.DataFrame:
    """Devuelve las primeras N filas de un ranking."""
    return frame.head(limit).copy()
