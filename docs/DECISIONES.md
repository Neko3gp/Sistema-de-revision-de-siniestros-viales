# Registro de decisiones

## D001 — Enganchar historial real (no `git init` vacío)
**Fecha**: 2026-12-03
**Contexto**: El directorio local era un ZIP descomprimido sin `.git`. El remoto `origin/main` tiene 1 commit (`b2f81bb`) con 31 archivos idénticos byte a byte.
**Decisión**: `git remote add origin`, `fetch`, `reset --hard origin/main`, rama `refactor/estructura`.
**Por qué**: Conserva el commit original "Initial project delivery", autor, fecha. No reescribe historia (D4). Permite PR limpio.

## D002 — Python 3.14 + `pandas<3`
**Fecha**: 2026-12-03
**Contexto**: Sistema tiene Python 3.14.7; pandas 3.x rompe API (p.ej. `fillna(False)` en object).
**Decisión**: Fijar `pandas>=2.1,<3` en `pyproject.toml`. Hay wheels cp314 para pandas 2.3.3.
**Por qué**: Evita migración accidental a pandas 3 en Fase 0. La migración será fase aparte con tests.

## D003 — Capa Gi* opcional (`hotspots_gi.gpkg`)
**Fecha**: 2026-12-03
**Contexto**: `pipeline_map.py` fallaba porque `hotspots_gi.gpkg` no existe en `data/processed/`.
**Decisión**: En `map/build_map.py`, `load_hotspots_optional()` retorna `None` si falta; se omite capa con `logging.warning`.
**Por qué**: Robustez, no cambio de lógica. El pipeline corre sin Gi*; la capa se añade cuando el archivo exista (Fase A2).

## D004 — Configuración en YAML fuera del paquete (`config/`)
**Fecha**: 2026-12-03
**Contexto**: `src/config.py` tenía 5 constantes hardcoded; pesos y rutas duplicados en scripts.
**Decisión**: `config/{settings,scoring,countermeasures,sources,signals}.yaml` + `settings.py` que resuelve rutas con `pathlib` desde `SINIESTROS_ROOT` o `parents[2]`.
**Por qué**: Separación config/código, sin `../`, editable install (`pip install -e .`), extensible para Fases B–E.

## D005 — Paquete `src/siniestros/` con estructura modular
**Fecha**: 2026-12-03
**Contexto**: `src/` plano, imports con `sys.path.insert`, `from config import *`.
**Decisión**: Estructura por dominio (`io/`, `analytics/`, `reports/`, `model/`, `map/`, `cli.py`).
**Por qué**: Imports explícitos, testable, escalable. `src/config.py` queda como re-export de compatibilidad.

## D006 — CLI única (`python -m siniestros run|map|report|...`)
**Fecha**: 2026-12-03
**Contexto**: `run_pipeline.py` usaba `subprocess` con `cwd=src`.
**Decisión**: `cli.py` + `__main__.py` con subcomandos; llamadas directas a funciones.
**Por qué**: Sin `subprocess`, testable, extensible (`quality`, `recommend`, `signals` stubs para Fases A1, C, E).

## D007 — Baseline real antes de refactorizar
**Fecha**: 2026-12-03
**Contexto**: Necesidad de verificar equivalencia numérica tras cada paso.
**Decisión**: Copia de `reports/`, `outputs/mapa_*.html`, `data/processed/*_modelo.parquet` a `/tmp/baseline` **antes** de tocar código. Comparación con `pd.testing.assert_frame_equal(rtol=1e-10)`.
**Por qué**: Garantía de no regresión en rankings, mapas, reportes.

## D008 — D1: PDFs huérfanos → `docs/entregables/`
**Fecha**: 2026-12-03
**Contexto**: `intersecciones_2019_2024.pdf` (9 MB) y `avenidas_2019_2024.pdf` (2 MB) en `reports/` sin script generador.
**Decisión**: Mover a `docs/entregables/` con README de "legado".
**Por qué**: Conservador (no borrar), separa entregados de generados.

## D009 — D2: Datos con PII solo documentados en Fase 0
**Fecha**: 2026-12-03
**Contexto**: `siniestros_asignados.gpkg` (36 MB, 50k filas) tiene `sexo`, `edad`, `aliento`, `cinturon`, `id`, coords exactas. Repo público.
**Decisión**: No tocar archivos en Fase 0. Documentar en `data/processed/README.md` y `docs/LIMITACIONES.md`. Versión publicable se decide después (commit aparte, o Git LFS, o repo privado).
**Por qué**: Fase 0 = solo reorganizar. Borrar columnas en commit nuevo **no elimina del historial de GitHub**. Privacidad real requiere repo privado o reescritura de historia (prohibida por D4).

## D010 — Separar `outputs/` (generados) de `reports/` (versionados)
**Fecha**: 2026-12-03
**Contexto**: `reports/` mezclaba CSVs versionados (3 KB–1 MB) con HTML/PDF/PNG generados (MBs).
**Decisión**:
- `reports/` → solo `top_50_*.csv`, `intersecciones_*.csv`, `metadatos.json` (versionados).
- `outputs/{mapa,reportes,fichas,graficas,modelos}/` → todo lo generado (ignorado por Git).
- `.gitignore` actualizado con `!reports/top_50_*.csv` etc.

## D011 — `.gitkeep` → `README.md` en cada carpeta de datos
**Fecha**: 2026-12-03
**Contexto**: `.gitkeep` no explica propósito.
**Decisión**: `README.md` en `data/raw`, `processed`, `interim`, `external`, `outputs`, `reports`.
**Por qué**: Documentación viva, explica qué, quién, versión, si va en Git.

## D012 — Renombrar `propuesta_del_proyecto (1).pdf`
**Fecha**: 2026-12-03
**Contexto**: Nombre con espacios y paréntesis.
**Decisión**: `propuesta_del_proyecto.pdf` (snake_case, sin espacios).

## D013 — `ruff` + `pytest` en CI local (`Makefile`)
**Fecha**: 2026-12-03
**Contexto**: Sin linter ni tests.
**Decisión**: `pyproject.toml` con `ruff` (line-length=100, py311), `pytest` con markers `data`/`slow`. `Makefile` con `install|run|map|app|test|lint|clean`.
**Por qué**: Calidad automática, onboarding fácil.

## D014 — App Streamlit en `app/main.py`
**Fecha**: 2026-12-03
**Contexto**: `app.py` en raíz con `sys.path.insert`.
**Decisión**: Mover a `app/main.py`, imports desde `siniestros.*`, ficha PDF a `outputs/fichas/`. `pages/` y `components/` creados vacíos (se llenan en Fases C/D/E).
**Por qué**: Estructura lista para crecer, sin `sys.path` hacks.

---

*Formato: D### — Título | Fecha | Contexto | Decisión | Justificación*