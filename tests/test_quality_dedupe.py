"""Regresiones de deduplicacion y consistencia de severidad (Fase A1)."""

from __future__ import annotations

from datetime import datetime

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import Point

from siniestros.quality import (
    check_severity_consistency,
    deduplicate_accidents,
    detect_duplicate_accidents,
)


def _gdf(rows: list[dict]) -> gpd.GeoDataFrame:
    df = pd.DataFrame(rows)
    df["geometry"] = [
        Point(xy[0], xy[1])
        for xy in zip(df.longitud, df.latitud, strict=False)
    ]
    return gpd.GeoDataFrame(df, crs="EPSG:4326")


def test_dedupe_elimina_mismo_evento_fecha_hora_lugar():
    """Misma fecha+hora+coordenadas+calles con distinto id_unico es duplicado."""
    base = {
        "fecha": datetime(2021, 9, 2),
        "año": 2021,
        "hora": 10,
        "minutos": 45,
        "latitud": 28.56765,
        "longitud": -106.14426,
        "calle1_norm": "presa chihuahua",
        "calle2_norm": "carretera a cuauhtemoc",
        "clase": "Sólo daños",
        "indice_severidad": 1,
    }
    gdf = _gdf([{**base, "id_unico": 1}, {**base, "id_unico": 2}])

    # detectar: ambas filas son duplicados
    dups = detect_duplicate_accidents(gdf)
    assert len(dups) == 2

    # deduplicar: conserva la primera (id_unico=1), elimina 1 fila
    cleaned, stats = deduplicate_accidents(gdf)
    assert len(cleaned) == 1
    assert stats["n_rows_to_drop"] == 1
    assert stats["removed_by_year"].get("2021", 0) == 1
    assert cleaned.iloc[0]["id_unico"] == 1


def test_dedupe_no_elimina_distinta_hora():
    """Mismo lugar y fecha pero distinta hora NO es duplicado."""
    base = {
        "fecha": datetime(2021, 9, 2),
        "hora": 10,
        "minutos": 45,
        "latitud": 28.56765,
        "longitud": -106.14426,
        "calle1_norm": "presa chihuahua",
        "calle2_norm": "carretera a cuauhtemoc",
        "clase": "Sólo daños",
        "indice_severidad": 1,
    }
    gdf = _gdf([{**base, "id_unico": 1, "hora": 10}, {**base, "id_unico": 2, "hora": 11}])
    cleaned, stats = deduplicate_accidents(gdf)
    assert len(cleaned) == 2
    assert stats["n_rows_to_drop"] == 0


def test_severidad_etiquetas_reales():
    """Etiquetas reales con severidad dentro de rango: sin inconsistencias."""
    gdf = _gdf(
        [
            {"id_unico": 1, "fecha": datetime(2021, 1, 1), "hora": 0, "minutos": 0,
             "latitud": 28.0, "longitud": -106.0, "calle1_norm": "a", "calle2_norm": "b",
             "clase": "Sólo daños", "indice_severidad": 1},
            {"id_unico": 2, "fecha": datetime(2021, 1, 1), "hora": 0, "minutos": 0,
             "latitud": 28.0, "longitud": -106.0, "calle1_norm": "a", "calle2_norm": "b",
             "clase": "No fatal", "indice_severidad": 4},
            {"id_unico": 3, "fecha": datetime(2021, 1, 1), "hora": 0, "minutos": 0,
             "latitud": 28.0, "longitud": -106.0, "calle1_norm": "a", "calle2_norm": "b",
             "clase": "Fatal", "indice_severidad": 11},
        ]
    )
    res = check_severity_consistency(gdf)
    assert res["inconsistencies"] == []
    assert res["total_checked"] == 3


def test_severidad_fuera_de_rango_se_detecta():
    """Fatal con severidad 2 es inconsistencia."""
    gdf = _gdf(
        [
            {"id_unico": 1, "fecha": datetime(2021, 1, 1), "hora": 0, "minutos": 0,
             "latitud": 28.0, "longitud": -106.0, "calle1_norm": "a", "calle2_norm": "b",
             "clase": "Fatal", "indice_severidad": 2},
        ]
    )
    res = check_severity_consistency(gdf)
    assert len(res["inconsistencies"]) == 1
    assert res["inconsistencies"][0]["clase"] == "Fatal"


@pytest.mark.data
def test_ranking_usa_indice_prioridad():
    """El ranking expone `indice_prioridad` y nunca `aforo_relativo`."""
    from siniestros.analytics.ranking import intersection_ranking
    from siniestros.io.loaders import load_data

    accidents, *_ = load_data()  # carga ya deduplicada
    inter = intersection_ranking(accidents)
    assert "indice_prioridad" in inter.columns
    assert "aforo_relativo" not in inter.columns
    assert (inter["indice_prioridad"] >= 0).all()
    assert (inter["indice_prioridad"] <= 100).all()
