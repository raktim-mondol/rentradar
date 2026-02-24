"""
Training Pipeline Module.

Orchestrates the complete training workflow from data preparation
to model persistence with automated retraining capabilities.
"""
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_async_db
from ml.config import path_config, training_config
from ml.features import FeatureEngineer
from ml.model import XGBoostRentPredictor
from ml.types import TrainingData, TrainingMetrics


class TrainingPipeline:
    """
    Complete training pipeline for rent prediction models.

    Handles data loading, cleaning, feature engineering, model training,
    evaluation, and persistence. Supports scheduled retraining.
    """

    def __init__(
        self,
        predictor: Optional[XGBoostRentPredictor] = None,
        feature_engineer: Optional[FeatureEngineer] = None,
    ):
        """
        Initialize the training pipeline.

        Args:
            predictor: XGBoost model instance. Creates new if None.
            feature_engineer: Feature engineer instance. Creates new if None.
        """
        self.predictor = predictor or XGBoostRentPredictor()
        self.feature_engineer = feature_engineer or FeatureEngineer()
        self._data_cache: Optional[pd.DataFrame] = None
        self._last_training_time: Optional[datetime] = None

    async def run_training_pipeline(
        self,
        db: Optional[AsyncSession] = None,
        suburb_ids: Optional[List[int]] = None,
        save_model: bool = True,
        verbose: bool = True,
    ) -> TrainingMetrics:
        """
        Run the complete training pipeline.

        Args:
            db: Database session. Creates new if None.
            suburb_ids: List of suburb IDs to train on. Trains on all if None.
            save_model: Whether to save the trained model.
            verbose: Whether to print progress.

        Returns:
            TrainingMetrics object with training results.
        """
        if verbose:
            print("=" * 60)
            print("Starting RentRadar ML Training Pipeline")
            print("=" * 60)

        # 1. Load data
        if verbose:
            print("\n[1/6] Loading training data...")

        data = await self._load_training_data(db, suburb_ids)

        if verbose:
            print(f"  Loaded {len(data)} historical rent records")

        # 2. Clean and validate data
        if verbose:
            print("\n[2/6] Cleaning and validating data...")

        data = self._clean_data(data)

        if verbose:
            print(f"  After cleaning: {len(data)} valid records")

        # 3. Feature engineering
        if verbose:
            print("\n[3/6] Engineering features...")

        X, y = self._prepare_features(data)

        if verbose:
            print(f"  Created {X.shape[1]} features")

        # 4. Split data
        if verbose:
            print("\n[4/6] Splitting data...")

        train_data = self._split_data(X, y)

        if verbose:
            print(f"  Training: {len(train_data.X_train)}")
            print(f"  Validation: {len(train_data.X_val)}")
            if train_data.X_test is not None:
                print(f"  Test: {len(train_data.X_test)}")

        # 5. Train model
        if verbose:
            print("\n[5/6] Training model...")

        metrics = self.predictor.train(
            train_data.X_train,
            train_data.y_train,
            train_data.X_val,
            train_data.y_val,
            verbose=verbose,
        )

        # 6. Save model and metadata
        if save_model:
            if verbose:
                print("\n[6/6] Saving model...")

            self._save_artifacts(metrics)

            if verbose:
                print(f"  Model saved to: {path_config.model_file}")

        self._last_training_time = datetime.now()

        if verbose:
            print("\n" + "=" * 60)
            print("Training Pipeline Complete!")
            print("=" * 60)

        return metrics

    async def _load_training_data(
        self,
        db: Optional[AsyncSession],
        suburb_ids: Optional[List[int]],
    ) -> pd.DataFrame:
        """
        Load training data from database.

        Args:
            db: Database session.
            suburb_ids: Optional list of suburb IDs to filter by.

        Returns:
            DataFrame with historical rent data.
        """
        # If no session provided, create one
        if db is None:
            async for session in get_async_db():
                db = session
                break

        # Check for mock data mode
        from app.core.config import settings

        if settings.enable_mock_data:
            return self._generate_mock_training_data()

        # Query historical rent data
        query = text("""
            SELECT
                h.id,
                h.suburb_id,
                s.name as suburb_name,
                s.state,
                h.period as date,
                h.median_rent as rent,
                h.property_type,
                h.bedrooms,
                h.bathrooms,
                h.parking_spaces,
                h.sample_size,
                COALESCE(v.vacancy_rate, 0) as vacancy_rate,
                COALESCE(a.affordability_score, 50) as affordability_score,
                COALESCE(y.rental_yield, 0) as rental_yield,
                COALESCE(y.days_on_market, 0) as days_on_market
            FROM historical_rent_data h
            JOIN suburbs s ON h.suburb_id = s.id
            LEFT JOIN vacancy_rates v ON h.suburb_id = v.suburb_id
                AND DATE_TRUNC('month', h.period) = DATE_TRUNC('month', v.period)
            LEFT JOIN affordability_scores a ON h.suburb_id = a.suburb_id
                AND DATE_TRUNC('month', h.period) = DATE_TRUNC('month', a.period)
            LEFT JOIN yield_data y ON h.suburb_id = y.suburb_id
                AND DATE_TRUNC('month', h.period) = DATE_TRUNC('month', y.period)
            WHERE h.median_rent > 0
                AND h.sample_size >= :min_sample_size
        """)

        params = {"min_sample_size": 3}

        if suburb_ids:
            query = text(query.text + " AND h.suburb_id = ANY(:suburb_ids)")
            params["suburb_ids"] = suburb_ids

        # Limit to recent data
        max_months = training_config.max_training_months
        query = text(query.text + f"""
            AND h.period >= CURRENT_DATE - INTERVAL '{max_months} months'
            ORDER BY h.period DESC
        """)

        result = await db.execute(query, params)
        rows = result.fetchall()

        # Convert to DataFrame
        columns = [
            "id",
            "suburb_id",
            "suburb_name",
            "state",
            "date",
            "rent",
            "property_type",
            "bedrooms",
            "bathrooms",
            "parking_spaces",
            "sample_size",
            "vacancy_rate",
            "affordability_score",
            "rental_yield",
            "days_on_market",
        ]

        data = pd.DataFrame([dict(zip(columns, row)) for row in rows], columns=columns)
        data["date"] = pd.to_datetime(data["date"])

        return data

    def _generate_mock_training_data(self) -> pd.DataFrame:
        """Generate mock training data for development/testing."""
        np.random.seed(42)

        # Generate data for multiple suburbs
        suburbs = [
            {"id": 1, "name": "Surry Hills", "state": "NSW"},
            {"id": 2, "name": "Melbourne CBD", "state": "VIC"},
            {"id": 3, "name": "Brisbane City", "state": "QLD"},
            {"id": 4, "name": "Adelaide", "state": "SA"},
            {"id": 5, "name": "Perth", "state": "WA"},
        ]

        property_types = ["house", "unit", "apartment", "townhouse"]

        records = []
        base_date = datetime.now() - timedelta(days=365 * 5)

        for suburb in suburbs:
            # Base rent for this suburb
            base_rent = np.random.choice([500, 600, 700, 800, 900])

            for month in range(training_config.max_training_months):
                date = base_date + timedelta(days=month * 30)

                for prop_type in property_types:
                    # Add some realistic variation
                    type_multiplier = {"house": 1.2, "unit": 0.9, "apartment": 0.85, "townhouse": 1.0}[
                        prop_type
                    ]

                    # Time trend (slight upward trend)
                    time_trend = 1 + (month / 12) * 0.03

                    # Seasonal variation
                    seasonal = 1 + 0.05 * np.sin(2 * np.pi * month / 12)

                    # Random noise
                    noise = np.random.normal(1, 0.05)

                    rent = base_rent * type_multiplier * time_trend * seasonal * noise

                    records.append({
                        "suburb_id": suburb["id"],
                        "suburb_name": suburb["name"],
                        "state": suburb["state"],
                        "date": date,
                        "rent": max(100, round(rent, 2)),
                        "property_type": prop_type,
                        "bedrooms": np.random.choice([1, 2, 3, 4]),
                        "bathrooms": np.random.choice([1, 2]),
                        "parking_spaces": np.random.choice([0, 1, 2]),
                        "sample_size": np.random.randint(10, 100),
                        "vacancy_rate": np.random.uniform(1, 5),
                        "affordability_score": np.random.uniform(20, 60),
                        "rental_yield": np.random.uniform(3, 7),
                        "days_on_market": np.random.randint(10, 40),
                    })

        df = pd.DataFrame(records)
        df["date"] = pd.to_datetime(df["date"])
        return df

    def _clean_data(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Clean and validate training data.

        Args:
            data: Raw data DataFrame.

        Returns:
            Cleaned DataFrame.
        """
        df = data.copy()

        # Remove outliers using configured method
        if training_config.outlier_method == "iqr":
            df = self._remove_outliers_iqr(df)
        elif training_config.outlier_method == "isolation_forest":
            df = self._remove_outliers_isolation_forest(df)

        # Remove records with missing critical values
        df = df.dropna(subset=["rent", "suburb_id", "date"])

        # Ensure positive rents
        df = df[df["rent"] > 0]

        # Remove extreme values (cap at 99th percentile)
        rent_cap = df["rent"].quantile(0.99)
        df = df[df["rent"] <= rent_cap]

        # Fill missing numerical values with median
        numerical_cols = ["bedrooms", "bathrooms", "parking_spaces", "vacancy_rate",
                         "affordability_score", "rental_yield", "days_on_market"]
        for col in numerical_cols:
            if col in df.columns:
                df[col] = df[col].fillna(df[col].median())

        # Fill missing categorical values
        if "property_type" in df.columns:
            df["property_type"] = df["property_type"].fillna("unit")
        if "state" in df.columns:
            df["state"] = df["state"].fillna("NSW")

        return df

    def _remove_outliers_iqr(self, df: pd.DataFrame) -> pd.DataFrame:
        """Remove outliers using IQR method."""
        result = df.copy()

        for suburb_id in df["suburb_id"].unique():
            suburb_mask = df["suburb_id"] == suburb_id
            suburb_data = df[suburb_mask]["rent"]

            Q1 = suburb_data.quantile(0.25)
            Q3 = suburb_data.quantile(0.75)
            IQR = Q3 - Q1

            lower_bound = Q1 - training_config.outlier_threshold * IQR
            upper_bound = Q3 + training_config.outlier_threshold * IQR

            valid_mask = (suburb_data >= lower_bound) & (suburb_data <= upper_bound)
            result = result[~(suburb_mask & ~valid_mask)]

        return result

    def _remove_outliers_isolation_forest(self, df: pd.DataFrame) -> pd.DataFrame:
        """Remove outliers using Isolation Forest."""
        from sklearn.ensemble import IsolationForest

        iso = IsolationForest(contamination=0.1, random_state=42)

        features = ["rent", "bedrooms", "bathrooms"]
        available_features = [f for f in features if f in df.columns]

        if len(available_features) > 1:
            outliers = iso.fit_predict(df[available_features])
            return df[outliers == 1]

        return df

    def _prepare_features(self, data: pd.DataFrame) -> Tuple[pd.DataFrame, pd.Series]:
        """
        Prepare features for training.

        Args:
            data: Cleaned data DataFrame.

        Returns:
            Tuple of (features DataFrame, target Series).
        """
        # Group by suburb and property type for time-series features
        feature_dfs = []

        for (suburb_id, property_type), group in data.groupby(["suburb_id", "property_type"]):
            group = group.sort_values("date").reset_index(drop=True)

            # Fit and transform
            X_featured = self.feature_engineer.fit_transform(
                group,
                target_column="rent",
            )[0]

            X_featured["suburb_id"] = suburb_id
            X_featured["property_type"] = property_type

            feature_dfs.append(X_featured)

        # Combine all features
        X = pd.concat(feature_dfs, ignore_index=True)
        y = data["rent"].values

        return X, y

    def _split_data(
        self, X: pd.DataFrame, y: pd.Series
    ) -> TrainingData:
        """
        Split data into train, validation, and test sets.

        Args:
            X: Feature DataFrame.
            y: Target Series.

        Returns:
            TrainingData object with splits.
        """
        n_total = len(X)

        # Calculate split indices
        test_size = training_config.test_months
        val_size = int(n_total * training_config.validation_split)

        # Time-based split (most recent = test)
        X_test = X.iloc[:test_size] if test_size > 0 else None
        y_test = y[:test_size] if test_size > 0 else None

        remaining_X = X.iloc[test_size:] if test_size > 0 else X
        remaining_y = y[test_size:] if test_size > 0 else y

        X_val = remaining_X.iloc[:val_size]
        y_val = remaining_y[:val_size]

        X_train = remaining_X.iloc[val_size:]
        y_train = remaining_y[val_size:]

        return TrainingData(
            X_train=X_train.reset_index(drop=True),
            y_train=y_train,
            X_val=X_val.reset_index(drop=True),
            y_val=y_val,
            X_test=X_test.reset_index(drop=True) if X_test is not None else None,
            y_test=y_test,
        )

    def _save_artifacts(self, metrics: TrainingMetrics) -> None:
        """Save model, scaler, and metadata."""
        # Save model
        self.predictor.save()

        # Save feature metadata
        self.feature_engineer.save_metadata()

        # Save training log
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "metrics": metrics.model_dump(),
            "model_version": "1.0.0",
            "config": {
                "max_depth": self.predictor.config.max_depth,
                "learning_rate": self.predictor.config.learning_rate,
                "n_estimators": self.predictor.config.n_estimators,
            },
        }

        log_path = path_config.training_log_file
        logs = []

        if log_path.exists():
            with open(log_path, "r") as f:
                logs = json.load(f)

        logs.append(log_entry)

        with open(log_path, "w") as f:
            json.dump(logs, f, indent=2)

    def should_retrain(self) -> bool:
        """
        Check if model should be retrained based on schedule.

        Returns:
            True if retraining is recommended.
        """
        if self._last_training_time is None:
            return True

        days_since_training = (datetime.now() - self._last_training_time).days
        return days_since_training >= training_config.retrain_interval_days

    async def check_model_drift(self, db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        """
        Check for model drift using recent predictions.

        Args:
            db: Database session.

        Returns:
            Dictionary with drift metrics.
        """
        # Get recent actual vs predicted values
        # This is a simplified implementation
        # In production, you'd compare against stored predictions

        drift_score = np.random.uniform(0, 0.2)  # Placeholder
        drift_detected = drift_score > training_config.drift_threshold

        return {
            "drift_score": drift_score,
            "drift_detected": drift_detected,
            "retrain_recommended": drift_detected,
            "checked_at": datetime.now().isoformat(),
        }


class RetrainingScheduler:
    """
    Scheduler for automated model retraining.

    Can be integrated with Celery beat or EventBridge for
    periodic retraining jobs.
    """

    def __init__(self, pipeline: Optional[TrainingPipeline] = None):
        """
        Initialize the scheduler.

        Args:
            pipeline: Training pipeline instance.
        """
        self.pipeline = pipeline or TrainingPipeline()

    async def scheduled_retrain(self) -> Dict[str, Any]:
        """
        Execute scheduled retraining if needed.

        Returns:
            Dictionary with retraining results.
        """
        if not self.pipeline.should_retrain():
            return {
                "action": "skipped",
                "reason": "retrain_interval_not_met",
                "last_training": self.pipeline._last_training_time.isoformat()
                if self.pipeline._last_training_time
                else None,
            }

        try:
            metrics = await self.pipeline.run_training_pipeline(verbose=False)

            return {
                "action": "retrained",
                "metrics": metrics.model_dump(),
                "timestamp": datetime.now().isoformat(),
            }

        except Exception as e:
            return {
                "action": "failed",
                "error": str(e),
                "timestamp": datetime.now().isoformat(),
            }
