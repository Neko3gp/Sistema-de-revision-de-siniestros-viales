"""Generación de gráficas para el reporte de intersecciones."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import matplotlib.pyplot as plt
import pandas as pd

if TYPE_CHECKING:
    from ..settings import Settings


def _get_settings() -> Settings:
    from ..settings import settings
    return settings


def make_charts(
    summary: pd.DataFrame,
    yearly: pd.DataFrame,
    output_dir: Path,
    settings_obj: Settings | None = None,
) -> list[Path]:
    """Genera las 3 gráficas del reporte y retorna sus rutas."""
    settings_obj or _get_settings()
    output_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []

    # 1. Tendencia anual: siniestros (línea) + fatales (barras)
    yearly_totals = (
        yearly.groupby("año", as_index=False)
        .agg(siniestros=("siniestros", "sum"), fatales=("fatales", "sum"))
        .sort_values("año")
    )
    fig, ax1 = plt.subplots(figsize=(10, 5.5))
    ax1.plot(yearly_totals["año"], yearly_totals["siniestros"], marker="o", color="#1f77b4")
    ax1.set_ylabel("Siniestros", color="#1f77b4")
    ax1.set_xlabel("Año")
    ax1.grid(axis="y", alpha=0.25)
    ax2 = ax1.twinx()
    ax2.bar(yearly_totals["año"], yearly_totals["fatales"], alpha=0.25, color="#c0392b", width=0.55)
    ax2.set_ylabel("Siniestros fatales", color="#c0392b")
    ax1.set_title("Evolución anual del volumen y fatalidad")
    fig.tight_layout()
    path = output_dir / "intersecciones_tendencia_anual.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    paths.append(path)

    # 2. Top 15 severidad (barras horizontales)
    top = summary.head(15).sort_values("severidad")
    fig, ax = plt.subplots(figsize=(10, 7))
    ax.barh(top["interseccion"], top["severidad"], color="#7b2cbf")
    ax.set_xlabel("Índice de severidad acumulado")
    ax.set_title("15 intersecciones con mayor severidad acumulada")
    fig.tight_layout()
    path = output_dir / "intersecciones_top_severidad.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    paths.append(path)

    # 3. Heatmap anual top 12
    top_names = summary.head(12)["interseccion"].tolist()
    heat = yearly[yearly["interseccion"].isin(top_names)].pivot(
        index="interseccion", columns="año", values="siniestros"
    ).fillna(0)
    heat = heat.reindex(top_names)
    fig, ax = plt.subplots(figsize=(10, 6.5))
    image = ax.imshow(heat.values, aspect="auto", cmap="YlOrRd")
    ax.set_yticks(range(len(heat.index)), labels=heat.index)
    ax.set_xticks(range(len(heat.columns)), labels=[str(x) for x in heat.columns])
    ax.set_xlabel("Año")
    ax.set_title("Evolución de siniestros en las 12 intersecciones más severas")
    fig.colorbar(image, ax=ax, label="Siniestros")
    fig.tight_layout()
    path = output_dir / "intersecciones_heatmap_anual.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    paths.append(path)

    return paths
