#!/usr/bin/env python3
"""
RentRadar ML CLI - Command-line interface for the ML forecasting engine.

Usage:
    python -m ml.cli train                    # Train a new model
    python -m ml.cli predict <suburb_id>      # Predict for a suburb
    python -m ml.cli evaluate                 # Evaluate model performance
    python -m ml.cli export                   # Export forecasts
    python -m ml.cli retrain                  # Check and retrain if needed
"""
import asyncio
import sys
from datetime import datetime
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from ml import (
    ForecastExporter,
    ModelEvaluator,
    Predictor,
    TrainingPipeline,
    XGBoostRentPredictor,
    feature_config,
    model_config,
    path_config,
    prediction_config,
    training_config,
)
from ml.utils import create_feature_importance_plot


async def cmd_train(args):
    """Train a new model."""
    print("=" * 60)
    print("RentRadar ML - Model Training")
    print("=" * 60)

    pipeline = TrainingPipeline()

    try:
        metrics = await pipeline.run_training_pipeline(
            suburb_ids=getattr(args, "suburb_ids", None),
            save_model=True,
            verbose=True,
        )

        print("\n" + "=" * 60)
        print("Training Summary")
        print("=" * 60)
        print(f"Validation RMSE: ${metrics.val_rmse:.2f}")
        print(f"Validation R²: {metrics.val_r2:.4f}")
        print(f"Training Duration: {metrics.training_duration_seconds:.2f}s")
        print(f"Model saved to: {path_config.model_file}")

        # Create feature importance plot
        if metrics.feature_importance:
            plot_path = create_feature_importance_plot(metrics.feature_importance)
            print(f"Feature importance plot: {plot_path}")

        return 0

    except Exception as e:
        print(f"\nError during training: {e}")
        import traceback

        traceback.print_exc()
        return 1


async def cmd_predict(args):
    """Generate predictions for a suburb."""
    print("=" * 60)
    print("RentRadar ML - Rent Prediction")
    print("=" * 60)

    suburb_id = getattr(args, "suburb_id", 1)
    suburb_name = getattr(args, "suburb_name", "Surry Hills")
    state = getattr(args, "state", "NSW")
    property_type = getattr(args, "property_type", "unit")
    horizon_months = getattr(args, "horizon", 6)

    try:
        predictor = Predictor()

        forecast = await predictor.predict_suburb_forecast(
            suburb_id=suburb_id,
            suburb_name=suburb_name,
            state=state,
            property_type=property_type,
            horizon_months=horizon_months,
        )

        print(f"\nForecast for {suburb_name}, {state} ({property_type})")
        print("-" * 60)
        print(f"Current Median Rent: ${forecast.current_median_rent:.2f}/week")
        print(f"\n{horizon_months}-Month Forecast:")
        print("-" * 60)

        for point in forecast.forecasts:
            change = ((point.predicted_rent - forecast.current_median_rent) /
                     forecast.current_median_rent * 100)
            change_str = f"+{change:.1f}%" if change > 0 else f"{change:.1f}%"

            print(f"  {point.date.strftime('%b %Y')}: "
                  f"${point.predicted_rent:.2f}/week "
                  f"(${point.confidence_low:.2f} - ${point.confidence_high:.2f}) "
                  f"({change_str})")

        print(f"\nData Quality Score: {forecast.data_quality_score:.2f}")
        print(f"\nTop 5 Feature Importance:")
        for feature, importance in list(forecast.feature_importance.items())[:5]:
            print(f"  {feature}: {importance:.4f}")

        return 0

    except Exception as e:
        print(f"\nError during prediction: {e}")
        import traceback

        traceback.print_exc()
        return 1


async def cmd_appraise(args):
    """Generate a property appraisal."""
    print("=" * 60)
    print("RentRadar ML - Property Appraisal")
    print("=" * 60)

    try:
        predictor = Predictor()

        appraisal = await predictor.generate_appraisal(
            suburb_id=getattr(args, "suburb_id", 1),
            suburb_name=getattr(args, "suburb_name", "Surry Hills"),
            state=getattr(args, "state", "NSW"),
            property_type=getattr(args, "property_type", "unit"),
            bedrooms=getattr(args, "bedrooms", 2),
            bathrooms=getattr(args, "bathrooms", 1),
            parking_spaces=getattr(args, "parking", 1),
        )

        print(f"\nAppraisal for {appraisal.bedrooms}bed, "
              f"{appraisal.bathrooms}bath {appraisal.property_type} "
              f"in {appraisal.suburb_name}, {appraisal.state}")
        print("-" * 60)
        print(f"Rent Estimate: ${appraisal.rent_median:.2f}/week")
        print(f"  Range: ${appraisal.rent_low:.2f} - ${appraisal.rent_high:.2f}/week")
        print(f"Confidence: {appraisal.confidence_score:.0%}")
        print(f"Sample Size: {appraisal.sample_size} comparable properties")

        if appraisal.comparables:
            print(f"\nRecent Comparables:")
            for comp in appraisal.comparables[:5]:
                print(f"  {comp['date']}: ${comp['median_rent']:.2f} "
                      f"({comp['bedrooms']}bed, {comp['bathrooms']}bath)")

        return 0

    except Exception as e:
        print(f"\nError during appraisal: {e}")
        import traceback

        traceback.print_exc()
        return 1


async def cmd_evaluate(args):
    """Evaluate model performance."""
    print("=" * 60)
    print("RentRadar ML - Model Evaluation")
    print("=" * 60)

    try:
        # Load model
        predictor = XGBoostRentPredictor()
        predictor.load()

        print(f"Model loaded successfully")
        print(f"Features: {predictor.n_features}")

        # Show feature importance
        importance = predictor.get_feature_importance(top_n=15)

        print("\nFeature Importance:")
        print("-" * 60)
        for feature, score in importance.items():
            print(f"  {feature}: {score:.4f}")

        return 0

    except Exception as e:
        print(f"\nError during evaluation: {e}")
        import traceback

        traceback.print_exc()
        return 1


async def cmd_retrain(args):
    """Check if retraining is needed and execute if so."""
    print("=" * 60)
    print("RentRadar ML - Retrain Check")
    print("=" * 60)

    from ml.train import RetrainingScheduler

    scheduler = RetrainingScheduler()

    # Check if retraining is needed
    if scheduler.pipeline.should_retrain():
        print("Model retraining is due. Starting retraining...")

        result = await scheduler.scheduled_retrain()

        if result["action"] == "retrained":
            print("\nRetraining completed successfully!")
            metrics = result["metrics"]
            print(f"  Validation RMSE: ${metrics['val_rmse']:.2f}")
            print(f"  Validation R²: {metrics['val_r2']:.4f}")
        else:
            print(f"\nRetraining failed: {result.get('error')}")
            return 1
    else:
        print("Model is up to date. No retraining needed.")
        print(f"Last training: {scheduler.pipeline._last_training_time}")

    return 0


async def cmd_config(args):
    """Display current configuration."""
    print("=" * 60)
    print("RentRadar ML - Configuration")
    print("=" * 60)

    print("\nModel Configuration:")
    print("-" * 60)
    print(f"  Max Depth: {model_config.max_depth}")
    print(f"  Learning Rate: {model_config.learning_rate}")
    print(f"  N Estimators: {model_config.n_estimators}")
    print(f"  Early Stopping Rounds: {model_config.early_stopping_rounds}")

    print("\nFeature Configuration:")
    print("-" * 60)
    print(f"  Use Time Features: {feature_config.use_time_features}")
    print(f"  Lag Periods: {feature_config.lag_periods}")
    print(f"  Rolling Windows: {feature_config.rolling_windows}")

    print("\nTraining Configuration:")
    print("-" * 60)
    print(f"  Min Observations: {training_config.min_observations_per_suburb}")
    print(f"  Max Training Months: {training_config.max_training_months}")
    print(f"  Retrain Interval: {training_config.retrain_interval_days} days")

    print("\nPrediction Configuration:")
    print("-" * 60)
    print(f"  Short-term Horizon: {prediction_config.short_term_horizon} months")
    print(f"  Long-term Horizon: {prediction_config.long_term_horizon} months")
    print(f"  Confidence Levels: {prediction_config.confidence_levels}")
    print(f"  Cache TTL: {prediction_config.cache_ttl_hours} hours")

    print("\nPaths:")
    print("-" * 60)
    print(f"  Model File: {path_config.model_file}")
    print(f"  Metrics Dir: {path_config.metrics_dir}")
    print(f"  Data Dir: {path_config.data_dir}")

    return 0


def main():
    """Main CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(
        description="RentRadar ML Forecasting Engine CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Train command
    train_parser = subparsers.add_parser("train", help="Train a new model")
    train_parser.add_argument(
        "--suburb-ids",
        nargs="+",
        type=int,
        help="Specific suburb IDs to train on (default: all)",
    )

    # Predict command
    predict_parser = subparsers.add_parser("predict", help="Generate rent forecast")
    predict_parser.add_argument("suburb_id", type=int, help="Suburb ID")
    predict_parser.add_argument("--suburb-name", default="Unknown", help="Suburb name")
    predict_parser.add_argument("--state", default="NSW", help="State code")
    predict_parser.add_argument("--property-type", default="unit", help="Property type")
    predict_parser.add_argument("--horizon", type=int, default=6, help="Forecast horizon (months)")

    # Appraise command
    appraise_parser = subparsers.add_parser("appraise", help="Generate property appraisal")
    appraise_parser.add_argument("suburb_id", type=int, help="Suburb ID")
    appraise_parser.add_argument("--suburb-name", default="Unknown", help="Suburb name")
    appraise_parser.add_argument("--state", default="NSW", help="State code")
    appraise_parser.add_argument("--property-type", default="unit", help="Property type")
    appraise_parser.add_argument("--bedrooms", type=int, default=2, help="Number of bedrooms")
    appraise_parser.add_argument("--bathrooms", type=int, default=1, help="Number of bathrooms")
    appraise_parser.add_argument("--parking", type=int, default=1, help="Parking spaces")

    # Evaluate command
    subparsers.add_parser("evaluate", help="Evaluate model performance")

    # Retrain command
    subparsers.add_parser("retrain", help="Check and retrain if needed")

    # Config command
    subparsers.add_parser("config", help="Display configuration")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 1

    # Map commands to async functions
    commands = {
        "train": cmd_train,
        "predict": cmd_predict,
        "appraise": cmd_appraise,
        "evaluate": cmd_evaluate,
        "retrain": cmd_retrain,
        "config": cmd_config,
    }

    if args.command in commands:
        return asyncio.run(commands[args.command](args))

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
