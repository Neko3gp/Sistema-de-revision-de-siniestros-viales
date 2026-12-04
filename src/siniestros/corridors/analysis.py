"""Análisis de corredores viales y fichas de corredor (Plan v1, Fase D)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

import geopandas as gpd
import numpy as np

if TYPE_CHECKING:
    from ..settings import Settings


def _get_settings() -> Settings:
    from ..settings import settings
    return settings


def identify_corridors(
    segments: gpd.GeoDataFrame,
    min_length_km: float = 2.0,
    min_segments: int = 5,
    settings_obj: Settings | None = None,
) -> gpd.GeoDataFrame:
    """Identifica corredores viales contiguos por vialidad canónica.

    Args:
        segments: Tramos viales con vialidad_canon y geometría.
        min_length_km: Longitud mínima del corredor (km).
        min_segments: Mínimo tramos para formar corredor.
        settings_obj: Configuración.

    Returns:
        GeoDataFrame con corredores identificados.
    """
    s = settings_obj or _get_settings()

    # Asegurar CRS métrico
    if segments.crs != s.crs_metric:
        segments = segments.to_crs(s.crs_metric)

    # Agrupar por vialidad canónica
    corridors = segments.groupby("vialidad_canon").agg(
        n_segments=("id_tramo", "count"),
        total_length_m=("longitud_m", "sum"),
        total_crashes=("n_todos", "sum"),
        total_severity=("sev_todos", "sum"),
        fatal_crashes=("fatales_todos", "sum"),
        n_fatal=("fatales_todos", "sum"),
        n_dead=("muertos_todos", "sum"),
        n_injured=("heridos_todos", "sum"),
        n_pedestrian=("n_peaton", "sum"),
        n_cyclist=("n_ciclista", "sum"),
        n_motorcycle=("n_moto", "sum"),
        geometry=("geometry", lambda geoms: geoms.union_all() if hasattr(geoms, "union_all") else geoms.unary_union),
    ).reset_index()

    # Calcular severity_rate después del groupby (más eficiente)
    # Longitud total en km por corredor
    length_km_by_corridor = segments.groupby("vialidad_canon")["longitud_m"].sum() / 1000
    corridors = corridors.merge(length_km_by_corridor.rename("total_length_km"), on="vialidad_canon", how="left")
    corridors["severity_rate"] = corridors["total_severity"] / corridors["total_length_km"].replace(0, np.nan)

    corridors["total_length_km"] = corridors["total_length_m"] / 1000

    # Filtrar por criterios mínimos
    corridors = corridors[
        (corridors["total_length_km"] >= min_length_km) &
        (corridors["n_segments"] >= min_segments)
    ].copy()

    # Calcular métricas adicionales
    corridors["crash_rate_per_km"] = corridors["total_crashes"] / corridors["total_length_km"]
    corridors["severity_rate_per_km"] = corridors["total_severity"] / corridors["total_length_km"]
    corridors["fatal_rate"] = corridors["fatal_crashes"] / corridors["total_crashes"].replace(0, np.nan)
    corridors["vulnerable_rate"] = (corridors["n_pedestrian"] + corridors["n_cyclist"] + corridors["n_motorcycle"]) / corridors["total_crashes"].replace(0, np.nan)

    # Asignar ID de corredor
    corridors["corridor_id"] = range(1, len(corridors) + 1)

    return gpd.GeoDataFrame(corridors, crs=s.crs_metric)


def analyze_corridor_gaps(
    corridor: gpd.GeoDataFrame,
    signals_gdf: gpd.GeoDataFrame | None = None,
    crossings_gdf: gpd.GeoDataFrame | None = None,
    settings_obj: Settings | None = None,
) -> dict:
    """Analiza brechas en un corredor (semáforos, cruces peatonales, iluminación).

    Args:
        corridor: GeoDataFrame con una fila (el corredor).
        signals_gdf: Semáforos (opcional).
        crossings_gdf: Cruces peatonales (opcional).
        settings_obj: Configuración.

    Returns:
        Dict con análisis de brechas.
    """
    s = settings_obj or _get_settings()

    if corridor.crs != s.crs_metric:
        corridor = corridor.to_crs(s.crs_metric)

    geom = corridor.geometry.iloc[0]
    length_km = corridor["total_length_km"].iloc[0]

    result = {
        "corridor_id": int(corridor["corridor_id"].iloc[0]),
        "vialidad": corridor["vialidad_canon"].iloc[0],
        "length_km": length_km,
        "gaps": [],
    }

    # Análisis de semáforos
    if signals_gdf is not None and len(signals_gdf) > 0:
        if signals_gdf.crs != s.crs_metric:
            signals_gdf = signals_gdf.to_crs(s.crs_metric)

        # Semáforos dentro del corredor (buffer)
        corridor_buffer = geom.buffer(50)  # 50m a cada lado
        signals_in_corridor = signals_gdf[signals_gdf.intersects(corridor_buffer)]

        if len(signals_in_corridor) > 0:
            # Distancia entre semáforos consecutivos
            signal_coords = np.column_stack([signals_in_corridor.geometry.x, signals_in_corridor.geometry.y])
            if len(signal_coords) > 1:
                from scipy.spatial.distance import pdist
                dists = pdist(signal_coords)
                avg_spacing = np.mean(dists) / 1000  # km
                max_spacing = np.max(dists) / 1000

                result["signals_count"] = len(signals_in_corridor)
                result["avg_signal_spacing_km"] = avg_spacing
                result["max_signal_spacing_km"] = max_spacing

                # Detectar brechas > 1km sin semáforo
                if max_spacing > 1.0:
                    result["gaps"].append({
                        "type": "signal_spacing",
                        "severity": "high" if max_spacing > 2.0 else "medium",
                        "description": f"Tramo de {max_spacing:.1f}km sin semáforo",
                        "recommendation": "Evaluar instalación de semáforo en punto medio",
                    })

    # Análisis de cruces peatonales
    if crossings_gdf is not None and len(crossings_gdf) > 0:
        if crossings_gdf.crs != s.crs_metric:
            crossings_gdf = crossings_gdf.to_crs(s.crs_metric)

        crossings_in_corridor = crossings_gdf[crossings_gdf.intersects(corridor_buffer)]
        result["crossings_count"] = len(crossings_in_corridor)

        if length_km > 0:
            crossings_per_km = len(crossings_in_corridor) / length_km
            result["crossings_per_km"] = crossings_per_km

            if crossings_per_km < 0.5:  # Menos de 1 cruce cada 2km
                result["gaps"].append({
                    "type": "pedestrian_crossing",
                    "severity": "high" if crossings_per_km < 0.2 else "medium",
                    "description": f"Solo {crossings_per_km:.1f} cruces peatonales por km",
                    "recommendation": "Instalar cruces peatonales seguros cada 500-800m",
                })

    # Brechas de iluminación (placeholder - requeriría datos de alumbrado)
    result["lighting_gaps"] = "requires_lighting_data"

    return result


def generate_corridor_ficha(
    corridor: gpd.GeoDataFrame,
    gaps_analysis: dict,
    recommendations: list[dict] | None = None,
    settings_obj: Settings | None = None,
) -> Path:
    """Genera ficha PDF del corredor."""
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    s = settings_obj or _get_settings()
    output_dir = s.outputs_dir / "corridors" / "fichas"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / f"ficha_corredor_{corridor['corridor_id'].iloc[0]:03d}_{corridor['vialidad_canon'].iloc[0].replace(' ', '_')}.pdf"

    with PdfPages(output_path) as pdf:
        # Página 1: Resumen general
        fig = plt.figure(figsize=(8.27, 11.69))
        fig.text(0.08, 0.95, f"Ficha de Corredor: {corridor['vialidad_canon'].iloc[0]}", fontsize=18, weight="bold")
        fig.text(0.08, 0.91, f"ID: {corridor['corridor_id'].iloc[0]}", fontsize=12)

        y = 0.85
        info_lines = [
            f"Longitud: {corridor['total_length_km'].iloc[0]:.2f} km",
            f"Tramos: {int(corridor['n_segments'].iloc[0])}",
            f"Siniestros totales: {int(corridor['total_crashes'].iloc[0])}",
            f"Severidad total: {int(corridor['total_severity'].iloc[0])}",
            f"Siniestros fatales: {int(corridor['fatal_crashes'].iloc[0])}",
            f"Muertos: {int(corridor['n_dead'].iloc[0])}, Heridos: {int(corridor['n_injured'].iloc[0])}",
            f"Peatones: {int(corridor['n_pedestrian'].iloc[0])}, Ciclistas: {int(corridor['n_cyclist'].iloc[0])}, Motos: {int(corridor['n_motorcycle'].iloc[0])}",
            f"Tasa siniestros/km: {corridor['crash_rate_per_km'].iloc[0]:.1f}",
            f"Tasa severidad/km: {corridor['severity_rate_per_km'].iloc[0]:.1f}",
        ]
        for line in info_lines:
            fig.text(0.08, y, line, fontsize=10)
            y -= 0.035

        pdf.savefig(fig, bbox_inches="tight")
        plt.close(fig)

        # Página 2: Análisis de brechas
        fig = plt.figure(figsize=(8.27, 11.69))
        fig.text(0.08, 0.95, "Análisis de Brechas y Deficiencias", fontsize=16, weight="bold")
        y = 0.88

        if "signals_count" in gaps_analysis:
            fig.text(0.08, y, f"Semáforos en corredor: {gaps_analysis['signals_count']}", fontsize=11, weight="bold")
            y -= 0.03
            if "avg_signal_spacing_km" in gaps_analysis:
                fig.text(0.08, y, f"Espaciamiento promedio: {gaps_analysis['avg_signal_spacing_km']:.2f} km", fontsize=10)
                y -= 0.03
                fig.text(0.08, y, f"Máximo espaciamiento: {gaps_analysis['max_signal_spacing_km']:.2f} km", fontsize=10)
                y -= 0.03

        if "crossings_count" in gaps_analysis:
            fig.text(0.08, y, f"Cruces peatonales: {gaps_analysis['crossings_count']}", fontsize=11, weight="bold")
            y -= 0.03
            if "crossings_per_km" in gaps_analysis:
                fig.text(0.08, y, f"Densidad: {gaps_analysis['crossings_per_km']:.2f} cruces/km", fontsize=10)
                y -= 0.03

        y -= 0.02
        fig.text(0.08, y, "Brechas detectadas:", fontsize=11, weight="bold")
        y -= 0.03

        for gap in gaps_analysis.get("gaps", []):
            fig.text(0.08, y, f"• [{gap['severity'].upper()}] {gap['type']}: {gap['description']}", fontsize=10)
            y -= 0.025
            fig.text(0.12, y, f"  → {gap['recommendation']}", fontsize=9, style="italic")
            y -= 0.03

        pdf.savefig(fig, bbox_inches="tight")
        plt.close(fig)

        # Página 3: Recomendaciones
        if recommendations:
            fig = plt.figure(figsize=(8.27, 11.69))
            fig.text(0.08, 0.95, "Recomendaciones Priorizadas", fontsize=16, weight="bold")
            y = 0.88
            for i, rec in enumerate(recommendations[:10], 1):
                fig.text(0.08, y, f"{i}. {rec.get('cm_nombre', rec.get('name', 'N/A'))}", fontsize=11, weight="bold")
                y -= 0.03
                fig.text(0.12, y, f"Tipo: {rec.get('cm_tipo', rec.get('type', 'N/A'))} | Costo: {rec.get('cm_costo', rec.get('cost', 'N/A'))}", fontsize=9)
                y -= 0.025
                fig.text(0.12, y, f"Efectividad: {rec.get('cm_efectividad', rec.get('effectiveness', 'N/A'))}", fontsize=9)
                y -= 0.025
                if 'bcr' in rec:
                    fig.text(0.12, y, f"B/C: {rec['bcr']:.1f} | Eficiencia: {rec.get('efficiency_score', 0):.1f}", fontsize=9)
                    y -= 0.025
                y -= 0.02
            pdf.savefig(fig, bbox_inches="tight")
            plt.close(fig)

    return output_path


def run_corridor_analysis(
    segments: gpd.GeoDataFrame,
    signals_gdf: gpd.GeoDataFrame | None = None,
    crossings_gdf: gpd.GeoDataFrame | None = None,
    settings_obj: Settings | None = None,
) -> gpd.GeoDataFrame:
    """Ejecuta análisis completo de corredores y genera fichas."""
    s = settings_obj or _get_settings()

    logging.info("Identificando corredores...")
    corridors = identify_corridors(segments, settings_obj=s)

    if len(corridors) == 0:
        logging.warning("No se identificaron corredores con los criterios mínimos.")
        return corridors

    logging.info(f"Corredores identificados: {len(corridors)}")

    # Análisis de brechas por corredor
    all_gaps = []
    for _, corr in corridors.iterrows():
        gaps = analyze_corridor_gaps(
            corr.to_frame().T,
            signals_gdf=signals_gdf,
            crossings_gdf=crossings_gdf,
            settings_obj=s,
        )
        all_gaps.append(gaps)

    # Guardar resultados
    corridors_path = s.outputs_dir / "corridors" / "corridors.gpkg"
    corridors_path.parent.mkdir(parents=True, exist_ok=True)
    corridors.to_file(corridors_path, driver="GPKG")

    gaps_path = s.outputs_dir / "corridors" / "gaps_analysis.json"
    import json
    gaps_path.write_text(json.dumps(all_gaps, indent=2, default=str), encoding="utf-8")

    # Generar fichas PDF
    for _, corr in corridors.iterrows():
        corr_gaps = next((g for g in all_gaps if g["corridor_id"] == corr["corridor_id"]), {})
        generate_corridor_ficha(
            corr.to_frame().T,
            corr_gaps,
            settings_obj=s,
        )

    logging.info(f"Análisis de corredores completado: {len(corridors)} corredores")
    return corridors
