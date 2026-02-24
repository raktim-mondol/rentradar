"""
Feature Engineering Module.

Handles transformation of raw rental data into features suitable for
XGBoost model training and prediction.
"""
import json
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.preprocessing import LabelEncoder, StandardScaler

from ml.config import feature_config, path_config
from ml.types import FeatureMetadata


class FeatureEngineer:
    """
    Engineer features for rental price prediction.

    Creates temporal, lag, rolling, and external features from raw data.
    Handles encoding, scaling, and metadata persistence.
    """

    def __init__(self, config: Optional[feature_config.__class__] = None):
        """
        Initialize the feature engineer.

        Args:
            config: Feature configuration. Uses default if None.
        """
        self.config = config or feature_config
        self.scaler: Optional[StandardScaler] = None
        self.label_encoders: Dict[str, LabelEncoder] = {}
        self.feature_metadata: Optional[FeatureMetadata] = None
        self._is_fitted = False

    def fit_transform(
        self, data: pd.DataFrame, target_column: str = "rent"
    ) -> Tuple[pd.DataFrame, pd.Series]:
        """
        Fit transformers and transform data in one step.

        Args:
            data: Input DataFrame with raw features.
            target_column: Name of target column.

        Returns:
            Tuple of (features DataFrame, target Series)
        """
        # Extract target
        y = data[target_column].copy()
        X = data.drop(columns=[target_column])

        # Transform
        X_transformed = self.fit(X, data)

        return X_transformed, y

    def fit(self, X: pd.DataFrame, original_data: Optional[pd.DataFrame] = None) -> pd.DataFrame:
        """
        Fit feature transformers on the data.

        Args:
            X: Feature DataFrame.
            original_data: Original data with target column (for lag features).

        Returns:
            Transformed DataFrame.
        """
        if original_data is None:
            original_data = X.copy()

        # Create all features
        X_featured = self._create_features(X, original_data)

        # Fit and apply scaling
        numerical_cols = self._get_numerical_columns(X_featured)
        if numerical_cols:
            self.scaler = StandardScaler()
            X_featured[numerical_cols] = self.scaler.fit_transform(X_featured[numerical_cols])

        # Fit label encoders
        categorical_cols = self._get_categorical_columns(X_featured)
        for col in categorical_cols:
            if col not in self.label_encoders:
                le = LabelEncoder()
                X_featured[col] = le.fit_transform(X_featured[col].astype(str))
                self.label_encoders[col] = le

        # Build metadata
        self._build_metadata(X_featured)

        self._is_fitted = True
        return X_featured

    def transform(self, X: pd.DataFrame, original_data: Optional[pd.DataFrame] = None) -> pd.DataFrame:
        """
        Transform data using fitted transformers.

        Args:
            X: Feature DataFrame.
            original_data: Original data with target column (for lag features).

        Returns:
            Transformed DataFrame.

        Raises:
            ValueError: If transformer is not fitted.
        """
        if not self._is_fitted:
            raise ValueError("FeatureEngineer must be fitted before transform.")

        if original_data is None:
            original_data = X.copy()

        # Create features
        X_featured = self._create_features(X, original_data)

        # Apply scaling
        numerical_cols = self._get_numerical_columns(X_featured)
        if numerical_cols and self.scaler is not None:
            X_featured[numerical_cols] = self.scaler.transform(X_featured[numerical_cols])

        # Apply label encoding
        categorical_cols = self._get_categorical_columns(X_featured)
        for col in categorical_cols:
            if col in self.label_encoders:
                # Handle unseen categories
                le = self.label_encoders[col]
                unique_values = set(le.classes_)
                X_featured[col] = X_featured[col].apply(
                    lambda x: x if x in unique_values else "unknown"
                )
                # Add unknown class if needed
                if "unknown" not in le.classes_:
                    unique_values.add("unknown")
                    le_classes = list(le.classes_) + ["unknown"]
                    le_mapping = {cls: i for i, cls in enumerate(le_classes)}
                    X_featured[col] = X_featured[col].map(le_mapping)
                else:
                    X_featured[col] = le.transform(X_featured[col].astype(str))

        return X_featured

    def _create_features(self, X: pd.DataFrame, original_data: pd.DataFrame) -> pd.DataFrame:
        """
        Create all feature types from the input data.

        Args:
            X: Feature DataFrame.
            original_data: Original data with target column.

        Returns:
            DataFrame with engineered features.
        """
        df = X.copy()

        # Ensure date column exists
        if "date" not in df.columns and "period" in df.columns:
            df["date"] = pd.to_datetime(df["period"])
        elif "date" not in df.columns:
            df["date"] = pd.to_datetime(df.index)

        df["date"] = pd.to_datetime(df["date"])

        # Temporal features
        if self.config.use_time_features:
            df = self._add_temporal_features(df)

        # Lag features (if we have historical data)
        if "rent" in original_data.columns:
            df = self._add_lag_features(df, original_data)

        # Rolling features
        if self.config.use_rolling_features and "rent" in original_data.columns:
            df = self._add_rolling_features(df, original_data)

        # Property type encoding
        df = self._encode_property_type(df)

        # State encoding
        df = self._encode_state(df)

        # External features (if available)
        df = self._add_external_features(df)

        # Remove non-feature columns
        feature_cols = [c for c in df.columns if not c.startswith("_")]
        return df[feature_cols]

    def _add_temporal_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add temporal/cyclical features."""
        df = df.copy()

        # Basic time features
        df["year"] = df["date"].dt.year
        df["month"] = df["date"].dt.month
        df["quarter"] = df["date"].dt.quarter
        df["week_of_year"] = df["date"].dt.isocalendar().week.astype(int)
        df["day_of_year"] = df["date"].dt.dayofyear

        # Cyclical encoding for periodic features
        for cycle in self.config.time_feature_cycles:
            if cycle == "monthly":
                # Encode month as cyclical (12-month cycle)
                df["month_sin"] = np.sin(2 * np.pi * df["month"] / 12)
                df["month_cos"] = np.cos(2 * np.pi * df["month"] / 12)
            elif cycle == "quarterly":
                # Encode quarter as cyclical (4-quarter cycle)
                df["quarter_sin"] = np.sin(2 * np.pi * df["quarter"] / 4)
                df["quarter_cos"] = np.cos(2 * np.pi * df["quarter"] / 4)

        # Year progress (for seasonal patterns)
        df["year_progress"] = df["day_of_year"] / 365
        df["year_progress_sin"] = np.sin(2 * np.pi * df["year_progress"])
        df["year_progress_cos"] = np.cos(2 * np.pi * df["year_progress"])

        return df

    def _add_lag_features(self, df: pd.DataFrame, original_data: pd.DataFrame) -> pd.DataFrame:
        """Add lag features for rent values."""
        df = df.copy()
        df = df.sort_values("date")

        if "rent" not in original_data.columns:
            return df

        # Create lag features
        for period in self.config.lag_periods:
            df[f"rent_lag_{period}"] = original_data["rent"].shift(period)

        # Calculate rate of change
        if 1 in self.config.lag_periods:
            df["rent_pct_change_1"] = (
                (original_data["rent"] - original_data["rent"].shift(1))
                / original_data["rent"].shift(1)
                * 100
            ).fillna(0)

        return df

    def _add_rolling_features(self, df: pd.DataFrame, original_data: pd.DataFrame) -> pd.DataFrame:
        """Add rolling window features."""
        df = df.copy()
        df = df.sort_values("date")

        if "rent" not in original_data.columns:
            return df

        for window in self.config.rolling_windows:
            # Rolling mean
            df[f"rent_rolling_mean_{window}"] = (
                original_data["rent"].rolling(window=window, min_periods=1).mean()
            )

            # Rolling std
            df[f"rent_rolling_std_{window}"] = (
                original_data["rent"].rolling(window=window, min_periods=1).std().fillna(0)
            )

            # Rolling trend (linear trend coefficient)
            if len(original_data) >= window:
                rolling_trend = []
                for i in range(len(original_data)):
                    start_idx = max(0, i - window + 1)
                    window_data = original_data["rent"].iloc[start_idx : i + 1].values
                    if len(window_data) >= 2:
                        x = np.arange(len(window_data))
                        z = np.polyfit(x, window_data, 1)
                        rolling_trend.append(z[0])
                    else:
                        rolling_trend.append(0)
                df[f"rent_rolling_trend_{window}"] = rolling_trend
            else:
                df[f"rent_rolling_trend_{window}"] = 0

        return df

    def _encode_property_type(self, df: pd.DataFrame) -> pd.DataFrame:
        """Encode property type as categorical."""
        df = df.copy()

        if "property_type" not in df.columns:
            df["property_type"] = "unknown"

        # Normalize property type names
        property_type_mapping = {
            "house": "house",
            "h": "house",
            "unit": "unit",
            "u": "unit",
            "apartment": "apartment",
            "apt": "apartment",
            "townhouse": "townhouse",
            "th": "townhouse",
            "studio": "studio",
        }

        df["property_type"] = (
            df["property_type"].str.lower().map(property_type_mapping).fillna("unknown")
        )

        return df

    def _encode_state(self, df: pd.DataFrame) -> pd.DataFrame:
        """Encode state as categorical."""
        df = df.copy()

        if "state" not in df.columns:
            df["state"] = "NSW"  # Default

        df["state"] = df["state"].str.upper()

        return df

    def _add_external_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add external data features if available."""
        df = df.copy()

        # Vacancy rate features
        if self.config.use_vacancy_rate and "vacancy_rate" in df.columns:
            df["vacancy_rate"] = df["vacancy_rate"].fillna(0)
            df["vacancy_rate_category"] = pd.cut(
                df["vacancy_rate"],
                bins=[-np.inf, 2, 3, 4, np.inf],
                labels=["very_tight", "tight", "balanced", "loose"],
            )
        else:
            df["vacancy_rate"] = 0

        # Affordability score features
        if self.config.use_affordability_score and "affordability_score" in df.columns:
            df["affordability_score"] = df["affordability_score"].fillna(50)
        else:
            df["affordability_score"] = 50

        # Yield data features
        if self.config.use_yield_data and "rental_yield" in df.columns:
            df["rental_yield"] = df["rental_yield"].fillna(0)
        else:
            df["rental_yield"] = 0

        # Days on market features
        if self.config.use_days_on_market and "days_on_market" in df.columns:
            df["days_on_market"] = df["days_on_market"].fillna(0)
        else:
            df["days_on_market"] = 0

        return df

    def _get_numerical_columns(self, df: pd.DataFrame) -> List[str]:
        """Get numerical column names."""
        numerical_types = ["int64", "int32", "float64", "float32", "int", "float"]
        return [
            col
            for col in df.columns
            if str(df[col].dtype) in numerical_types
            and col not in ["suburb_id", "year"]
        ]

    def _get_categorical_columns(self, df: pd.DataFrame) -> List[str]:
        """Get categorical column names."""
        categorical_cols = ["property_type", "state", "vacancy_rate_category"]
        return [col for col in categorical_cols if col in df.columns]

    def _build_metadata(self, X: pd.DataFrame) -> None:
        """Build feature metadata from transformed data."""
        numerical_cols = self._get_numerical_columns(X)
        categorical_cols = self._get_categorical_columns(X)

        temporal_cols = [c for c in X.columns if any(x in c for x in ["month", "quarter", "year"])]
        lag_cols = [c for c in X.columns if "lag" in c]
        rolling_cols = [c for c in X.columns if "rolling" in c]
        external_cols = ["vacancy_rate", "affordability_score", "rental_yield", "days_on_market"]
        external_cols = [c for c in external_cols if c in X.columns]

        # Feature statistics
        feature_means = {}
        feature_stds = {}
        feature_mins = {}
        feature_maxs = {}

        for col in numerical_cols:
            feature_means[col] = float(X[col].mean())
            feature_stds[col] = float(X[col].std())
            feature_mins[col] = float(X[col].min())
            feature_maxs[col] = float(X[col].max())

        # Categorical mappings
        categorical_mappings = {}
        for col, le in self.label_encoders.items():
            categorical_mappings[col] = {
                str(cls): int(idx) for cls, idx in zip(le.classes_, le.transform(le.classes_))
            }

        self.feature_metadata = FeatureMetadata(
            numerical_features=numerical_cols,
            categorical_features=categorical_cols,
            temporal_features=temporal_cols,
            lag_features=lag_cols,
            rolling_features=rolling_cols,
            external_features=external_cols,
            feature_means=feature_means,
            feature_stds=feature_stds,
            feature_mins=feature_mins,
            feature_maxs=feature_maxs,
            categorical_mappings=categorical_mappings,
        )

    def get_feature_names(self) -> List[str]:
        """
        Get the names of all features.

        Returns:
            List of feature names.

        Raises:
            ValueError: If transformer is not fitted.
        """
        if not self._is_fitted or self.feature_metadata is None:
            raise ValueError("FeatureEngineer must be fitted first.")

        all_features = []
        all_features.extend(self.feature_metadata.numerical_features)
        all_features.extend(self.feature_metadata.categorical_features)

        return list(set(all_features))

    def save_metadata(self, path: Optional[str] = None) -> None:
        """
        Save feature metadata to disk.

        Args:
            path: Path to save metadata. Uses default if None.
        """
        if self.feature_metadata is None:
            raise ValueError("No metadata to save.")

        save_path = path or str(path_config.feature_metadata_file)

        metadata_dict = {
            "numerical_features": self.feature_metadata.numerical_features,
            "categorical_features": self.feature_metadata.categorical_features,
            "temporal_features": self.feature_metadata.temporal_features,
            "lag_features": self.feature_metadata.lag_features,
            "rolling_features": self.feature_metadata.rolling_features,
            "external_features": self.feature_metadata.external_features,
            "feature_means": self.feature_metadata.feature_means,
            "feature_stds": self.feature_metadata.feature_stds,
            "feature_mins": self.feature_metadata.feature_mins,
            "feature_maxs": self.feature_metadata.feature_maxs,
            "categorical_mappings": self.feature_metadata.categorical_mappings,
            "model_version": self.feature_metadata.model_version,
            "created_at": self.feature_metadata.created_at.isoformat(),
        }

        with open(save_path, "w") as f:
            json.dump(metadata_dict, f, indent=2)

    def load_metadata(self, path: Optional[str] = None) -> FeatureMetadata:
        """
        Load feature metadata from disk.

        Args:
            path: Path to load metadata from. Uses default if None.

        Returns:
            Loaded feature metadata.
        """
        load_path = path or str(path_config.feature_metadata_file)

        with open(load_path, "r") as f:
            metadata_dict = json.load(f)

        self.feature_metadata = FeatureMetadata(
            numerical_features=metadata_dict["numerical_features"],
            categorical_features=metadata_dict["categorical_features"],
            temporal_features=metadata_dict["temporal_features"],
            lag_features=metadata_dict["lag_features"],
            rolling_features=metadata_dict["rolling_features"],
            external_features=metadata_dict["external_features"],
            feature_means=metadata_dict["feature_means"],
            feature_stds=metadata_dict["feature_stds"],
            feature_mins=metadata_dict["feature_mins"],
            feature_maxs=metadata_dict["feature_maxs"],
            categorical_mappings=metadata_dict["categorical_mappings"],
            model_version=metadata_dict.get("model_version", "1.0.0"),
            created_at=datetime.fromisoformat(metadata_dict["created_at"]),
        )

        self._is_fitted = True
        return self.feature_metadata
