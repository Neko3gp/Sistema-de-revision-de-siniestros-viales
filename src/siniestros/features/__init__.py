"""Módulo de ingeniería de features (Plan v1, Fase B3)."""

from .engineering import (
    build_feature_matrix,
    create_road_features,
    create_spatial_features,
    create_temporal_features,
    create_vehicle_features,
    create_victim_features,
    create_weather_features,
    encode_categorical_features,
    load_feature_artifacts,
    save_feature_artifacts,
    scale_numerical_features,
)

__all__ = [
    "create_temporal_features",
    "create_spatial_features",
    "create_road_features",
    "create_weather_features",
    "create_vehicle_features",
    "create_victim_features",
    "encode_categorical_features",
    "scale_numerical_features",
    "build_feature_matrix",
    "save_feature_artifacts",
    "load_feature_artifacts",
]
