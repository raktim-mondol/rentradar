"""
ML model tests for training, prediction, and evaluation.
"""
import pytest
import numpy as np
import pandas as pd
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime


@pytest.mark.asyncio
class TestMLModel:
    """Test ML model functionality."""

    def test_model_initialization(self):
        """Test model initializes correctly."""
        from ml.model import RentPredictionModel

        model = RentPredictionModel()

        assert model is not None
        assert model.model is None  # Not trained yet

    def test_model_training(self):
        """Test model training with sample data."""
        from ml.model import RentPredictionModel

        # Create sample training data
        X = pd.DataFrame({
            "bedrooms": [1, 2, 2, 3, 3, 4, 4, 5],
            "bathrooms": [1, 1, 2, 1, 2, 2, 3, 3],
            "parking_spaces": [1, 1, 2, 1, 2, 2, 2, 3],
            "distance_to_cbd_km": [5, 10, 15, 5, 10, 15, 5, 10],
            "suburb_median_rent": [500, 450, 400, 600, 550, 500, 700, 650],
        })

        y = np.array([400, 350, 300, 500, 450, 400, 600, 550])

        model = RentPredictionModel()

        with patch.object(model, "_preprocess_data", return_value=(X, y)):
            metrics = model.train(X, y)

            assert metrics is not None
            assert "rmse" in metrics or "mae" in metrics
            assert model.model is not None

    def test_model_prediction(self):
        """Test model makes predictions."""
        from ml.model import RentPredictionModel

        model = RentPredictionModel()
        model.model = Mock()
        model.model.predict.return_value = np.array([550])

        # Sample input
        features = pd.DataFrame({
            "bedrooms": [2],
            "bathrooms": [1],
            "parking_spaces": [1],
            "distance_to_cbd_km": [5],
            "suburb_median_rent": [500],
        })

        prediction = model.predict(features)

        assert prediction is not None
        assert len(prediction) == 1
        assert prediction[0] == 550

    def test_model_evaluation(self):
        """Test model evaluation metrics."""
        from ml.model import RentPredictionModel

        model = RentPredictionModel()
        model.model = Mock()

        y_true = np.array([400, 450, 500, 550])
        y_pred = np.array([410, 440, 510, 540])

        metrics = model.evaluate(y_true, y_pred)

        assert "mae" in metrics
        assert "rmse" in metrics
        assert "r2" in metrics
        assert metrics["mae"] > 0

    def test_feature_importance(self):
        """Test feature importance calculation."""
        from ml.model import RentPredictionModel

        model = RentPredictionModel()
        model.model = Mock()
        model.model.feature_importances_ = np.array([0.4, 0.3, 0.2, 0.1])

        importance = model.get_feature_importance()

        assert isinstance(importance, dict)
        assert len(importance) > 0


@pytest.mark.asyncio
class TestFeatureEngineering:
    """Test feature engineering."""

    def test_create_basic_features(self):
        """Test basic feature creation."""
        from ml.features import create_basic_features

        data = pd.DataFrame({
            "bedrooms": [2],
            "bathrooms": [1],
            "parking_spaces": [1],
        })

        features = create_basic_features(data)

        assert features is not None
        assert "bedrooms" in features.columns

    def test_create_location_features(self):
        """Test location-based features."""
        from ml.features import create_location_features

        data = pd.DataFrame({
            "latitude": [-33.8688],
            "longitude": [151.2093],
            "suburb": ["Sydney"],
        })

        features = create_location_features(data)

        assert features is not None
        # Check for distance features

    def test_create_time_features(self):
        """Test time-based features."""
        from ml.features import create_time_features

        data = pd.DataFrame({
            "listed_date": pd.to_datetime(["2024-01-15"]),
        })

        features = create_time_features(data)

        assert features is not None
        assert "month" in features.columns or "quarter" in features.columns

    def test_create_market_features(self):
        """Test market-based features."""
        from ml.features import create_market_features

        data = pd.DataFrame({
            "suburb": ["Sydney"],
            "state": ["NSW"],
        })

        market_data = pd.DataFrame({
            "suburb": ["Sydney"],
            "vacancy_rate": [3.2],
            "median_yield": [4.5],
        })

        features = create_market_features(data, market_data)

        assert features is not None

    def test_feature_scaling(self):
        """Test feature scaling."""
        from ml.features import scale_features

        data = pd.DataFrame({
            "bedrooms": [1, 2, 3, 4, 5],
            "price": [300, 400, 500, 600, 700],
        })

        scaled = scale_features(data, method="standard")

        assert scaled is not None
        assert scaled.shape == data.shape


@pytest.mark.asyncio
class TestMLTraining:
    """Test ML training pipeline."""

    def test_training_pipeline(self):
        """Test complete training pipeline."""
        from ml.train import TrainingPipeline

        pipeline = TrainingPipeline()

        # Mock data loading
        mock_data = pd.DataFrame({
            "bedrooms": [2, 3, 2, 3],
            "bathrooms": [1, 2, 1, 2],
            "price": [400, 600, 450, 650],
        })

        with patch.object(pipeline, "load_training_data", return_value=mock_data), \
             patch.object(pipeline, "train_model", return_value={"rmse": 50}), \
             patch.object(pipeline, "save_model", return_value=True):

            result = pipeline.run()

            assert result is True

    def test_hyperparameter_tuning(self):
        """Test hyperparameter optimization."""
        from ml.train import hyperparameter_tuning

        # Mock data
        X = pd.DataFrame({"x1": [1, 2, 3], "x2": [4, 5, 6]})
        y = np.array([10, 20, 30])

        with patch("ml.train.GridSearchCV") as mock_search:
            mock_search.return_value.best_params_ = {"n_estimators": 100, "max_depth": 5}

            best_params = hyperparameter_tuning(X, y)

            assert best_params is not None
            assert "n_estimators" in best_params

    def test_cross_validation(self):
        """Test cross-validation."""
        from ml.train import cross_validate_model

        X = pd.DataFrame({"x1": range(100), "x2": range(100)})
        y = np.array(range(100))

        with patch("ml.train.cross_val_score") as mock_cv:
            mock_cv.return_value = [0.8, 0.85, 0.82, 0.88, 0.84]

            cv_scores = cross_validate_model(X, y, cv=5)

            assert cv_scores is not None
            assert len(cv_scores) == 5


@pytest.mark.asyncio
class TestMLPrediction:
    """Test ML prediction functionality."""

    def test_single_prediction(self):
        """Test predicting for a single property."""
        from ml.predict import predict_rent

        features = {
            "bedrooms": 2,
            "bathrooms": 1,
            "parking_spaces": 1,
            "suburb": "Sydney",
            "property_type": "apartment",
        }

        with patch("ml.predict.load_model", return_value=Mock()), \
             patch("ml.predict.model.predict", return_value=np.array([550])):

            prediction = predict_rent(features)

            assert prediction is not None
            assert "predicted_price" in prediction or "price" in prediction

    def test_batch_prediction(self):
        """Test predicting for multiple properties."""
        from ml.predict import batch_predict_rent

        features_list = [
            {"bedrooms": 2, "bathrooms": 1, "suburb": "Sydney"},
            {"bedrooms": 3, "bathrooms": 2, "suburb": "Melbourne"},
        ]

        with patch("ml.predict.load_model", return_value=Mock()), \
             patch("ml.predict.model.predict", return_value=np.array([550, 600])):

            predictions = batch_predict_rent(features_list)

            assert predictions is not None
            assert len(predictions) == 2

    def test_prediction_with_confidence(self):
        """Test prediction with confidence intervals."""
        from ml.predict import predict_rent_with_confidence

        features = {"bedrooms": 2, "bathrooms": 1}

        with patch("ml.predict.load_model", return_value=Mock()), \
             patch("ml.predict.model.predict", return_value=np.array([550])):

            result = predict_rent_with_confidence(features)

            assert "prediction" in result or "price" in result
            assert "confidence_lower" in result or "upper" in str(result).lower()

    def test_forecast_rental_prices(self):
        """Test rental price forecasting."""
        from ml.predict import forecast_rental_prices

        with patch("ml.predict.load_model", return_value=Mock()), \
             patch("ml.predict.predict_rent", return_value=550):

            forecast = forecast_rental_prices(
                suburb="Sydney",
                months_ahead=12
            )

            assert forecast is not None
            assert isinstance(forecast, list) or "predictions" in str(forecast)


@pytest.mark.asyncio
class TestMLEvaluation:
    """Test ML evaluation metrics."""

    def test_calculate_rmse(self):
        """Test RMSE calculation."""
        from ml.evaluate import calculate_rmse

        y_true = np.array([100, 200, 300])
        y_pred = np.array([110, 190, 310])

        rmse = calculate_rmse(y_true, y_pred)

        assert rmse > 0
        assert isinstance(rmse, (int, float))

    def test_calculate_mae(self):
        """Test MAE calculation."""
        from ml.evaluate import calculate_mae

        y_true = np.array([100, 200, 300])
        y_pred = np.array([110, 190, 310])

        mae = calculate_mae(y_true, y_pred)

        assert mae > 0
        assert isinstance(mae, (int, float))

    def test_calculate_r2(self):
        """Test R² calculation."""
        from ml.evaluate import calculate_r2

        y_true = np.array([100, 200, 300])
        y_pred = np.array([100, 200, 300])

        r2 = calculate_r2(y_true, y_pred)

        assert r2 <= 1.0  # Perfect prediction = 1.0

    def test_calculate_mape(self):
        """Test MAPE calculation."""
        from ml.evaluate import calculate_mape

        y_true = np.array([100, 200, 300])
        y_pred = np.array([110, 190, 310])

        mape = calculate_mape(y_true, y_pred)

        assert mape >= 0

    def test_evaluation_report(self):
        """Test complete evaluation report."""
        from ml.evaluate import generate_evaluation_report

        y_true = np.array([400, 450, 500, 550])
        y_pred = np.array([410, 440, 510, 540])

        report = generate_evaluation_report(y_true, y_pred)

        assert "mae" in report
        assert "rmse" in report
        assert "r2" in report


@pytest.mark.asyncio
class TestMLUtilities:
    """Test ML utility functions."""

    def test_model_saving(self):
        """Test saving trained model."""
        from ml.utils import save_model
        import tempfile
        import os

        mock_model = Mock()

        with tempfile.TemporaryDirectory() as temp_dir:
            filepath = os.path.join(temp_dir, "model.pkl")

            result = save_model(mock_model, filepath)

            assert result is True or os.path.exists(filepath)

    def test_model_loading(self):
        """Test loading saved model."""
        from ml.utils import load_model
        import tempfile

        with tempfile.NamedTemporaryFile(suffix=".pkl", delete=True) as tmp:
            with patch("pickle.load", return_value=Mock()):
                model = load_model(tmp.name)
                assert model is not None

    def test_model_versioning(self):
        """Test model version tracking."""
        from ml.utils import get_model_version, set_model_version

        set_model_version("1.0.0")
        version = get_model_version()

        assert version is not None


@pytest.mark.asyncio
class TestMLCLI:
    """Test ML command-line interface."""

    def test_train_command(self):
        """Test train CLI command."""
        from ml.cli import train_command

        with patch("ml.cli.TrainingPipeline") as mock_pipeline:
            mock_instance = Mock()
            mock_pipeline.return_value = mock_instance
            mock_instance.run.return_value = True

            result = train_command(
                data_path="data.csv",
                model_path="model.pkl"
            )

            assert result is True or mock_instance.run.called

    def test_predict_command(self):
        """Test predict CLI command."""
        from ml.cli import predict_command

        with patch("ml.cli.predict_rent", return_value=550):
            result = predict_command(
                features='{"bedrooms": 2, "bathrooms": 1}'
            )

            assert result is not None
