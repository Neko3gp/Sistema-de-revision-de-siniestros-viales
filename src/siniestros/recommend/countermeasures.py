"""Matching de contramedidas y estimación de impacto (Plan v1, Fase C)."""

from __future__ import annotations

import re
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


def _parse_effectividad(countermeasure: dict) -> tuple[str, float, float]:
    """Devuelve (metrica, min_pct, max_pct) de una contramedida.

    Prioridad: campo estructurado `efectividad` ({metrica, min, max}).
    Fallback: parseo con regex del texto legacy `efectividad_esperada`
    (se mantiene por compatibilidad con entradas antiguas).
    """
    eff = countermeasure.get("efectividad")
    if isinstance(eff, dict):
        metrica = str(eff.get("metrica", "siniestros_totales"))
        vmin = float(eff.get("min", 0))
        vmax = float(eff.get("max", 0))
        return metrica, vmin, vmax

    eff_str = str(countermeasure.get("efectividad_esperada", "0%"))
    nums = [float(x) for x in re.findall(r"[\d.]+", eff_str)]
    if len(nums) >= 2:
        vmin, vmax = nums[0], nums[1]
    elif len(nums) == 1:
        vmin = vmax = nums[0]
    else:
        vmin = vmax = 0.0
    return "siniestros_totales", vmin, vmax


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
            if pattern_type in cm.get("aplicabilidad", []) or "cualquier_tipo" in cm.get(
                "aplicabilidad", []
            ):
                applicable.append(cm)

        # Si no hay específicas, usar todas
        if not applicable:
            applicable = countermeasures

        for cm in applicable:
            metrica, eff_min, eff_max = _parse_effectividad(cm)
            results.append(
                {
                    "pattern_id": pattern.get("pattern_id"),
                    "cm_id": cm["id"],
                    "cm_nombre": cm["nombre"],
                    "cm_tipo": cm["tipo"],
                    "cm_descripcion": cm["descripcion"],
                    "cm_costo": cm.get("costo_estimado", "medio"),
                    "cm_metrica_efectividad": metrica,
                    "cm_efectividad_min": eff_min,
                    "cm_efectividad_max": eff_max,
                    "cm_aplicabilidad": ", ".join(cm.get("aplicabilidad", [])),
                    "cm_referencias": "; ".join(cm.get("referencias", [])),
                }
            )

    return pd.DataFrame(results)


def estimate_impact(
    pattern: pd.Series,
    countermeasure: dict,
    years_observed: float = 1.0,
    settings_obj: Settings | None = None,
) -> dict:
    """Estima impacto anual de una contramedida en un patrón.

    Los "siniestros prevenidos por año" se calculan como:
        (n_crashes / years_observed) * efectividad_promedio.

    El beneficio-costo (BCR) solo se calcula si `economics.enabled` es true en
    config; de lo contrario se deja vacio y se indica que es ilustrativo.

    Args:
        pattern: Serie con datos del patrón.
        countermeasure: Dict con datos de la contramedida.
        years_observed: Años cubiertos por el dataset (para anualizar).
        settings_obj: Configuracion.

    Returns:
        Dict con metricas de impacto estimado.
    """
    s = settings_obj or _get_settings()
    economics = s.economics
    enabled = bool(economics.get("enabled", False))

    metrica, eff_min, eff_max = _parse_effectividad(countermeasure)
    eff_avg = (eff_min + eff_max) / 2 / 100  # fraccion

    years = max(float(years_observed or 1.0), 0.1)

    # Baseline del patrón (conteos totales en el periodo observado)
    n_crashes = float(pattern.get("n_crashes", 0) or 0)
    n_fatal = float(pattern.get("n_fatal", 0) or 0)
    n_injured = float(pattern.get("n_injured", 0) or 0)
    n_dead = float(pattern.get("n_dead", 0) or 0)

    # Anualizacion
    crashes_per_year = n_crashes / years
    fatal_per_year = n_fatal / years
    injured_per_year = n_injured / years
    dead_per_year = n_dead / years

    crashes_prevented_yr = crashes_per_year * eff_avg
    fatal_prevented_yr = fatal_per_year * eff_avg
    injured_prevented_yr = injured_per_year * eff_avg
    dead_prevented_yr = dead_per_year * eff_avg

    out: dict = {
        "cm_metrica_efectividad": metrica,
        "cm_efectividad_min_pct": eff_min,
        "cm_efectividad_max_pct": eff_max,
        "cm_efectividad_promedio_pct": round(eff_avg * 100, 1),
        "years_observed": round(years, 2),
        "crashes_prevented_anio": round(crashes_prevented_yr, 2),
        "fatal_prevented_anio": round(fatal_prevented_yr, 2),
        "injured_prevented_anio": round(injured_prevented_yr, 2),
        "dead_prevented_anio": round(dead_prevented_yr, 2),
        "costo_mxn": None,
        "beneficio_mxn": None,
        "bcr": None,
        "bcr_ilustrativo": False,
    }

    if enabled:
        cost_map = economics.get("cost_map_mxn", {"bajo": 50000, "medio": 500000, "alto": 5000000})
        cost = float(cost_map.get(countermeasure.get("costo_estimado", "medio"), 500000))

        vsl = float(economics.get("vsl_mxn", 50_000_000))
        costo_herido = float(economics.get("costo_herido_mxn", 5_000_000))
        costo_material = float(economics.get("costo_siniestro_material_mxn", 100_000))

        # Beneficio anual ilustrativo (VSL para muertos/heridos graves, costo material para el resto)
        benefit = (
            dead_prevented_yr * vsl
            + injured_prevented_yr * costo_herido
            + crashes_prevented_yr * costo_material
        )
        bcr = benefit / cost if cost > 0 else 0.0

        out.update(
            {
                "costo_mxn": round(cost, 0),
                "beneficio_mxn": round(benefit, 0),
                "bcr": round(bcr, 2),
                "bcr_ilustrativo": True,
            }
        )

    return out


def rank_recommendations(
    patterns: pd.DataFrame,
    settings_obj: Settings | None = None,
    top_n: int = 10,
    years_observed: float = 1.0,
) -> pd.DataFrame:
    """Genera ranking de recomendaciones por impacto esperado anual.

    Orden principal: `crashes_prevented_anio` descendente.
    Desempate: `fatal_prevented_anio` descendente.
    El BCR solo se incluye (y es ilustrativo) si `economics.enabled` es true.

    Args:
        patterns: DataFrame con patrones detectados.
        settings_obj: Configuracion.
        top_n: Numero de recomendaciones a devolver.
        years_observed: Anos cubiertos por el dataset (para anualizar).

    Returns:
        DataFrame con recomendaciones ordenadas.
    """
    countermeasures = load_countermeasures(settings_obj)

    all_recs = []
    for _, pattern in patterns.iterrows():
        pattern_type = pattern.get("pattern_type", "general")
        for cm in countermeasures:
            if pattern_type in cm.get("aplicabilidad", []) or "cualquier_tipo" in cm.get(
                "aplicabilidad", []
            ):
                impact = estimate_impact(pattern, cm, years_observed=years_observed, settings_obj=settings_obj)
                all_recs.append(
                    {
                        "pattern_id": pattern.get("pattern_id"),
                        "pattern_type": pattern_type,
                        "n_crashes": pattern.get("n_crashes"),
                        "cm_id": cm["id"],
                        "cm_nombre": cm["nombre"],
                        "cm_tipo": cm["tipo"],
                        "cm_costo": cm.get("costo_estimado", "medio"),
                        **impact,
                    }
                )

    df = pd.DataFrame(all_recs)

    if len(df) > 0:
        sort_cols = ["crashes_prevented_anio", "fatal_prevented_anio"]
        df = df.sort_values(sort_cols, ascending=False).head(top_n).reset_index(drop=True)

    return df
