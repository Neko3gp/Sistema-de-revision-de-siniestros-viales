"""Interfaz de línea de comandos (CLI) para el pipeline."""

from __future__ import annotations

import argparse
import logging
import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .settings import Settings


def _get_settings() -> Settings:
    from .settings import settings
    return settings


def setup_logging(level: str = "INFO") -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
    )


def cmd_run(args: argparse.Namespace) -> int:
    """Ejecuta el pipeline completo: rankings + mapa + reporte."""
    from .analytics.ranking import (
        intersection_ranking,
        road_ranking,
        segment_ranking,
        top_rows,
        zone_ranking,
    )
    from .io.loaders import load_data, write_csv, write_json
    from .map.build_map import build_map
    from .model.export import write_ml_extract
    from .reports.intersection_report import generate_intersection_report

    s = _get_settings()
    s.ensure_dirs()

    logging.info("Cargando datos...")
    accidents, segments, points = load_data(s)

    logging.info("Calculando rankings...")
    rankings = {
        "top_50_intersecciones": top_rows(intersection_ranking(accidents, s)),
        "top_50_tramos": top_rows(segment_ranking(segments, s)),
        "top_50_vialidades": top_rows(road_ranking(segments, s)),
        "top_50_zonas": top_rows(zone_ranking(points, s)),
    }

    logging.info("Escribiendo CSVs de rankings...")
    for name, frame in rankings.items():
        write_csv(frame.drop(columns=["geometry"], errors="ignore"), name, s)

    logging.info("Exportando extractos para ML...")
    ml_outputs = write_ml_extract(accidents, segments, points, s)

    logging.info("Generando reporte de intersecciones...")
    generate_intersection_report(accidents, s)

    metadata = {
        "version": "1.0",
        "descripcion": "Extractos analíticos para revisión y futura modelación predictiva.",
        "aforo_relativo": "Índice proxy 0-100; no representa vehículos observados.",
        "fuentes": {
            "siniestros": str(s.accidents_path.relative_to(s.root)),
            "red_vial": str(s.segments_path.relative_to(s.root)),
        },
        "salidas_parquet": [str(p.relative_to(s.root)) for p in ml_outputs],
    }
    write_json(metadata, "metadatos", s)

    logging.info("Generando mapa interactivo...")
    map_path = build_map(s)
    logging.info("Mapa generado: %s", map_path)

    logging.info("Pipeline completado.")
    return 0


def cmd_map(args: argparse.Namespace) -> int:
    """Genera solo el mapa interactivo."""
    from .map.build_map import build_map

    s = _get_settings()
    s.ensure_dirs()

    logging.info("Cargando datos para mapa...")
    map_path = build_map(s)
    logging.info("Mapa generado: %s", map_path)
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    """Genera solo el reporte de intersecciones."""
    from .io.loaders import load_data
    from .reports.intersection_report import generate_intersection_report

    s = _get_settings()
    accidents, _, _ = load_data(s)
    outputs = generate_intersection_report(accidents, s)
    logging.info("Reporte generado: %s", outputs)
    return 0


def cmd_quality(args: argparse.Namespace) -> int:
    """Ejecuta chequeos de calidad de datos (Plan v1, Fase A1)."""
    from .io.loaders import load_data
    from .quality import export_quality_report, run_quality_checks

    s = _get_settings()
    s.ensure_dirs()

    logging.info("Cargando datos para chequeos de calidad...")
    accidents, segments, points = load_data(s)

    logging.info("Ejecutando chequeos de calidad...")
    report = run_quality_checks(accidents, segments, points, s)

    # Exportar reporte
    output_path = s.outputs_dir / "quality_report.json"
    export_quality_report(report, output_path, s)
    logging.info("Reporte de calidad exportado: %s", output_path)

    # Log resumen
    logging.info("=== RESUMEN CALIDAD ===")
    logging.info("Total siniestros: %d", report["summary"]["total_accidents"])
    logging.info("Duplicados (PK): %d", report["duplicates"]["n_duplicates_pk"])
    logging.info("Grupos puntos apilados: %d (max apilados: %d, %.1f%%)",
                 report["stacked_points"]["n_groups"],
                 report["stacked_points"]["max_stacked"],
                 report["stacked_points"]["pct_stacked"])
    logging.info("Alerta 2021: %s", "SÍ" if report["y2021_anomaly"]["alert"] else "NO")
    logging.info("Coords nulas: %.1f%%", report["coordinate_quality"]["pct_null_geometry"])
    logging.info("Coords fuera de rango: %.1f%%", report["coordinate_quality"]["pct_out_of_bounds"])
    logging.info("Inconsistencias severidad: %d", len(report["severity_consistency"]["inconsistencies"]))

    if report["summary"]["alerts"]:
        logging.warning("ALERTAS: %s", "; ".join(report["summary"]["alerts"]))
    else:
        logging.info("Sin alertas críticas.")

    return 0


def cmd_recommend(args: argparse.Namespace) -> int:
    """Genera recomendaciones de contramedidas (Plan v1, Fase C)."""
    logging.info("Recomendaciones no implementadas aún (Plan v1 Fase C).")
    return 0


def cmd_signals(args: argparse.Namespace) -> int:
    """Análisis de semáforos y corredores (Plan v1, Fase E)."""
    logging.info("Módulo de semáforos no implementado aún (Plan v1 Fase E).")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="siniestros",
        description="Sistema de revisión de siniestros viales — Chihuahua",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Logging verbose (DEBUG)",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Nivel de logging",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("run", help="Ejecuta pipeline completo (rankings + mapa + reporte)").set_defaults(func=cmd_run)
    subparsers.add_parser("map", help="Genera solo el mapa interactivo").set_defaults(func=cmd_map)
    subparsers.add_parser("report", help="Genera solo el reporte de intersecciones").set_defaults(func=cmd_report)
    subparsers.add_parser("quality", help="Chequeos de calidad de datos (Fase A1)").set_defaults(func=cmd_quality)
    subparsers.add_parser("recommend", help="Recomendaciones de contramedidas (Fase C)").set_defaults(func=cmd_recommend)
    subparsers.add_parser("signals", help="Análisis de semáforos y corredores (Fase E)").set_defaults(func=cmd_signals)

    args = parser.parse_args(argv)
    setup_logging("DEBUG" if args.verbose else args.log_level)

    try:
        return args.func(args)
    except Exception as e:
        logging.exception("Error: %s", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
