"""Entrenamiento y evaluación de modelos predictivos (Plan v1, Fase B4)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import (
    mean_absolute_error,
    mean_absolute_percentage_error,
    mean_squared_error,
    r2_score,
)
from sklearn.model_selection import TimeSeriesSplit, cross_val_score

if TYPE_CHECKING:
    from ..settings import Settings

logger = logging.getLogger(__name__)


def _get_settings() -> Settings:
    from ..settings import settings
    return settings


def get_models() -> dict[str, Any]:
    """Retorna diccionario de modelos a evaluar."""
    return {
        "linear_regression": LinearRegression(),
        "ridge": Ridge(alpha=1.0, random_state=42),
        "random_forest": RandomForestRegressor(
            n_estimators=200,
            max_depth=15,
            min_samples_split=5,
            min_samples_leaf=2,
            random_state=42,
            n_jobs=-1,
        ),
        "gradient_boosting": GradientBoostingRegressor(
            n_estimators=200,
            max_depth=6,
            learning_rate=0.1,
            subsample=0.8,
            random_state=42,
        ),
    }


def temporal_train_test_split(
    X: pd.DataFrame,
    y: pd.Series,
    test_size: float = 0.2,
    time_column: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    """Split temporal (no aleatorio) para series temporales."""
    if time_column and time_column in X.columns:
        # Ordenar por tiempo
        sort_idx = X[time_column].argsort()
        X = X.iloc[sort_idx]
        y = y.iloc[sort_idx]

    split_idx = int(len(X) * (1 - test_size))
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]

    return X_train, X_test, y_train, y_test


def evaluate_model(
    model: Any,
    X_test: pd.DataFrame,
    y_test: pd.Series,
) -> dict[str, float]:
    """Evalúa un modelo y retorna métricas."""
    y_pred = model.predict(X_test)

    metrics = {
        "mse": mean_squared_error(y_test, y_pred),
        "rmse": np.sqrt(mean_squared_error(y_test, y_pred)),
        "mae": mean_absolute_error(y_test, y_pred),
        "r2": r2_score(y_test, y_pred),
        "mape": mean_absolute_percentage_error(y_test, y_pred),
    }

    return metrics


def cross_validate_model(
    model: Any,
    X: pd.DataFrame,
    y: pd.Series,
    cv: int | Any = 5,
    scoring: str = "neg_root_mean_squared_error",
) -> dict[str, float]:
    """Validación cruzada con métricas agregadas."""
    scores = cross_val_score(model, X, y, cv=cv, scoring=scoring, n_jobs=-1)

    return {
        "cv_mean": -scores.mean(),  # negativo porque scoring es neg_rmse
        "cv_std": scores.std(),
        "cv_scores": scores.tolist(),
    }


def train_and_evaluate(
    X: pd.DataFrame,
    y: pd.Series,
    test_size: float = 0.2,
    time_column: str | None = None,
    models: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, dict], pd.DataFrame]:
    """Entrena y evalúa múltiples modelos.

    Returns:
        (best_model, all_results, predictions_df)
    """
    if models is None:
        models = get_models()

    # Split temporal
    X_train, X_test, y_train, y_test = temporal_train_test_split(
        X, y, test_size=test_size, time_column=time_column
    )

    logger.info(f"Train: {len(X_train)}, Test: {len(X_test)}")

    results = {}
    predictions = {"y_true": y_test.values}

    for name, model in models.items():
        logger.info(f"Entrenando {name}...")

        # Entrenar
        model.fit(X_train, y_train)

        # Evaluar en test
        test_metrics = evaluate_model(model, X_test, y_test)

        # Validación cruzada en train
        cv_results = cross_validate_model(model, X_train, y_train, cv=TimeSeriesSplit(n_splits=5))

        results[name] = {
            "model": model,
            "test_metrics": test_metrics,
            "cv_results": cv_results,
        }

        predictions[f"y_pred_{name}"] = model.predict(X_test)

        logger.info(f"  {name}: RMSE={test_metrics['rmse']:.4f}, R2={test_metrics['r2']:.4f}")

    # Seleccionar mejor modelo por RMSE en test
    best_name = min(results.keys(), key=lambda k: results[k]["test_metrics"]["rmse"])
    best_model = results[best_name]["model"]

    logger.info(f"Mejor modelo: {best_name} (RMSE={results[best_name]['test_metrics']['rmse']:.4f})")

    return results, best_model, pd.DataFrame(predictions, index=y_test.index)


def get_feature_importance(
    model: Any,
    feature_names: list[str],
    top_n: int = 20,
) -> pd.DataFrame:
    """Extrae importancia de features del modelo."""
    if hasattr(model, "feature_importances_"):
        importance = model.feature_importances_
    elif hasattr(model, "coef_"):
        importance = np.abs(model.coef_)
        if importance.ndim > 1:
            importance = importance.mean(axis=0)
    else:
        return pd.DataFrame()

    importance_df = pd.DataFrame({
        "feature": feature_names,
        "importance": importance,
    }).sort_values("importance", ascending=False).head(top_n)

    return importance_df


def save_model(
    model: Any,
    feature_names: list[str],
    encoders: dict,
    scaler: Any,
    metrics: dict,
    output_dir: Path,
    model_name: str = "best_model",
) -> Path:
    """Guarda modelo entrenado con todos sus artifacts."""
    output_dir.mkdir(parents=True, exist_ok=True)

    model_path = output_dir / f"{model_name}.joblib"
    joblib.dump(model, model_path)

    # Guardar metadata
    metadata = {
        "model_name": model_name,
        "feature_names": feature_names,
        "metrics": metrics,
        "model_type": type(model).__name__,
    }
    joblib.dump(metadata, output_dir / f"{model_name}_metadata.joblib")

    # Los encoders y scaler ya se guardan por separado en features
    logger.info(f"Modelo guardado en: {model_path}")

    return model_path


def load_model(model_path: Path) -> tuple[Any, dict]:
    """Carga modelo y metadata."""
    model = joblib.load(model_path)
    metadata_path = model_path.parent / f"{model_path.stem}_metadata.joblib"
    metadata = joblib.load(metadata_path) if metadata_path.exists() else {}
    return model, metadata


def predict_with_model(
    model: Any,
    X: pd.DataFrame,
    feature_names: list[str],
) -> np.ndarray:
    """Realiza predicciones asegurando columnas correctas."""
    # Reordenar columnas si es necesario
    missing = set(feature_names) - set(X.columns)
    if missing:
        for col in missing:
            X[col] = 0
    X = X[feature_names]

    return model.predict(X)


def run_training_pipeline(
    accidents: pd.DataFrame,
    segments: pd.DataFrame | None = None,
    points: pd.DataFrame | None = None,
    settings_obj: Settings | None = None,
    target_column: str = "indice_severidad",
    output_dir: Path | None = None,
    test_size: float = 0.2,
) -> dict[str, Any]:
    """Pipeline completo de entrenamiento (Plan v1, Fase B4)."""
    s = settings_obj or _get_settings()

    if output_dir is None:
        output_dir = s.paths.outputs / "modelos"

    logger.info("=== Iniciando pipeline de entrenamiento ===")

    # 1. Construir features
    from ..features import build_feature_matrix, save_feature_artifacts

    logger.info("Construyendo matriz de features...")
    X, y, feature_cols, encoders, scaler = build_feature_matrix(
        accidents, segments, points, s, target_column
    )

    logger.info(f"Features: {len(feature_cols)}, Muestras: {len(X)}")

    # 2. Guardar artifacts de features
    save_feature_artifacts(feature_cols, encoders, scaler, output_dir)

    # 3. Entrenar y evaluar
    logger.info("Entrenando modelos...")
    results, best_model, predictions = train_and_evaluate(
        X, y, test_size=test_size, time_column="year" if "year" in X.columns else None
    )

    # 4. Importancia de features del mejor modelo
    best_name = min(results.keys(), key=lambda k: results[k]["test_metrics"]["rmse"])
    importance_df = get_feature_importance(
        results[best_name]["model"], feature_cols, top_n=30
    )

    # 5. Guardar mejor modelo
    best_metrics = results[best_name]["test_metrics"]
    save_model(
        best_model, feature_cols, encoders, scaler,
        best_metrics, output_dir, f"best_{best_name}"
    )

    # 6. Guardar predicciones e importancia
    predictions.to_csv(output_dir / "predictions_test.csv", index=False)
    importance_df.to_csv(output_dir / "feature_importance.csv", index=False)

    # 7. Resumen
    summary = {
        "best_model": best_name,
        "best_metrics": best_metrics,
        "all_results": {k: v["test_metrics"] for k, v in results.items()},
        "feature_importance": importance_df.to_dict("records"),
        "n_features": len(feature_cols),
        "n_samples": len(X),
        "target_column": target_column,
    }

    import json
    (output_dir / "training_summary.json").write_text(
        json.dumps(summary, indent=2, default=str), encoding="utf-8"
    )

    logger.info("=== Entrenamiento completado ===")
    logger.info(f"Mejor modelo: {best_name}")
    logger.info(f"RMSE: {best_metrics['rmse']:.4f}, R2: {best_metrics['r2']:.4f}")

    return summary
