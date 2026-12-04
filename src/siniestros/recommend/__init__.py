"""Módulo de recomendaciones de contramedidas (Plan v1, Fase C)."""

from .countermeasures import (
    estimate_impact,
    load_countermeasures,
    match_countermeasures,
    rank_recommendations,
)
from .distances import (
    calculate_all_distances,
    calculate_distances_to_points,
    classify_proximity,
    distance_to_nearest_signal,
    load_infrastructure,
)
from .patterns import (
    classify_pattern_type,
    detect_crash_patterns,
)

__all__ = [
    "detect_crash_patterns",
    "classify_pattern_type",
    "load_countermeasures",
    "match_countermeasures",
    "estimate_impact",
    "rank_recommendations",
    "calculate_distances_to_points",
    "load_infrastructure",
    "calculate_all_distances",
    "distance_to_nearest_signal",
    "classify_proximity",
]
