# Limitaciones conocidas

## 1. Salto de registros en 2021
El volumen de siniestros registrados en 2021 es atípicamente alto respecto a años adyacentes (11,493 registros frente a rangos menores en 2019, 2020, 2022–2024). Se detectaron y eliminaron **2,346 filas duplicadas** de 2021 al aplicar la clave de deduplicación `fecha + hora + minutos + latitud + longitud + calle1 + calle2` (mismo evento capturado dos veces con distinto `id_unico`), reduciendo 2021 de 11,493 a **9,147 registros**. El volumen restante (≈9,1k) sigue sin validarse con la fuente (INEGI), por lo que no se descarta:

- Mejora real en captura/reporte
- Cambio metodológico en la fuente
- Duplicación residual no detectable por coordenadas+tiempo (misma clave pero distinto `id_unico`)
- Error de geocodificación masiva

**Impacto**: Las tendencias temporales que incluyen 2021 deben interpretarse con extrema cautela. No usar 2021 como baseline para modelos predictivos sin validación externa.

## 2. Geocodificación apilada (puntos críticos)
Múltiples siniestros pueden compartir coordenadas idénticas o muy cercanas (redondeo, geocodificación a centroide de intersección). Esto infla artificialmente la concentración en `puntos_criticos.gpkg`.

**Mitigación**: El campo `calidad_match` en `siniestros_asignados.gpkg` indica calidad de la asignación a tramo. Filtrar por `calidad_match >= 0.8` para análisis finos.

## 3. Índice de priorización ≠ aforo real
`indice_prioridad` es un **índice proxy 0–100** construido con:
- Volumen de siniestros
- Severidad
- Participación de usuarios vulnerables (peatones, ciclistas, motocicletas)

**No representa** vehículos/hora ni ADT. Sirve solo para **priorización comparativa** dentro del dataset.

## 4. Cobertura espacial y temporal
- **Espacial**: Solo municipio de Chihuahua (vías federales + urbanas principales). No incluye vialidades rurales no federales.
- **Temporal**: 2019–2024. No hay datos antes de 2019 en esta entrega.
- **Población expuesta**: No se cuenta con aforos reales ni población expuesta por tramo. Las tasas no están normalizadas.

## 5. Severidad (Empirical Bayes)
`nivel_todos` / `nivel_reciente` usan suavizado Empirical Bayes sobre `sev_km` (severidad por km). Esto reduce ruido en tramos cortos pero introduce sesgo hacia la media global.

## 6. Datos de semáforos y aforos
**No disponibles** en esta entrega. Requeridos para:
- Fase C: Recomendaciones con distancias a semáforos
- Fase E: Módulo de semáforos (capacidad, Webster, offsets, apagones)
- Validación del índice de priorización

Ver `config/sources.yaml` (SRC04, SRC05, SRC06).

## 7. Modelo predictivo (Fase B)
No hay modelo entrenado en esta versión. Los `_modelo.parquet` son solo extractos de features para futuro entrenamiento.

## 8. App Streamlit
- Mapa estático (HTML pregenerado). No hay filtrado dinámico en el frontend.
- Ficha PDF individual solo para elemento seleccionado en ranking auxiliar.
- No hay autenticación ni multiusuario.

---

*Última actualización: 2026-12-04 (deduplicación + severidad)*