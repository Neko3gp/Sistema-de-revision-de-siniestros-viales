# Datos intermedios (`data/interim/`)

**Contenido**: Pasos intermedios del pipeline (no necesarios para ejecutar la app).

**Ignorado por Git**: Sí.

**Ejemplos**:
- Siniestros geocodificados intermedios
- Tramos antes de calcular métricas EB
- Clusters preliminares
- Joins espaciales temporales

**Quién genera**: Scripts de preprocesamiento (fuera del pipeline principal).

**Notas**: Estos archivos son reproducibles desde `data/raw/`. No versionar.