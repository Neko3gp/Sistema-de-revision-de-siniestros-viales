"""Reporte general de intersecciones históricas (cálculo + exportación CSV/HTML/PDF)."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd

if TYPE_CHECKING:
    from ..settings import Settings


def _get_settings() -> Settings:
    from ..settings import settings
    return settings


def _numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").fillna(0)


def _intersection_data(accidents: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, int]:
    """Procesa datos brutos y genera resumen por intersección + serie anual."""
    data = accidents.copy()
    data["calle1_norm"] = data["calle1_norm"].fillna("").astype(str).str.strip()
    data["calle2_norm"] = data["calle2_norm"].fillna("").astype(str).str.strip()
    missing = int(((data["calle1_norm"] == "") | (data["calle2_norm"] == "")).sum())
    data = data[(data["calle1_norm"] != "") & (data["calle2_norm"] != "")].copy()
    data["interseccion"] = data.apply(
        lambda row: " / ".join(sorted((row["calle1_norm"], row["calle2_norm"]))),
        axis=1,
    )
    data["fatal"] = data["clase"].eq("Fatal").astype(int)
    data["usuario_vulnerable"] = (
        data["involucra_peaton"].fillna(False)
        | data["involucra_ciclista"].fillna(False)
        | data["involucra_moto"].fillna(False)
    ).astype(int)
    data["año"] = pd.to_numeric(data["año"], errors="coerce").astype("Int64")
    data = data.dropna(subset=["año"])

    summary = (
        data.groupby("interseccion", as_index=False)
        .agg(
            siniestros=("id_unico", "count"),
            severidad=("indice_severidad", "sum"),
            severidad_promedio=("indice_severidad", "mean"),
            fatales=("fatal", "sum"),
            muertos=("totmuertos", "sum"),
            heridos=("totheridos", "sum"),
            usuarios_vulnerables=("usuario_vulnerable", "sum"),
            peatones=("involucra_peaton", "sum"),
            ciclistas=("involucra_ciclista", "sum"),
            motocicletas=("involucra_moto", "sum"),
            primer_año=("año", "min"),
            ultimo_año=("año", "max"),
        )
    )
    summary["tasa_fatalidad_pct"] = (
        summary["fatales"] / summary["siniestros"] * 100
    ).round(2)
    summary["ranking"] = (
        summary["severidad"].rank(method="min", ascending=False).astype(int)
    )
    summary = summary.sort_values(
        ["severidad", "siniestros", "fatales"], ascending=False
    ).reset_index(drop=True)

    yearly = (
        data.groupby(["interseccion", "año"], as_index=False)
        .agg(
            siniestros=("id_unico", "count"),
            severidad=("indice_severidad", "sum"),
            fatales=("fatal", "sum"),
            muertos=("totmuertos", "sum"),
            heridos=("totheridos", "sum"),
            usuarios_vulnerables=("usuario_vulnerable", "sum"),
        )
        .sort_values(["interseccion", "año"])
    )
    return summary, yearly, missing


def _yearly_summary(accidents: pd.DataFrame, yearly: pd.DataFrame) -> pd.DataFrame:
    """Resumen anual agregado."""
    years = sorted(yearly["año"].unique())
    result = (
        yearly.groupby("año", as_index=False)
        .agg(
            siniestros=("siniestros", "sum"),
            severidad=("severidad", "sum"),
            fatales=("fatales", "sum"),
            muertos=("muertos", "sum"),
            heridos=("heridos", "sum"),
            usuarios_vulnerables=("usuarios_vulnerables", "sum"),
            intersecciones_activas=("interseccion", "nunique"),
        )
        .sort_values("año")
    )
    result["registros_originales"] = (
        accidents.groupby("año").size().reindex(years, fill_value=0).values
    )
    result["severidad_promedio"] = (
        result["severidad"] / result["siniestros"]
    ).round(2)
    result["cambio_siniestros_pct"] = (
        result["siniestros"].pct_change() * 100
    ).round(2)
    return result


def _trend_text(yearly_summary: pd.DataFrame) -> list[str]:
    first = yearly_summary.iloc[0]
    last = yearly_summary.iloc[-1]
    volume_change = (last["siniestros"] / first["siniestros"] - 1) * 100
    peak = yearly_summary.loc[yearly_summary["siniestros"].idxmax()]
    fatal_peak = yearly_summary.loc[yearly_summary["fatales"].idxmax()]
    direction = "aumentó" if volume_change >= 0 else "disminuyó"
    return [
        f"El histórico abarca {int(first['año'])}-{int(last['año'])}. Entre el primer y último año, el volumen {direction} {abs(volume_change):.1f}% ({int(first['siniestros']):,} a {int(last['siniestros']):,} siniestros).",
        f"El máximo volumen se observó en {int(peak['año'])}, con {int(peak['siniestros']):,} siniestros y {int(peak['intersecciones_activas']):,} intersecciones activas.",
        f"El mayor número de eventos fatales se observó en {int(fatal_peak['año'])}, con {int(fatal_peak['fatales']):,} casos.",
        "Las variaciones anuales deben interpretarse junto con cambios en cobertura, captura y geocodificación; un aumento de registros no prueba por sí solo un aumento real de riesgo.",
    ]


def _observations(summary: pd.DataFrame, yearly_summary: pd.DataFrame, missing: int) -> list[str]:
    total = summary["siniestros"].sum()
    top10 = summary.head(10)["siniestros"].sum()
    concentration = top10 / total * 100
    vulnerable = summary["usuarios_vulnerables"].sum()
    fatal = summary["fatales"].sum()
    return [
        f"Se identificaron {len(summary):,} intersecciones con ambos nombres de calle y {int(total):,} siniestros asociados. {missing:,} registros ({missing / (total + missing) * 100:.2f}%) no tenían una segunda calle válida y se excluyeron del ranking de intersecciones.",
        f"Las 10 intersecciones más severas concentran {concentration:.1f}% de los siniestros clasificados como intersección. Esto sugiere priorizar intervenciones focalizadas, sin concluir que el resto de la red sea irrelevante.",
        f"Se contabilizaron {int(fatal):,} siniestros fatales y {int(vulnerable):,} eventos con peatones, ciclistas o motocicletas involucrados. La severidad debe analizarse junto con exposición y aforos reales antes de asignar causalidad.",
        f"El promedio de intersecciones activas por año fue {yearly_summary['intersecciones_activas'].mean():,.0f}; la cobertura espacial cambia con el tiempo, por lo que conviene comparar también tasas normalizadas cuando existan aforos o población expuesta.",
    ]


def generate_intersection_report(
    accidents: pd.DataFrame,
    settings_obj: Settings | None = None,
) -> list[Path]:
    """Genera el reporte completo: CSVs, HTML, PDF, gráficas.

    Returns:
        Lista de rutas a archivos generados.
    """
    s = settings_obj or _get_settings()

    summary, yearly, missing = _intersection_data(accidents)
    yearly_summary = _yearly_summary(accidents, yearly)

    # Directorios de salida (outputs/, no reports/)
    chart_dir = s.paths.outputs / "graficas"
    reportes_dir = s.paths.outputs / "reportes"
    chart_dir.mkdir(parents=True, exist_ok=True)
    reportes_dir.mkdir(parents=True, exist_ok=True)

    # Generar gráficas
    from .charts import make_charts
    chart_paths = make_charts(summary, yearly, chart_dir, s)

    # Escribir CSVs (en reports/, versionados)
    from ..io.loaders import write_csv
    summary_path = write_csv(summary, "intersecciones_historico", s)
    yearly_path = write_csv(yearly_summary, "intersecciones_tendencia_anual", s)

    # Textos
    trend_text = _trend_text(yearly_summary)
    observations = _observations(summary, yearly_summary, missing)

    # HTML (en outputs/reportes/)
    from .html_report import write_html_report
    html_path = reportes_dir / "reporte_intersecciones_historico.html"
    write_html_report(summary, yearly_summary, trend_text, observations, chart_paths, html_path, s)

    # PDF (en outputs/reportes/)
    from .pdf_report import write_pdf_report
    pdf_path = reportes_dir / "reporte_intersecciones_historico.pdf"
    write_pdf_report(yearly_summary, summary, trend_text, observations, chart_paths, pdf_path, s)

    return [summary_path, yearly_path, html_path, pdf_path, *chart_paths]
