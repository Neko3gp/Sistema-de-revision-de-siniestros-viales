"""Módulo de calidad de datos (Plan v1, Fase A1)."""

from .data_quality import (
    check_2021_anomaly,
    check_coordinate_quality,
    check_duplicate_ids,
    check_severity_consistency,
    deduplicate_accidents,
    detect_duplicate_accidents,
    detect_stacked_points,
    duplicate_event_stats,
    export_quality_report,
    run_quality_checks,
)

__all__ = [
    "deduplicate_accidents",
    "check_duplicate_ids",
    "duplicate_event_stats",
    "detect_duplicate_accidents",
    "detect_stacked_points",
    "check_2021_anomaly",
    "check_coordinate_quality",
    "check_severity_consistency",
    "run_quality_checks",
    "export_quality_report",
]
