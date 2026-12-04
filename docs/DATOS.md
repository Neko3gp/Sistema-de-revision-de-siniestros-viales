# Diccionario de datos

## Convenciones
- **Nombres de columnas**: `snake_case`, español (herencia de INEGI).
- **Código/funciones**: Inglés técnico.
- **Textos de usuario**: Español.
- **CRS métrico**: EPSG:32613 (UTM 13N).
- **CRS web**: EPSG:4326 (WGS84).

---

## 1. `siniestros_asignados.gpkg` (50,625 registros)

| Columna | Tipo | Unidad/Valores | Origen | Descripción |
|---------|------|----------------|--------|-------------|
| `id_unico` | string | — | Derivada | PK: `OBJECTID` + `año` |
| `OBJECTID` | int | — | INEGI | ID original |
| `id` | string | — | INEGI | ID siniestro |
| `longitud`, `latitud` | float | grados (EPSG:4326) | INEGI | Coordenadas originales |
| `año` | int | 2019–2024 | INEGI | Año del siniestro |
| `hora`, `minutos` | int | 0–23, 0–59 | INEGI | Hora de ocurrencia |
| `clase` | string | `Fatal`, `Lesionados`, `Solo daños` | INEGI | Clasificación de severidad |
| `totmuertos`, `totheridos` | int | conteo | INEGI | Totales |
| `calle1`, `calle2` | string | — | INEGI | Nombres de calles (originales) |
| `calle1_norm`, `calle2_norm` | string | — | Limpieza | Nombres normalizados (minúsculas, sin acentos, trim) |
| `tipaccid` | string | — | INEGI | Tipo de accidente |
| `causaacci` | string | — | INEGI | Causa del accidente |
| `sexo` | string | `M`, `F` | INEGI | **Sensible** — Sexo del conductor |
| `edad` | int | años | INEGI | **Sensible** — Edad del conductor |
| `aliento` | string | `Positivo`, `Negativo`, `No practicado` | INEGI | **Sensible** — Alcoholemia |
| `cinturon` | string | `Sí`, `No` | INEGI | **Sensible** — Uso de cinturón |
| `indice_severidad` | float | — | Derivada | `fatal=10`, `herido_grave=5`, `herido_leve=2`, `solo_daños=1` |
| `involucra_peaton` | bool | — | Derivada | `totmuertos_peaton + totheridos_peaton > 0` |
| `involucra_ciclista` | bool | — | Derivada | Idem ciclista |
| `involucra_moto` | bool | — | Derivada | Idem motocicleta |
| `id_tramo` | string | — | Asignación | FK a `tramos_con_metricas.id_tramo` |
| `nombre_via` | string | — | Red vial | Nombre de la vialidad |
| `jerarquia` | string | `primaria`, `secundaria`, `local` | Red vial | Jerarquía vial |
| `vialidad_canonica` | string | — | Limpieza | Nombre canónico agrupado |
| `dist_asignacion` | float | metros | Asignación | Distancia punto–tramo |
| `calidad_match` | float | 0–1 | Asignación | Score de asignación tramo |
| `geometry` | Point | EPSG:32613 | Proyección | Geometría proyectada |

---

## 2. `tramos_con_metricas.gpkg` (46,917 tramos)

| Columna | Tipo | Unidad | Descripción |
|---------|------|--------|-------------|
| `id_tramo` | string | — | PK |
| `vialidad_canon` | string | — | Nombre canónico |
| `nombre_via` | string | — | Nombre original |
| `jerarquia` | string | — | `primaria`/`secundaria`/`local` |
| `longitud_m` | float | metros | Longitud del tramo |
| `n_todos`, `n_reciente` | int | conteo | Siniestros 2019–24 / 2022–24 |
| `fatales_todos`, `fatales_reciente` | int | conteo | Siniestros fatales |
| `muertos_todos`, `heridos_todos` | int | conteo | Víctimas |
| `sev_todos`, `sev_reciente` | float | — | Severidad acumulada |
| `n_peaton`, `n_ciclista`, `n_moto` | int | conteo | Usuarios vulnerables |
| `sev_km_todos`, `sev_km_reciente` | float | severidad/km | Severidad lineal |
| `sev_km_eb_todos`, `sev_km_eb_reciente` | float | severidad/km | **Empirical Bayes** suavizado |
| `nivel_todos`, `nivel_reciente` | int | 1–5 | Cuantil de `sev_km_eb` (1=Bajo..5=Crítico) |
| `tipo_dominante`, `causa_dominante` | string | — | Moda por tramo |
| `hora_pico`, `dia_pico` | int/string | — | Hora/día con más siniestros |
| `geometry` | LineString | EPSG:32613 | Geometría del tramo |

---

## 3. `puntos_criticos.gpkg` (75 clusters)

| Columna | Tipo | Descripción |
|---------|------|-------------|
| `cluster` | int | ID del cluster |
| `n_siniestros` | int | Total siniestros en cluster |
| `severidad` | float | Severidad acumulada |
| `fatales`, `muertos`, `heridos` | int | Víctimas |
| `n_peaton_ciclista` | int | Peatones + ciclistas |
| `x`, `y` | float | Centroide (EPSG:32613) |
| `tipo_dominante`, `causa_dominante` | string | Moda |
| `hora_pico` | int | Hora pico |
| `n_reciente` | int | Siniestros 2022–24 |
| `vialidades` | string | Nombres de vialidades en cluster |
| `conf_gi_todos`, `conf_gi_reciente` | int | Confianza Gi* (0, 95, 99) |
| `ranking` | int | Ranking por severidad |
| `geometry` | Point | Centroide |

---

## 4. Rankings (CSVs en `reports/`)

| Archivo | Filas | Columnas clave |
|---------|-------|----------------|
| `top_50_intersecciones.csv` | 50 | `cruce`, `siniestros`, `severidad`, `indice_prioridad`, `geometry` |
| `top_50_tramos.csv` | 50 | `id_tramo`, `vialidad_canon`, `n_todos`, `sev_todos`, `indice_prioridad`, `geometry` |
| `top_50_vialidades.csv` | 50 | `vialidad_canon`, `n_todos`, `sev_todos`, `indice_prioridad` |
| `top_50_zonas.csv` | 50 | `cluster`, `n_siniestros`, `severidad`, `indice_prioridad`, `geometry` |

**`indice_prioridad`**: Índice 0–100 (min-max ponderado). Ver `config/scoring.yaml` para pesos.

---

## 5. Reporte de intersecciones

| Archivo | Descripción |
|---------|-------------|
| `intersecciones_historico.csv` | Catálogo completo (todas las intersecciones con 2 calles válidas) |
| `intersecciones_tendencia_anual.csv` | Serie anual: `año`, `siniestros`, `severidad`, `fatales`, `intersecciones_activas`, `cambio_siniestros_pct` |

---

## 6. Metadatos (`metadatos.json`)

```json
{
  "version": "1.0",
  "descripcion": "Extractos analíticos para revisión y futura modelación predictiva.",
  "indice_prioridad": "Índice proxy 0-100; no representa vehículos observados.",
  "fuentes": { "siniestros": "...", "red_vial": "..." },
  "salidas_parquet": [ "data/processed/siniestros_modelo.parquet", ... ]
}
```

---

*Generado automáticamente desde `config/*.yaml` y código en `src/siniestros/`.*