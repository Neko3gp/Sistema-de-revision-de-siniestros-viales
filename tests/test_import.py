"""Tests básicos de importación y carga de datos."""

import pytest


def test_import_siniestros_package():
    """El paquete siniestros debe poder importarse sin errores."""
    import siniestros  # noqa: F401
    assert hasattr(siniestros, "__version__")


def test_import_settings():
    """settings.py debe cargarse y exponer Settings."""
    from siniestros.settings import Settings
    assert Settings is not None


def test_import_analytics_ranking():
    """analytics.ranking debe importarse."""
    from siniestros.analytics import ranking  # noqa: F401


def test_import_io_loaders():
    """io.loaders debe importarse."""
    from siniestros.io import loaders  # noqa: F401


def test_import_reports_pdf():
    """reports.pdf_ficha debe importarse."""
    from siniestros.reports import pdf_ficha  # noqa: F401


def test_import_map_build():
    """map.build_map debe importarse."""
    from siniestros.map import build_map  # noqa: F401


def test_import_cli():
    """cli debe importarse."""
    from siniestros import cli  # noqa: F401


@pytest.mark.data
def test_load_gpkg_files():
    """Los 3 GeoPackage procesados deben cargarse y tener columnas esperadas."""
    import geopandas as gpd

    accidents = gpd.read_file("data/processed/siniestros_asignados.gpkg")
    segments = gpd.read_file("data/processed/tramos_con_metricas.gpkg")
    points = gpd.read_file("data/processed/puntos_criticos.gpkg")

    # Columnas mínimas esperadas
    assert "id_unico" in accidents.columns
    assert "indice_severidad" in accidents.columns
    assert "geometry" in accidents.columns

    assert "n_todos" in segments.columns
    assert "sev_todos" in segments.columns
    assert "geometry" in segments.columns

    assert "n_siniestros" in points.columns
    assert "severidad" in points.columns
    assert "geometry" in points.columns

    # Cantidades básicas
    assert len(accidents) > 1000
    assert len(segments) > 1000
    assert len(points) > 10


@pytest.mark.data
def test_rankings_return_ordered_frames():
    """Los rankings deben devolver DataFrames ordenados por severidad descendente."""
    from siniestros.analytics.ranking import (
        intersection_ranking,
        road_ranking,
        segment_ranking,
        zone_ranking,
    )
    from siniestros.io.loaders import load_data

    accidents, segments, points = load_data()

    inter = intersection_ranking(accidents)
    seg = segment_ranking(segments)
    road = road_ranking(segments)
    zone = zone_ranking(points)

    for df, name in [(inter, "intersections"), (seg, "segments"), (road, "roads"), (zone, "zones")]:
        assert len(df) > 0, f"{name} ranking empty"
        if "severidad" in df.columns:
            # Verificar orden descendente (no estricto por empates)
            sev = df["severidad"].values
            assert all(sev[i] >= sev[i + 1] for i in range(len(sev) - 1)), f"{name} not sorted by severidad"
        elif "sev_todos" in df.columns:
            sev = df["sev_todos"].values
            assert all(sev[i] >= sev[i + 1] for i in range(len(sev) - 1)), f"{name} not sorted by sev_todos"
