"""Módulo de entrada/salida de datos."""

from .loaders import (
    load_data,
    load_hotspots,
    read_parquet,
    write_csv,
    write_json,
    write_parquet,
)

__all__ = [
    "load_data",
    "load_hotspots",
    "write_parquet",
    "read_parquet",
    "write_csv",
    "write_json",
]
