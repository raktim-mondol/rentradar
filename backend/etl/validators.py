"""
Data Validation Module for ETL Pipeline.

Provides comprehensive validation for incoming data including schema validation,
business rule validation, and data quality checks.
"""
import logging
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import (
    Any,
    Callable,
    Dict,
    Generic,
    List,
    Optional,
    TypeVar,
    Union,
)

from pydantic import BaseModel, ValidationError as PydanticValidationError

from etl.monitoring import ValidationError

logger = logging.getLogger(__name__)

T = TypeVar("T")


class ValidationSeverity(str, Enum):
    """Severity levels for validation issues."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class ValidationIssue:
    """A single validation issue found during validation."""

    field: Optional[str]
    message: str
    severity: ValidationSeverity
    value: Any = None
    code: Optional[str] = None

    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return {
            "field": self.field,
            "message": self.message,
            "severity": self.severity.value,
            "value": str(self.value) if self.value is not None else None,
            "code": self.code,
        }


@dataclass
class ValidationResult:
    """Result of a validation operation."""

    is_valid: bool
    issues: List[ValidationIssue] = field(default_factory=list)
    valid_data: Optional[Dict[str, Any]] = None

    @property
    def errors(self) -> List[ValidationIssue]:
        """Get only error-level issues."""
        return [i for i in self.issues if i.severity in (ValidationSeverity.ERROR, ValidationSeverity.CRITICAL)]

    @property
    def warnings(self) -> List[ValidationIssue]:
        """Get only warning-level issues."""
        return [i for i in self.issues if i.severity == ValidationSeverity.WARNING]

    def add_issue(
        self,
        field: Optional[str],
        message: str,
        severity: ValidationSeverity = ValidationSeverity.ERROR,
        value: Any = None,
        code: Optional[str] = None,
    ) -> None:
        """Add a validation issue."""
        issue = ValidationIssue(
            field=field,
            message=message,
            severity=severity,
            value=value,
            code=code,
        )
        self.issues.append(issue)

        # Update is_valid based on severity
        if severity in (ValidationSeverity.ERROR, ValidationSeverity.CRITICAL):
            self.is_valid = False

    def merge(self, other: "ValidationResult") -> None:
        """Merge another validation result into this one."""
        self.issues.extend(other.issues)
        if not other.is_valid:
            self.is_valid = False

    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return {
            "is_valid": self.is_valid,
            "issue_count": len(self.issues),
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "issues": [i.to_dict() for i in self.issues],
        }


class Validator(ABC, Generic[T]):
    """
    Base class for validators.

    Validators check data against specific rules and return
    ValidationResult objects with any issues found.
    """

    @abstractmethod
    async def validate(self, data: T) -> ValidationResult:
        """
        Validate data and return result.

        Args:
            data: Data to validate

        Returns:
            ValidationResult with any issues found
        """
        pass


class RequiredFieldValidator(Validator[Dict[str, Any]]):
    """Validates that required fields are present and non-empty."""

    def __init__(self, required_fields: List[str]):
        """
        Initialize validator.

        Args:
            required_fields: List of required field names
        """
        self.required_fields = required_fields

    async def validate(self, data: Dict[str, Any]) -> ValidationResult:
        """Validate required fields."""
        result = ValidationResult(is_valid=True)

        for field_name in self.required_fields:
            value = data.get(field_name)

            if value is None:
                result.add_issue(
                    field=field_name,
                    message=f"Required field '{field_name}' is missing",
                    severity=ValidationSeverity.ERROR,
                    code="MISSING_REQUIRED",
                )
            elif isinstance(value, str) and not value.strip():
                result.add_issue(
                    field=field_name,
                    message=f"Required field '{field_name}' is empty",
                    severity=ValidationSeverity.ERROR,
                    code="EMPTY_REQUIRED",
                )

        return result


class TypeValidator(Validator[Dict[str, Any]]):
    """Validates field types."""

    def __init__(
        self,
        field_types: Dict[str, type],
        strict: bool = False,
    ):
        """
        Initialize validator.

        Args:
            field_types: Mapping of field names to expected types
            strict: Whether to use strict type checking
        """
        self.field_types = field_types
        self.strict = strict

    async def validate(self, data: Dict[str, Any]) -> ValidationResult:
        """Validate field types."""
        result = ValidationResult(is_valid=True)

        for field_name, expected_type in self.field_types.items():
            value = data.get(field_name)

            if value is None:
                continue

            if not isinstance(value, expected_type):
                result.add_issue(
                    field=field_name,
                    message=f"Field '{field_name}' should be {expected_type.__name__}, got {type(value).__name__}",
                    severity=ValidationSeverity.ERROR,
                    value=value,
                    code="TYPE_MISMATCH",
                )

        return result


class RangeValidator(Validator[Dict[str, Any]]):
    """Validates numeric fields are within specified ranges."""

    def __init__(
        self,
        field_ranges: Dict[str, tuple],
        inclusive: bool = True,
    ):
        """
        Initialize validator.

        Args:
            field_ranges: Mapping of field names to (min, max) tuples
            inclusive: Whether range bounds are inclusive
        """
        self.field_ranges = field_ranges
        self.inclusive = inclusive

    async def validate(self, data: Dict[str, Any]) -> ValidationResult:
        """Validate ranges."""
        result = ValidationResult(is_valid=True)

        for field_name, (min_val, max_val) in self.field_ranges.items():
            value = data.get(field_name)

            if value is None:
                continue

            if not isinstance(value, (int, float)):
                continue

            is_valid = True
            if self.inclusive:
                is_valid = min_val <= value <= max_val
            else:
                is_valid = min_val < value < max_val

            if not is_valid:
                result.add_issue(
                    field=field_name,
                    message=f"Field '{field_name}' value {value} is outside range [{min_val}, {max_val}]",
                    severity=ValidationSeverity.ERROR,
                    value=value,
                    code="OUT_OF_RANGE",
                )

        return result


class RegexValidator(Validator[Dict[str, Any]]):
    """Validates fields match regex patterns."""

    def __init__(
        self,
        field_patterns: Dict[str, str],
        flags: int = 0,
    ):
        """
        Initialize validator.

        Args:
            field_patterns: Mapping of field names to regex patterns
            flags: Regex flags
        """
        self.field_patterns = {
            k: re.compile(v, flags) for k, v in field_patterns.items()
        }

    async def validate(self, data: Dict[str, Any]) -> ValidationResult:
        """Validate regex patterns."""
        result = ValidationResult(is_valid=True)

        for field_name, pattern in self.field_patterns.items():
            value = data.get(field_name)

            if value is None or not isinstance(value, str):
                continue

            if not pattern.match(value):
                result.add_issue(
                    field=field_name,
                    message=f"Field '{field_name}' does not match required pattern",
                    severity=ValidationSeverity.ERROR,
                    value=value,
                    code="PATTERN_MISMATCH",
                )

        return result


class AustralianPostcodeValidator(Validator[Dict[str, Any]]):
    """Validates Australian postcodes."""

    async def validate(self, data: Dict[str, Any]) -> ValidationResult:
        """Validate postcode format."""
        result = ValidationResult(is_valid=True)
        postcode = data.get("postcode")

        if not postcode:
            return result

        postcode_str = str(postcode).strip()

        # Must be 4 digits
        if not re.match(r"^\d{4}$", postcode_str):
            result.add_issue(
                field="postcode",
                message=f"Invalid Australian postcode format: {postcode}",
                severity=ValidationSeverity.ERROR,
                value=postcode,
                code="INVALID_POSTCODE",
            )
        else:
            # Check valid range (0200-9999, excluding some ranges)
            postcode_int = int(postcode_str)
            if postcode_int < 200 or postcode_int > 9999:
                result.add_issue(
                    field="postcode",
                    message=f"Postcode out of valid range: {postcode}",
                    severity=ValidationSeverity.WARNING,
                    value=postcode,
                    code="POSTCODE_OUT_OF_RANGE",
                )

        return result


class AustralianAddressValidator(Validator[Dict[str, Any]]):
    """Validates Australian address components."""

    VALID_STATES = {"NSW", "VIC", "QLD", "WA", "SA", "TAS", "ACT", "NT"}

    async def validate(self, data: Dict[str, Any]) -> ValidationResult:
        """Validate address components."""
        result = ValidationResult(is_valid=True)

        # Validate state
        state = data.get("state", "")
        if state and state.upper() not in self.VALID_STATES:
            result.add_issue(
                field="state",
                message=f"Invalid Australian state: {state}",
                severity=ValidationSeverity.ERROR,
                value=state,
                code="INVALID_STATE",
            )

        # Validate suburb
        suburb = data.get("suburb", "")
        if suburb and (len(suburb.strip()) < 2 or len(suburb) > 50):
            result.add_issue(
                field="suburb",
                message="Suburb name must be between 2 and 50 characters",
                severity=ValidationSeverity.ERROR,
                value=suburb,
                code="INVALID_SUBURB",
            )

        return result


class CoordinateValidator(Validator[Dict[str, Any]]):
    """Validates geographic coordinates for Australia."""

    # Rough bounding box for Australia
    AU_LAT_MIN = -44.0
    AU_LAT_MAX = -10.0
    AU_LON_MIN = 112.0
    AU_LON_MAX = 154.0

    async def validate(self, data: Dict[str, Any]) -> ValidationResult:
        """Validate coordinates."""
        result = ValidationResult(is_valid=True)

        lat = data.get("latitude")
        lon = data.get("longitude")

        if lat is not None:
            try:
                lat_float = float(lat)
                if not (self.AU_LAT_MIN <= lat_float <= self.AU_LAT_MAX):
                    result.add_issue(
                        field="latitude",
                        message=f"Latitude {lat} is outside Australian bounds",
                        severity=ValidationSeverity.WARNING,
                        value=lat,
                        code="LATITUDE_OUT_OF_BOUNDS",
                    )
            except (ValueError, TypeError):
                result.add_issue(
                    field="latitude",
                    message=f"Invalid latitude value: {lat}",
                    severity=ValidationSeverity.ERROR,
                    value=lat,
                    code="INVALID_LATITUDE",
                )

        if lon is not None:
            try:
                lon_float = float(lon)
                if not (self.AU_LON_MIN <= lon_float <= self.AU_LON_MAX):
                    result.add_issue(
                        field="longitude",
                        message=f"Longitude {lon} is outside Australian bounds",
                        severity=ValidationSeverity.WARNING,
                        value=lon,
                        code="LONGITUDE_OUT_OF_BOUNDS",
                    )
            except (ValueError, TypeError):
                result.add_issue(
                    field="longitude",
                    message=f"Invalid longitude value: {lon}",
                    severity=ValidationSeverity.ERROR,
                    value=lon,
                    code="INVALID_LONGITUDE",
                )

        return result


class PriceValidator(Validator[Dict[str, Any]]):
    """Validates price values for rental listings."""

    def __init__(
        self,
        min_price: int = 50,  # $50/week minimum
        max_price: int = 100000,  # $100,000/week maximum (sanity check)
    ):
        """
        Initialize validator.

        Args:
            min_price: Minimum valid weekly rent
            max_price: Maximum valid weekly rent
        """
        self.min_price = min_price
        self.max_price = max_price

    async def validate(self, data: Dict[str, Any]) -> ValidationResult:
        """Validate price."""
        result = ValidationResult(is_valid=True)
        price = data.get("price")

        if price is None:
            return result

        try:
            price_int = int(price)

            if price_int < self.min_price:
                result.add_issue(
                    field="price",
                    message=f"Price ${price_int}/week is below minimum ${self.min_price}/week",
                    severity=ValidationSeverity.WARNING,
                    value=price,
                    code="PRICE_TOO_LOW",
                )
            elif price_int > self.max_price:
                result.add_issue(
                    field="price",
                    message=f"Price ${price_int}/week exceeds maximum ${self.max_price}/week",
                    severity=ValidationSeverity.WARNING,
                    value=price,
                    code="PRICE_TOO_HIGH",
                )

        except (ValueError, TypeError):
            result.add_issue(
                field="price",
                message=f"Invalid price value: {price}",
                severity=ValidationSeverity.ERROR,
                value=price,
                code="INVALID_PRICE",
            )

        return result


class PropertyListingValidator(Validator[Dict[str, Any]]):
    """Comprehensive validator for property listings."""

    VALID_PROPERTY_TYPES = {
        "house",
        "apartment",
        "townhouse",
        "studio",
        "unit",
        "villa",
        "duplex",
        "terrace",
        "semi_detached",
        "land",
        "rural",
        "commercial",
        "other",
    }

    def __init__(self, strict: bool = False):
        """
        Initialize validator.

        Args:
            strict: Whether to use strict validation mode
        """
        self.strict = strict

        # Compose validators
        self.required_validator = RequiredFieldValidator(
            required_fields=["address_line1", "suburb", "state", "postcode"]
        )
        self.address_validator = AustralianAddressValidator()
        self.postcode_validator = AustralianPostcodeValidator()
        self.coordinate_validator = CoordinateValidator()
        self.price_validator = PriceValidator()

    async def validate(self, data: Dict[str, Any]) -> ValidationResult:
        """Validate property listing."""
        result = ValidationResult(is_valid=True)

        # Run all validators
        validators = [
            self.required_validator,
            self.address_validator,
            self.postcode_validator,
            self.coordinate_validator,
            self.price_validator,
        ]

        for validator in validators:
            sub_result = await validator.validate(data)
            result.merge(sub_result)

        # Validate property type
        property_type = data.get("property_type", "")
        if property_type and property_type.lower() not in self.VALID_PROPERTY_TYPES:
            result.add_issue(
                field="property_type",
                message=f"Unknown property type: {property_type}",
                severity=ValidationSeverity.WARNING,
                value=property_type,
                code="UNKNOWN_PROPERTY_TYPE",
            )

        # Validate bedrooms/bathrooms are non-negative
        for field in ["bedrooms", "bathrooms", "parking_spaces"]:
            value = data.get(field)
            if value is not None and isinstance(value, int) and value < 0:
                result.add_issue(
                    field=field,
                    message=f"{field} cannot be negative: {value}",
                    severity=ValidationSeverity.ERROR,
                    value=value,
                    code="NEGATIVE_VALUE",
                )

        return result


class DataValidator:
    """
    Main data validation coordinator.

    Orchestrates multiple validators and provides high-level
    validation functionality for ETL operations.
    """

    def __init__(
        self,
        quarantine_invalid: bool = True,
        max_errors: int = 100,
    ):
        """
        Initialize validator.

        Args:
            quarantine_invalid: Whether to quarantine invalid records
            max_errors: Maximum errors to record before stopping
        """
        self.quarantine_invalid = quarantine_invalid
        self.max_errors = max_errors

        # Pre-configured validators
        self.listing_validator = PropertyListingValidator()
        self.suburb_validator = AustralianAddressValidator()

    async def validate_record(
        self,
        data: Dict[str, Any],
        record_type: str,
    ) -> ValidationResult:
        """
        Validate a single record.

        Args:
            data: Record data
            record_type: Type of record (listing, suburb, etc.)

        Returns:
            ValidationResult
        """
        validator_map = {
            "listing": self.listing_validator,
            "property": self.listing_validator,
            "suburb": self.suburb_validator,
        }

        validator = validator_map.get(record_type)
        if not validator:
            # Generic validation - just check required fields
            validator = RequiredFieldValidator(required_fields=["id"])

        return await validator.validate(data)

    async def validate_batch(
        self,
        records: List[Dict[str, Any]],
        record_type: str,
    ) -> Dict[str, Any]:
        """
        Validate a batch of records.

        Args:
            records: List of records to validate
            record_type: Type of records

        Returns:
            Dictionary with validation results
        """
        total = len(records)
        valid = []
        invalid = []
        errors = []

        for i, record in enumerate(records):
            if len(errors) >= self.max_errors:
                logger.warning(f"Reached max errors ({self.max_errors}), stopping validation")
                break

            try:
                result = await self.validate_record(record, record_type)

                if result.is_valid:
                    valid.append(record)
                else:
                    invalid.append({
                        "record": record,
                        "issues": [issue.to_dict() for issue in result.issues],
                    })

                    if result.errors:
                        errors.extend(result.errors)

            except Exception as e:
                logger.error(f"Validation error for record {i}: {e}")
                invalid.append({
                    "record": record,
                    "issues": [{"message": f"Validation exception: {str(e)}"}],
                })

        return {
            "total": total,
            "valid_count": len(valid),
            "invalid_count": len(invalid),
            "valid": valid,
            "invalid": invalid,
            "sample_errors": errors[:10],  # First 10 errors
        }

    def create_quarantine_record(
        self,
        record: Dict[str, Any],
        validation_result: ValidationResult,
        source: str,
    ) -> Dict[str, Any]:
        """
        Create a quarantine record for invalid data.

        Args:
            record: Invalid record
            validation_result: Validation result with issues
            source: Data source identifier

        Returns:
            Quarantine record dictionary
        """
        return {
            "source": source,
            "original_data": record,
            "validation_issues": [issue.to_dict() for issue in validation_result.issues],
            "quarantined_at": datetime.now().isoformat(),
        }
