"""Módulo de calidad de datos (Plan v1, Fase A1)."""

from .data_quality import (
    check_2021_anomaly,
    check_coordinate_quality,
    check_severity_consistency,
    detect_duplicate_accidents,
    detect_stacked_points,
    export_quality_report,
    run_quality_checks,
)

__all__ = [
    "detect_duplicate_accidents",
    "detect_stacked_points",
    "check_2021_anomaly",
    "check_coordinate_quality",
    "check_severity_consistency",
    "run_quality_checks",
    "export_quality_report",
]
