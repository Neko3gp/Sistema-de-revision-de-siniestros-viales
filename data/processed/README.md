# Datos procesados (`data/processed/`)

**Contenido**: Capas listas para la aplicación, generadas por el pipeline.

**Versionado en Git**: Parcialmente (solo 3 archivos base).

| Archivo | Tamaño | Descripción | En Git |
|---------|--------|-------------|--------|
| `siniestros_asignados.gpkg` | ~37 MB | 50,625 siniestros con geometría, asignados a tramos/vialidades. Incluye columnas: `id_unico`, `indice_severidad`, `año`, `calle1_norm`, `calle2_norm`, `involucra_peaton`, `involucra_moto`, `sexo`, `edad`, `aliento`, `cinturon`, `latitud`, `longitud`, etc. | ✅ |
| `tramos_con_metricas.gpkg` | ~17 MB | 46,917 tramos viales con métricas agregadas: `n_todos`, `sev_todos`, `nivel_todos`, `nivel_reciente`, `jerarquia`, `vialidad_canon`, etc. | ✅ |
| `puntos_criticos.gpkg` | ~0.1 MB | 75 puntos críticos (clusters) con ranking Gi*: `n_siniestros`, `severidad`, `conf_gi_todos`, `vialidades`, etc. | ✅ |
| `hotspots_gi.gpkg` | variable | Zonas calientes Gi* (opcional, generada en Fase A2). | ❌ |
| `*_modelo.parquet` | variable | Extractos para ML (generados por `write_ml_extract`). | ❌ |

**Quién genera**: Pipeline (`python -m siniestros run`).

**Columnas sensibles**: `siniestros_asignados.gpkg` contiene `sexo`, `edad`, `aliento`, `cinturon`, `id`, coordenadas exactas. Ver `docs/DECISIONES.md` y `docs/LIMITACIONES.md`.

**Decisión D2**: En Fase 0 solo se documenta. La versión publicable (sin PII) se evaluará después.