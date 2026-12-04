"""Módulo de análisis de corredores viales (Plan v1, Fase D)."""

from .analysis import (
    analyze_corridor_gaps,
    generate_corridor_ficha,
    identify_corridors,
    run_corridor_analysis,
)

__all__ = [
    "identify_corridors",
    "analyze_corridor_gaps",
    "generate_corridor_ficha",
    "run_corridor_analysis",
]
