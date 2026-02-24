"""
Input validation utilities.
"""
import re
from typing import Any

from pydantic import validator


def validate_email(email: str) -> bool:
    """
    Validate email address format.

    Args:
        email: Email address to validate

    Returns:
        True if email is valid
    """
    pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    return re.match(pattern, email) is not None


def validate_postcode(postcode: str, state: str | None = None) -> bool:
    """
    Validate Australian postcode.

    Args:
        postcode: Postcode to validate
        state: Optional state for more specific validation

    Returns:
        True if postcode is valid
    """
    if not postcode.isdigit() or len(postcode) != 4:
        return False

    pc = int(postcode)

    # Australian postcode ranges by state
    if state:
        state_ranges = {
            "NSW": (1000, 2599),
            "ACT": (2600, 2919),
            "VIC": (3000, 3999),
            "QLD": (4000, 4999),
            "SA": (5000, 5799),
            "WA": (6000, 6797),
            "TAS": (7000, 7799),
            "NT": (800, 899),
        }

        if state in state_ranges:
            min_pc, max_pc = state_ranges[state]
            return min_pc <= pc <= max_pc

    # General Australian postcode range
    return 800 <= pc <= 7999


def validate_phone(phone: str) -> bool:
    """
    Validate Australian phone number.

    Args:
        phone: Phone number to validate

    Returns:
        True if phone is valid
    """
    # Remove spaces and common separators
    cleaned = re.sub(r"[\s\-\(\)]", "", phone)

    # Australian mobile: 04XX XXX XXX
    if cleaned.startswith("04") and len(cleaned) == 10:
        return True

    # Australian landline: 02/03/07/08 XXXX XXXX
    if cleaned.startswith(("02", "03", "07", "08")) and len(cleaned) == 9:
        return True

    return False


def validate_lat_long(latitude: float, longitude: float) -> bool:
    """
    Validate Australian latitude and longitude coordinates.

    Args:
        latitude: Latitude coordinate
        longitude: Longitude coordinate

    Returns:
        True if coordinates are within Australia
    """
    # Rough bounding box for Australia
    return -43.58 <= latitude <= -9.22 and 112.93 <= longitude <= 153.99


def sanitize_string(input_string: str, max_length: int = 255) -> str:
    """
    Sanitize string input.

    Args:
        input_string: String to sanitize
        max_length: Maximum length

    Returns:
        Sanitized string
    """
    if not input_string:
        return ""

    # Remove extra whitespace
    cleaned = " ".join(input_string.split())

    # Truncate if needed
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length]

    return cleaned


def validate_property_type(property_type: str) -> bool:
    """
    Validate property type.

    Args:
        property_type: Property type to validate

    Returns:
        True if property type is valid
    """
    valid_types = {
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

    return property_type.lower() in valid_types


def validate_state(state: str) -> bool:
    """
    Validate Australian state code.

    Args:
        state: State code to validate

    Returns:
        True if state code is valid
    """
    valid_states = {"NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT"}

    return state.upper() in valid_states
