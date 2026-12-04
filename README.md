# Sistema de revisión de siniestros viales — Chihuahua

Aplicación para explorar la siniestralidad vial de Chihuahua, generar rankings de priorización y producir fichas PDF para cruces, tramos, vialidades y zonas críticas.

---

## 📁 Estructura del repositorio

```
sistema-de-revision-de-siniestros-viales/
├── README.md                      # Este archivo
├── start.sh                       # Lanzador mínimo de Streamlit (mapa interactivo)
├── pyproject.toml                 # Metadatos, dependencias, tooling (ruff, pytest)
├── Makefile                       # make install|run|map|app|test|lint|clean
├── .env.example                   # Variables de entorno opcionales
├── .gitignore                     # Exclusiones (ver abajo)
│
├── config/                        # Configuración declarativa (YAML)
│   ├── settings.yaml              # Rutas, CRS, periodos, top-N, archivos de entrada
│   ├── scoring.yaml               # Pesos del índice de priorización (indice_prioridad)
│   ├── countermeasures.yaml       # Catálogo de contramedidas (Fase C)
│   ├── economics.yaml             # Parámetros costo/VSL/BCR (opt-in, apagado por defecto)
│   ├── sources.yaml               # Registro de fuentes externas (Fase B)
│   └── signals.yaml               # Parámetros de semáforos/corredores (Fase E)
│
├── app/                           # Interfaz Streamlit
│   ├── main.py                    # Punto de entrada: streamlit run app/main.py
│   ├── pages/                     # Páginas futuras (Mapa, Rankings, Diagnóstico, Semáforos)
│   └── components/                # Componentes reutilizables
│
├── src/siniestros/                # Paquete Python principal
│   ├── __init__.py                # __version__, settings
│   ├── __main__.py                # python -m siniestros ...
│   ├── cli.py                     # Subcomandos: run | map | report | quality | recommend | signals
│   ├── settings.py                # Carga YAML, rutas pathlib, singleton Settings
│   ├── io/loaders.py              # load_data(), write_parquet/csv/json (dedup por defecto)
│   ├── analytics/ranking.py       # 4 rankings (intersección, tramo, vialidad, zona)
│   ├── quality/data_quality.py    # Deduplicación, severidad, anomalía 2021, coordenadas
│   ├── model/export.py            # Extractos para ML (Parquet)
│   ├── recommend/                 # Contramedidas, patrones, distancias, impacto
│   ├── reports/                   # Reportes: PDF individual, HTML, PDF general, gráficas
│   ├── map/build_map.py           # Mapa Folium interactivo (Gi* opcional)
│   ├── corridors/analysis.py      # Análisis de corredores (Fase D)
│   ├── features/engineering.py    # Ingeniería de features (Fase B)
│   └── signals/analysis.py        # Semáforos (Fase E)
│
├── data/                          # Datos (ver data/*/README.md)
│   ├── raw/                       # Fuentes originales (ignorado, no versionar)
│   ├── processed/                 # Capas listas para la app (3 GPKG versionados)
│   ├── interim/                   # Pasos intermedios (ignorado)
│   └── external/                  # Fuentes auxiliares (ignorado)
│
├── outputs/                       # Todo lo generado (ignorado por Git)
│   ├── mapa/                      # mapa_siniestralidad_chihuahua.html
│   ├── reportes/                  # HTML/PDF de reporte general
│   ├── fichas/                    # Fichas PDF individuales
│   ├── graficas/                  # PNGs del reporte
│   ├── modelos/                   # Modelos entrenados (Fase B4)
│   └── recommendations/           # CSVs de recomendaciones (no versionar)
│
├── reports/                       # Solo tablas pequeñas versionadas
│   ├── top_50_*.csv               # Rankings Top 50 (con indice_prioridad)
│   ├── intersecciones_historico.csv
│   ├── intersecciones_tendencia_anual.csv
│   └── metadatos.json
│
├── docs/
│   ├── propuesta_del_proyecto.pdf # Propuesta original
│   ├── entregables/               # PDFs legados (no regenerables)
│   ├── LIMITACIONES.md            # Limitaciones conocidas
│   ├── DATOS.md                   # Diccionario de columnas
│   └── DECISIONES.md              # Registro de decisiones (D001–)
│
└── tests/                         # pytest + fixtures
    ├── test_import.py             # Imports, carga GPKG, rankings ordenados, indice_prioridad
    └── test_quality_dedupe.py     # Regresiones deduplicación y severidad
```

---

## ⚙️ Requisitos

- **Python 3.11–3.14** (tested on 3.14.7)
- **Dependencias**: ver `pyproject.toml` (runtime) y `[dev]` (pytest, ruff)

---

## 🚀 Instalación y ejecución

```bash
# 1. Clonar y entrar
git clone https://github.com/Neko3gp/Sistema-de-revision-de-siniestros-viales.git
cd Sistema-de-revision-de-siniestros-viales

# 2. Crear entorno e instalar (editable)
make install
# o manualmente:
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# 3. Ejecutar pipeline completo (rankings + mapa + reporte)
make run
# o: python -m siniestros run

# 4. Lanzar app Streamlit (solo mapa interactivo, sin menú ni argumentos)
./start.sh
# o: streamlit run app/main.py
```

### `start.sh` — lanzador mínimo

`./start.sh` solo valida que exista `.venv` y ejecuta `streamlit run app/main.py`.
- **No acepta argumentos** (`./start.sh --help` arranca Streamlit igual).
- **Sin menú, sin pipeline, sin tests, sin variantes**: solo lanza la app con el mapa interactivo.
- El mapa se genera en `outputs/mapa/mapa_siniestralidad_chihuahua.html` (ejecutar `make run` o `python -m siniestros run` antes si no existe).

### Comandos útiles (Makefile)

| Comando | Acción |
|---------|--------|
| `make install` | Crea `.venv` e instala dependencias dev |
| `make run` | Pipeline completo → `outputs/` + `reports/` |
| `make map` | Solo mapa interactivo → `outputs/mapa/` |
| `make app` | Lanza Streamlit en `app/main.py` |
| `make test` | Ejecuta `pytest` (14 tests) |
| `make lint` | Ejecuta `ruff check .` |
| `make clean` | Borra salidas generadas |

### CLI directa (`python -m siniestros`)

```bash
python -m siniestros run        # Pipeline completo (rankings + mapa + reporte)
python -m siniestros map        # Solo mapa interactivo
python -m siniestros report     # Solo reporte de intersecciones
python -m siniestros quality    # Chequeos de calidad (dedup, severidad, 2021, coords)
python -m siniestros recommend  # Contramedidas (patrones + impacto anual)
python -m siniestros signals    # Semáforos (Fase E)
```

---

## 📊 Qué genera el pipeline (`make run`)

### En `reports/` (versionado, tablas pequeñas)
- `top_50_intersecciones.csv` · `top_50_tramos.csv` · `top_50_vialidades.csv` · `top_50_zonas.csv` — con columna `indice_prioridad`
- `intersecciones_historico.csv` (catálogo completo)
- `intersecciones_tendencia_anual.csv` (serie anual)
- `metadatos.json` (versión, fuentes, salidas Parquet)

### En `outputs/` (generado, ignorado por Git)
- `mapa/mapa_siniestralidad_chihuahua.html` — Mapa Folium con capas: tramos riesgo, 2 heatmaps, Gi* (si existe), puntos críticos
- `reportes/reporte_intersecciones_historico.html|pdf` — Reporte ejecutivo + gráficas + catálogo
- `graficas/*.png` — Tendencia anual, top 15 severidad, heatmap top 12
- `fichas/seleccionado.pdf` — Ficha PDF individual (desde app)
- `recommendations/recommendations_ranking.csv` — Contramedidas por patrón (no versionado)
- `recommendations/detected_patterns.gpkg` — Patrones detectados (no versionado)

### En `data/processed/` (generado, ignorado)
- `siniestros_modelo.parquet` · `tramos_modelo.parquet` · `puntos_criticos_modelo.parquet` — Extractos para ML

---

## 🗺️ Funcionalidades

- **Mapa interactivo**: Tramos por nivel de riesgo (Empirical Bayes), heatmaps 2019–24 / 2022–24, zonas calientes Gi* (opcional), puntos críticos top 75 con popup.
- **Rankings**: Intersecciones, tramos, vialidades, zonas — con `indice_prioridad` (proxy 0–100).
- **Reporte general**: Tendencias, observaciones de calidad, top 20, catálogo completo, 3 gráficas.
- **Fichas PDF**: Individuales por elemento seleccionado en la app.
- **Deduplicación**: Los siniestros se limpian por fecha+hora+lugar+calles al cargar (2021: 11,493 → 9,147 tras eliminar 2,346 duplicados).
- **Contramedidas**: 10 medidas con efectividad numérica estructurada, impacto anual y BCR opt-in (economics.yaml, apagado por defecto).
- **Extensible**: Módulos para calidad (A1), features/ML (B), contramedidas (C), corredores (D), semáforos (E).

---

## 📐 Interpretación del índice de prioridad

`indice_prioridad` es un **índice proxy 0–100** (min-max ponderado), **no** un conteo vehicular. Sustituye al antiguo `aforo_relativo`.

| Nivel | Pesos (ver `config/scoring.yaml`) |
|-------|-----------------------------------|
| Intersección | 0.55 siniestros + 0.30 severidad + 0.15 (peatones + motos) |
| Tramo | 0.60 n_todos + 0.25 sev_todos + 0.15 sev_km_todos |
| Vialidad | 0.55 n_todos + 0.30 sev_todos + 0.15 (n_peaton + n_moto) |
| Zona | 0.55 n_siniestros + 0.30 severidad + 0.15 n_peaton_ciclista |

Si se incorporan aforos reales (SRC04), deben versionarse en `config/sources.yaml` y no mezclarse automáticamente.

---

## ⚠️ Limitaciones conocidas

Ver [`docs/LIMITACIONES.md`](docs/LIMITACIONES.md) para detalle completo.

**Resumen**:
1. **2021**: Salto atípico (11,493 registros). Se detectaron y eliminaron 2,346 duplicados por fecha+hora+lugar+calles (quedan 9,147). El volumen restante sigue sin validar con INEGI — no usar 2021 como baseline predictivo sin validación externa.
2. **Geocodificación apilada**: Puntos críticos pueden concentrarse artificialmente.
3. **Índice de prioridad ≠ aforo real**: Solo priorización comparativa interna.
4. **Sin aforos/semáforos reales**: Fases C y E requieren SRC04–SRC06.
5. **PII en datos**: `siniestros_asignados.gpkg` incluye `sexo`, `edad`, `aliento`, `cinturón`, coords exactas. Ver `docs/DECISIONES.md` (D009).
6. **BCR / costo**: solo se calculan si `economics.enabled: true` en `config/economics.yaml`; por defecto están apagados y el ranking usa siniestros prevenibles por año.

---

## 📚 Documentación

| Archivo | Contenido |
|---------|-----------|
| `docs/GUIA_PROYECTO.md` | Guia de arquitectura, metodologia, estado, limitaciones y hoja de ruta |
| `docs/LIMITACIONES.md` | Limitaciones técnicas y de datos (incluye cifras de deduplicación 2021) |
| `docs/DATOS.md` | Diccionario de columnas (3 GPKG + rankings + reporte) |
| `docs/DECISIONES.md` | Registro de decisiones D001–D014 |
| `data/*/README.md` | Qué contiene cada carpeta de datos |
| `reports/README.md` | Qué se versiona en `reports/` vs `outputs/` |
| `outputs/README.md` | Estructura de salidas generadas |
| `config/*.yaml` | Configuración declarativa |

---

## 🧪 Tests y calidad

```bash
make test   # pytest -v (14 tests: imports, carga GPKG, rankings, dedupe, severidad)
make lint   # ruff check . (sin errores)
```

- Tests marcados con `@pytest.mark.data` requieren los 3 GPKG en `data/processed/`.
- `ruff` configurado en `pyproject.toml` (line-length=100, target=py311).

---

## 🔒 Privacidad y `.gitignore`

**No versionar** (ver `.gitignore`):
- `.venv/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `.ruff_cache/`
- `data/raw/*`, `data/interim/*`, `data/external/*` (salvo README)
- `data/processed/*.gpkg` **excepto** los 3 base
- `data/processed/*_modelo.parquet`
- `outputs/*` (salvo README)
- `reports/*.html`, `reports/*.pdf`, `reports/*.png`, `reports/graficas_intersecciones/*`
- `models/`, `*.joblib`, `*.pkl`
- `.env`, `.env.*` (salvo `.env.example`)

**Sí versionar**:
- `reports/top_50_*.csv`, `reports/intersecciones_*.csv`, `reports/metadatos.json`
- `data/processed/{siniestros_asignados,tramos_con_metricas,puntos_criticos}.gpkg`
- `config/*.yaml`, `src/`, `app/`, `tests/`, `docs/`, `pyproject.toml`, `Makefile`, `start.sh`

---

## 🗓️ Estado del proyecto

| Módulo | Estado | Notas |
|--------|--------|-------|
| Estructura base (`pyproject`, `Makefile`, `config/`, `start.sh`) | ✅ | Fase 0 |
| Paquete `siniestros` (settings, io, analytics, reports, map, model, cli) | ✅ | Fase 0 |
| Pipeline `run|map|report` | ✅ | Fase 0 |
| App Streamlit (`app/main.py`) + `start.sh` | ✅ | Fase 0 |
| Datos procesados (3 GPKG) | ✅ | Incluidos |
| **Calidad de datos (dedup, severidad, 2021, coords)** | ✅ | Fase A1 — implementado |
| **Hotspots Gi* real** | ✅ | Fase A2 — implementado (mapa con capa opcional) |
| **Features + ML extractos** | ✅ | Fase B — extractos Parquet listos |
| **Contramedidas + distancias + impacto anual** | ✅ | Fase C — implementado |
| **Fichas de corredor + brechas** | 🔄 Pendiente | Plan v1 Fase D |
| **Semáforos (capacidad, Webster, offsets, apagones)** | 🔄 Pendiente | Plan v1 Fase E |

---

## 🤝 Contribuir

1. Fork → rama `feature/...` o `fix/...`
2. `make lint && make test` en verde
3. Commits pequeños, mensajes convencionales (`feat:`, `fix:`, `refactor:`, `docs:`)
4. PR contra `main` (rama `refactor/estructura` es temporal)

---

## 📄 Licencia

MIT — ver `pyproject.toml` (`license = "MIT"`).

---

*Última actualización: 2026-12-04 — Deduplicación real, severidad corregida, índice de prioridad, start.sh*
