"""Generación de fichas PDF individuales."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd

if TYPE_CHECKING:
    from ..settings import Settings


def _get_settings() -> Settings:
    from ..settings import settings
    return settings


def _format_value(value: object) -> str:
    """Formatea un valor para presentación en PDF."""
    if pd.isna(value):
        return "Sin dato"
    if isinstance(value, float):
        return f"{value:,.2f}"
    return f"{value:,}" if isinstance(value, int) else str(value)


def write_pdf_report(
    title: str,
    row: pd.Series,
    output_path: Path,
    settings_obj: Settings | None = None,
) -> Path:
    """Genera una ficha PDF con los datos de una fila del ranking.

    Args:
        title: Título del reporte.
        row: Serie con los datos (una fila de un ranking).
        output_path: Ruta donde guardar el PDF.
        settings_obj: Configuración opcional.

    Returns:
        Ruta al archivo generado.
    """
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    settings_obj or _get_settings()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    excluded = {"geometry"}
    items = [(key, _format_value(value)) for key, value in row.items() if key not in excluded]

    with PdfPages(output_path) as pdf:
        fig = plt.figure(figsize=(8.27, 11.69))  # A4
        fig.text(0.08, 0.93, title, fontsize=18, weight="bold", va="top")
        fig.text(0.08, 0.885, "Sistema de revisión de siniestros · Chihuahua", fontsize=10, color="#555555")
        y = 0.82
        for key, value in items:
            fig.text(0.08, y, f"{key.replace('_', ' ').title()}:", fontsize=10, weight="bold")
            fig.text(0.38, y, value, fontsize=10)
            y -= 0.032
            if y < 0.08:
                pdf.savefig(fig, bbox_inches="tight")
                plt.close(fig)
                fig = plt.figure(figsize=(8.27, 11.69))
                y = 0.92
        pdf.savefig(fig, bbox_inches="tight")
        plt.close(fig)
    return output_path
