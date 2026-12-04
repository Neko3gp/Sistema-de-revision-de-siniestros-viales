"""Análisis de corredores semafóricos, capacidad y offsets (Plan v1, Fase E)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

import geopandas as gpd
import numpy as np
import pandas as pd

if TYPE_CHECKING:
    from ..settings import Settings


logger = logging.getLogger(__name__)


def _get_settings() -> Settings:
    from ..settings import settings
    return settings


# Import corridor functions
try:
    from ..corridors import analyze_corridor_gaps, identify_corridors
except ImportError:
    identify_corridors = None
    analyze_corridor_gaps = None


# ============================================================
# CAPACIDAD (HCM 6th Edition adaptado)
# ============================================================

def calculate_capacity(
    lanes: int,
    lane_width_m: float = 3.5,
    heavy_vehicle_pct: float = 0.05,
    grade_pct: float = 0.0,
    parking: bool = False,
    bus_blockage: int = 0,
    area_type: str = "urban",
    settings_obj: Settings | None = None,
) -> float:
    """Calcula capacidad de un tramo según HCM 6th Edition.

    Args:
        lanes: Número de carriles por sentido.
        lane_width_m: Ancho de carril (m).
        heavy_vehicle_pct: Porcentaje de vehículos pesados (0-1).
        grade_pct: Pendiente (%).
        parking: Estacionamiento lateral.
        bus_blockage: Paradas de autobús por hora.
        area_type: "urban", "suburban", "rural".
        settings_obj: Configuración.

    Returns:
        Capacidad en veh/h.
    """
    s = settings_obj or _get_settings()
    cfg = s.signals.get("capacity", {})

    base_sf = cfg.get("saturation_flow_rate", 1900)  # vphgpl
    f_w = cfg.get("lane_width_adjustment", 1.0)
    f_hv = cfg.get("heavy_vehicle_factor", 0.95)
    f_g = cfg.get("grade_factor", 1.0)
    f_p = cfg.get("parking_factor", 0.9)
    f_bb = cfg.get("bus_blockage_factor", 0.95)

    # Ajustes simplificados
    if lane_width_m < 3.0:
        f_w = 0.96
    elif lane_width_m < 3.3:
        f_w = 0.98
    else:
        f_w = 1.0

    f_hv = 1 / (1 + heavy_vehicle_pct * (1 / f_hv - 1))

    if grade_pct > 2:
        f_g = 0.9
    elif grade_pct > 4:
        f_g = 0.8

    if parking:
        f_p = 0.9
    else:
        f_p = 1.0

    if bus_blockage > 0:
        f_bb = 1 - (bus_blockage / 60) * 0.05

    capacity_per_lane = base_sf * f_w * f_hv * f_g * f_p * f_bb
    total_capacity = capacity_per_lane * lanes

    return total_capacity


def calculate_v_c_ratio(
    volume_vph: float,
    capacity_vph: float,
) -> float:
    """Calcula ratio volumen/capacidad (v/c)."""
    if capacity_vph <= 0:
        return np.inf
    return volume_vph / capacity_vph


def classify_los(vc_ratio: float) -> str:
    """Clasifica Nivel de Servicio (LOS) según v/c."""
    if vc_ratio <= 0.60:
        return "A"
    elif vc_ratio <= 0.70:
        return "B"
    elif vc_ratio <= 0.80:
        return "C"
    elif vc_ratio <= 0.90:
        return "D"
    elif vc_ratio <= 1.00:
        return "E"
    else:
        return "F"


# ============================================================
# WEBSTER - CICLO ÓPTIMO
# ============================================================

def webster_optimal_cycle(
    critical_lane_volumes: list[float],  # vph por carril crítico por fase
    saturation_flows: list[float],       # vphgpl por fase
    lost_time_per_phase: float = 4.0,    # seg
    phases: int = 2,
    min_cycle: int = 60,
    max_cycle: int = 180,
    settings_obj: Settings | None = None,
) -> dict:
    """Calcula ciclo óptimo según Webster.

    Fórmula: C = (1.5*L + 5) / (1 - Y)
    donde L = lost_time_total, Y = sum(y_i), y_i = v_i / s_i

    Args:
        critical_lane_volumes: Volúmenes por carril crítico por fase (vph).
        saturation_flows: Flujos de saturación por fase (vphgpl).
        lost_time_per_phase: Tiempo perdido por fase (seg).
        phases: Número de fases.
        min_cycle: Ciclo mínimo (seg).
        max_cycle: Ciclo máximo (seg).
        settings_obj: Configuración.

    Returns:
        Dict con ciclo óptimo, tiempos verdes, etc.
    """
    s = settings_obj or _get_settings()
    cfg = s.signals.get("webster", {})
    L = cfg.get("lost_time_per_phase", lost_time_per_phase) * phases
    Y = sum(v / s for v, s in zip(critical_lane_volumes, saturation_flows, strict=False)) if saturation_flows else 0

    if Y >= 1.0:
        logger.warning("Saturación Y >= 1.0, ciclo tendente a infinito")
        return {
            "optimal_cycle": max_cycle,
            "Y": Y,
            "L": L,
            "practical_cycle": max_cycle,
            "green_times": [],
            "status": "oversaturated",
        }

    C_opt = (1.5 * L + 5) / (1 - Y)
    C_practical = cfg.get("practical_y_factor", 0.9) * C_opt
    C_practical = max(min_cycle, min(max_cycle, round(C_practical / 5) * 5))

    # Tiempos verdes efectivos
    g_eff = [(v / s) * C_practical for v, s in zip(critical_lane_volumes, saturation_flows, strict=False)]
    g_eff = [max(cfg.get("min_cycle", min_cycle) / phases, g) for g in g_eff]

    # Tiempos verdes reales (adding lost time)
    g_real = [g + lost_time_per_phase for g in g_eff]

    return {
        "optimal_cycle": round(C_opt),
        "practical_cycle": C_practical,
        "Y": Y,
        "L": L,
        "green_times_effective": g_eff,
        "green_times_real": g_real,
        "status": "ok" if Y < 0.9 else "near_capacity",
    }


def webster_green_split(
    cycle_length: float,
    critical_lane_volumes: list[float],
    saturation_flows: list[float],
    lost_time_per_phase: float = 4.0,
    settings_obj: Settings | None = None,
) -> list[float]:
    """Calcula división de verdes para un ciclo dado."""
    Y = sum(v / s for v, s in zip(critical_lane_volumes, saturation_flows, strict=False))
    if Y >= 1.0:
        return [cycle_length / len(critical_lane_volumes)] * len(critical_lane_volumes)

    available = cycle_length - lost_time_per_phase * len(critical_lane_volumes)
    greens = [(v / s) / Y * available for v, s in zip(critical_lane_volumes, saturation_flows, strict=False)]
    return greens


# ============================================================
# OFFSETS Y COORDINACIÓN
# ============================================================

def calculate_offset(
    distance_m: float,
    speed_kmh: float = 40,
    reference: str = "upstream",
    cycle_length: float = 120,
    settings_obj: Settings | None = None,
) -> float:
    """Calcula offset para coordinación.

    Args:
        distance_m: Distancia desde referencia (m).
        speed_kmh: Velocidad de progresión (km/h).
        reference: "upstream", "downstream", "midpoint".
        cycle_length: Longitud de ciclo (seg).
        settings_obj: Configuración.

    Returns:
        Offset en segundos (0 a cycle_length).
    """
    s = settings_obj or _get_settings()
    cfg = s.signals.get("coordination", {})

    speed = cfg.get("speed_progression", speed_kmh)
    travel_time = (distance_m / 1000) / speed * 3600  # segundos

    if reference == "upstream":
        offset = travel_time
    elif reference == "downstream":
        offset = cycle_length - travel_time
    else:  # midpoint
        offset = travel_time / 2

    # Normalizar a [0, cycle_length)
    offset = offset % cycle_length
    return round(offset)


def calculate_offsets_for_corridor(
    signals_gdf: gpd.GeoDataFrame,
    corridor_geom: gpd.GeoSeries,
    cycle_length: float = 120,
    speed_kmh: float = 40,
    reference_point: str = "upstream",
    settings_obj: Settings | None = None,
) -> gpd.GeoDataFrame:
    """Calcula offsets para todos los semáforos de un corredor.

    Args:
        signals_gdf: Semáforos con geometría y orden en corredor.
        corridor_geom: Geometría del corredor (LineString).
        cycle_length: Longitud de ciclo (seg).
        speed_kmh: Velocidad de progresión (km/h).
        reference_point: "upstream", "downstream", "midpoint".
        settings_obj: Configuración.

    Returns:
        GeoDataFrame con offsets calculados.
    """
    s = settings_obj or _get_settings()

    # Proyectar semáforos al corredor para obtener distancia
    if signals_gdf.crs != corridor_geom.crs:
        signals_gdf = signals_gdf.to_crs(corridor_geom.crs)

    corridor_line = corridor_geom.geometry.iloc[0] if hasattr(corridor_geom, 'geometry') else corridor_geom.iloc[0]

    results = []
    for _, signal in signals_gdf.iterrows():
        # Distancia desde inicio del corredor
        projected = corridor_line.project(signal.geometry)
        offset = calculate_offset(
            projected,
            speed_kmh=speed_kmh,
            reference=reference_point,
            cycle_length=cycle_length,
            settings_obj=s,
        )
        res = signal.to_dict()
        res["offset_sec"] = offset
        res["distance_from_start_m"] = projected
        results.append(res)

    return gpd.GeoDataFrame(results, crs=signals_gdf.crs)


# ============================================================
# ANÁLISIS DE APAGONES / FALLAS
# ============================================================

def analyze_signal_outages(
    accidents: gpd.GeoDataFrame,
    signals_gdf: gpd.GeoDataFrame,
    outage_log: pd.DataFrame,  # cols: signal_id, start_time, end_time, type, cause
    buffer_m: float = 150,
    comparison_window_days: int = 7,
    settings_obj: Settings | None = None,
) -> pd.DataFrame:
    """Analiza impacto de apagones de semáforos en siniestralidad.

    Args:
        accidents: Siniestros con timestamp y geometría.
        signals_gdf: Semáforos con ID y geometría.
        outage_log: Log de apagones (signal_id, start_time, end_time, type, cause).
        buffer_m: Radio de influencia del semáforo (m).
        comparison_window_days: Ventana antes/después para comparación.
        settings_obj: Configuración.

    Returns:
        DataFrame con análisis por apagón.
    """
    s = settings_obj or _get_settings()
    cfg = s.signals.get("outage_analysis", {})

    buffer_m = cfg.get("outage_threshold_hours", 2) * 0  # no usado directamente
    comparison_window = cfg.get("comparison_window_days", comparison_window_days)
    severity_weight = cfg.get("severity_weight", 1.5)
    cfg.get("min_crashes_for_significance", 3)

    # Asegurar CRS
    if accidents.crs != signals_gdf.crs:
        accidents = accidents.to_crs(signals_gdf.crs)

    if "fecha_dt" not in accidents.columns:
        raise ValueError("Se requiere columna fecha_dt en siniestros")

    accidents["timestamp"] = pd.to_datetime(accidents["fecha_dt"])
    outage_log["start_time"] = pd.to_datetime(outage_log["start_time"])
    outage_log["end_time"] = pd.to_datetime(outage_log["end_time"])

    results = []

    for _, outage in outage_log.iterrows():
        signal_id = outage["signal_id"]
        start = outage["start_time"]
        end = outage["end_time"]
        duration_h = (end - start).total_seconds() / 3600

        if duration_h < cfg.get("outage_threshold_hours", 2):
            continue

        # Geometría del semáforo
        signal = signals_gdf[signals_gdf["id_semaforo"] == signal_id]
        if len(signal) == 0:
            continue
        signal_geom = signal.geometry.iloc[0]

        # Buffer de influencia
        influence_area = signal_geom.buffer(buffer_m)

        # Siniestros DURANTE el apagón
        during = accidents[
            (accidents["timestamp"] >= start) &
            (accidents["timestamp"] <= end) &
            (accidents.intersects(influence_area))
        ].copy()

        # Siniestros ANTES (ventana de comparación)
        before_start = start - pd.Timedelta(days=comparison_window)
        before = accidents[
            (accidents["timestamp"] >= before_start) &
            (accidents["timestamp"] < start) &
            (accidents.intersects(influence_area))
        ].copy()

        # Siniestros DESPUÉS
        after_end = end + pd.Timedelta(days=comparison_window)
        after = accidents[
            (accidents["timestamp"] > end) &
            (accidents["timestamp"] <= after_end) &
            (accidents.intersects(influence_area))
        ].copy()

        # Métricas
        n_during = len(during)
        n_before = len(before)
        n_after = len(after)

        if n_during < cfg.get("min_crashes_for_significance", 3):
            continue

        # Severidad ponderada
        sev_during = (during["indice_severidad"] * severity_weight).sum() if "indice_severidad" in during.columns else n_during
        sev_before = before["indice_severidad"].sum() if "indice_severidad" in before.columns else n_before
        sev_after = after["indice_severidad"].sum() if "indice_severidad" in after.columns else n_after

        # Rate por día
        duration_days = duration_h / 24
        rate_during = n_during / duration_days if duration_days > 0 else 0
        rate_before = n_before / comparison_window
        rate_after = n_after / comparison_window

        # Incremento relativo
        baseline_rate = (rate_before + rate_after) / 2
        increase_pct = ((rate_during - baseline_rate) / baseline_rate * 100) if baseline_rate > 0 else 0

        # Test estadístico simple (Poisson)
        from scipy import stats
        try:
            # H0: tasa durante = tasa baseline
            # Usar test exacto de Poisson
            stat, p_val = stats.poisson_test(n_during, baseline_rate * duration_days, alternative='greater')
        except Exception:
            p_val = 1.0

        results.append({
            "signal_id": signal_id,
            "outage_start": start,
            "outage_end": end,
            "duration_h": duration_h,
            "outage_type": outage.get("type", "unknown"),
            "outage_cause": outage.get("cause", "unknown"),
            "n_during": n_during,
            "n_before": n_before,
            "n_after": n_after,
            "rate_during_per_day": rate_during,
            "rate_baseline_per_day": baseline_rate,
            "increase_pct": increase_pct,
            "severity_during": sev_during,
            "severity_baseline": (sev_before + sev_after) / 2,
            "p_value": p_val,
            "significant": p_val < 0.05 and increase_pct > 20,
        })

    return pd.DataFrame(results)


def generate_outage_report(
    outage_analysis: pd.DataFrame,
    settings_obj: Settings | None = None,
    output_path: Path | None = None,
) -> Path:
    """Genera reporte PDF de análisis de apagones."""
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    s = settings_obj or _get_settings()

    if output_path is None:
        output_dir = s.outputs_dir / "signals" / "reports"
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / "outage_analysis_report.pdf"

    with PdfPages(output_path) as pdf:
        # Página 1: Resumen
        fig = plt.figure(figsize=(8.27, 11.69))
        fig.text(0.08, 0.95, "Análisis de Impacto de Apagones de Semáforos", fontsize=18, weight="bold")
        fig.text(0.08, 0.91, f"Fecha: {pd.Timestamp.now().strftime('%Y-%m-%d')}", fontsize=10)

        y = 0.85
        if len(outage_analysis) > 0:
            sig = outage_analysis[outage_analysis["significant"]]
            fig.text(0.08, y, f"Total apagones analizados: {len(outage_analysis)}", fontsize=12)
            y -= 0.03
            fig.text(0.08, y, f"Apagones con impacto significativo: {len(sig)}", fontsize=12)
            y -= 0.03
            fig.text(0.08, y, f"Incremento promedio: {sig['increase_pct'].mean():.1f}%", fontsize=12)
            y -= 0.03
        else:
            fig.text(0.08, y, "No se detectaron apagones con impacto significativo.", fontsize=12)

        pdf.savefig(fig, bbox_inches="tight")
        plt.close(fig)

        # Páginas detalladas por apagón significativo
        for _, outage in outage_analysis[outage_analysis["significant"]].iterrows():
            fig = plt.figure(figsize=(8.27, 11.69))
            fig.text(0.08, 0.95, f"Apagón Semáforo #{outage['signal_id']}", fontsize=16, weight="bold")

            info = [
                f"Inicio: {outage['outage_start']}",
                f"Fin: {outage['outage_end']}",
                f"Duración: {outage['duration_h']:.1f} horas",
                f"Tipo: {outage['outage_type']}",
                f"Causa: {outage['outage_cause']}",
                "",
                f"Siniestros DURANTE: {outage['n_during']}",
                f"Siniestros ANTES (promedio/día): {outage['rate_baseline_per_day']:.1f}",
                f"Siniestros DURANTE (promedio/día): {outage['rate_during_per_day']:.1f}",
                f"Incremento: {outage['increase_pct']:.1f}%",
                f"P-valor: {outage['p_value']:.4f}",
            ]
            y = 0.85
            for line in info:
                fig.text(0.08, y, line, fontsize=11)
                y -= 0.035

            pdf.savefig(fig, bbox_inches="tight")
            plt.close(fig)

    return output_path


# ============================================================
# PIPELINE PRINCIPAL
# ============================================================

def run_signal_analysis(
    accidents: gpd.GeoDataFrame,
    segments: gpd.GeoDataFrame,
    signals_gdf: gpd.GeoDataFrame,
    outage_log: pd.DataFrame | None = None,
    crossings_gdf: gpd.GeoDataFrame | None = None,
    settings_obj: Settings | None = None,
) -> dict:
    """Ejecuta análisis completo de semáforos y corredores."""
    s = settings_obj or _get_settings()

    logger.info("=== Iniciando análisis de semáforos (Fase E) ===")

    results = {}

    # 1. Análisis de capacidad por tramo
    logger.info("Calculando capacidad y v/c por tramo...")
    capacity_results = []
    for _, seg in segments.iterrows():
        lanes = 2  # placeholder - requeriría dato de carriles por sentido
        vol = seg.get("n_todos", 0) / 365  # AADT aproximado
        cap = calculate_capacity(lanes=lanes, settings_obj=s)
        vc = calculate_v_c_ratio(vol, cap)
        los = classify_los(vc)
        capacity_results.append({
            "id_tramo": seg.get("id_tramo"),
            "vialidad": seg.get("vialidad_canon"),
            "volume_daily": vol,
            "capacity": cap,
            "vc_ratio": vc,
            "los": los,
        })
    results["capacity"] = pd.DataFrame(capacity_results)

    # 2. Corredores semafóricos
    logger.info("Identificando corredores semafóricos...")
    # Usar corredores definidos en config/signals.yaml
    corridors_cfg = s.signals.get("corridors", [])
    corridor_results = []

    for corr_cfg in corridors_cfg:
        vialidades = corr_cfg.get("vialidades", [])
        corr_segments = segments[segments["vialidad_canon"].isin(vialidades)]

        if len(corr_segments) == 0:
            continue

        # Geometría del corredor
        corridor_geom = corr_segments.geometry.union_all()

        # Semáforos en corredor
        corr_signals = signals_gdf[signals_gdf.intersects(corridor_geom.buffer(50))]

        if len(corr_signals) > 1:
            # Calcular offsets
            offsets = calculate_offsets_for_corridor(
                corr_signals,
                corridor_geom,
                cycle_length=120,
                speed_kmh=40,
                settings_obj=s,
            )

            # Webster para intersección principal (placeholder)
            webster = webster_optimal_cycle(
                critical_lane_volumes=[500, 400],  # placeholder
                saturation_flows=[1800, 1800],
                phases=2,
                settings_obj=s,
            )

            corridor_results.append({
                "corridor_id": corr_cfg.get("id"),
                "corridor_name": corr_cfg.get("nombre"),
                "vialidades": vialidades,
                "length_km": corr_segments["longitud_m"].sum() / 1000,
                "n_signals": len(corr_signals),
                "webster_cycle": webster.get("practical_cycle"),
                "webster_Y": webster.get("Y"),
                "offsets": offsets.to_dict("records"),
            })

    results["corridors"] = corridor_results

    # 3. Análisis de apagones (si hay log)
    if outage_log is not None and len(outage_log) > 0:
        logger.info("Analizando apagones de semáforos...")
        outage_analysis = analyze_signal_outages(
            accidents, signals_gdf, outage_log, settings_obj=s
        )
        results["outages"] = outage_analysis

        if len(outage_analysis) > 0:
            generate_outage_report(outage_analysis, settings_obj=s)

    # 4. Análisis de corredores (Fase D integration)
    logger.info("Ejecutando análisis de corredores viales...")
    corridors_gdf = identify_corridors(segments, settings_obj=s)
    if len(corridors_gdf) > 0:
        gaps = []
        for _, corr in corridors_gdf.iterrows():
            # Convertir a GeoDataFrame de una fila
            corr_gdf = gpd.GeoDataFrame([corr], crs=corridors_gdf.crs)
            g = analyze_corridor_gaps(
                corr_gdf,
                signals_gdf=signals_gdf,
                crossings_gdf=crossings_gdf,
                settings_obj=s,
            )
            gaps.append(g)
        results["vial_corridors"] = corridors_gdf
        results["vial_gaps"] = gaps

    # Guardar resultados
    output_dir = s.outputs_dir / "signals"
    output_dir.mkdir(parents=True, exist_ok=True)

    for key, df in results.items():
        if isinstance(df, pd.DataFrame) and len(df) > 0:
            path = output_dir / f"{key}.csv"
            df.to_csv(path, index=False, encoding="utf-8")

    logger.info("Análisis de semáforos completado.")
    return results
