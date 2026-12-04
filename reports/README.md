# Reportes versionados (`reports/`)

**Contenido**: Solo tablas pequeñas y metadatos que se versionan en Git.

**Qué SÍ se versiona**:

| Archivo | Descripción | Tamaño aprox |
|---------|-------------|--------------|
| `top_50_intersecciones.csv` | Ranking top 50 intersecciones | ~3 KB |
| `top_50_tramos.csv` | Ranking top 50 tramos | ~17 KB |
| `top_50_vialidades.csv` | Ranking top 50 vialidades | ~3 KB |
| `top_50_zonas.csv` | Ranking top 50 zonas | ~8 KB |
| `intersecciones_historico.csv` | Catálogo completo de intersecciones válidas | ~1 MB |
| `intersecciones_tendencia_anual.csv` | Serie anual agregada | ~0.5 KB |
| `metadatos.json` | Metadatos de la corrida (versión, fuentes, salidas) | ~0.5 KB |

**Qué NO se versiona** (van en `outputs/`):
- `graficas_intersecciones/*.png` → `outputs/graficas/`
- `reporte_intersecciones_historico.html/pdf` → `outputs/reportes/`
- `seleccionado.pdf`, `prueba_reporte.pdf` → `outputs/fichas/`
- PDFs huérfanos (`intersecciones_2019_2024.pdf`, `avenidas_2019_2024.pdf`) → `docs/entregables/`

**Origen**: Generados por `python -m siniestros run` (función `generate_intersection_report`).

**Snapshot**: Cada commit que modifica estos CSVs representa una "corrida oficial" del pipeline. Ver `metadatos.json` para trazabilidad.