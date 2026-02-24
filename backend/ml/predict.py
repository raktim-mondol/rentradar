"""
Prediction Module.

Handles inference for single and batch predictions, including
confidence intervals, caching, and result formatting.
"""
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Union

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_async_db
from app.core.config import settings
from ml.config import path_config, prediction_config
from ml.features import FeatureEngineer
from ml.model import XGBoostRentPredictor
from ml.types import (
    AppraisalResult,
    BatchPredictionInput,
    BatchPredictionResult,
    ForecastPoint,
    RentForecast,
)


class Predictor:
    """
    High-level prediction interface for rent forecasting.

    Provides methods for single and batch predictions with automatic
    feature engineering and confidence interval calculation.
    """

    def __init__(
        self,
        predictor: Optional[XGBoostRentPredictor] = None,
        feature_engineer: Optional[FeatureEngineer] = None,
    ):
        """
        Initialize the predictor.

        Args:
            predictor: Trained XGBoost model. Loads from disk if None.
            feature_engineer: Feature engineer instance. Loads from disk if None.
        """
        self.predictor = predictor
        self.feature_engineer = feature_engineer

        if predictor is None:
            self.predictor = XGBoostRentPredictor()
            self._load_model()

        if feature_engineer is None:
            self.feature_engineer = FeatureEngineer()
            self._load_feature_engineer()

    def _load_model(self) -> None:
        """Load trained model from disk."""
        try:
            self.predictor.load()
        except Exception as e:
            raise RuntimeError(f"Failed to load model: {e}. Ensure model is trained first.")

    def _load_feature_engineer(self) -> None:
        """Load feature engineer metadata from disk."""
        try:
            self.feature_engineer.load_metadata()
        except Exception:
            # Feature engineer can work without metadata for new predictions
            pass

    async def predict_suburb_forecast(
        self,
        suburb_id: int,
        suburb_name: str,
        state: str,
        property_type: str = "unit",
        horizon_months: int = 6,
        bedrooms: Optional[int] = None,
        bathrooms: Optional[int] = None,
        use_cache: bool = True,
    ) -> RentForecast:
        """
        Generate a rent forecast for a specific suburb.

        Args:
            suburb_id: Suburb identifier.
            suburb_name: Name of the suburb.
            state: State code (e.g., 'NSW').
            property_type: Property type to forecast for.
            horizon_months: Number of months to forecast.
            bedrooms: Number of bedrooms (optional).
            bathrooms: Number of bathrooms (optional).
            use_cache: Whether to use cached predictions.

        Returns:
            RentForecast with predictions and confidence intervals.
        """
        if use_cache:
            cached = await self._get_cached_forecast(suburb_id, property_type, horizon_months)
            if cached is not None:
                return cached

        # Get historical data for feature context
        async for db in get_async_db():
            historical_data = await self._fetch_historical_data(
                db, suburb_id, property_type
            )
            break

        # Generate forecast dates
        forecast_dates = self._generate_forecast_dates(horizon_months)

        # Get current median rent
        current_rent = await self._get_current_median_rent(suburb_id, property_type)

        # Build feature matrix for prediction
        feature_matrix = self._build_prediction_features(
            suburb_id, suburb_name, state, property_type, bedrooms, bathrooms, historical_data
        )

        # Make predictions with confidence intervals
        forecasts = []

        for forecast_date in forecast_dates:
            # Add temporal features for this specific date
            features = feature_matrix.copy()
            features["date"] = pd.to_datetime(forecast_date)

            # Transform features
            X = self.feature_engineer.transform(features)

            # Get prediction with confidence interval
            pred, lower, upper = self.predictor.predict_with_interval(
                X,
                confidence_level=prediction_config.confidence_levels[0],
                n_samples=prediction_config.prediction_samples,
            )

            forecasts.append(
                ForecastPoint(
                    date=forecast_date,
                    predicted_rent=float(pred[0]),
                    confidence_low=float(lower[0]),
                    confidence_high=float(upper[0]),
                    confidence_level=prediction_config.confidence_levels[0],
                )
            )

        # Get feature importance
        importance = self.predictor.get_feature_importance(top_n=10)

        # Build result
        result = RentForecast(
            suburb_id=suburb_id,
            suburb_name=suburb_name,
            state=state,
            property_type=property_type,
            current_median_rent=current_rent,
            forecast_horizon_months=horizon_months,
            forecasts=forecasts,
            feature_importance=importance,
            data_quality_score=self._calculate_data_quality_score(historical_data),
        )

        # Cache result
        if use_cache and prediction_config.cache_predictions:
            await self._cache_forecast(result)

        return result

    async def predict_batch(
        self, input_data: BatchPredictionInput, use_cache: bool = True
    ) -> BatchPredictionResult:
        """
        Generate predictions for multiple suburbs.

        Args:
            input_data: Batch prediction input.
            use_cache: Whether to use cached predictions.

        Returns:
            BatchPredictionResult with all forecasts.
        """
        results = []
        errors = []

        for prediction_input in input_data.predictions:
            try:
                result = await self.predict_suburb_forecast(
                    suburb_id=prediction_input.suburb_id,
                    suburb_name=prediction_input.suburb_name,
                    state=prediction_input.state,
                    property_type=prediction_input.property_type,
                    horizon_months=prediction_input.horizon_months,
                    bedrooms=prediction_input.bedrooms,
                    bathrooms=prediction_input.bathrooms,
                    use_cache=use_cache,
                )
                results.append(result)

            except Exception as e:
                errors.append({
                    "suburb_id": prediction_input.suburb_id,
                    "suburb_name": prediction_input.suburb_name,
                    "error": str(e),
                })

        # Generate summary
        summary = {
            "total_requested": len(input_data.predictions),
            "successful": len(results),
            "failed": len(errors),
            "errors": errors,
        }

        # Calculate statistics across forecasts
        if results:
            all_rents = []
            for result in results:
                all_rents.extend([f.predicted_rent for f in result.forecasts])

            summary["rent_statistics"] = {
                "min": float(np.min(all_rents)),
                "max": float(np.max(all_rents)),
                "mean": float(np.mean(all_rents)),
                "median": float(np.median(all_rents)),
                "std": float(np.std(all_rents)),
            }

        return BatchPredictionResult(
            results=results,
            summary=summary,
            processed_at=datetime.now(),
        )

    async def generate_appraisal(
        self,
        suburb_id: int,
        suburb_name: str,
        state: str,
        property_type: str,
        bedrooms: int,
        bathrooms: int,
        parking_spaces: int = 0,
    ) -> AppraisalResult:
        """
        Generate a property appraisal with rent estimates.

        Args:
            suburb_id: Suburb identifier.
            suburb_name: Name of the suburb.
            state: State code.
            property_type: Type of property.
            bedrooms: Number of bedrooms.
            bathrooms: Number of bathrooms.
            parking_spaces: Number of parking spaces.

        Returns:
            AppraisalResult with rent estimates.
        """
        # Get comparable properties
        async for db in get_async_db():
            comparables = await self._fetch_comparables(
                db,
                suburb_id,
                property_type,
                bedrooms,
                bathrooms,
            )
            break

        # Calculate base statistics from comparables
        if comparables:
            rents = [c["median_rent"] for c in comparables]
            sample_sizes = [c["sample_size"] for c in comparables]

            # Weight by sample size
            weights = np.array(sample_sizes)
            weighted_rents = np.array(rents)

            rent_median = float(np.average(weighted_rents, weights=weights))
            rent_std = float(np.sqrt(np.average((weighted_rents - rent_median) ** 2, weights=weights)))

            rent_low = max(50, rent_median - rent_std)
            rent_high = rent_median + rent_std

            confidence_score = min(1.0, sum(sample_sizes) / 100)
        else:
            # Fall back to prediction
            forecast = await self.predict_suburb_forecast(
                suburb_id=suburb_id,
                suburb_name=suburb_name,
                state=state,
                property_type=property_type,
                horizon_months=1,
                bedrooms=bedrooms,
                bathrooms=bathrooms,
                use_cache=False,
            )

            current = forecast.current_median_rent
            variance = current * prediction_config.fallback_variance_factor

            rent_low = current - variance
            rent_median = current
            rent_high = current + variance

            confidence_score = 0.5  # Lower confidence for fallback

        return AppraisalResult(
            suburb_id=suburb_id,
            suburb_name=suburb_name,
            state=state,
            property_type=property_type,
            bedrooms=bedrooms,
            bathrooms=bathrooms,
            parking_spaces=parking_spaces,
            rent_low=round(rent_low, 2),
            rent_median=round(rent_median, 2),
            rent_high=round(rent_high, 2),
            confidence_score=round(confidence_score, 3),
            sample_size=len(comparables) if comparables else 0,
            comparables=comparables[:10] if comparables else [],
        )

    def _generate_forecast_dates(self, horizon_months: int) -> List[date]:
        """Generate date sequence for forecast period."""
        today = date.today()
        return [
            (today.replace(day=1) + timedelta(days=32 * i)).replace(day=1)
            for i in range(1, horizon_months + 1)
        ]

    def _build_prediction_features(
        self,
        suburb_id: int,
        suburb_name: str,
        state: str,
        property_type: str,
        bedrooms: Optional[int],
        bathrooms: Optional[int],
        historical_data: Optional[pd.DataFrame],
    ) -> pd.DataFrame:
        """Build feature matrix for prediction."""
        features = {
            "suburb_id": suburb_id,
            "suburb_name": suburb_name,
            "state": state,
            "property_type": property_type,
            "bedrooms": bedrooms or 2,
            "bathrooms": bathrooms or 1,
            "parking_spaces": 1,
        }

        # Add historical context if available
        if historical_data is not None and len(historical_data) > 0:
            latest = historical_data.iloc[0]
            features.update({
                "vacancy_rate": latest.get("vacancy_rate", 3.0),
                "affordability_score": latest.get("affordability_score", 50),
                "rental_yield": latest.get("rental_yield", 4.0),
                "days_on_market": latest.get("days_on_market", 25),
            })
        else:
            features.update({
                "vacancy_rate": 3.0,
                "affordability_score": 50,
                "rental_yield": 4.0,
                "days_on_market": 25,
            })

        return pd.DataFrame([features])

    async def _fetch_historical_data(
        self,
        db: AsyncSession,
        suburb_id: int,
        property_type: str,
        months: int = 24,
    ) -> Optional[pd.DataFrame]:
        """Fetch historical rent data for a suburb."""
        query = text("""
            SELECT
                period as date,
                median_rent as rent,
                vacancy_rate,
                affordability_score,
                rental_yield,
                days_on_market
            FROM historical_rent_data h
            LEFT JOIN vacancy_rates v ON h.suburb_id = v.suburb_id
                AND DATE_TRUNC('month', h.period) = DATE_TRUNC('month', v.period)
            LEFT JOIN affordability_scores a ON h.suburb_id = a.suburb_id
                AND DATE_TRUNC('month', h.period) = DATE_TRUNC('month', a.period)
            LEFT JOIN yield_data y ON h.suburb_id = y.suburb_id
                AND DATE_TRUNC('month', h.period) = DATE_TRUNC('month', y.period)
            WHERE h.suburb_id = :suburb_id
                AND h.property_type = :property_type
                AND h.period >= CURRENT_DATE - INTERVAL ':months months'
            ORDER BY h.period DESC
        """)

        result = await db.execute(
            query,
            {"suburb_id": suburb_id, "property_type": property_type, "months": months},
        )
        rows = result.fetchall()

        if not rows:
            return None

        columns = ["date", "rent", "vacancy_rate", "affordability_score", "rental_yield", "days_on_market"]
        df = pd.DataFrame([dict(zip(columns, row)) for row in rows], columns=columns)
        df["date"] = pd.to_datetime(df["date"])

        return df

    async def _fetch_comparables(
        self,
        db: AsyncSession,
        suburb_id: int,
        property_type: str,
        bedrooms: int,
        bathrooms: int,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """Fetch comparable properties for appraisal."""
        query = text("""
            SELECT
                h.period as date,
                h.median_rent,
                h.sample_size,
                h.bedrooms,
                h.bathrooms
            FROM historical_rent_data h
            WHERE h.suburb_id = :suburb_id
                AND h.property_type = :property_type
                AND h.bedrooms BETWEEN :bedrooms_min AND :bedrooms_max
                AND h.bathrooms BETWEEN :bathrooms_min AND :bathrooms_max
                AND h.period >= CURRENT_DATE - INTERVAL '6 months'
            ORDER BY h.sample_size DESC, h.period DESC
            LIMIT :limit
        """)

        result = await db.execute(
            query,
            {
                "suburb_id": suburb_id,
                "property_type": property_type,
                "bedrooms_min": max(0, bedrooms - 1),
                "bedrooms_max": bedrooms + 1,
                "bathrooms_min": max(0, bathrooms - 1),
                "bathrooms_max": bathrooms + 1,
                "limit": limit,
            },
        )
        rows = result.fetchall()

        return [
            {
                "date": str(row[0]),
                "median_rent": float(row[1]),
                "sample_size": int(row[2]),
                "bedrooms": int(row[3]),
                "bathrooms": int(row[4]),
            }
            for row in rows
        ]

    async def _get_current_median_rent(
        self, suburb_id: int, property_type: str
    ) -> float:
        """Get the current median rent for a suburb and property type."""
        async for db in get_async_db():
            query = text("""
                SELECT median_rent
                FROM historical_rent_data
                WHERE suburb_id = :suburb_id
                    AND property_type = :property_type
                ORDER BY period DESC
                LIMIT 1
            """)
            result = await db.execute(
                query, {"suburb_id": suburb_id, "property_type": property_type}
            )
            row = result.fetchone()
            break

        if row:
            return float(row[0])

        # Return fallback value
        return 500.0

    def _calculate_data_quality_score(self, historical_data: Optional[pd.DataFrame]) -> float:
        """Calculate a data quality score (0-1) based on available historical data."""
        if historical_data is None or len(historical_data) == 0:
            return 0.3  # Low score for no data

        # More data points = higher quality
        n_points = len(historical_data)
        recency_score = min(1.0, n_points / 24)  # Max score at 24 months

        # Check for missing values
        missing_ratio = historical_data.isnull().sum().sum() / (
            len(historical_data) * len(historical_data.columns)
        )
        completeness_score = 1 - missing_ratio

        return round((recency_score + completeness_score) / 2, 2)

    async def _get_cached_forecast(
        self, suburb_id: int, property_type: str, horizon_months: int
    ) -> Optional[RentForecast]:
        """Get cached forecast if available and valid."""
        import json

        cache_key = f"forecast:{suburb_id}:{property_type}:{horizon_months}"

        try:
            import redis

            redis_client = redis.from_url(settings.redis_url)

            cached_data = redis_client.get(cache_key)
            if cached_data:
                data = json.loads(cached_data)
                # Check if cache is still valid
                cached_at = datetime.fromisoformat(data["created_at"])
                age_hours = (datetime.now() - cached_at).total_seconds() / 3600

                if age_hours < prediction_config.cache_ttl_hours:
                    return RentForecast(**data)

        except Exception:
            pass

        return None

    async def _cache_forecast(self, forecast: RentForecast) -> None:
        """Cache a forecast result."""
        import json

        cache_key = f"forecast:{forecast.suburb_id}:{forecast.property_type}:{forecast.forecast_horizon_months}"

        try:
            import redis

            redis_client = redis.from_url(settings.redis_url)
            redis_client.setex(
                cache_key,
                prediction_config.cache_ttl_hours * 3600,
                forecast.model_dump_json(),
            )
        except Exception:
            pass


class ForecastExporter:
    """
    Export forecasts to various formats (CSV, JSON, PDF).
    """

    def __init__(self):
        """Initialize the exporter."""
        pass

    def export_to_json(
        self, forecasts: Union[RentForecast, List[RentForecast]], filepath: str
    ) -> None:
        """
        Export forecasts to JSON file.

        Args:
            forecasts: Single forecast or list of forecasts.
            filepath: Path to save JSON file.
        """
        import json

        if isinstance(forecasts, RentForecast):
            data = forecasts.model_dump()
        else:
            data = [f.model_dump() for f in forecasts]

        with open(filepath, "w") as f:
            json.dump(data, f, indent=2, default=str)

    def export_to_csv(
        self, forecasts: Union[RentForecast, List[RentForecast]], filepath: str
    ) -> None:
        """
        Export forecasts to CSV file.

        Args:
            forecasts: Single forecast or list of forecasts.
            filepath: Path to save CSV file.
        """
        if isinstance(forecasts, RentForecast):
            forecasts = [forecasts]

        rows = []
        for forecast in forecasts:
            for point in forecast.forecasts:
                rows.append({
                    "suburb_id": forecast.suburb_id,
                    "suburb_name": forecast.suburb_name,
                    "state": forecast.state,
                    "property_type": forecast.property_type,
                    "forecast_date": point.date,
                    "predicted_rent": point.predicted_rent,
                    "confidence_low": point.confidence_low,
                    "confidence_high": point.confidence_high,
                    "confidence_level": point.confidence_level,
                })

        df = pd.DataFrame(rows)
        df.to_csv(filepath, index=False)

    def export_forecast_summary(
        self, forecasts: List[RentForecast], filepath: str
    ) -> None:
        """
        Export a summary of multiple forecasts.

        Args:
            forecasts: List of forecasts.
            filepath: Path to save summary file.
        """
        import json

        summary = {
            "generated_at": datetime.now().isoformat(),
            "total_forecasts": len(forecasts),
            "suburbs": [],
        }

        for forecast in forecasts:
            summary["suburbs"].append({
                "suburb_id": forecast.suburb_id,
                "suburb_name": forecast.suburb_name,
                "state": forecast.state,
                "property_type": forecast.property_type,
                "current_rent": forecast.current_median_rent,
                "forecast_3m": forecast.forecasts[2].predicted_rent if len(forecast.forecasts) > 2 else None,
                "forecast_6m": forecast.forecasts[-1].predicted_rent if forecast.forecasts else None,
                "data_quality": forecast.data_quality_score,
            })

        with open(filepath, "w") as f:
            json.dump(summary, f, indent=2)
