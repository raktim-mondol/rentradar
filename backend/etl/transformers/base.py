"""
Base Transformer Class.

Abstract base class for all data transformers providing common functionality
for data normalization, cleaning, and transformation.
"""
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional, TypeVar

from etl.monitoring import ETLLogger, ValidationError

T = TypeVar("T")
logger = logging.getLogger(__name__)


@dataclass
class TransformResult:
    """Result of a transformation operation."""

    success: bool
    transformed_count: int = 0
    failed_count: int = 0
    skipped_count: int = 0
    errors: List[str] = None
    warnings: List[str] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.errors is None:
            self.errors = []
        if self.warnings is None:
            self.warnings = []
        if self.metadata is None:
            self.metadata = {}


class BaseTransformer(ABC):
    """
    Abstract base class for data transformers.

    Transformers are responsible for:
    - Normalizing data from different sources into a standard format
    - Cleaning and validating data
    - Enriching data with computed fields
    - Handling missing or invalid values
    """

    def __init__(self, strict_mode: bool = False):
        """
        Initialize transformer.

        Args:
            strict_mode: If True, raise exceptions on transformation errors.
                       If False, log errors and continue.
        """
        self.strict_mode = strict_mode
        self.logger = ETLLogger(f"transformer.{self.__class__.__name__}")

    @abstractmethod
    def transform(self, raw_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Transform a single record.

        Args:
            raw_data: Raw data from source

        Returns:
            Transformed data or None if transformation failed
        """
        pass

    async def transform_batch(
        self,
        raw_batch: List[Dict[str, Any]],
    ) -> TransformResult:
        """
        Transform a batch of records.

        Args:
            raw_batch: List of raw data records

        Returns:
            TransformResult with transformed data
        """
        result = TransformResult(success=True)
        transformed = []

        for i, raw_data in enumerate(raw_batch):
            try:
                transformed_data = self.transform(raw_data)

                if transformed_data:
                    transformed.append(transformed_data)
                    result.transformed_count += 1
                else:
                    result.skipped_count += 1

            except Exception as e:
                result.failed_count += 1
                error_msg = f"Record {i}: {str(e)}"
                result.errors.append(error_msg)

                if self.strict_mode:
                    raise

                self.logger.warning(f"Transform failed: {error_msg}")

        result.metadata["transformed"] = transformed

        if result.failed_count > 0:
            result.success = not self.strict_mode

        return result

    def clean_string(self, value: Any) -> Optional[str]:
        """
        Clean a string value.

        Args:
            value: Value to clean

        Returns:
            Cleaned string or None
        """
        if value is None:
            return None

        if not isinstance(value, str):
            value = str(value)

        return value.strip()

    def clean_int(
        self,
        value: Any,
        default: Optional[int] = None,
        min_value: Optional[int] = None,
        max_value: Optional[int] = None,
    ) -> Optional[int]:
        """
        Clean and validate an integer value.

        Args:
            value: Value to clean
            default: Default value if None
            min_value: Minimum allowed value
            max_value: Maximum allowed value

        Returns:
            Cleaned integer or default
        """
        if value is None:
            return default

        try:
            int_value = int(value)

            if min_value is not None and int_value < min_value:
                self.logger.warning(f"Value {int_value} below minimum {min_value}")
                return min_value

            if max_value is not None and int_value > max_value:
                self.logger.warning(f"Value {int_value} above maximum {max_value}")
                return max_value

            return int_value

        except (ValueError, TypeError):
            return default

    def clean_float(
        self,
        value: Any,
        default: Optional[float] = None,
        min_value: Optional[float] = None,
        max_value: Optional[float] = None,
        decimals: int = 2,
    ) -> Optional[float]:
        """
        Clean and validate a float value.

        Args:
            value: Value to clean
            default: Default value if None
            min_value: Minimum allowed value
            max_value: Maximum allowed value
            decimals: Number of decimal places to round to

        Returns:
            Cleaned float or default
        """
        if value is None:
            return default

        try:
            float_value = float(value)

            if min_value is not None and float_value < min_value:
                return min_value

            if max_value is not None and float_value > max_value:
                return max_value

            return round(float_value, decimals)

        except (ValueError, TypeError):
            return default

    def clean_bool(self, value: Any) -> bool:
        """
        Clean a boolean value.

        Args:
            value: Value to clean

        Returns:
            Boolean value
        """
        if isinstance(value, bool):
            return value

        if isinstance(value, str):
            return value.lower() in ("true", "yes", "1", "on")

        return bool(value)

    def clean_date(
        self,
        value: Any,
        default: Optional[datetime] = None,
        date_format: Optional[str] = None,
    ) -> Optional[datetime]:
        """
        Clean and parse a date value.

        Args:
            value: Value to clean
            default: Default value if parsing fails
            date_format: Expected date format (optional)

        Returns:
            Parsed datetime or default
        """
        if value is None:
            return default

        if isinstance(value, datetime):
            return value

        if isinstance(value, str):
            from etl.utils.date_utils import parse_australian_date

            parsed = parse_australian_date(value)
            if parsed:
                return parsed

        self.logger.warning(f"Failed to parse date: {value}")
        return default

    def normalize_suburb_name(self, suburb: str) -> str:
        """
        Normalize suburb name.

        Args:
            suburb: Suburb name

        Returns:
            Normalized suburb name
        """
        if not suburb:
            return ""

        suburb = suburb.strip()
        suburb = " ".join(word.capitalize() for word in suburb.split())

        return suburb

    def normalize_state(self, state: str) -> str:
        """
        Normalize state code.

        Args:
            state: State code

        Returns:
            Normalized uppercase state code
        """
        if not state:
            return ""

        return state.strip().upper()

    def normalize_postcode(self, postcode: Any) -> Optional[str]:
        """
        Normalize postcode.

        Args:
            postcode: Postcode value

        Returns:
            Normalized postcode string
        """
        if postcode is None:
            return None

        postcode_str = str(postcode).strip().zfill(4)

        if len(postcode_str) == 4 and postcode_str.isdigit():
            return postcode_str

        return None

    def extract_number(self, text: str) -> Optional[int]:
        """
        Extract first number from text.

        Args:
            text: Text to extract from

        Returns:
            Extracted number or None
        """
        import re

        if not text:
            return None

        match = re.search(r"\d+", str(text))
        return int(match.group()) if match else None

    def extract_price(self, price_text: str) -> Optional[int]:
        """
        Extract price from text.

        Args:
            price_text: Price text (e.g., "$500 per week")

        Returns:
            Extracted price or None
        """
        import re

        if not price_text:
            return None

        # Remove currency symbols
        text = price_text.replace("$", "").replace(",", "")

        # Extract number
        match = re.search(r"(\d+)", text)
        if match:
            price = int(match.group(1))

            # Convert to weekly if specified as monthly
            if "month" in text.lower():
                price = int(price / 4.33)

            return price

        return None

    def safe_get(
        self,
        data: Dict[str, Any],
        *keys,
        default: Any = None,
    ) -> Any:
        """
        Safely get nested value from dictionary.

        Args:
            data: Dictionary to get value from
            *keys: Keys to traverse
            default: Default value if not found

        Returns:
            Value or default
        """
        current = data

        for key in keys:
            if isinstance(current, dict) and key in current:
                current = current[key]
            else:
                return default

        return current

    def merge_metadata(
        self,
        base_data: Dict[str, Any],
        additional_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Merge metadata into base data.

        Args:
            base_data: Base data dictionary
            additional_data: Additional data to merge

        Returns:
            Merged dictionary
        """
        result = base_data.copy()

        if "metadata" not in result:
            result["metadata"] = {}

        result["metadata"].update(additional_data)

        return result
