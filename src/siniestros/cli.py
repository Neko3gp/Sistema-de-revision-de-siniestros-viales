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
        "indice_prioridad": "Índice proxy 0-100; no representa vehículos observados.",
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
    # Cargar sin deduplicar para poder reportar los duplicados detectados.
    accidents, segments, points = load_data(s, deduplicate=False)

    logging.info("Ejecutando chequeos de calidad...")
    report = run_quality_checks(accidents, segments, points, s)

    # Exportar reporte
    output_path = s.outputs_dir / "quality_report.json"
    export_quality_report(report, output_path, s)
    logging.info("Reporte de calidad exportado: %s", output_path)

    # Log resumen
    logging.info("=== RESUMEN CALIDAD ===")
    logging.info("Total siniestros: %d", report["summary"]["total_accidents"])
    dups = report["duplicates"]
    logging.info("Duplicados de evento (filas a eliminar): %d", dups.get("n_rows_to_drop", 0))
    logging.info("Grupos duplicados detectados: %d", dups.get("n_duplicate_groups", 0))
    logging.info("IDs duplicados (PK): %d", dups.get("n_duplicate_ids", 0))
    logging.info("Filas con ID duplicado: %d", dups.get("n_rows_with_duplicate_id", 0))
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
    from .io.loaders import load_data, write_csv_outputs
    from .recommend import (
        calculate_all_distances,
        classify_pattern_type,
        detect_crash_patterns,
        rank_recommendations,
    )

    s = _get_settings()
    s.ensure_dirs()

    logging.info("Cargando datos para recomendaciones...")
    accidents, segments, points = load_data(s)

    logging.info("Detectando patrones de siniestralidad...")
    patterns = detect_crash_patterns(
        accidents,
        min_crashes=args.min_crashes,
        time_window_hours=args.time_window,
        distance_m=args.distance,
        settings_obj=s,
    )

    if len(patterns) == 0:
        logging.warning("No se detectaron patrones con los parámetros dados.")
        return 0

    # Clasificar tipo de patrón
    patterns["pattern_type"] = patterns.apply(classify_pattern_type, axis=1)

    # Calcular distancias a infraestructura
    logging.info("Calculando distancias a infraestructura...")
    patterns = calculate_all_distances(patterns, s)

    # Anos observados para anualizar los siniestros prevenidos
    if "año" in accidents.columns:
        years_observed = float(accidents["año"].max() - accidents["año"].min() + 1)
    else:
        years_observed = 1.0
    logging.info("Anos observados: %.1f", years_observed)

    # Generar ranking de recomendaciones
    logging.info("Generando ranking de recomendaciones...")
    recommendations = rank_recommendations(
        patterns, s, top_n=args.top_n, years_observed=years_observed
    )

    # Exportar resultados
    output_dir = s.outputs_dir / "recommendations"
    output_dir.mkdir(parents=True, exist_ok=True)

    patterns_path = output_dir / "detected_patterns.gpkg"
    patterns.to_file(patterns_path, driver="GPKG")
    logging.info("Patrones guardados: %s", patterns_path)

    recs_path = output_dir / "recommendations_ranking.csv"
    write_csv_outputs(recommendations, "recommendations_ranking", s, subdir="recommendations")
    logging.info("Recomendaciones guardadas: %s", recs_path)

    # Resumen por tipo de patrón
    summary = patterns.groupby("pattern_type").agg(
        n_patterns=("pattern_id", "count"),
        total_crashes=("n_crashes", "sum"),
        avg_severity=("severidad_promedio", "mean"),
    ).reset_index()
    summary_path = output_dir / "patterns_summary.csv"
    write_csv_outputs(summary, "patterns_summary", s, subdir="recommendations")
    logging.info("Resumen de patrones: %s", summary_path)

    # Log resumen
    logging.info("=== RESUMEN RECOMENDACIONES ===")
    logging.info("Patrones detectados: %d", len(patterns))
    logging.info("  Por tipo: %s", patterns["pattern_type"].value_counts().to_dict())
    logging.info("Top %d recomendaciones generadas", len(recommendations))

    return 0


def cmd_train(args: argparse.Namespace) -> int:
    """Entrena modelo predictivo (Plan v1, Fase B4)."""
    from .io.loaders import load_data
    from .model import run_training_pipeline

    s = _get_settings()
    s.ensure_dirs()

    logging.info("Cargando datos para entrenamiento...")
    accidents, segments, points = load_data(s)

    logging.info("Ejecutando pipeline de entrenamiento...")
    summary = run_training_pipeline(
        accidents=accidents,
        segments=segments,
        points=points,
        settings_obj=s,
        target_column=args.target,
        test_size=args.test_size,
    )

    logging.info("Entrenamiento completado.")
    logging.info(f"Mejor modelo: {summary['best_model']}")
    logging.info(f"RMSE: {summary['best_metrics']['rmse']:.4f}, R2: {summary['best_metrics']['r2']:.4f}")

    return 0


def cmd_hotspots(args: argparse.Namespace) -> int:
    """Genera capa de hotspots Gi* (Plan v1, Fase A2)."""
    from .analytics.hotspots import generate_hotspots_layer
    from .io.loaders import load_data

    s = _get_settings()
    s.ensure_dirs()

    logging.info("Cargando datos para hotspots Gi*...")
    accidents, _, _ = load_data(s)

    logging.info("Calculando hotspots Gi* (esto puede tardar varios minutos)...")
    generate_hotspots_layer(
        accidents=accidents,
        settings_obj=s,
        cell_size_m=args.cell_size,
        permutations=args.permutations,
    )

    logging.info("Hotspots Gi* generados: %s", s.hotspots_path)
    return 0


def cmd_signals(args: argparse.Namespace) -> int:
    """Análisis de semáforos y corredores (Plan v1, Fase E)."""
    from .io.loaders import load_data
    from .signals import run_signal_analysis

    s = _get_settings()
    s.ensure_dirs()

    logging.info("Cargando datos para análisis de semáforos...")
    accidents, segments, points = load_data(s)

    # Cargar semáforos si existen
    signals_path = s.external_dir / "semaforos.gpkg"
    signals_gdf = None
    if signals_path.exists():
        import geopandas as gpd
        signals_gdf = gpd.read_file(signals_path)
        logging.info(f"Semáforos cargados: {len(signals_gdf)}")
    else:
        logging.warning("No se encontró semaforos.gpkg en data/external/")

    # Cargar cruces peatonales si existen
    crossings_path = s.external_dir / "cruces_peatonales.gpkg"
    crossings_gdf = None
    if crossings_path.exists():
        import geopandas as gpd
        crossings_gdf = gpd.read_file(crossings_path)
        logging.info(f"Cruces peatonales cargados: {len(crossings_gdf)}")

    # Cargar log de apagones si existe
    outage_log = None
    outage_path = s.external_dir / "apagones_semaforos.csv"
    if outage_path.exists():
        import pandas as pd
        outage_log = pd.read_csv(outage_path)
        logging.info(f"Log de apagones cargado: {len(outage_log)} registros")

    logging.info("Ejecutando análisis de semáforos...")
    results = run_signal_analysis(
        accidents=accidents,
        segments=segments,
        signals_gdf=signals_gdf,
        outage_log=outage_log,
        crossings_gdf=crossings_gdf,
        settings_obj=s,
    )

    logging.info("Análisis de semáforos completado.")
    if "capacity" in results:
        logging.info(f"Análisis de capacidad: {len(results['capacity'])} tramos")
    if "corridors" in results:
        logging.info(f"Corredores semafóricos: {len(results['corridors'])}")
    if "outages" in results:
        logging.info(f"Apagones analizados: {len(results['outages'])}")
    if "vial_corridors" in results:
        logging.info(f"Corredores viales: {len(results['vial_corridors'])}")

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

    hotspots_parser = subparsers.add_parser("hotspots", help="Genera hotspots Gi* (Fase A2)")
    hotspots_parser.add_argument("--cell-size", type=int, default=500, help="Tamaño de celda hexagonal en metros (default: 500)")
    hotspots_parser.add_argument("--permutations", type=int, default=999, help="Permutaciones para p-valor (default: 999)")
    hotspots_parser.set_defaults(func=cmd_hotspots)

    recommend_parser = subparsers.add_parser("recommend", help="Recomendaciones de contramedidas (Fase C)")
    recommend_parser.add_argument("--min-crashes", type=int, default=3, help="Mínimo siniestros para patrón (default: 3)")
    recommend_parser.add_argument("--time-window", type=int, default=2, help="Ventana temporal en horas (default: 2)")
    recommend_parser.add_argument("--distance", type=int, default=50, help="Distancia espacial en metros (default: 50)")
    recommend_parser.add_argument("--top-n", type=int, default=10, help="Top N recomendaciones (default: 10)")
    recommend_parser.set_defaults(func=cmd_recommend)

    train_parser = subparsers.add_parser("train", help="Entrena modelo predictivo (Fase B4)")
    train_parser.add_argument("--target", default="indice_severidad", help="Columna objetivo (default: indice_severidad)")
    train_parser.add_argument("--test-size", type=float, default=0.2, help="Proporción de test (default: 0.2)")
    train_parser.set_defaults(func=cmd_train)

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
