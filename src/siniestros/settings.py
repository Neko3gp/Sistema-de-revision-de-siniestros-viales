"""Configuración centralizada del proyecto.

Lee YAML desde config/ y expone objetos Settings con rutas resueltas (pathlib).
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml


def _find_project_root() -> Path:
    """Encuentra la raíz del proyecto buscando pyproject.toml o config/."""
    # 1. Variable de entorno explícita
    if root := os.environ.get("SINIESTROS_ROOT"):
        return Path(root).resolve()

    # 2. Desde este archivo (src/siniestros/settings.py -> parents[2] = root)
    here = Path(__file__).resolve()
    candidate = here.parents[2]
    if (candidate / "pyproject.toml").exists() or (candidate / "config").exists():
        return candidate

    # 3. CWD si tiene estructura esperada
    cwd = Path.cwd()
    if (cwd / "pyproject.toml").exists() or (cwd / "config").exists():
        return cwd

    # 4. Fallback: directorio de este archivo
    return here.parents[2]


@lru_cache(maxsize=1)
def _load_yaml(name: str) -> dict[str, Any]:
    """Carga un archivo YAML desde config/."""
    root = _find_project_root()
    path = root / "config" / name
    if not path.exists():
        raise FileNotFoundError(f"Config no encontrado: {path}")
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


class _PathResolver:
    """Resuelve rutas relativas a la raíz del proyecto."""

    def __init__(self, root: Path, paths_cfg: dict[str, str]) -> None:
        self._root = root
        self._cfg = paths_cfg

    def __getattr__(self, name: str) -> Path:
        if name in self._cfg:
            return (self._root / self._cfg[name]).resolve()
        raise AttributeError(f"Ruta no configurada: {name}")

    def __call__(self, name: str) -> Path:
        return getattr(self, name)

    def input_file(self, key: str) -> Path:
        """Ruta a archivo de entrada en data/processed."""
        input_files = _load_yaml("settings.yaml").get("input_files", {})
        rel = input_files.get(key)
        if not rel:
            raise KeyError(f"input_files.{key} no definido en settings.yaml")
        return self.processed / rel


class Settings:
    """Configuración global del proyecto (singleton)."""

    _instance: Settings | None = None

    def __new__(cls) -> Settings:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init()
        return cls._instance

    def _init(self) -> None:
        self.root = _find_project_root()
        cfg = _load_yaml("settings.yaml")

        self.project = cfg.get("project", {})
        self.periods = cfg.get("periods", {})
        self.top_n = cfg.get("top_n", {})
        self.labels = cfg.get("labels", {})
        self.key_columns = cfg.get("key_columns", {})

        paths_cfg = cfg.get("paths", {})
        self.paths = _PathResolver(self.root, paths_cfg)

        # CRS
        self.crs_metric = self.project.get("crs_metric", "EPSG:32613")
        self.crs_web = self.project.get("crs_web", "EPSG:4326")

        # Cargar configs adicionales (lazy)
        self._scoring = None
        self._countermeasures = None
        self._sources = None
        self._signals = None
        self._economics = None

    @property
    def scoring(self) -> dict[str, Any]:
        if self._scoring is None:
            self._scoring = _load_yaml("scoring.yaml")
        return self._scoring

    @property
    def countermeasures(self) -> dict[str, Any]:
        if self._countermeasures is None:
            self._countermeasures = _load_yaml("countermeasures.yaml")
        return self._countermeasures

    @property
    def sources(self) -> dict[str, Any]:
        if self._sources is None:
            self._sources = _load_yaml("sources.yaml")
        return self._sources

    @property
    def signals(self) -> dict[str, Any]:
        if self._signals is None:
            self._signals = _load_yaml("signals.yaml")
        return self._signals

    @property
    def economics(self) -> dict[str, Any]:
        if self._economics is None:
            self._economics = _load_yaml("economics.yaml")
        return self._economics

    # Aliases de rutas comunes
    @property
    def raw_dir(self) -> Path:
        return self.paths.raw

    @property
    def processed_dir(self) -> Path:
        return self.paths.processed

    @property
    def interim_dir(self) -> Path:
        return self.paths.interim

    @property
    def external_dir(self) -> Path:
        return self.paths.external

    @property
    def outputs_dir(self) -> Path:
        return self.paths.outputs

    @property
    def reports_dir(self) -> Path:
        return self.paths.reports

    @property
    def config_dir(self) -> Path:
        return self.paths.config

    @property
    def docs_dir(self) -> Path:
        return self.paths.docs

    # Archivos de entrada
    @property
    def accidents_path(self) -> Path:
        return self.paths.input_file("accidents")

    @property
    def segments_path(self) -> Path:
        return self.paths.input_file("segments")

    @property
    def points_path(self) -> Path:
        return self.paths.input_file("points")

    @property
    def hotspots_path(self) -> Path:
        return self.paths.input_file("hotspots")

    def ensure_dirs(self) -> None:
        """Crea directorios de salida si no existen."""
        for d in [
            self.outputs_dir,
            self.reports_dir,
            self.interim_dir,
            self.external_dir,
        ]:
            d.mkdir(parents=True, exist_ok=True)

    def reload(self) -> None:
        """Recarga toda la configuración (útil en tests)."""
        _load_yaml.cache_clear()
        self._scoring = self._countermeasures = self._sources = self._signals = self._economics = None
        self._init()


# Instancia global
settings = Settings()
