# Salidas generadas (`outputs/`)

**Contenido**: Todo lo que genera el pipeline y la app. **Ignorado por Git** (excepto README).

**Estructura**:

```
outputs/
├── mapa/           # Mapas HTML interactivos
│   └── mapa_siniestralidad_chihuahua.html
├── reportes/       # Reportes HTML/PDF generados
│   ├── reporte_intersecciones_historico.html
│   ├── reporte_intersecciones_historico.pdf
│   └── (fichas PDF individuales en fichas/)
├── fichas/         # Fichas PDF individuales (descargadas desde app)
│   └── seleccionado.pdf
├── graficas/       # PNGs de gráficas del reporte
│   ├── intersecciones_tendencia_anual.png
│   ├── intersecciones_top_severidad.png
│   └── intersecciones_heatmap_anual.png
└── modelos/        # Modelos entrenados (Fase B4)
    └── (joblib, pkl, onnx)
```

**Quién genera**:
- `python -m siniestros run` → mapa, reportes, gráficas
- `python -m siniestros map` → solo mapa
- `python -m siniestros report` → solo reporte
- App Streamlit → fichas PDF individuales

**Notas**:
- Todos los archivos aquí son **reproducibles** desde `data/processed/`.
- No versionar. Se regeneran con `make run` o `python -m siniestros run`.
- Para compartir resultados: comprimir `outputs/` o usar artifacts de CI.