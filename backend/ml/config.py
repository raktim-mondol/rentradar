"""
ML module configuration.

Defines model parameters, feature settings, and paths for the forecasting engine.
"""
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Literal

from app.core.config import settings


@dataclass
class ModelConfig:
    """XGBoost model hyperparameters."""

    # Core parameters
    max_depth: int = 6
    learning_rate: float = 0.05
    n_estimators: int = 500
    min_child_weight: int = 3
    subsample: float = 0.8
    colsample_bytree: float = 0.8
    reg_alpha: float = 0.1
    reg_lambda: float = 1.0
    gamma: float = 0.0

    # Training parameters
    early_stopping_rounds: int = 50
    validation_split: float = 0.2

    # Objective and evaluation
    objective: str = "reg:squarederror"
    eval_metric: List[str] = field(default_factory=lambda: ["rmse", "mae"])

    # Device settings
    n_jobs: int = -1
    random_state: int = 42


@dataclass
class FeatureConfig:
    """Feature engineering configuration."""

    # Temporal features
    use_time_features: bool = True
    time_feature_cycles: List[str] = field(default_factory=lambda: ["monthly", "quarterly"])

    # Lag features
    lag_periods: List[int] = field(default_factory=lambda: [1, 2, 3, 6, 12])
    use_rolling_features: bool = True
    rolling_windows: List[int] = field(default_factory=lambda: [3, 6, 12])

    # External data features
    use_vacancy_rate: bool = True
    use_affordability_score: bool = True
    use_yield_data: bool = True
    use_days_on_market: bool = True

    # Property type encoding
    property_types: List[str] = field(
        default_factory=lambda: ["house", "unit", "townhouse", "apartment", "studio"]
    )

    # State encoding
    states: List[str] = field(
        default_factory=lambda: ["NSW", "VIC", "QLD", "WA", "SA", "TAS", "NT", "ACT"]
    )


@dataclass
class TrainingConfig:
    """Training pipeline configuration."""

    # Data parameters
    min_observations_per_suburb: int = 24  # Minimum months of data
    max_training_months: int = 60  # Use last 5 years for training
    test_months: int = 6  # Last 6 months for testing

    # Feature selection
    feature_importance_threshold: float = 0.01
    max_features: int = 50

    # Cross-validation
    cv_folds: int = 5
    time_series_cv: bool = True

    # Retraining schedule
    retrain_interval_days: int = 7
    drift_threshold: float = 0.15  # MAPE threshold for triggering retrain

    # Data quality
    outlier_method: Literal["iqr", "isolation_forest", "none"] = "iqr"
    outlier_threshold: float = 3.0


@dataclass
class PredictionConfig:
    """Prediction configuration."""

    # Forecast horizons (months)
    short_term_horizon: int = 3
    long_term_horizon: int = 6

    # Confidence intervals
    confidence_levels: List[float] = field(default_factory=lambda: [0.80, 0.95])
    prediction_samples: int = 100  # For bootstrapping CIs

    # Caching
    cache_predictions: bool = True
    cache_ttl_hours: int = 24

    # Fallback
    fallback_to_median: bool = True
    fallback_variance_factor: float = 0.1


@dataclass
class PathConfig:
    """File and directory paths for ML artifacts."""

    # Base directory
    base_dir: Path = field(default_factory=lambda: Path(__file__).parent)

    # Model artifacts
    models_dir: Path = field(init=False)
    model_file: Path = field(init=False)
    scaler_file: Path = field(init=False)
    encoder_file: Path = field(init=False)

    # Training data
    data_dir: Path = field(init=False)
    training_data_file: Path = field(init=False)
    test_data_file: Path = field(init=False)

    # Metrics and logs
    metrics_dir: Path = field(init=False)
    training_log_file: Path = field(init=False)
    prediction_log_file: Path = field(init=False)

    # Feature metadata
    feature_metadata_file: Path = field(init=False)

    def __post_init__(self):
        """Set up derived paths."""
        self.models_dir = self.base_dir / "artifacts" / "models"
        self.model_file = self.models_dir / "xgboost_rent_predictor.json"
        self.scaler_file = self.models_dir / "scaler.pkl"
        self.encoder_file = self.models_dir / "encoder.pkl"

        self.data_dir = self.base_dir / "artifacts" / "data"
        self.training_data_file = self.data_dir / "training_data.parquet"
        self.test_data_file = self.data_dir / "test_data.parquet"

        self.metrics_dir = self.base_dir / "artifacts" / "metrics"
        self.training_log_file = self.metrics_dir / "training_log.json"
        self.prediction_log_file = self.metrics_dir / "prediction_log.json"

        self.feature_metadata_file = self.models_dir / "feature_metadata.json"

        # Create directories
        for path in [
            self.models_dir,
            self.data_dir,
            self.metrics_dir,
        ]:
            path.mkdir(parents=True, exist_ok=True)


# Global configuration instances
model_config = ModelConfig()
feature_config = FeatureConfig()
training_config = TrainingConfig()
prediction_config = PredictionConfig()
path_config = PathConfig()


def get_model_config() -> ModelConfig:
    """Get the model configuration."""
    return model_config


def get_feature_config() -> FeatureConfig:
    """Get the feature engineering configuration."""
    return feature_config


def get_training_config() -> TrainingConfig:
    """Get the training configuration."""
    return training_config


def get_prediction_config() -> PredictionConfig:
    """Get the prediction configuration."""
    return prediction_config


def get_path_config() -> PathConfig:
    """Get the path configuration."""
    return path_config
