"""Generación del mapa interactivo (Folium/Leaflet)."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import TYPE_CHECKING

import folium
import geopandas as gpd
import pandas as pd
from folium.plugins import HeatMap
from shapely import set_precision

if TYPE_CHECKING:
    from ..settings import Settings


logger = logging.getLogger(__name__)


def _get_settings() -> Settings:
    from ..settings import settings
    return settings


COLORES = {
    0: "#b5b5b5",
    1: "#2e9e5b",
    2: "#f2d024",
    3: "#f28c28",
    4: "#d7301f",
    5: "#8e24aa",
}
NOMBRES = {
    0: "Sin siniestros",
    1: "Bajo",
    2: "Medio",
    3: "Alto",
    4: "Muy alto",
    5: "Crítico",
}
ANCHO = {"pri": 4.5, "sec": 3.2, "loc": 2.2}


def build_map(settings_obj: Settings | None = None, output_path: Path | None = None) -> Path:
    """Genera el mapa interactivo HTML.

    Args:
        settings_obj: Configuración opcional.
        output_path: Ruta de salida (por defecto outputs/mapa_siniestralidad_chihuahua.html).

    Returns:
        Ruta al archivo HTML generado.
    """
    s = settings_obj or _get_settings()

    if output_path is None:
        output_path = s.outputs_dir / "mapa" / "mapa_siniestralidad_chihuahua.html"

    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Cargar datos
    segments = gpd.read_file(s.segments_path)
    points = gpd.read_file(s.points_path)
    accidents = gpd.read_file(s.accidents_path)

    hotspots = load_hotspots_optional(s)

    # Preparar datos
    idx = {e: i + 1 for i, e in enumerate(s.labels.get("risk", ["Bajo", "Medio", "Alto", "Muy alto", "Crítico"]))}
    idx["Sin siniestros"] = 0

    segments = segments.copy()
    segments["nt"] = segments.get("nivel_todos", pd.Series(0, index=segments.index)).map(idx).fillna(0).astype(int)
    segments["nr"] = segments.get("nivel_reciente", pd.Series(0, index=segments.index)).map(idx).fillna(0).astype(int)

    # Selección de tramos para el mapa
    m_sel = (segments.get("n_todos", 0) > 0) | (segments.get("jerarquia", "").isin(["primaria", "secundaria"]))
    mp = segments[m_sel].copy()
    mp = mp.sort_values("nt")
    g4 = mp.geometry.simplify(2).to_crs(s.crs_web)

    def coords(geom):
        g = set_precision(geom, 1e-5)
        parts = [g] if g.geom_type == "LineString" else list(g.geoms)
        return [[[round(x, 5), round(y, 5)] for x, y in p.coords] for p in parts]

    feats = []
    for (_i, r), geom in zip(mp.iterrows(), g4, strict=False):
        if geom.is_empty:
            continue
        cs = coords(geom)
        jer = str(r.get("jerarquia", "local"))[:3]
        jer_key = {"pri": "pri", "sec": "sec", "loc": "loc"}.get(jer, "loc")
        feats.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "LineString" if len(cs) == 1 else "MultiLineString",
                    "coordinates": cs[0] if len(cs) == 1 else cs,
                },
                "properties": {
                    "nm": r.get("nombre_via", ""),
                    "j": jer_key,
                    "L": int(round(r.get("longitud_m", 0))),
                    "nt": int(r.get("nt", 0)),
                    "nr": int(r.get("nr", 0)),
                    "t": [
                        int(r.get("n_todos", 0)),
                        int(r.get("fatales_todos", 0)),
                        int(r.get("muertos_todos", 0)),
                        int(r.get("heridos_todos", 0)),
                        int(r.get("sev_todos", 0)),
                    ],
                    "r": [
                        int(r.get("n_reciente", 0)),
                        int(r.get("fatales_reciente", 0)),
                        int(r.get("muertos_reciente", 0)),
                        int(r.get("heridos_reciente", 0)),
                        int(r.get("sev_reciente", 0)),
                    ],
                    "ti": r.get("tipo_dominante", "") or "",
                    "ca": r.get("causa_dominante", "") or "",
                    "hp": int(r.get("hora_pico", -1)) if r.get("n_todos", 0) > 0 else -1,
                    "dp": r.get("dia_pico", "") or "",
                    "pc": [
                        int(r.get("n_peaton", 0)),
                        int(r.get("n_ciclista", 0)),
                        int(r.get("n_moto", 0)),
                    ],
                },
            }
        )

    geo = {"type": "FeatureCollection", "features": feats}
    logger.info("Tramos en el mapa: %d", len(feats))

    # Centro del mapa
    cen = accidents.to_crs(s.crs_web).geometry
    m = folium.Map(
        location=[float(cen.y.mean()), float(cen.x.mean())],
        zoom_start=12,
        tiles="OpenStreetMap",
        prefer_canvas=True,
        control_scale=True,
    )

    # Capa de tramos
    gj = folium.GeoJson(
        geo,
        name="Tramos de riesgo",
        smooth_factor=0.5,
        style_function=lambda f: {
            "color": COLORES[f["properties"]["nt"]],
            "weight": ANCHO[f["properties"]["j"]] if f["properties"]["nt"] > 0 else 1.6,
            "opacity": 0.95 if f["properties"]["nt"] > 0 else 0.55,
        },
    )
    gj.add_to(m)

    # Capas de calor (dos periodos)
    for _suf, (a, b), vis in (
        ("todos", s.periods.get("all", [2019, 2024]), False),
        ("reciente", s.periods.get("recent", [2022, 2024]), False),
    ):
        d = accidents[(accidents["año"] >= a) & (accidents["año"] <= b)].to_crs(s.crs_web)
        k = d.assign(lat=d.geometry.y.round(4), lon=d.geometry.x.round(4)).groupby(["lat", "lon"]).indice_severidad.sum().reset_index()
        k["w"] = (k.indice_severidad / k.indice_severidad.quantile(0.995)).clip(upper=1)
        fg = folium.FeatureGroup(name=f"Mapa de calor {a}-{b}", show=vis)
        HeatMap(k[["lat", "lon", "w"]].values.tolist(), radius=13, blur=16, min_opacity=0.25, max_zoom=15).add_to(fg)
        fg.add_to(m)

    # Zonas calientes Gi* (opcional)
    if hotspots is not None:
        for suf, (a, b) in s.periods.items():
            conf_col = f"conf_{suf}"
            sev_col = f"sev_{suf}"
            if conf_col in hotspots.columns:
                h = hotspots[hotspots[conf_col] >= 95].to_crs(s.crs_web)
                fg = folium.FeatureGroup(name=f"Zonas calientes Gi* {a}-{b} (conf. ≥95 %)", show=False)
                for _, r in h.iterrows():
                    color = "#8e24aa" if r[conf_col] == 99 else "#c779d4"
                    sev_val = int(r.get(sev_col, 0))
                    folium.Polygon(
                        [(y, x) for x, y in r.geometry.exterior.coords],
                        color=color,
                        weight=0.5,
                        fill=True,
                        fill_opacity=0.35,
                        tooltip=f"Gi* confianza {int(r[conf_col])}% · severidad en celda: {sev_val}",
                    ).add_to(fg)
                fg.add_to(m)
    else:
        logger.warning("Capa hotspots_gi.gpkg no encontrada; omitiendo zonas calientes Gi*")

    # Puntos críticos
    p4 = points.to_crs(s.crs_web)
    fg = folium.FeatureGroup(name=f"Puntos críticos (top {len(p4)}, 2019-2024)", show=True)
    for _, r in p4.iterrows():
        gi = f"{int(r.get('conf_gi_todos', 0))}%" if r.get("conf_gi_todos") else "no significativa"
        pop = (
            f"<b>#{int(r.get('ranking', 0))} · {r.get('vialidades', '').title()}</b><br>"
            f"Siniestros: {int(r.get('n_siniestros', 0))} (2022-24: {int(r.get('n_reciente', 0))})<br>"
            f"Fatales: {int(r.get('fatales', 0))} · Muertos: {int(r.get('muertos', 0))} · Heridos: {int(r.get('heridos', 0))}<br>"
            f"Peatón/ciclista: {int(r.get('n_peaton_ciclista', 0))}<br>"
            f"Tipo dominante: {r.get('tipo_dominante', '')}<br>"
            f"Hora pico: {int(r.get('hora_pico', 0)):02d}:00<br>"
            f"Zona Gi*: {gi}"
        )
        folium.Marker(
            [r.geometry.y, r.geometry.x],
            popup=folium.Popup(pop, max_width=300),
            tooltip=f"#{int(r.get('ranking', 0))} {r.get('vialidades', '').title()}",
            icon=folium.DivIcon(
                html=f'<div style="background:#c62828;color:#fff;border:2px solid #fff;border-radius:50%;width:22px;height:22px;line-height:18px;text-align:center;font:bold 10px Arial;box-shadow:0 0 3px #000">{int(r.get("ranking", 0))}</div>',
                icon_size=(22, 22),
                icon_anchor=(11, 11),
            ),
        ).add_to(fg)
    fg.add_to(m)

    folium.LayerControl(collapsed=False, position="topright").add_to(m)

    # Leyenda HTML
    leyenda = _build_legend_html()
    m.get_root().html.add_child(folium.Element(leyenda))

    # JavaScript para control de periodo
    js = _build_js(COLORES, NOMBRES, gj.get_name())
    m.get_root().html.add_child(folium.Element(js))

    m.save(str(output_path))
    size_mb = output_path.stat().st_size / 1e6
    logger.info("Mapa generado: %s (%.1f MB)", output_path, size_mb)
    return output_path


def load_hotspots_optional(settings_obj: Settings | None = None) -> gpd.GeoDataFrame | None:
    """Carga hotspots si existe, sino retorna None."""
    s = settings_obj or _get_settings()
    path = s.hotspots_path
    if path.exists():
        return gpd.read_file(path)
    return None


def _build_legend_html() -> str:
    items = "".join(
        f'<div><span class="sw" style="background:{COLORES[i]}"></span>{NOMBRES[i]}</div>'
        for i in (5, 4, 3, 2, 1, 0)
    )
    return f"""
<style>
.pnl{{position:fixed;z-index:9999;background:rgba(255,255,255,.96);border-radius:8px;box-shadow:0 1px 8px rgba(0,0,0,.35);font:13px/1.35 Arial,sans-serif;color:#222}}
.pnl h4{{margin:0 0 6px;font-size:14px}}
.sw{{display:inline-block;width:26px;height:5px;border-radius:2px;margin-right:8px;vertical-align:middle}}
</style>
<div class="pnl" style="left:12px;bottom:28px;padding:10px 14px;max-width:290px">
<h4>Siniestralidad vial · Chihuahua</h4>
<div style="margin-bottom:6px"><b>Periodo:</b><br>
<label><input type="radio" name="per" value="t" checked onchange="setPer('t')"> 2019-2024 (todos)</label><br>
<label><input type="radio" name="per" value="r" onchange="setPer('r')"> 2022-2024 (reciente)</label></div>
<b>Nivel de riesgo del tramo</b><br>
{items}
<div style="margin-top:6px"><span style="display:inline-block;width:18px;height:18px;line-height:15px;text-align:center;background:#c62828;color:#fff;border-radius:50%;font:bold 9px Arial;vertical-align:middle;margin-right:6px">1</span>Punto crítico (ranking)</div>
<div style="margin-top:6px;font-size:11px;color:#555">Nivel = severidad por km suavizada (Empirical Bayes). Grosor: vías primarias > secundarias > locales. Fuente: INEGI, 2019-2024. Nota: 2021 muestra un volumen de registros atípicamente alto; interpretar tendencias con cautela.</div>
</div>
"""


def _build_js(colores: dict, nombres: dict, layer_name: str) -> str:
    c_json = json.dumps({str(k): v for k, v in colores.items()})
    n_json = json.dumps({str(k): v for k, v in nombres.items()})
    layer_json = json.dumps(layer_name)
    # Usar replace para evitar problemas con llaves en .format()
    js = """
<script>
window.addEventListener('load', function(){
  var C=__C_JSON__,
      N=__N_JSON__,
      W={pri:4.5,sec:3.2,loc:2.2},
      P='t',
      capa=__LAYER_JSON__;
  var T={t:'2019-2024',r:'2022-2024'};
  function estilo(f){var n=f.properties['n'+P]; return {color:C[n], weight:n>0?W[f.properties.j]:1.6, opacity:n>0?0.95:0.55};}
  window.setPer=function(p){P=p; capa.setStyle(estilo); capa.eachLayer(function(l){if(l.feature.properties['n'+P]>=4) l.bringToFront();});};
  var hrs=function(h){return h<0?'—':(h<10?'0':'')+h+':00';};
  capa.eachLayer(function(l){
    var pr=l.feature.properties;
    l.bindTooltip(function(){var n=pr['n'+P];return '<b>'+pr.nm+'</b> · '+N[n];},{sticky:true});
    l.bindPopup(function(){
      var d=pr[P], n=pr['n'+P];
      var s='<div style="min-width:210px"><b>'+pr.nm+'</b><br><span style="color:'+C[n]+'">&#9632;</span> Riesgo: <b>'+N[n]+'</b> ('+T[P]+')<br>'+
        'Tramo de '+pr.L+' m · vía '+(pr.j=='pri'?'primaria':pr.j=='sec'?'secundaria':'local')+'<hr style="margin:4px 0">'+
        'Siniestros: <b>'+d[0]+'</b> · Fatales: '+d[1]+'<br>Muertos: '+d[2]+' · Heridos: '+d[3]+'<br>Índice de severidad: '+d[4];
      if(pr.t[0]>0) s+='<br>Peatón/ciclista/moto: '+pr.pc[0]+'/'+pr.pc[1]+'/'+pr.pc[2]+'<br>Tipo dominante: '+pr.ti+'<br>Causa dominante: '+pr.ca+'<br>Hora pico: '+hrs(pr.hp)+' · Día: '+pr.dp+'<br><i style="font-size:11px">Datos descriptivos: 2019-2024</i>';
      return s+'</div>';});
  });
});
</script>
"""
    return js.replace("__C_JSON__", c_json).replace("__N_JSON__", n_json).replace("__LAYER_JSON__", layer_json)
