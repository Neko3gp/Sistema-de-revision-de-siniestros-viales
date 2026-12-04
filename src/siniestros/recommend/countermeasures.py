"""Matching de contramedidas y estimación de impacto (Plan v1, Fase C)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pandas as pd

if TYPE_CHECKING:
    from ..settings import Settings


def _get_settings() -> Settings:
    from ..settings import settings
    return settings


def load_countermeasures(settings_obj: Settings | None = None) -> list[dict]:
    """Carga catálogo de contramedidas desde config."""
    s = settings_obj or _get_settings()
    return s.countermeasures.get("countermeasures", [])


def match_countermeasures(
    patterns: pd.DataFrame,
    settings_obj: Settings | None = None,
) -> pd.DataFrame:
    """Asigna contramedidas recomendadas a cada patrón detectado.

    Args:
        patterns: DataFrame con patrones detectados (salida de detect_crash_patterns).
        settings_obj: Configuración.

    Returns:
        DataFrame con contramedidas asignadas por patrón.
    """
    countermeasures = load_countermeasures(settings_obj)

    results = []
    for _, pattern in patterns.iterrows():
        pattern_type = pattern.get("pattern_type", "general")

        # Filtrar contramedidas aplicables
        applicable = []
        for cm in countermeasures:
            if pattern_type in cm.get("aplicabilidad", []) or "cualquier_tipo" in cm.get("aplicabilidad", []):
                applicable.append(cm)

        # Si no hay específicas, usar todas
        if not applicable:
            applicable = countermeasures

        for cm in applicable:
            results.append({
                "pattern_id": pattern.get("pattern_id"),
                "cm_id": cm["id"],
                "cm_nombre": cm["nombre"],
                "cm_tipo": cm["tipo"],
                "cm_descripcion": cm["descripcion"],
                "cm_costo": cm["costo_estimado"],
                "cm_efectividad": cm["efectividad_esperada"],
                "cm_aplicabilidad": ", ".join(cm.get("aplicabilidad", [])),
                "cm_referencias": "; ".join(cm.get("referencias", [])),
            })

    return pd.DataFrame(results)


def estimate_impact(
    pattern: pd.Series,
    countermeasure: dict,
    settings_obj: Settings | None = None,
) -> dict:
    """Estima impacto de una contramedida en un patrón.

    Args:
        pattern: Serie con datos del patrón.
        countermeasure: Dict con datos de la contramedida.
        settings_obj: Configuración.

    Returns:
        Dict con métricas de impacto estimado.
    """
    # Parsear efectividad esperada (ej. "30-50% reducción siniestros")
    eff_str = countermeasure.get("efectividad_esperada", "0%")
    try:
        # Extraer números del string
        import re
        nums = [float(x) for x in re.findall(r"[\d.]+", eff_str)]
        if len(nums) >= 2:
            eff_min, eff_max = nums[0], nums[1]
        elif len(nums) == 1:
            eff_min = eff_max = nums[0]
        else:
            eff_min = eff_max = 0
    except Exception:
        eff_min = eff_max = 0

    eff_avg = (eff_min + eff_max) / 2 / 100  # convertir a fracción

    # Baseline del patrón
    n_crashes = pattern.get("n_crashes", 0)
    n_fatal = pattern.get("n_fatal", 0)
    n_injured = pattern.get("n_injured", 0)
    n_dead = pattern.get("n_dead", 0)
    severity = pattern.get("severidad_promedio", 0)

    # Estimaciones
    crashes_prevented = n_crashes * eff_avg
    fatal_prevented = n_fatal * eff_avg
    injured_prevented = n_injured * eff_avg
    dead_prevented = n_dead * eff_avg
    severity_reduced = severity * eff_avg

    # Costo (mapeo cualitativo a cuantitativo)
    cost_map = {"bajo": 50000, "medio": 500000, "alto": 5000000}
    cost = cost_map.get(countermeasure.get("costo_estimado", "medio"), 500000)

    # Beneficio-costo (simplificado: valor estadístico de vida ~50M MXN)
    vsl = 50_000_000  # MXN
    benefit = (dead_prevented * vsl) + (injured_prevented * vsl * 0.1) + (crashes_prevented * 100_000)
    bcr = benefit / cost if cost > 0 else 0

    return {
        "crashes_prevented_yr": round(crashes_prevented, 1),
        "fatal_prevented_yr": round(fatal_prevented, 2),
        "injured_prevented_yr": round(injured_prevented, 1),
        "dead_prevented_yr": round(dead_prevented, 2),
        "severity_reduced": round(severity_reduced, 2),
        "cost_mxn": cost,
        "benefit_mxn": round(benefit, 0),
        "bcr": round(bcr, 2),
        "efficiency_score": round(bcr * eff_avg * 100, 1),  # score compuesto
    }


def rank_recommendations(
    patterns: pd.DataFrame,
    settings_obj: Settings | None = None,
    top_n: int = 10,
) -> pd.DataFrame:
    """Genera ranking de recomendaciones por impacto esperado."""
    countermeasures = load_countermeasures(settings_obj)

    all_recs = []

    for _, pattern in patterns.iterrows():
        pattern_type = pattern.get("pattern_type", "general")

        for cm in countermeasures:
            if pattern_type in cm.get("aplicabilidad", []) or "cualquier_tipo" in cm.get("aplicabilidad", []):
                impact = estimate_impact(pattern, cm, settings_obj)
                all_recs.append({
                    "pattern_id": pattern.get("pattern_id"),
                    "pattern_type": pattern_type,
                    "n_crashes": pattern.get("n_crashes"),
                    "cm_id": cm["id"],
                    "cm_nombre": cm["nombre"],
                    "cm_tipo": cm["tipo"],
                    "cm_costo": cm["costo_estimado"],
                    **impact,
                })

    df = pd.DataFrame(all_recs)

    # Ordenar por efficiency_score descendente
    if len(df) > 0:
        df = df.sort_values("efficiency_score", ascending=False).head(top_n).reset_index(drop=True)

    return df
