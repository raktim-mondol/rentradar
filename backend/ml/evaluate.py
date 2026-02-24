"""
Model Evaluation Module.

Provides comprehensive model evaluation including metrics calculation,
visualization, comparison, and drift detection.
"""
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ml.config import path_config
from ml.model import XGBoostRentPredictor
from ml.types import ModelDriftReport, TrainingMetrics


class ModelEvaluator:
    """
    Comprehensive model evaluation utilities.

    Calculates performance metrics, generates comparison reports,
    and detects model drift over time.
    """

    def __init__(self, predictor: XGBoostRentPredictor):
        """
        Initialize the evaluator.

        Args:
            predictor: Trained XGBoost model.
        """
        self.predictor = predictor

    def evaluate(
        self,
        X_test: "np.ndarray",
        y_test: "np.ndarray",
        sample_weights: Optional["np.ndarray"] = None,
    ) -> TrainingMetrics:
        """
        Evaluate model on test data.

        Args:
            X_test: Test features.
            y_test: Test target values.
            sample_weights: Optional sample weights for metrics.

        Returns:
            TrainingMetrics with test results populated.
        """
        from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

        # Generate predictions
        y_pred = self.predictor.predict(X_test)

        # Calculate metrics
        test_rmse = np.sqrt(mean_squared_error(y_test, y_pred, sample_weight=sample_weights))
        test_mae = mean_absolute_error(y_test, y_pred, sample_weight=sample_weights)
        test_r2 = r2_score(y_test, y_pred, sample_weight=sample_weights)

        # Calculate MAPE (handle zero values)
        y_test_safe = np.maximum(y_test, 1)
        test_mape = np.mean(np.abs((y_test - y_pred) / y_test_safe)) * 100

        # Get feature importance
        importance = self.predictor.get_feature_importance()

        return TrainingMetrics(
            train_rmse=0,  # Not calculated here
            train_mae=0,
            train_r2=0,
            train_mape=0,
            val_rmse=0,
            val_mae=0,
            val_r2=0,
            val_mape=0,
            test_rmse=test_rmse,
            test_mae=test_mae,
            test_r2=test_r2,
            test_mape=test_mape,
            n_features=X_test.shape[1],
            n_samples=len(X_test),
            feature_importance=importance,
            training_duration_seconds=0,
            model_version="1.0.0",
        )

    def calculate_residuals(
        self, y_true: "np.ndarray", y_pred: "np.ndarray"
    ) -> Dict[str, "np.ndarray"]:
        """
        Calculate residual statistics for diagnostic analysis.

        Args:
            y_true: True values.
            y_pred: Predicted values.

        Returns:
            Dictionary with residual arrays and statistics.
        """
        residuals = y_true - y_pred
        standardized_residuals = residuals / np.std(residuals)
        absolute_errors = np.abs(residuals)
        percentage_errors = (residuals / np.maximum(y_true, 1)) * 100

        return {
            "residuals": residuals,
            "standardized_residuals": standardized_residuals,
            "absolute_errors": absolute_errors,
            "percentage_errors": percentage_errors,
            "mean_residual": np.mean(residuals),
            "std_residual": np.std(residuals),
            "median_absolute_error": np.median(absolute_errors),
            "mean_absolute_percentage_error": np.mean(np.abs(percentage_errors)),
        }

    def calculate_accuracy_by_bin(
        self, y_true: "np.ndarray", y_pred: "np.ndarray", n_bins: int = 10
    ) -> Dict[str, Any]:
        """
        Calculate accuracy metrics grouped by value bins.

        Useful for understanding model performance across rent ranges.

        Args:
            y_true: True values.
            y_pred: Predicted values.
            n_bins: Number of bins to create.

        Returns:
            Dictionary with binned accuracy metrics.
        """
        # Create bins based on true values
        bin_edges = np.percentile(y_true, np.linspace(0, 100, n_bins + 1))
        bin_indices = np.digitize(y_true, bin_edges[:-1]) - 1

        results = {
            "bin_edges": bin_edges.tolist(),
            "bin_centers": ((bin_edges[:-1] + bin_edges[1:]) / 2).tolist(),
            "n_samples": [],
            "mean_true": [],
            "mean_pred": [],
            "rmse": [],
            "mae": [],
            "mape": [],
        }

        for i in range(n_bins):
            mask = bin_indices == i
            if np.sum(mask) > 0:
                y_true_bin = y_true[mask]
                y_pred_bin = y_pred[mask]

                results["n_samples"].append(int(np.sum(mask)))
                results["mean_true"].append(float(np.mean(y_true_bin)))
                results["mean_pred"].append(float(np.mean(y_pred_bin)))
                results["rmse"].append(float(np.sqrt(np.mean((y_true_bin - y_pred_bin) ** 2))))
                results["mae"].append(float(np.mean(np.abs(y_true_bin - y_pred_bin))))

                y_true_safe = np.maximum(y_true_bin, 1)
                results["mape"].append(float(np.mean(np.abs((y_true_bin - y_pred_bin) / y_true_safe)) * 100))
            else:
                results["n_samples"].append(0)
                results["mean_true"].append(0.0)
                results["mean_pred"].append(0.0)
                results["rmse"].append(0.0)
                results["mae"].append(0.0)
                results["mape"].append(0.0)

        return results

    def compare_models(
        self,
        metrics_list: List[TrainingMetrics],
        model_names: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Compare multiple models by their metrics.

        Args:
            metrics_list: List of TrainingMetrics for each model.
            model_names: Optional names for each model.

        Returns:
            Comparison dictionary with rankings.
        """
        if model_names is None:
            model_names = [f"Model_{i}" for i in range(len(metrics_list))]

        comparison = {
            "model_names": model_names,
            "test_rmse": [],
            "test_mae": [],
            "test_r2": [],
            "test_mape": [],
            "rankings": {},
        }

        for metrics in metrics_list:
            comparison["test_rmse"].append(metrics.test_rmse or 0)
            comparison["test_mae"].append(metrics.test_mae or 0)
            comparison["test_r2"].append(metrics.test_r2 or 0)
            comparison["test_mape"].append(metrics.test_mape or 0)

        # Calculate rankings (lower is better for error metrics)
        for metric in ["test_rmse", "test_mae", "test_mape"]:
            values = comparison[metric]
            rankings = sorted(range(len(values)), key=lambda i: values[i])
            comparison["rankings"][metric] = [
                rankings.index(i) + 1 for i in range(len(values))
            ]

        # For R2, higher is better
        r2_values = comparison["test_r2"]
        r2_rankings = sorted(range(len(r2_values)), key=lambda i: -r2_values[i])
        comparison["rankings"]["test_r2"] = [
            r2_rankings.index(i) + 1 for i in range(len(r2_values))
        ]

        return comparison

    def detect_drift(
        self,
        reference_predictions: "np.ndarray",
        current_predictions: "np.ndarray",
        reference_targets: Optional["np.ndarray"] = None,
        current_targets: Optional["np.ndarray"] = None,
        threshold: float = 0.15,
    ) -> ModelDriftReport:
        """
        Detect model drift between reference and current predictions.

        Args:
            reference_predictions: Predictions from reference period.
            current_predictions: Recent predictions.
            reference_targets: True values from reference period (optional).
            current_targets: Recent true values (optional).
            threshold: Drift detection threshold.

        Returns:
            ModelDriftReport with drift analysis.
        """
        # Calculate prediction distribution shift
        ref_mean = np.mean(reference_predictions)
        curr_mean = np.mean(current_predictions)
        pred_drift = abs(curr_mean - ref_mean) / ref_mean if ref_mean > 0 else 0

        # Calculate performance degradation if targets available
        performance_degraded = False
        drift_reason = None

        if reference_targets is not None and current_targets is not None:
            ref_mae = np.mean(np.abs(reference_targets - reference_predictions))
            curr_mae = np.mean(np.abs(current_targets - current_predictions))

            if curr_mae > ref_mae * (1 + threshold):
                performance_degraded = True
                drift_reason = f"MAE increased from {ref_mae:.2f} to {curr_mae:.2f}"

        # Statistical test for distribution shift
        from scipy.stats import ks_2samp

        ks_statistic, ks_pvalue = ks_2samp(reference_predictions, current_predictions)
        feature_drift = ks_pvalue < 0.05  # Significant difference

        retrain_recommended = pred_drift > threshold or performance_degraded or feature_drift

        if drift_reason is None:
            if pred_drift > threshold:
                drift_reason = f"Prediction drift: {pred_drift:.1%} shift detected"
            elif feature_drift:
                drift_reason = f"Feature distribution shift detected (KS p-value: {ks_pvalue:.4f})"

        return ModelDriftReport(
            model_version="1.0.0",
            prediction_drift_score=pred_drift,
            feature_drift_detected=feature_drift,
            performance_degradation=performance_degraded,
            retrain_recommended=retrain_recommended,
            drift_reason=drift_reason,
            drifted_features=["prediction_distribution"] if feature_drift else [],
        )

    def evaluate_by_suburb(
        self,
        suburb_ids: List[int],
        predictions: Dict[int, float],
        actuals: Dict[int, float],
    ) -> Dict[int, Dict[str, float]]:
        """
        Evaluate model performance per suburb.

        Args:
            suburb_ids: List of suburb IDs.
            predictions: Predicted values by suburb ID.
            actuals: Actual values by suburb ID.

        Returns:
            Dictionary mapping suburb ID to metrics.
        """
        results = {}

        for suburb_id in suburb_ids:
            if suburb_id in predictions and suburb_id in actuals:
                pred = predictions[suburb_id]
                actual = actuals[suburb_id]

                error = actual - pred
                abs_error = abs(error)
                pct_error = (error / actual * 100) if actual > 0 else 0

                results[suburb_id] = {
                    "predicted": pred,
                    "actual": actual,
                    "error": error,
                    "absolute_error": abs_error,
                    "percentage_error": pct_error,
                }

        return results

    def generate_evaluation_report(
        self,
        metrics: TrainingMetrics,
        output_path: Optional[str] = None,
    ) -> str:
        """
        Generate a human-readable evaluation report.

        Args:
            metrics: Training metrics to report on.
            output_path: Optional path to save report.

        Returns:
            Report string.
        """
        lines = [
            "=" * 60,
            "RentRadar ML Model Evaluation Report",
            "=" * 60,
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"Model Version: {metrics.model_version}",
            "",
            "Training Metrics:",
            f"  RMSE: ${metrics.train_rmse:.2f}",
            f"  MAE: ${metrics.train_mae:.2f}",
            f"  R² Score: {metrics.train_r2:.4f}",
            f"  MAPE: {metrics.train_mape:.2f}%",
            "",
            "Validation Metrics:",
            f"  RMSE: ${metrics.val_rmse:.2f}",
            f"  MAE: ${metrics.val_mae:.2f}",
            f"  R² Score: {metrics.val_r2:.4f}",
            f"  MAPE: {metrics.val_mape:.2f}%",
        ]

        if metrics.test_rmse is not None:
            lines.extend([
                "",
                "Test Metrics:",
                f"  RMSE: ${metrics.test_rmse:.2f}",
                f"  MAE: ${metrics.test_mae:.2f}",
                f"  R² Score: {metrics.test_r2:.4f}",
                f"  MAPE: {metrics.test_mape:.2f}%",
            ])

        lines.extend([
            "",
            "Model Information:",
            f"  Features: {metrics.n_features}",
            f"  Training Samples: {metrics.n_samples}",
            f"  Training Duration: {metrics.training_duration_seconds:.2f}s",
            "",
            "Top 10 Feature Importances:",
        ])

        # Sort features by importance
        sorted_features = sorted(
            metrics.feature_importance.items(),
            key=lambda x: x[1],
            reverse=True,
        )[:10]

        for feature, importance in sorted_features:
            lines.append(f"  {feature}: {importance:.4f}")

        lines.append("=" * 60)

        report = "\n".join(lines)

        if output_path:
            with open(output_path, "w") as f:
                f.write(report)

        return report

    def save_evaluation_results(
        self,
        metrics: TrainingMetrics,
        additional_data: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Save evaluation results to JSON log.

        Args:
            metrics: Training metrics to save.
            additional_data: Optional additional data to include.
        """
        import json

        log_path = path_config.metrics_dir / "evaluation_log.jsonl"

        entry = {
            "timestamp": datetime.now().isoformat(),
            "metrics": metrics.model_dump(),
        }

        if additional_data:
            entry["additional_data"] = additional_data

        # Append to log file
        with open(log_path, "a") as f:
            f.write(json.dumps(entry) + "\n")


class ForecastsValidator:
    """
    Validates forecast quality against actuals.

    Used for ongoing monitoring of forecast accuracy.
    """

    def __init__(self):
        """Initialize the validator."""
        self.forecast_history: List[Dict[str, Any]] = []

    def validate_forecast(
        self,
        suburb_id: int,
        forecast_date: "datetime.date",
        predicted_rent: float,
        confidence_low: float,
        confidence_high: float,
        actual_rent: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Validate a single forecast.

        Args:
            suburb_id: Suburb identifier.
            forecast_date: Date of forecast.
            predicted_rent: Predicted rent value.
            confidence_low: Lower confidence bound.
            confidence_high: Upper confidence bound.
            actual_rent: Actual rent (if available for validation).

        Returns:
            Validation result dictionary.
        """
        result = {
            "suburb_id": suburb_id,
            "forecast_date": forecast_date.isoformat(),
            "predicted_rent": predicted_rent,
            "confidence_low": confidence_low,
            "confidence_high": confidence_high,
            "actual_rent": actual_rent,
            "validated_at": datetime.now().isoformat(),
        }

        if actual_rent is not None:
            # Calculate validation metrics
            error = actual_rent - predicted_rent
            abs_error = abs(error)
            pct_error = (error / actual_rent * 100) if actual_rent > 0 else 0

            result["error"] = error
            result["absolute_error"] = abs_error
            result["percentage_error"] = pct_error
            result["within_confidence_interval"] = (
                confidence_low <= actual_rent <= confidence_high
            )

        self.forecast_history.append(result)
        return result

    def get_forecast_accuracy_summary(self) -> Dict[str, Any]:
        """
        Get summary statistics for forecast accuracy.

        Returns:
            Summary statistics dictionary.
        """
        validated = [f for f in self.forecast_history if f.get("actual_rent") is not None]

        if not validated:
            return {"message": "No validated forecasts available"}

        errors = [f["error"] for f in validated]
        abs_errors = [f["absolute_error"] for f in validated]
        pct_errors = [f["percentage_error"] for f in validated]

        within_ci = sum(1 for f in validated if f.get("within_confidence_interval", False))
        ci_coverage = within_ci / len(validated)

        return {
            "total_forecasts": len(self.forecast_history),
            "validated_forecasts": len(validated),
            "mean_error": float(np.mean(errors)),
            "mean_absolute_error": float(np.mean(abs_errors)),
            "mean_absolute_percentage_error": float(np.mean(np.abs(pct_errors))),
            "rmse": float(np.sqrt(np.mean([e ** 2 for e in errors]))),
            "confidence_interval_coverage": ci_coverage,
            "expected_coverage": 0.95,
        }
