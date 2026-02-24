"""
Utility functions for the ML module.

Provides helper functions for data processing, validation,
and common operations used across the ML pipeline.
"""
import json
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
from scipy import stats


def calculate_seasonal_adjustment(
    dates: "pd.Series",
    values: "pd.Series",
    method: str = "moving_average",
    period: int = 12,
) -> "pd.Series":
    """
    Calculate seasonal adjustment factors for time series data.

    Args:
        dates: Date series.
        values: Value series to adjust.
        method: Adjustment method ('moving_average' or 'decompose').
        period: Seasonal period (default 12 for monthly data).

    Returns:
        Seasonal adjustment factors.
    """
    df = pd.DataFrame({"date": dates, "value": values})
    df = df.sort_values("date").reset_index(drop=True)

    if len(df) < period * 2:
        # Not enough data for seasonal adjustment
        return pd.Series([1.0] * len(df))

    if method == "moving_average":
        # Calculate centered moving average
        df["ma"] = df["value"].rolling(window=period, center=True).mean()

        # Calculate seasonal factors
        df["seasonal_factor"] = df["value"] / df["ma"]

        # Average seasonal factors by period position
        df["period_pos"] = df.index % period
        seasonal_avg = df.groupby("period_pos")["seasonal_factor"].mean()

        # Map back to original series
        seasonal_adjustment = df["period_pos"].map(seasonal_avg)
        seasonal_adjustment = seasonal_adjustment.fillna(1.0)

        return seasonal_adjustment

    elif method == "decompose":
        from statsmodels.tsa.seasonal import seasonal_decompose

        df.set_index("date", inplace=True)
        df = df.asfreq("MS")  # Monthly start frequency
        df["value"] = df["value"].interpolate()

        result = seasonal_decompose(df["value"], model="multiplicative", period=period)
        return result.seasonal

    return pd.Series([1.0] * len(df))


def detect_outliers(
    values: Union[List[float], np.ndarray, "pd.Series"],
    method: str = "iqr",
    threshold: float = 3.0,
) -> np.ndarray:
    """
    Detect outliers in a series of values.

    Args:
        values: Values to check for outliers.
        method: Detection method ('iqr', 'zscore', 'isolation').
        threshold: Outlier threshold.

    Returns:
        Boolean array indicating outliers.
    """
    if isinstance(values, list):
        values = np.array(values)

    if isinstance(values, pd.Series):
        values = values.values

    if method == "iqr":
        Q1 = np.percentile(values, 25)
        Q3 = np.percentile(values, 75)
        IQR = Q3 - Q1
        lower = Q1 - threshold * IQR
        upper = Q3 + threshold * IQR
        return (values < lower) | (values > upper)

    elif method == "zscore":
        z_scores = np.abs(stats.zscore(values, nan_policy="omit"))
        return z_scores > threshold

    elif method == "isolation":
        from sklearn.ensemble import IsolationForest

        iso = IsolationForest(contamination=0.1, random_state=42)
        outliers = iso.fit_predict(values.reshape(-1, 1))
        return outliers == -1

    return np.zeros(len(values), dtype=bool)


def smooth_time_series(
    values: Union[List[float], np.ndarray, "pd.Series"],
    method: str = "exponential",
    window: int = 3,
    alpha: float = 0.3,
) -> np.ndarray:
    """
    Smooth a time series to reduce noise.

    Args:
        values: Values to smooth.
        method: Smoothing method ('moving_average', 'exponential', 'savgol').
        window: Window size for moving average or Savitzky-Golay.
        alpha: Alpha parameter for exponential smoothing.

    Returns:
        Smoothed values.
    """
    if isinstance(values, list):
        values = np.array(values)

    if isinstance(values, pd.Series):
        values = values.values

    if method == "moving_average":
        return pd.Series(values).rolling(window=window, min_periods=1).mean().values

    elif method == "exponential":
        return pd.Series(values).ewm(alpha=alpha, adjust=False).mean().values

    elif method == "savgol":
        from scipy.signal import savgol_filter

        # Ensure window is odd
        if window % 2 == 0:
            window += 1

        # Need at least window points
        if len(values) < window:
            window = max(3, len(values) if len(values) % 2 == 1 else len(values) - 1)

        return savgol_filter(values, window, 2)

    return values


def calculate_growth_rate(
    values: Union[List[float], np.ndarray, "pd.Series"],
    periods: int = 1,
    method: str = "cagr",
) -> Union[float, np.ndarray]:
    """
    Calculate growth rate for a series.

    Args:
        values: Values to calculate growth for.
        periods: Number of periods for growth calculation.
        method: Calculation method ('cagr', 'simple', 'yoy').

    Returns:
        Growth rate(s).
    """
    if isinstance(values, list):
        values = np.array(values)

    if isinstance(values, pd.Series):
        values = values.values

    if len(values) < 2:
        return 0.0

    if method == "cagr":
        # Compound Annual Growth Rate
        start = values[0]
        end = values[-1]
        n_periods = len(values) - 1

        if start <= 0 or n_periods == 0:
            return 0.0

        cagr = ((end / start) ** (1 / n_periods)) - 1
        return cagr

    elif method == "simple":
        # Simple growth rate
        return (values[-1] - values[0]) / values[0] if values[0] > 0 else 0.0

    elif method == "yoy":
        # Year-over-year growth
        if len(values) < periods + 1:
            return np.zeros(len(values))

        growth = np.zeros(len(values))
        for i in range(periods, len(values)):
            if values[i - periods] > 0:
                growth[i] = (values[i] - values[i - periods]) / values[i - periods]

        return growth

    return 0.0


def create_feature_importance_plot(
    importance: Dict[str, float],
    top_n: int = 20,
    figsize: Tuple[int, int] = (10, 8),
) -> str:
    """
    Create a feature importance plot and save to file.

    Args:
        importance: Dictionary of feature names and importance scores.
        top_n: Number of top features to show.
        figsize: Figure size.

    Returns:
        Path to saved plot file.
    """
    import matplotlib
    matplotlib.use("Agg")  # Use non-interactive backend
    import matplotlib.pyplot as plt

    # Sort by importance
    sorted_features = sorted(importance.items(), key=lambda x: x[1], reverse=True)[:top_n]

    features, scores = zip(*sorted_features)

    # Create plot
    fig, ax = plt.subplots(figsize=figsize)

    y_pos = np.arange(len(features))
    ax.barh(y_pos, scores, align="center")
    ax.set_yticks(y_pos)
    ax.set_yticklabels(features)
    ax.invert_yaxis()
    ax.set_xlabel("Importance Score")
    ax.set_title("Feature Importance")

    plt.tight_layout()

    # Save plot
    from ml.config import path_config

    plot_path = path_config.metrics_dir / "feature_importance.png"
    plt.savefig(plot_path, dpi=150, bbox_inches="tight")
    plt.close()

    return str(plot_path)


def validate_rent_value(rent: float, suburb_state: str) -> Tuple[bool, Optional[str]]:
    """
    Validate that a rent value is within reasonable bounds.

    Args:
        rent: Rent value to validate.
        suburb_state: State code for state-specific validation.

    Returns:
        Tuple of (is_valid, error_message).
    """
    # State-specific rent ranges (weekly, in AUD)
    state_ranges = {
        "NSW": (100, 3000),
        "VIC": (100, 2500),
        "QLD": (100, 2000),
        "WA": (100, 1800),
        "SA": (80, 1500),
        "TAS": (80, 1200),
        "NT": (100, 1500),
        "ACT": (100, 2000),
    }

    min_rent, max_rent = state_ranges.get(suburb_state.upper(), (80, 3000))

    if rent < min_rent:
        return False, f"Rent ${rent} is below minimum ${min_rent} for {suburb_state}"

    if rent > max_rent:
        return False, f"Rent ${rent} is above maximum ${max_rent} for {suburb_state}"

    return True, None


def aggregate_suburb_predictions(
    predictions: List[Dict[str, Any]],
    aggregation_method: str = "weighted_average",
) -> Dict[str, float]:
    """
    Aggregate multiple predictions for the same suburb.

    Args:
        predictions: List of prediction dictionaries.
        aggregation_method: How to aggregate ('mean', 'median', 'weighted_average').

    Returns:
        Aggregated prediction with confidence bounds.
    """
    if not predictions:
        return {"predicted_rent": 0, "confidence_low": 0, "confidence_high": 0}

    predicted_rents = [p["predicted_rent"] for p in predictions]
    confidence_lows = [p.get("confidence_low", p["predicted_rent"]) for p in predictions]
    confidence_highs = [p.get("confidence_high", p["predicted_rent"]) for p in predictions]

    if aggregation_method == "mean":
        return {
            "predicted_rent": float(np.mean(predicted_rents)),
            "confidence_low": float(np.mean(confidence_lows)),
            "confidence_high": float(np.mean(confidence_highs)),
        }

    elif aggregation_method == "median":
        return {
            "predicted_rent": float(np.median(predicted_rents)),
            "confidence_low": float(np.median(confidence_lows)),
            "confidence_high": float(np.median(confidence_highs)),
        }

    elif aggregation_method == "weighted_average":
        # Use inverse variance weighting if available
        weights = []
        for p in predictions:
            variance = (p.get("confidence_high", p["predicted_rent"]) -
                       p.get("confidence_low", p["predicted_rent"])) ** 2
            weights.append(1 / (variance + 1e-6))

        weights = np.array(weights) / sum(weights)

        return {
            "predicted_rent": float(np.average(predicted_rents, weights=weights)),
            "confidence_low": float(np.average(confidence_lows, weights=weights)),
            "confidence_high": float(np.average(confidence_highs, weights=weights)),
        }

    return {
        "predicted_rent": float(np.mean(predicted_rents)),
        "confidence_low": float(np.mean(confidence_lows)),
        "confidence_high": float(np.mean(confidence_highs)),
    }


def format_prediction_response(
    suburb_id: int,
    suburb_name: str,
    state: str,
    property_type: str,
    predictions: np.ndarray,
    lower_bounds: np.ndarray,
    upper_bounds: np.ndarray,
    forecast_dates: List,
    current_rent: float,
    feature_importance: Dict[str, float],
) -> Dict[str, Any]:
    """
    Format prediction results into a response dictionary.

    Args:
        suburb_id: Suburb identifier.
        suburb_name: Suburb name.
        state: State code.
        property_type: Property type.
        predictions: Array of predicted values.
        lower_bounds: Array of lower confidence bounds.
        upper_bounds: Array of upper confidence bounds.
        forecast_dates: List of forecast dates.
        current_rent: Current median rent.
        feature_importance: Feature importance dictionary.

    Returns:
        Formatted response dictionary.
    """
    forecasts = []
    for i, (pred, lower, upper, date) in enumerate(
        zip(predictions, lower_bounds, upper_bounds, forecast_dates)
    ):
        forecasts.append({
            "month": i + 1,
            "date": date.isoformat() if isinstance(date, datetime) else str(date),
            "predicted_rent": round(float(pred), 2),
            "confidence_low": round(float(lower), 2),
            "confidence_high": round(float(upper), 2),
        })

    return {
        "suburb_id": suburb_id,
        "suburb_name": suburb_name,
        "state": state,
        "property_type": property_type,
        "current_median_rent": round(current_rent, 2),
        "forecasts": forecasts,
        "summary": {
            "forecast_3m": round(float(predictions[2]), 2) if len(predictions) > 2 else None,
            "forecast_6m": round(float(predictions[-1]), 2) if predictions else None,
            "projected_growth_pct": round(
                ((predictions[-1] - current_rent) / current_rent * 100) if current_rent > 0 else 0,
                2,
            ),
        },
        "feature_importance": dict(list(feature_importance.items())[:10]),
        "generated_at": datetime.now().isoformat(),
    }


def safe_divide(numerator: Union[float, np.ndarray], denominator: Union[float, np.ndarray],
                default: float = 0.0) -> Union[float, np.ndarray]:
    """
    Safely divide values, returning default for division by zero.

    Args:
        numerator: Values to divide.
        denominator: Values to divide by.
        default: Default value for zero division.

    Returns:
        Division result or default.
    """
    if isinstance(numerator, (int, float)) and isinstance(denominator, (int, float)):
        return numerator / denominator if denominator != 0 else default

    result = np.divide(numerator, denominator, out=np.full_like(numerator, default), where=denominator != 0)
    return result


def clip_rent_predictions(predictions: np.ndarray, min_rent: float = 100, max_rent: float = 10000) -> np.ndarray:
    """
    Clip rent predictions to reasonable bounds.

    Args:
        predictions: Array of predicted rents.
        min_rent: Minimum reasonable rent.
        max_rent: Maximum reasonable rent.

    Returns:
        Clipped predictions.
    """
    return np.clip(predictions, min_rent, max_rent)
