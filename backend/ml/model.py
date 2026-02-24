"""
XGBoost Rent Predictor Model.

Implements the XGBoost model for rental price prediction with
training, prediction, and serialization capabilities.
"""
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import xgboost as xgb
from sklearn.model_selection import TimeSeriesSplit

from ml.config import model_config, path_config
from ml.types import TrainingMetrics


class XGBoostRentPredictor:
    """
    XGBoost-based rental price predictor.

    Provides interface for training, prediction, and model persistence.
    Handles hyperparameter configuration and model evaluation.
    """

    def __init__(self, config: Optional[model_config.__class__] = None):
        """
        Initialize the predictor.

        Args:
            config: Model configuration. Uses default if None.
        """
        self.config = config or model_config
        self.model: Optional[xgb.XGBRegressor] = None
        self.feature_names: List[str] = []
        self._is_trained = False
        self._training_history: Dict[str, Any] = {}

    def train(
        self,
        X_train: Union[np.ndarray, "pd.DataFrame"],
        y_train: Union[np.ndarray, "pd.Series"],
        X_val: Optional[Union[np.ndarray, "pd.DataFrame"]] = None,
        y_val: Optional[Union[np.ndarray, "pd.Series"]] = None,
        verbose: bool = True,
    ) -> TrainingMetrics:
        """
        Train the XGBoost model.

        Args:
            X_train: Training features.
            y_train: Training target values.
            X_val: Validation features. If None, uses validation_split from config.
            y_val: Validation target values.
            verbose: Whether to print training progress.

        Returns:
            TrainingMetrics object with training results.
        """
        import pandas as pd

        # Convert to numpy arrays if needed
        if isinstance(X_train, pd.DataFrame):
            self.feature_names = list(X_train.columns)
            X_train = X_train.values
        else:
            self.feature_names = [f"feature_{i}" for i in range(X_train.shape[1])]

        if isinstance(y_train, pd.Series):
            y_train = y_train.values

        # Handle validation split
        if X_val is None and self.config.validation_split > 0:
            split_idx = int(len(X_train) * (1 - self.config.validation_split))
            X_val = X_train[split_idx:]
            y_val = y_train[split_idx:]
            X_train = X_train[:split_idx]
            y_train = y_train[:split_idx]

        if X_val is not None and isinstance(X_val, pd.DataFrame):
            X_val = X_val.values
        if y_val is not None and isinstance(y_val, pd.Series):
            y_val = y_val.values

        # Initialize model
        self.model = xgb.XGBRegressor(
            max_depth=self.config.max_depth,
            learning_rate=self.config.learning_rate,
            n_estimators=self.config.n_estimators,
            min_child_weight=self.config.min_child_weight,
            subsample=self.config.subsample,
            colsample_bytree=self.config.colsample_bytree,
            reg_alpha=self.config.reg_alpha,
            reg_lambda=self.config.reg_lambda,
            gamma=self.config.gamma,
            objective=self.config.objective,
            n_jobs=self.config.n_jobs,
            random_state=self.config.random_state,
        )

        # Setup evaluation sets
        eval_set = [(X_train, y_train)]
        if X_val is not None and y_val is not None:
            eval_set.append((X_val, y_val))

        # Train model
        start_time = datetime.now()

        if verbose:
            print(f"Training XGBoost model with {len(X_train)} samples...")
            print(f"Features: {len(self.feature_names)}")

        self.model.fit(
            X_train,
            y_train,
            eval_set=eval_set,
            eval_metric=self.config.eval_metric,
            verbose=verbose,
            early_stopping_rounds=self.config.early_stopping_rounds if X_val is not None else None,
        )

        training_duration = (datetime.now() - start_time).total_seconds()

        # Calculate metrics
        metrics = self._calculate_metrics(
            X_train, y_train, X_val, y_val, training_duration
        )

        self._is_trained = True
        self._training_history = {
            "metrics": metrics.model_dump(),
            "trained_at": datetime.now().isoformat(),
            "feature_names": self.feature_names,
        }

        if verbose:
            print(f"\nTraining completed in {training_duration:.2f} seconds")
            print(f"Training RMSE: ${metrics.train_rmse:.2f}")
            print(f"Validation RMSE: ${metrics.val_rmse:.2f}")
            print(f"Validation R²: {metrics.val_r2:.4f}")

        return metrics

    def _calculate_metrics(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        X_val: Optional[np.ndarray],
        y_val: Optional[np.ndarray],
        training_duration: float,
    ) -> TrainingMetrics:
        """Calculate training metrics."""
        from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

        # Training predictions
        train_pred = self.model.predict(X_train)
        train_rmse = np.sqrt(mean_squared_error(y_train, train_pred))
        train_mae = mean_absolute_error(y_train, train_pred)
        train_r2 = r2_score(y_train, train_pred)
        train_mape = np.mean(np.abs((y_train - train_pred) / y_train)) * 100

        # Validation predictions
        if X_val is not None and y_val is not None:
            val_pred = self.model.predict(X_val)
            val_rmse = np.sqrt(mean_squared_error(y_val, val_pred))
            val_mae = mean_absolute_error(y_val, val_pred)
            val_r2 = r2_score(y_val, val_pred)
            val_mape = np.mean(np.abs((y_val - val_pred) / np.maximum(y_val, 1))) * 100
        else:
            val_rmse = train_rmse
            val_mae = train_mae
            val_r2 = train_r2
            val_mape = train_mape

        # Feature importance
        importance_dict = self.get_feature_importance()

        return TrainingMetrics(
            train_rmse=train_rmse,
            train_mae=train_mae,
            train_r2=train_r2,
            train_mape=train_mape,
            val_rmse=val_rmse,
            val_mae=val_mae,
            val_r2=val_r2,
            val_mape=val_mape,
            n_features=len(self.feature_names),
            n_samples=len(X_train),
            feature_importance=importance_dict,
            training_duration_seconds=training_duration,
            model_version="1.0.0",
        )

    def predict(
        self,
        X: Union[np.ndarray, "pd.DataFrame"],
        return_std: bool = False,
    ) -> Union[np.ndarray, Tuple[np.ndarray, np.ndarray]]:
        """
        Make predictions.

        Args:
            X: Features to predict on.
            return_std: Whether to return prediction standard deviation.

        Returns:
            Predictions, optionally with standard deviations.

        Raises:
            ValueError: If model is not trained.
        """
        if not self._is_trained or self.model is None:
            raise ValueError("Model must be trained before prediction.")

        import pandas as pd

        if isinstance(X, pd.DataFrame):
            # Ensure feature order matches training
            X = X[self.feature_names]
            X = X.values

        predictions = self.model.predict(X)

        if return_std:
            # Use XGBoost's leaf-based variance estimation
            # This is a simplified approach
            leaf_indices = self.model.predict(X, pred_leaf=True)
            std = self._estimate_prediction_std(leaf_indices)
            return predictions, std

        return predictions

    def _estimate_prediction_std(self, leaf_indices: np.ndarray) -> np.ndarray:
        """
        Estimate prediction standard deviation from leaf indices.

        Uses the variance of training values that fell into each leaf.
        """
        # This is a simplified implementation
        # In practice, you'd store training statistics per leaf
        # For now, return a heuristic based on prediction magnitude
        predictions = self.model.predict(leaf_indices)
        return predictions * 0.1  # 10% of prediction as std

    def predict_with_interval(
        self,
        X: Union[np.ndarray, "pd.DataFrame"],
        confidence_level: float = 0.95,
        n_samples: int = 100,
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Make predictions with confidence intervals using bootstrapping.

        Args:
            X: Features to predict on.
            confidence_level: Confidence level for interval (0-1).
            n_samples: Number of bootstrap samples.

        Returns:
            Tuple of (predictions, lower_bound, upper_bound).
        """
        if not self._is_trained or self.model is None:
            raise ValueError("Model must be trained before prediction.")

        import pandas as pd

        if isinstance(X, pd.DataFrame):
            X = X[self.feature_names].values

        # Get base predictions
        base_pred = self.model.predict(X)

        # Bootstrap for confidence intervals
        bootstrap_preds = []
        for _ in range(n_samples):
            # Sample trees with replacement
            tree_indices = np.random.choice(
                self.model.n_estimators,
                size=self.model.n_estimators,
                replace=True,
            )
            # Average predictions from sampled trees
            sample_pred = np.zeros(len(X))
            for tree_idx in tree_indices:
                sample_pred += self.model.predict(X, iteration_range=(tree_idx, tree_idx + 1))
            bootstrap_preds.append(sample_pred / len(tree_indices))

        bootstrap_preds = np.array(bootstrap_preds)

        # Calculate confidence intervals
        alpha = 1 - confidence_level
        lower = np.percentile(bootstrap_preds, alpha / 2 * 100, axis=0)
        upper = np.percentile(bootstrap_preds, (1 - alpha / 2) * 100, axis=0)

        return base_pred, lower, upper

    def cross_validate(
        self,
        X: Union[np.ndarray, "pd.DataFrame"],
        y: Union[np.ndarray, "pd.Series"],
        n_folds: Optional[int] = None,
    ) -> Dict[str, List[float]]:
        """
        Perform time series cross-validation.

        Args:
            X: Features.
            y: Target values.
            n_folds: Number of CV folds. Uses config default if None.

        Returns:
            Dictionary with metric lists for each fold.
        """
        import pandas as pd

        n_folds = n_folds or self.config.cv_folds

        if isinstance(X, pd.DataFrame):
            X = X.values
        if isinstance(y, pd.Series):
            y = y.values

        if self.config.time_series_cv:
            cv = TimeSeriesSplit(n_splits=n_folds)
        else:
            from sklearn.model_selection import KFold

            cv = KFold(n_splits=n_folds, shuffle=True, random_state=self.config.random_state)

        cv_results = {
            "train_rmse": [],
            "val_rmse": [],
            "train_mae": [],
            "val_mae": [],
            "train_r2": [],
            "val_r2": [],
        }

        for fold, (train_idx, val_idx) in enumerate(cv.split(X)):
            X_train_fold = X[train_idx]
            X_val_fold = X[val_idx]
            y_train_fold = y[train_idx]
            y_val_fold = y[val_idx]

            # Clone model for this fold
            fold_model = xgb.XGBRegressor(
                max_depth=self.config.max_depth,
                learning_rate=self.config.learning_rate,
                n_estimators=self.config.n_estimators,
                min_child_weight=self.config.min_child_weight,
                subsample=self.config.subsample,
                colsample_bytree=self.config.colsample_bytree,
                reg_alpha=self.config.reg_alpha,
                reg_lambda=self.config.reg_lambda,
                gamma=self.config.gamma,
                objective=self.config.objective,
                n_jobs=self.config.n_jobs,
                random_state=self.config.random_state + fold,
            )

            fold_model.fit(
                X_train_fold,
                y_train_fold,
                eval_set=[(X_val_fold, y_val_fold)],
                eval_metric=self.config.eval_metric,
                verbose=False,
                early_stopping_rounds=self.config.early_stopping_rounds,
            )

            # Calculate metrics
            train_pred = fold_model.predict(X_train_fold)
            val_pred = fold_model.predict(X_val_fold)

            from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

            cv_results["train_rmse"].append(np.sqrt(mean_squared_error(y_train_fold, train_pred)))
            cv_results["val_rmse"].append(np.sqrt(mean_squared_error(y_val_fold, val_pred)))
            cv_results["train_mae"].append(mean_absolute_error(y_train_fold, train_pred))
            cv_results["val_mae"].append(mean_absolute_error(y_val_fold, val_pred))
            cv_results["train_r2"].append(r2_score(y_train_fold, train_pred))
            cv_results["val_r2"].append(r2_score(y_val_fold, val_pred))

        # Print summary
        print(f"\nCross-validation results ({n_folds} folds):")
        print(f"  Val RMSE: {np.mean(cv_results['val_rmse']):.2f} ± {np.std(cv_results['val_rmse']):.2f}")
        print(f"  Val MAE: {np.mean(cv_results['val_mae']):.2f} ± {np.std(cv_results['val_mae']):.2f}")
        print(f"  Val R²: {np.mean(cv_results['val_r2']):.4f} ± {np.std(cv_results['val_r2']):.4f}")

        return cv_results

    def get_feature_importance(self, top_n: Optional[int] = None) -> Dict[str, float]:
        """
        Get feature importance scores.

        Args:
            top_n: Number of top features to return. Returns all if None.

        Returns:
            Dictionary of feature names and importance scores.
        """
        if not self._is_trained or self.model is None:
            raise ValueError("Model must be trained first.")

        importance = self.model.feature_importances_
        importance_dict = dict(zip(self.feature_names, importance))

        # Sort by importance
        importance_dict = dict(sorted(importance_dict.items(), key=lambda x: x[1], reverse=True))

        if top_n:
            importance_dict = dict(list(importance_dict.items())[:top_n])

        return importance_dict

    def save(self, path: Optional[str] = None) -> None:
        """
        Save model to disk.

        Args:
            path: Path to save model. Uses default if None.

        Raises:
            ValueError: If model is not trained.
        """
        if not self._is_trained or self.model is None:
            raise ValueError("Model must be trained before saving.")

        save_path = path or str(path_config.model_file)
        save_path = Path(save_path)
        save_path.parent.mkdir(parents=True, exist_ok=True)

        self.model.save_model(save_path)

        # Save additional metadata
        metadata = {
            "feature_names": self.feature_names,
            "config": {
                "max_depth": self.config.max_depth,
                "learning_rate": self.config.learning_rate,
                "n_estimators": self.config.n_estimators,
                "min_child_weight": self.config.min_child_weight,
                "subsample": self.config.subsample,
                "colsample_bytree": self.config.colsample_bytree,
                "reg_alpha": self.config.reg_alpha,
                "reg_lambda": self.config.reg_lambda,
                "gamma": self.config.gamma,
            },
            "training_history": self._training_history,
            "saved_at": datetime.now().isoformat(),
        }

        metadata_path = save_path.parent / f"{save_path.stem}_metadata.json"
        with open(metadata_path, "w") as f:
            json.dump(metadata, f, indent=2)

    def load(self, path: Optional[str] = None) -> None:
        """
        Load model from disk.

        Args:
            path: Path to load model from. Uses default if None.
        """
        load_path = path or str(path_config.model_file)
        load_path = Path(load_path)

        self.model = xgb.XGBRegressor()
        self.model.load_model(load_path)

        # Load metadata
        metadata_path = load_path.parent / f"{load_path.stem}_metadata.json"
        if metadata_path.exists():
            with open(metadata_path, "r") as f:
                metadata = json.load(f)
            self.feature_names = metadata.get("feature_names", [])
            self._training_history = metadata.get("training_history", {})

        self._is_trained = True

    def is_trained(self) -> bool:
        """Check if model is trained."""
        return self._is_trained

    @property
    def n_features(self) -> int:
        """Number of features in the model."""
        return len(self.feature_names)

    @property
    def n_estimators(self) -> int:
        """Number of trees in the model."""
        if self.model is None:
            return 0
        return getattr(self.model, "n_estimators", 0) or getattr(self.model, "best_ntree_limit", 0)
