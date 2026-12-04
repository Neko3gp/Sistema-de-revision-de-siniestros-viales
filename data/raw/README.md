# Datos crudos (`data/raw/`)

**Contenido**: Fuentes originales sin procesar.

**Ignorado por Git**: Sí (archivos grandes, datos sensibles).

**Fuentes esperadas**:
- `siniestros_limpios.gpkg` — Registros de siniestros viales (INEGI)
- `red_vial_chihuahua.gpkg` — Red vial oficial
- `comercios.gpkg` — Puntos de interés comercial
- `poblacion_ageb.gpkg` — Población por AGEB (Censo 2020)
- `clima_nasa_power.csv` — Datos climáticos (NASA POWER)

**Quién genera**: Descarga manual desde fuentes oficiales.

**Formato**: GeoPackage (.gpkg), CSV, Shapefile.

**Notas**:
- No versionar archivos crudos.
- Documentar fecha de descarga y versión de la fuente en `docs/DATOS.md`.