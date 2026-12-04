# Sistema de revisión de siniestros viales — Chihuahua

Aplicación para explorar la siniestralidad vial de Chihuahua, generar rankings de priorización y producir fichas PDF para cruces, tramos, vialidades y zonas críticas.

---

## 📁 Estructura del repositorio

```
sistema-de-revision-de-siniestros-viales/
├── README.md                      # Este archivo
├── pyproject.toml                 # Metadatos, dependencias, tooling (ruff, pytest)
├── Makefile                       # make install|run|map|app|test|lint|clean
├── .env.example                   # Variables de entorno opcionales
├── .gitignore                     # Exclusiones (ver abajo)
│
├── config/                        # Configuración declarativa (YAML)
│   ├── settings.yaml              # Rutas, CRS, periodos, top-N, archivos de entrada
│   ├── scoring.yaml               # Pesos del índice de priorización (aforo_relativo)
│   ├── countermeasures.yaml       # Catálogo de contramedidas (Fase C)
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
│   ├── io/loaders.py              # load_data(), write_parquet/csv/json
│   ├── analytics/ranking.py       # 4 rankings (intersección, tramo, vialidad, zona)
│   ├── model/export.py            # Extractos para ML (Parquet)
│   ├── reports/                   # Reportes: PDF individual, HTML, PDF general, gráficas
│   └── map/build_map.py           # Mapa Folium interactivo (Gi* opcional)
│
├── data/                          # Datos (ver data/*/README.md)
│   ├── raw/                       # Fuentes originales (ignorado)
│   ├── processed/                 # Capas listas para la app (3 GPKG versionados)
│   ├── interim/                   # Pasos intermedios (ignorado)
│   └── external/                  # Fuentes auxiliares (ignorado)
│
├── outputs/                       # Todo lo generado (ignorado por Git)
│   ├── mapa/                      # mapa_siniestralidad_chihuahua.html
│   ├── reportes/                  # HTML/PDF de reporte general
│   ├── fichas/                    # Fichas PDF individuales
│   ├── graficas/                  # PNGs del reporte
│   └── modelos/                   # Modelos entrenados (Fase B4)
│
├── reports/                       # Solo tablas pequeñas versionadas
│   ├── top_50_*.csv               # Rankings Top 50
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
    └── test_import.py             # Imports, carga GPKG, rankings ordenados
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

# 4. Lanzar app Streamlit
make app
# o: streamlit run app/main.py
```

### Comandos útiles (Makefile)

| Comando | Acción |
|---------|--------|
| `make install` | Crea `.venv` e instala dependencias dev |
| `make run` | Pipeline completo → `outputs/` + `reports/` |
| `make map` | Solo mapa interactivo → `outputs/mapa/` |
| `make app` | Lanza Streamlit en `app/main.py` |
| `make test` | Ejecuta `pytest` (9 tests) |
| `make lint` | Ejecuta `ruff check .` |
| `make clean` | Borra salidas generadas |

### CLI directa (`python -m siniestros`)

```bash
python -m siniestros run        # Pipeline completo
python -m siniestros map        # Solo mapa
python -m siniestros report     # Solo reporte intersecciones
python -m siniestros quality    # Chequeos calidad (Fase A1, stub)
python -m siniestros recommend  # Contramedidas (Fase C, stub)
python -m siniestros signals    # Semáforos (Fase E, stub)
```

---

## 📊 Qué genera el pipeline (`make run`)

### En `reports/` (versionado, tablas pequeñas)
- `top_50_intersecciones.csv` · `top_50_tramos.csv` · `top_50_vialidades.csv` · `top_50_zonas.csv`
- `intersecciones_historico.csv` (catálogo completo)
- `intersecciones_tendencia_anual.csv` (serie anual)
- `metadatos.json` (versión, fuentes, salidas Parquet)

### En `outputs/` (generado, ignorado por Git)
- `mapa/mapa_siniestralidad_chihuahua.html` — Mapa Folium con capas: tramos riesgo, 2 heatmaps, Gi* (si existe), puntos críticos
- `reportes/reporte_intersecciones_historico.html|pdf` — Reporte ejecutivo + gráficas + catálogo
- `graficas/*.png` — Tendencia anual, top 15 severidad, heatmap top 12
- `fichas/seleccionado.pdf` — Ficha PDF individual (desde app)

### En `data/processed/` (generado, ignorado)
- `siniestros_modelo.parquet` · `tramos_modelo.parquet` · `puntos_criticos_modelo.parquet` — Extractos para ML

---

## 🗺️ Funcionalidades

- **Mapa interactivo**: Tramos por nivel de riesgo (Empirical Bayes), heatmaps 2019–24 / 2022–24, zonas calientes Gi* (opcional), puntos críticos top 75 con popup.
- **Rankings**: Intersecciones, tramos, vialidades, zonas — con `aforo_relativo` (proxy 0–100).
- **Reporte general**: Tendencias, observaciones de calidad, top 20, catálogo completo, 3 gráficas.
- **Fichas PDF**: Individuales por elemento seleccionado en la app.
- **Extensible**: Módulos stub para calidad (A1), features/ML (B), contramedidas (C), corredores (D), semáforos (E).

---

## 📐 Interpretación del aforo relativo

`aforo_relativo` es un **índice proxy 0–100** (min-max ponderado), **no** un conteo vehicular.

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
1. **2021**: Salto atípico de registros — validar con INEGI antes de usar tendencias.
2. **Geocodificación apilada**: Puntos críticos pueden concentrarse artificialmente.
3. **Aforo relativo ≠ aforo real**: Solo priorización comparativa interna.
4. **Sin aforos/semáforos reales**: Fases C y E requieren SRC04–SRC06.
5. **PII en datos**: `siniestros_asignados.gpkg` incluye `sexo`, `edad`, `aliento`, `cinturon`, coords exactas. Ver `docs/DECISIONES.md` (D009).

---

## 📚 Documentación

| Archivo | Contenido |
|---------|-----------|
| `docs/LIMITACIONES.md` | Limitaciones técnicas y de datos |
| `docs/DATOS.md` | Diccionario de columnas (3 GPKG + rankings + reporte) |
| `docs/DECISIONES.md` | Registro de decisiones D001–D014 |
| `data/*/README.md` | Qué contiene cada carpeta de datos |
| `reports/README.md` | Qué se versiona en `reports/` vs `outputs/` |
| `outputs/README.md` | Estructura de salidas generadas |
| `config/*.yaml` | Configuración declarativa |

---

## 🧪 Tests y calidad

```bash
make test   # pytest -v (9 tests: imports, carga GPKG, rankings ordenados)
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
- `config/*.yaml`, `src/`, `app/`, `tests/`, `docs/`, `pyproject.toml`, `Makefile`

---

## 🗓️ Estado del proyecto (Fase 0 completada)

| Módulo | Estado | Notas |
|--------|--------|-------|
| Estructura base (`pyproject`, `Makefile`, `config/`) | ✅ | Fase 0 |
| Paquete `siniestros` (settings, io, analytics, reports, map, model, cli) | ✅ | Fase 0 |
| Pipeline `run|map|report` | ✅ | Fase 0 |
| App Streamlit (`app/main.py`) | ✅ | Fase 0 |
| Tests + lint | ✅ | Fase 0 |
| Datos procesados (3 GPKG) | ✅ | Incluidos |
| **Calidad de datos (dedup, stacked points)** | 🔄 Pendiente | Plan v1 Fase A1 |
| **Hotspots Gi* real** | 🔄 Pendiente | Plan v1 Fase A2 |
| **Features + ML (entrenamiento, registro)** | 🔄 Pendiente | Plan v1 Fase B |
| **Contramedidas + distancias + impacto** | 🔄 Pendiente | Plan v1 Fase C |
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

*Última actualización: 2026-12-03 (Fase 0 — Reorganización y limpieza)*