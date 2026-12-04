"""Generación del reporte PDF de intersecciones."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages

if TYPE_CHECKING:
    from ..settings import Settings


def _get_settings() -> Settings:
    from ..settings import settings
    return settings


def write_pdf_report(
    yearly_summary: pd.DataFrame,
    summary: pd.DataFrame,
    trend_text: list[str],
    observations: list[str],
    chart_paths: list[Path],
    output_path: Path,
    settings_obj: Settings | None = None,
) -> Path:
    """Escribe el reporte PDF multipágina."""
    settings_obj or _get_settings()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with PdfPages(output_path) as pdf:
        pages: list[tuple[str, list[str]]] = [
            (
                "Reporte general de intersecciones viales",
                [
                    "Sistema de revisión de siniestros · Chihuahua",
                    "Cobertura: histórico completo disponible en la fuente procesada.",
                    "",
                    "Resumen ejecutivo",
                    *trend_text,
                    "",
                    "Observaciones de calidad y priorización",
                    *observations,
                ],
            ),
            ("Indicadores anuales", []),
            ("Intersecciones prioritarias", []),
        ]
        for title, lines in pages:
            fig = plt.figure(figsize=(8.27, 11.69))  # A4
            fig.text(0.07, 0.94, title, fontsize=18, weight="bold", va="top")
            y = 0.88
            for line in lines:
                fig.text(0.07, y, line, fontsize=10, va="top", wrap=True)
                y -= 0.045 if len(line) < 130 else 0.075
            if title == "Indicadores anuales":
                table = yearly_summary.round(2).to_string(index=False)
                fig.text(0.07, 0.87, table, family="monospace", fontsize=8, va="top")
            if title == "Intersecciones prioritarias":
                table = summary.head(20)[
                    ["ranking", "interseccion", "siniestros", "severidad", "fatales", "usuarios_vulnerables"]
                ].to_string(index=False)
                fig.text(0.07, 0.87, table, family="monospace", fontsize=8, va="top")
            pdf.savefig(fig, bbox_inches="tight")
            plt.close(fig)
        for chart in chart_paths:
            image = plt.imread(chart)
            fig, ax = plt.subplots(figsize=(11.69, 8.27))
            ax.imshow(image)
            ax.axis("off")
            pdf.savefig(fig, bbox_inches="tight")
            plt.close(fig)

    return output_path
