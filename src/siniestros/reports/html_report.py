"""Generación del reporte HTML de intersecciones."""

from __future__ import annotations

import base64
import html
from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd

if TYPE_CHECKING:
    from ..settings import Settings


def _get_settings() -> Settings:
    from ..settings import settings
    return settings


def _html_table(frame: pd.DataFrame, max_rows: int | None = None) -> str:
    data = frame if max_rows is None else frame.head(max_rows)
    return data.to_html(index=False, classes="data-table", border=0, float_format=lambda v: f"{v:,.2f}")


def _image_data_uri(path: Path) -> str:
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def write_html_report(
    summary: pd.DataFrame,
    yearly_summary: pd.DataFrame,
    trend_text: list[str],
    observations: list[str],
    chart_paths: list[Path],
    output_path: Path,
    settings_obj: Settings | None = None,
) -> Path:
    """Escribe el reporte HTML con gráficas embebidas en base64."""
    settings_obj or _get_settings()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    chart_html = "\n".join(
        f'<figure><img src="{_image_data_uri(chart)}"><figcaption>{html.escape(chart.stem.replace("_", " ").title())}</figcaption></figure>'
        for chart in chart_paths
    )

    html_content = f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><title>Reporte general de intersecciones</title>
<style>
body {{ font-family: Arial, sans-serif; max-width: 1250px; margin: 2rem auto; color: #202124; line-height: 1.45; }}
h1, h2 {{ color: #3d246c; }} .note {{ background: #f4f1fa; padding: 1rem; border-left: 4px solid #7b2cbf; }}
figure {{ margin: 1.5rem 0; }} img {{ max-width: 100%; }} figcaption {{ text-align: center; color: #555; }}
.data-table {{ border-collapse: collapse; width: 100%; font-size: .82rem; }}
.data-table th, .data-table td {{ border: 1px solid #ddd; padding: .35rem; }}
.data-table th {{ background: #eee; }}
</style></head><body>
<h1>Reporte general de intersecciones viales</h1>
<p><strong>Municipio/ámbito:</strong> Chihuahua · <strong>Histórico:</strong> {int(yearly_summary['año'].min())}-{int(yearly_summary['año'].max())}</p>
<div class="note"><strong>Alcance:</strong> el reporte agrega todos los registros con dos calles normalizadas. No contiene coordenadas ni registros individuales; las cifras son agregadas por intersección.</div>
<h2>Resumen ejecutivo</h2><ul>{"".join(f"<li>{html.escape(item)}</li>" for item in trend_text)}</ul>
<h2>Observaciones técnicas</h2><ul>{"".join(f"<li>{html.escape(item)}</li>" for item in observations)}</ul>
<h2>Tendencia anual</h2>{_html_table(yearly_summary)}
<h2>Gráficas</h2>{chart_html}
<h2>20 intersecciones prioritarias</h2>{_html_table(summary[['ranking','interseccion','siniestros','severidad','severidad_promedio','fatales','muertos','heridos','usuarios_vulnerables','tasa_fatalidad_pct']].head(20))}
<h2>Catálogo completo de intersecciones</h2>
<p>El archivo <code>intersecciones_historico.csv</code> contiene el catálogo completo y el archivo <code>intersecciones_tendencia_anual.csv</code> contiene la serie anual.</p>
{_html_table(summary)}
</body></html>"""

    output_path.write_text(html_content, encoding="utf-8")
    return output_path
