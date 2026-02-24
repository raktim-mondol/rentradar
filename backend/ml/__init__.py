"""
RentRadar ML Forecasting Engine

A machine learning module for predicting rental prices using XGBoost.
Provides 3-6 month rent forecasts with confidence intervals.

Main components:
- XGBoostRentPredictor: Core XGBoost model implementation
- FeatureEngineer: Feature engineering and transformation
- TrainingPipeline: End-to-end training workflow
- ModelEvaluator: Model evaluation and drift detection
- Predictor: High-level prediction interface

Example usage:
    from ml import XGBoostRentPredictor, FeatureEngineer, TrainingPipeline

    # Train a new model
    pipeline = TrainingPipeline()
    metrics = await pipeline.run_training_pipeline()

    # Make predictions
    predictor = Predictor()
    forecast = await predictor.predict_suburb_forecast(
        suburb_id=1,
        suburb_name="Surry Hills",
        state="NSW",
        property_type="unit",
        horizon_months=6,
    )
"""

from .config import (
    FeatureConfig,
    ModelConfig,
    PathConfig,
    PredictionConfig,
    TrainingConfig,
    feature_config,
    model_config,
    path_config,
    prediction_config,
    training_config,
)
from .evaluate import ForecastsValidator, ModelEvaluator
from .features import FeatureEngineer
from .model import XGBoostRentPredictor
from .predict import ForecastExporter, Predictor
from .train import RetrainingScheduler, TrainingPipeline
from .types import (
    AppraisalResult,
    BatchPredictionInput,
    BatchPredictionResult,
    ForecastPoint,
    ModelDriftReport,
    RentForecast,
    TrainingMetrics,
)

# Utility functions - import them lazily to avoid circular deps
def _import_utils():
    from . import utils
    return utils


def __getattr__(name):
    if name in [
        "calculate_seasonal_adjustment",
        "detect_outliers",
        "smooth_time_series",
        "calculate_growth_rate",
        "create_feature_importance_plot",
        "validate_rent_value",
        "aggregate_suburb_predictions",
        "format_prediction_response",
        "safe_divide",
        "clip_rent_predictions",
    ]:
        utils = _import_utils()
        return getattr(utils, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    # Core classes
    "XGBoostRentPredictor",
    "FeatureEngineer",
    "TrainingPipeline",
    "ModelEvaluator",
    "Predictor",
    "ForecastsValidator",
    "ForecastExporter",
    "RetrainingScheduler",
    # Configuration
    "ModelConfig",
    "FeatureConfig",
    "TrainingConfig",
    "PredictionConfig",
    "PathConfig",
    "model_config",
    "feature_config",
    "training_config",
    "prediction_config",
    "path_config",
    # Types
    "RentForecast",
    "ForecastPoint",
    "AppraisalResult",
    "TrainingMetrics",
    "ModelDriftReport",
    "BatchPredictionInput",
    "BatchPredictionResult",
    # Utilities (included for direct import)
    "calculate_seasonal_adjustment",
    "detect_outliers",
    "smooth_time_series",
    "calculate_growth_rate",
    "create_feature_importance_plot",
    "validate_rent_value",
    "aggregate_suburb_predictions",
    "format_prediction_response",
    "safe_divide",
    "clip_rent_predictions",
]

__version__ = "1.0.0"
