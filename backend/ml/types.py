"""
Type definitions and data schemas for the ML module.

Defines Pydantic models for API responses, internal data structures,
and type hints used throughout the ML pipeline.
"""
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Union

import pandas as pd
from pydantic import BaseModel, Field, field_validator


# =============================================================================
# Pydantic Models for API Responses
# =============================================================================


class ForecastPoint(BaseModel):
    """A single forecast data point."""

    date: date
    predicted_rent: float = Field(..., ge=0, description="Predicted weekly rent ($)")
    confidence_low: float = Field(..., ge=0, description="Lower bound of confidence interval")
    confidence_high: float = Field(..., ge=0, description="Upper bound of confidence interval")
    confidence_level: float = Field(default=0.95, description="Confidence level (0-1)")

    @field_validator("confidence_low")
    @classmethod
    def confidence_low_below_rent(cls, v: float, info) -> float:
        """Ensure confidence low is not above predicted rent."""
        if "predicted_rent" in info.data and v > info.data["predicted_rent"]:
            raise ValueError("confidence_low must be <= predicted_rent")
        return v

    @field_validator("confidence_high")
    @classmethod
    def confidence_high_above_rent(cls, v: float, info) -> float:
        """Ensure confidence high is not below predicted rent."""
        if "predicted_rent" in info.data and v < info.data["predicted_rent"]:
            raise ValueError("confidence_high must be >= predicted_rent")
        return v


class RentForecast(BaseModel):
    """Complete rent forecast for a suburb."""

    suburb_id: int
    suburb_name: str
    state: str
    property_type: str
    current_median_rent: float = Field(..., ge=0, description="Current median weekly rent ($)")
    forecast_horizon_months: int = Field(..., ge=1, le=6, description="Forecast horizon in months")
    forecasts: List[ForecastPoint] = Field(
        ..., min_length=1, description="List of forecast points"
    )
    model_version: str = Field(default="1.0.0", description="Model version used")
    created_at: datetime = Field(default_factory=datetime.now)
    data_quality_score: float = Field(default=1.0, ge=0, le=1, description="Data quality score (0-1)")
    feature_importance: Dict[str, float] = Field(
        default_factory=dict, description="Feature importance scores"
    )

    @field_validator("forecasts")
    @classmethod
    def forecasts_sorted_by_date(cls, v: List[ForecastPoint]) -> List[ForecastPoint]:
        """Ensure forecasts are sorted by date."""
        return sorted(v, key=lambda x: x.date)


class AppraisalResult(BaseModel):
    """Result of a property appraisal."""

    suburb_id: int
    suburb_name: str
    state: str
    property_type: str
    bedrooms: int = Field(..., ge=0, le=10)
    bathrooms: int = Field(..., ge=0, le=10)
    parking_spaces: int = Field(default=0, ge=0, le=10)

    # Rent estimates (weekly)
    rent_low: float = Field(..., ge=0, description="Low end of rent estimate ($/week)")
    rent_median: float = Field(..., ge=0, description="Median rent estimate ($/week)")
    rent_high: float = Field(..., ge=0, description="High end of rent estimate ($/week)")

    # Metadata
    confidence_score: float = Field(..., ge=0, le=1, description="Confidence in estimate (0-1)")
    sample_size: int = Field(..., ge=0, description="Number of comparable properties")
    last_updated: datetime = Field(default_factory=datetime.now)
    comparables: List[Dict[str, Any]] = Field(
        default_factory=list, description="Comparable properties used"
    )


class TrainingMetrics(BaseModel):
    """Model training metrics."""

    # Training metrics
    train_rmse: float = Field(..., ge=0, description="Training RMSE")
    train_mae: float = Field(..., ge=0, description="Training MAE")
    train_r2: float = Field(..., le=1, description="Training R² score")
    train_mape: float = Field(..., ge=0, description="Training MAPE (%)")

    # Validation metrics
    val_rmse: float = Field(..., ge=0, description="Validation RMSE")
    val_mae: float = Field(..., ge=0, description="Validation MAE")
    val_r2: float = Field(..., le=1, description="Validation R² score")
    val_mape: float = Field(..., ge=0, description="Validation MAPE (%)")

    # Test metrics (optional)
    test_rmse: Optional[float] = Field(None, ge=0, description="Test RMSE")
    test_mae: Optional[float] = Field(None, ge=0, description="Test MAE")
    test_r2: Optional[float] = Field(None, le=1, description="Test R² score")
    test_mape: Optional[float] = Field(None, ge=0, description="Test MAPE (%)")

    # Feature information
    n_features: int = Field(..., ge=0, description="Number of features used")
    n_samples: int = Field(..., ge=0, description="Number of training samples")
    feature_importance: Dict[str, float] = Field(
        default_factory=dict, description="Feature importance scores"
    )

    # Training metadata
    training_duration_seconds: float = Field(..., ge=0, description="Training time in seconds")
    model_version: str = Field(..., description="Model version")
    trained_at: datetime = Field(default_factory=datetime.now)


class ModelDriftReport(BaseModel):
    """Report on model drift detection."""

    model_version: str
    checked_at: datetime = Field(default_factory=datetime.now)

    # Drift metrics
    prediction_drift_score: float = Field(..., ge=0, description="Prediction drift magnitude")
    feature_drift_detected: bool = Field(default=False, description="Whether feature drift was detected")
    performance_degradation: bool = Field(default=False, description="Whether performance degraded")

    # Recommendations
    retrain_recommended: bool = Field(default=False, description="Whether retraining is recommended")
    drift_reason: Optional[str] = Field(None, description="Reason for detected drift")

    # Affected features
    drifted_features: List[str] = Field(default_factory=list, description="Features with significant drift")


class PredictionInput(BaseModel):
    """Input schema for single prediction."""

    suburb_id: int
    suburb_name: str
    state: str
    property_type: str
    bedrooms: Optional[int] = Field(None, ge=0, le=10)
    bathrooms: Optional[int] = Field(None, ge=0, le=10)
    parking_spaces: Optional[int] = Field(None, ge=0, le=10)
    horizon_months: int = Field(default=6, ge=1, le=6, description="Forecast horizon in months")

    # Historical context (optional)
    historical_rent_points: Optional[List[Dict[str, Any]]] = Field(
        None, description="Historical rent data points"
    )


class BatchPredictionInput(BaseModel):
    """Input schema for batch predictions."""

    predictions: List[PredictionInput] = Field(..., min_length=1, max_length=100)


class BatchPredictionResult(BaseModel):
    """Result of batch prediction."""

    results: List[RentForecast]
    summary: Dict[str, Any] = Field(
        default_factory=dict,
        description="Summary statistics for the batch",
    )
    processed_at: datetime = Field(default_factory=datetime.now)


# =============================================================================
# Internal Data Classes
# =============================================================================


@dataclass
class TrainingData:
    """Container for training data."""

    X_train: pd.DataFrame
    y_train: pd.Series
    X_val: pd.DataFrame
    y_val: pd.Series
    X_test: Optional[pd.DataFrame] = None
    y_test: Optional[pd.Series] = None
    feature_names: List[str] = None

    def __post_init__(self):
        """Set feature names from training data."""
        if self.feature_names is None:
            self.feature_names = list(self.X_train.columns)


@dataclass
class FeatureMetadata:
    """Metadata about features used in the model."""

    numerical_features: List[str]
    categorical_features: List[str]
    temporal_features: List[str]
    lag_features: List[str]
    rolling_features: List[str]
    external_features: List[str]

    # Feature statistics
    feature_means: Dict[str, float]
    feature_stds: Dict[str, float]
    feature_mins: Dict[str, float]
    feature_maxs: Dict[str, float]

    # Encoding mappings
    categorical_mappings: Dict[str, Dict[str, int]]

    model_version: str = "1.0.0"
    created_at: datetime = None

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now()


# =============================================================================
# Type Aliases
# =============================================================================

# Feature matrix type
FeatureMatrix = Union[pd.DataFrame, Dict[str, List[Any]]]

# Target vector type
TargetVector = Union[pd.Series, List[float]]

# Prediction result type
PredictionResult = Dict[str, Any]

# Model artifact type
ModelArtifact = Dict[str, Any]

# API response type
APIResponse = Dict[str, Any]
