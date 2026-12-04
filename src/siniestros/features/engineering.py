"""Ingeniería de features para modelado predictivo (Plan v1, Fase B3)."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import geopandas as gpd
import numpy as np
import pandas as pd
from sklearn.preprocessing import LabelEncoder, StandardScaler

if TYPE_CHECKING:
    from ..settings import Settings


def _get_settings() -> Settings:
    from ..settings import settings
    return settings


def create_temporal_features(df: pd.DataFrame) -> pd.DataFrame:
    """Crea features temporales a partir de columnas de fecha/hora."""
    df = df.copy()

    if "año" in df.columns:
        df["year"] = pd.to_numeric(df["año"], errors="coerce")
        df["year_sin"] = np.sin(2 * np.pi * df["year"] / df["year"].max())
        df["year_cos"] = np.cos(2 * np.pi * df["year"] / df["year"].max())

    if "mes" in df.columns:
        df["month"] = pd.to_numeric(df["mes"], errors="coerce")
        df["month_sin"] = np.sin(2 * np.pi * df["month"] / 12)
        df["month_cos"] = np.cos(2 * np.pi * df["month"] / 12)

    if "dia" in df.columns:
        df["day"] = pd.to_numeric(df["dia"], errors="coerce")
        df["day_sin"] = np.sin(2 * np.pi * df["day"] / 31)
        df["day_cos"] = np.cos(2 * np.pi * df["day"] / 31)

    if "hora" in df.columns:
        df["hour"] = pd.to_numeric(df["hora"], errors="coerce")
        df["hour_sin"] = np.sin(2 * np.pi * df["hour"] / 24)
        df["hour_cos"] = np.cos(2 * np.pi * df["hour"] / 24)

    if "diasemana" in df.columns:
        df["weekday"] = pd.to_numeric(df["diasemana"], errors="coerce")
        df["is_weekend"] = df["weekday"].isin([6, 7]).astype(int)

    return df


def create_spatial_features(
    gdf: gpd.GeoDataFrame,
    reference_points: gpd.GeoDataFrame | None = None,
) -> gpd.GeoDataFrame:
    """Crea features espaciales (distancias, densidad, etc.)."""
    gdf = gdf.copy()

    # Coordenadas normalizadas
    if gdf.crs and gdf.crs.is_projected:
        gdf["x_norm"] = (gdf.geometry.x - gdf.geometry.x.min()) / (gdf.geometry.x.max() - gdf.geometry.x.min())
        gdf["y_norm"] = (gdf.geometry.y - gdf.geometry.y.min()) / (gdf.geometry.y.max() - gdf.geometry.y.min())
    else:
        gdf["x_norm"] = gdf.geometry.x
        gdf["y_norm"] = gdf.geometry.y

    # Distancia a puntos de referencia (ej. centro ciudad, hospitales, escuelas)
    if reference_points is not None and len(reference_points) > 0:
        if gdf.crs != reference_points.crs:
            reference_points = reference_points.to_crs(gdf.crs)
        for i, ref in reference_points.iterrows():
            dist = gdf.geometry.distance(ref.geometry)
            gdf[f"dist_ref_{i}"] = dist

    return gdf


def create_road_features(
    accidents: gpd.GeoDataFrame,
    segments: gpd.GeoDataFrame,
) -> gpd.GeoDataFrame:
    """Enriquece siniestros con features de la red vial (tramos)."""
    # Join espacial: asignar cada siniestro a su tramo más cercano
    if accidents.crs != segments.crs:
        accidents = accidents.to_crs(segments.crs)

    # Preparar segmentos con nombres de columnas únicos para evitar conflictos
    seg_cols = ["geometry", "id_tramo", "jerarquia", "longitud_m", "n_todos", "sev_todos",
                "nivel_todos", "vialidad_canon", "tipo_dominante", "causa_dominante"]
    segments_sub = segments[seg_cols].copy()
    segments_sub.columns = [f"seg_{c}" if c != "geometry" else c for c in segments_sub.columns]

    joined = gpd.sjoin_nearest(
        accidents[["geometry"] + [c for c in accidents.columns if c != "geometry"]],
        segments_sub,
        how="left",
        distance_col="dist_to_segment",
    )

    # Features derivadas (usar nombres con prefijo seg_)
    joined["seg_length_log"] = np.log1p(joined["seg_longitud_m"])
    joined["seg_sev_rate"] = joined["seg_sev_todos"] / (joined["seg_longitud_m"] / 1000)
    joined["seg_accident_rate"] = joined["seg_n_todos"] / (joined["seg_longitud_m"] / 1000)

    # Encoding jerarquía
    hierarchy_map = {"primaria": 3, "secundaria": 2, "local": 1}
    joined["hierarchy_encoded"] = joined["seg_jerarquia"].map(hierarchy_map).fillna(0).astype(int)

    return joined


def create_weather_features(df: pd.DataFrame) -> pd.DataFrame:
    """Crea features meteorológicas a partir de columnas climáticas."""
    df = df.copy()

    weather_cols = {
        "precipitation_sum": "precip",
        "temperature_2m_max": "temp_max",
        "temperature_2m_min": "temp_min",
        "windspeed_10m_max": "wind_max",
    }

    for src, prefix in weather_cols.items():
        if src in df.columns:
            df[f"{prefix}"] = pd.to_numeric(df[src], errors="coerce")
            # Binning
            df[f"{prefix}_heavy"] = (df[f"{prefix}"] > df[f"{prefix}"].quantile(0.9)).astype(int)
            df[f"{prefix}_extreme"] = (df[f"{prefix}"] > df[f"{prefix}"].quantile(0.99)).astype(int)

    # Compuestos
    if "precip" in df.columns and "wind_max" in df.columns:
        df["storm_index"] = df["precip"] * df["wind_max"]

    return df


def create_vehicle_features(df: pd.DataFrame) -> pd.DataFrame:
    """Crea features de tipos de vehículos involucrados."""
    df = df.copy()

    vehicle_cols = [
        "automovil", "camioneta", "camion", "motociclet", "bicicleta",
        "microbus", "pascamion", "omnibus", "tranvia", "tractor",
        "ferrocarri", "otrovehic"
    ]

    available = [c for c in vehicle_cols if c in df.columns]
    if available:
        df["n_vehicle_types"] = df[available].gt(0).sum(axis=1)
        df["has_heavy_vehicle"] = df[available].apply(
            lambda row: any(v in row.index for v in ["camion", "pascamion", "omnibus"] if row[v] > 0), axis=1
        ).astype(int)
        df["has_motorcycle"] = (df.get("motociclet", 0) > 0).astype(int)
        df["has_bicycle"] = (df.get("bicicleta", 0) > 0).astype(int)
        df["has_pedestrian"] = df.get("involucra_peaton", 0).astype(int)

    return df


def create_victim_features(df: pd.DataFrame) -> pd.DataFrame:
    """Crea features de víctimas y severidad."""
    df = df.copy()

    # Totales
    df["total_victims"] = df.get("totmuertos", 0) + df.get("totheridos", 0)
    df["fatality_rate"] = df.get("totmuertos", 0) / (df.get("totmuertos", 0) + df.get("totheridos", 0) + 1e-6)

    # Por tipo de usuario vulnerable
    df["pedestrian_victims"] = df.get("peatherido", 0) + df.get("peatmuerto", 0)
    df["cyclist_victims"] = df.get("ciclherido", 0) + df.get("ciclmuerto", 0)
    df["motorcycle_victims"] = df.get("otroherido", 0)  # proxy

    # Severidad codificada
    severity_map = {"Fatal": 3, "Lesionados": 2, "Solo daños": 1}
    df["severity_encoded"] = df.get("clase", "").map(severity_map).fillna(0).astype(int)

    return df


def encode_categorical_features(
    df: pd.DataFrame,
    columns: list[str],
    encoders: dict[str, LabelEncoder] | None = None,
    fit: bool = True,
) -> tuple[pd.DataFrame, dict[str, LabelEncoder]]:
    """Codifica variables categóricas con LabelEncoder."""
    df = df.copy()
    if encoders is None:
        encoders = {}

    for col in columns:
        if col not in df.columns:
            continue
        if fit:
            le = LabelEncoder()
            df[col + "_encoded"] = le.fit_transform(df[col].astype(str).fillna("missing"))
            encoders[col] = le
        else:
            le = encoders.get(col)
            if le is not None:
                # Manejar valores no vistos
                known = set(le.classes_)
                values = df[col].astype(str).fillna("missing")
                df[col + "_encoded"] = values.apply(
                    lambda x, le=le, known=known: le.transform([x])[0] if x in known else -1
                )

    return df, encoders


def scale_numerical_features(
    df: pd.DataFrame,
    columns: list[str],
    scaler: StandardScaler | None = None,
    fit: bool = True,
) -> tuple[pd.DataFrame, StandardScaler]:
    """Estandariza features numéricas."""
    df = df.copy()
    available = [c for c in columns if c in df.columns]

    if not available:
        return df, scaler

    if fit:
        scaler = StandardScaler()
        df[available] = scaler.fit_transform(df[available].fillna(0))
    else:
        if scaler is not None:
            df[available] = scaler.transform(df[available].fillna(0))

    return df, scaler


def build_feature_matrix(
    accidents: gpd.GeoDataFrame,
    segments: gpd.GeoDataFrame | None = None,
    points: gpd.GeoDataFrame | None = None,
    settings_obj: Settings | None = None,
    target_column: str = "indice_severidad",
) -> tuple[pd.DataFrame, pd.Series, list[str]]:
    """Construye matriz de features completa para modelado.

    Args:
        accidents: Siniestros base.
        segments: Tramos viales (opcional).
        points: Puntos críticos (opcional).
        settings_obj: Configuración.
        target_column: Columna objetivo.

    Returns:
        (X, y, feature_names)
    """
    settings_obj or _get_settings()

    # Copia base
    df = accidents.copy()

    # 1. Features temporales
    df = create_temporal_features(df)

    # 2. Features espaciales
    df = create_spatial_features(df)

    # 3. Features de vehículos
    df = create_vehicle_features(df)

    # 4. Features de víctimas/severidad
    df = create_victim_features(df)

    # 5. Features meteorológicas
    df = create_weather_features(df)

    # 5. Features de red vial (si hay segmentos)
    if segments is not None:
        df = create_road_features(df, segments)

    # Columnas que causan data leakage (componentes directos del target indice_severidad)
    leakage_cols = [
        "totmuertos", "totheridos", "peatherido", "peatmuerto", "ciclherido", "ciclmuerto",
        "otroherido", "otromuerto", "condmuerto", "condherido", "pasamuerto", "pasaherido",
        "total_victims", "fatality_rate", "pedestrian_victims", "cyclist_victims",
        "motorcycle_victims", "severity_encoded",  # derivados directos
        "has_pedestrian", "has_motorcycle", "has_bicycle",  # flags derivados
        "involucra_peaton", "involucra_ciclista", "involucra_moto",  # flags originales
        "peatherido", "peatmuerto", "ciclherido", "ciclmuerto",  # duplicados
    ]

    # Seleccionar features numéricas y categóricas
    exclude_cols = [
        "geometry", "id_unico", "OBJECTID", "id", "calle1", "calle2", "calle1_norm", "calle2_norm",
        "carretera", "nom_ent", "nom_region", "nom_mun", "nom_loc",
        "tipaccid", "causaacci", "caparod", "sexo", "aliento", "cinturon", "clase",
        "fuente", "fecha", "fecha_dt", "franja_horaria", "tipo_dominante", "causa_dominante",
        "dia_pico", "vialidad_canonica", "nombre_via", "nombre_base", "vialidad_canon",
        target_column,
    ] + leakage_cols

    # Features candidatas
    candidate_cols = [c for c in df.columns if c not in exclude_cols and not c.startswith("geometry")]

    # Separar numéricas y categóricas
    numeric_cols = []
    categorical_cols = []

    for col in candidate_cols:
        if df[col].dtype in ["int64", "float64", "Int64", "Float64"]:
            numeric_cols.append(col)
        else:
            categorical_cols.append(col)

    # Codificar categóricas
    df, encoders = encode_categorical_features(df, categorical_cols, fit=True)

    # Features finales: numéricas + codificadas
    encoded_cols = [c + "_encoded" for c in categorical_cols]
    feature_cols = numeric_cols + encoded_cols

    # Escalar numéricas
    df, scaler = scale_numerical_features(df, numeric_cols, fit=True)

    # Target
    y = df[target_column] if target_column in df.columns else None

    # X matrix
    X = df[feature_cols].fillna(0)

    return X, y, feature_cols, encoders, scaler


def save_feature_artifacts(
    feature_cols: list[str],
    encoders: dict,
    scaler: StandardScaler,
    output_dir: Path,
) -> None:
    """Guarda artifacts de features (columnas, encoders, scaler)."""
    import joblib
    output_dir.mkdir(parents=True, exist_ok=True)

    joblib.dump(feature_cols, output_dir / "feature_columns.joblib")
    joblib.dump(encoders, output_dir / "encoders.joblib")
    joblib.dump(scaler, output_dir / "scaler.joblib")


def load_feature_artifacts(
    input_dir: Path,
) -> tuple[list[str], dict, StandardScaler]:
    """Carga artifacts de features."""
    import joblib

    feature_cols = joblib.load(input_dir / "feature_columns.joblib")
    encoders = joblib.load(input_dir / "encoders.joblib")
    scaler = joblib.load(input_dir / "scaler.joblib")

    return feature_cols, encoders, scaler
