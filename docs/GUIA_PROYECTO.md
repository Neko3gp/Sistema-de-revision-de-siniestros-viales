# Guia del proyecto

Estado de referencia: 2026-12-04. Esta guia describe el codigo, la configuracion y los datos disponibles en el workspace. Para cambios posteriores, actualizar tambien los conteos y el estado de las fases.

## Proposito

El proyecto organiza y analiza siniestros viales del municipio de Chihuahua para apoyar la exploracion, priorizacion y revision tecnica. Produce rankings comparativos, mapas, reportes y recomendaciones preliminares. El indice de prioridad no es un aforo vehicular, una tasa de riesgo ni una prediccion de siniestros.

La aplicacion no sustituye la validacion de INEGI, los estudios de ingenieria vial ni la evaluacion de campo. Las cifras sirven para orientar analisis y requieren contexto antes de sustentar decisiones o inversiones.

## Estado actual

| Area | Estado en el codigo | Consideracion |
|---|---|---|
| Ingesta analitica | Lee GeoPackages procesados definidos en `config/settings.yaml` | La ejecucion normal necesita los archivos de `data/processed/`. |
| Deduplicacion | `load_data()` elimina duplicados por evento en memoria | No reescribe los GeoPackages fuente. Algunas rutas leen el archivo directamente; ver Limitaciones. |
| Rankings | Intersecciones, tramos, vialidades y zonas | El indice `indice_prioridad` es relativo y usa pesos de `config/scoring.yaml`. |
| Calidad | Chequeos de ID, evento, severidad, anomalia 2021 y coordenadas | El comando `quality` mide despues de que `load_data()` ya deduplico. |
| Recomendaciones | Deteccion espacio-temporal y ranking de contramedidas | Los impactos son preliminares; el estimador no respeta todas las metricas configuradas. |
| App | Streamlit con mapa Folium pregenerado y rankings auxiliares | Ejecutar el pipeline para generar o actualizar el mapa. |
| Modelo | Existe codigo de entrenamiento temporal | Los artefactos de `outputs/` no se versionan; no asumir que sean actuales o reproducibles. |
| Corredores y semaforos | Hay modulos y configuracion | Requieren completar validacion, fuentes y flujos operativos antes de uso institucional. |

## Arquitectura y flujo

```mermaid
flowchart LR
    CFG[config/*.yaml] --> SET[src/siniestros/settings.py]
    GPKG[data/processed/*.gpkg] --> LOAD[io/loaders.py]
    LOAD --> DEDUP[Deduplicacion por evento]
    DEDUP --> RANK[Rankings]
    DEDUP --> QUALITY[Calidad]
    DEDUP --> REC[Patrones y recomendaciones]
    RANK --> REPORT[reports/*.csv]
    RANK --> APP[app Streamlit]
    LOAD --> PIPE[CLI run]
    PIPE --> MAP[Mapa Folium en outputs/]
    PIPE --> PDF[Reportes y extractos en outputs/]
```

La configuracion y las rutas se centralizan en `src/siniestros/settings.py`. La CLI (`python -m siniestros`) coordina operaciones; los calculos se mantienen en modulos por dominio dentro de `src/siniestros/`. `app/main.py` usa las mismas funciones de carga y ranking para la interfaz.

### Modulos principales

- `io/`: lectura de GeoPackages y escritura de CSV, JSON y Parquet.
- `quality/`: claves de deduplicacion, chequeos de calidad y reporte JSON.
- `analytics/`: rankings de intersecciones, segmentos, vialidades y zonas.
- `recommend/`: deteccion de patrones, distancias a infraestructura e impacto estimado.
- `map/` y `reports/`: mapa interactivo y reportes HTML/PDF.
- `features/` y `model/`: variables derivadas, extractos y entrenamiento exploratorio.
- `corridors/` y `signals/`: analisis de corredores y herramientas de semaforos.

## Datos y resultados

`config/settings.yaml` define las rutas, el CRS metrico (EPSG:32613), el CRS web (EPSG:4326), los periodos y los GeoPackages esperados. La entrega procesada incluye accidentes asignados, tramos con metricas y puntos criticos. `data/raw/`, `data/interim/` y `data/external/` son espacios para insumos y pasos de preparacion; el pipeline analitico actual consume los GeoPackages procesados.

`load_data()` lee los tres GeoPackages y, por defecto, deduplica los accidentes en memoria. La clave actual es `fecha + hora + minutos + latitud + longitud + calle1_norm + calle2_norm`. Se conserva la fila con menor `id_unico` ordenado. El archivo fuente no se modifica; por eso los conteos del GeoPackage pueden ser mayores que los conteos despues de cargarlo.

En la copia de datos disponible al redactar esta guia:

- Accidentes originales: 50,625.
- Filas excedentes retiradas por la clave: 2,374 en total; 2,346 corresponden a 2021.
- Filas tras deduplicar: 48,251; 2021 pasa de 11,493 a 9,147.
- Duplicados de `id_unico`: cero. Esta comprobacion valida la unicidad de la PK, no sustituye la clave de evento.
- Las etiquetas observadas de severidad son `Fatal`, `No fatal` y `Sólo daños`.

Los valores anteriores son una medicion sobre los archivos locales, no una confirmacion externa de que cada coincidencia represente el mismo evento. Validar la clave y el volumen residual con la fuente antes de presentar cifras oficiales.

### Donde quedan los productos

- `reports/`: tablas versionadas y metadatos pequenos; se regeneran con el pipeline.
- `outputs/`: mapa, HTML/PDF, graficas, extractos, modelos y recomendaciones generadas; esta carpeta se excluye de Git salvo su README.
- `data/processed/`: capas de entrada analitica. Los GPKG base estan versionados y contienen datos sensibles; consultar `docs/DECISIONES.md` (D009) y `docs/LIMITACIONES.md` antes de redistribuirlos.

No editar manualmente CSV generados sin documentar el proceso: volver a ejecutar el pipeline puede reemplazarlos.

## Metodologia y decisiones

### Calidad y severidad

`id_unico` se verifica como clave primaria. Los eventos repetidos se detectan aparte con fecha, hora, ubicacion y calles normalizadas. La severidad compara `indice_severidad` con rangos por etiqueta: `Sólo daños` = 1, `No fatal` = 3-5 y `Fatal` = 10-12. La alerta 2021 identifica cambios abruptos; no determina por si sola la causa del cambio.

### Prioridad

`indice_prioridad` se calcula con normalizacion min-max de los componentes ponderados que define `config/scoring.yaml`. Incluye volumen de siniestros, severidad y usuarios vulnerables segun el nivel de agregacion. Es una puntuacion comparativa dentro del conjunto analizado. Sin volumen de transito o poblacion expuesta no representa riesgo por viaje, tasa de colision ni aforo.

### Recomendaciones y economia

`config/countermeasures.yaml` describe medidas y porcentajes estructurados por metrica. La CLI de recomendaciones calcula el periodo observado para anualizar los conteos. Sin embargo, `estimate_impact()` actualmente aplica el porcentaje a `n_crashes` y a conteos de victimas sin comprobar si la metrica es `atropellos`, `siniestros_nocturnos` u otra. Los impactos por medida no deben utilizarse como beneficios validados hasta corregir y probar esa correspondencia. El parser de compatibilidad para textos antiguos tambien puede tomar los primeros numeros, aunque la configuracion actual usa campos estructurados.

El BCR esta apagado en `config/economics.yaml` por defecto. Los costos y valores monetarios configurados son ilustrativos y no tienen fuente local citada; activar el calculo no los convierte en valores oficiales.

## Como se construyo

El historial de decisiones en `docs/DECISIONES.md` explica la migracion desde scripts sueltos a un paquete `src/siniestros/`, la centralizacion de configuracion YAML, la CLI unica, la separacion de productos versionados y generados, y las decisiones de compatibilidad y privacidad. La estructura prioriza modulos testeables y configuracion fuera del codigo. No implica que cada fase del plan este terminada: el estado operativo debe contrastarse con el codigo y las limitaciones de esta guia.

## Preparacion y uso local

Requisitos declarados: Python 3.11 a 3.14. Desde la raiz del repositorio:

```bash
make install
make test
make lint
make run
```

`make run` ejecuta la CLI completa y regenera reportes, mapa y extractos. Comandos especificos:

```bash
python -m siniestros quality
python -m siniestros recommend
python -m siniestros map
python -m siniestros report
python -m siniestros train
```

`./start.sh` solo arranca Streamlit desde `.venv`; no genera el mapa ni ejecuta el pipeline. Ejecutar `make run` antes si el mapa pregenerado no existe o esta desactualizado. `make clean` elimina salidas generadas, asi que revisar `outputs/` antes de usarlo.

Los tests de datos necesitan los GeoPackages. `make lint` y `make test` son los controles locales antes de proponer un cambio. Agregar pruebas de regresion para toda nueva regla de deduplicacion, severidad, metricas de recomendacion y anualizacion.

## Limitaciones conocidas

1. **2021 y deduplicacion:** hay evidencia de coincidencias repetidas, pero falta reconciliar el volumen restante con INEGI. La clave exacta tambien puede fusionar eventos distintos si sus campos coinciden o son incompletos.
2. **Rutas no uniformes:** `map/build_map.py` carga el GeoPackage directamente, sin pasar por `load_data()`, por lo que su mapa puede incluir duplicados. El comando `quality` llama a `load_data()` antes de medir duplicados y puede reportar cero despues de haberlos retirado.
3. **Impacto de contramedidas:** la metrica estructurada no controla aun el denominador del impacto. Las cifras de reduccion pueden estar sobreestimadas o representar una categoria distinta.
4. **Referencias de efectividad:** las referencias del catalogo son generales; verificar fuente, definicion de medida, contexto y poblacion antes de presentar porcentajes. Los IDs numericos de CMF no se incluyen en el catalogo actual.
5. **Costos y BCR:** parametros ilustrativos sin fuente o calibracion local; BCR desactivado por defecto.
6. **Exposicion:** no hay aforos vehiculares ni poblacion expuesta por tramo. Los rankings no se interpretan como tasas de riesgo.
7. **Calidad espacial:** coordenadas apiladas o asignaciones imprecisas pueden alterar clusters y rankings; revisar `calidad_match` y la geocodificacion.
8. **Privacidad:** los datos procesados contienen atributos personales y coordenadas precisas. Eliminar archivos del ultimo commit no los elimina del historial Git; aplicar la decision D009 antes de publicar o redistribuir.
9. **Modelo:** el codigo de entrenamiento existe, pero los artefactos en `outputs/modelos/` se ignoran en Git. La copia local revisada registra 50,641 muestras, cifra distinta al GPKG actual de 50,625 filas; no considerar esos artefactos actuales ni reproducibles sin volver a entrenar y validar sobre la carga deduplicada.
10. **Interfaz:** la app presenta el mapa HTML pregenerado y rankings auxiliares; no es un sistema de operacion en tiempo real ni ofrece autenticacion.

## Direccion recomendada

Priorizar en este orden:

1. Hacer que mapa, calidad, reportes y recomendaciones reciban el mismo conjunto deduplicado; conservar por separado las estadisticas anteriores a la limpieza para que el reporte de calidad no oculte duplicados.
2. Cambiar el estimador para seleccionar el conteo correspondiente a cada metrica y dejar sin estimacion las metricas sin datos compatibles. Retirar o validar explicitamente el parser numerico de texto libre.
3. Agregar pruebas de regresion para el conteo real, los datos de 2021, el flujo de `quality`, CM04/CM08 y los denominadores especificos de cada medida.
4. Validar el conjunto depurado con INEGI, registrar linaje y version de fuentes, y regenerar rankings y modelos desde una ejecucion reproducible.
5. Documentar fuentes trazables y aplicabilidad para cada porcentaje y para parametros economicos antes de habilitar BCR.
6. Incorporar aforos e inventarios de semaforos para calcular tasas con exposicion y terminar las fases de corredores y control semaforico.
7. Revisar privacidad de los GPKG y artefactos del modelo antes de publicar; decidir si el repositorio debe ser privado o si se requiere otra estrategia de distribucion.

## Documentos relacionados

- `README.md`: instalacion, comandos y resumen de funcionalidades.
- `docs/DATOS.md`: diccionario de columnas.
- `docs/LIMITACIONES.md`: advertencias detalladas de datos y metodologia.
- `docs/DECISIONES.md`: decisiones historicas y sus justificaciones.
- `config/sources.yaml`: registro de fuentes previstas y pendientes de gestion.
- `config/scoring.yaml`, `config/countermeasures.yaml` y `config/economics.yaml`: parametros analiticos.