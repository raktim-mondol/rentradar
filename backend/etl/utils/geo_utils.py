"""
Geographic utilities for ETL pipeline.

Provides functions for working with Australian locations, coordinates,
and geographic calculations.
"""
import logging
import math
import re
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

# Australian CBD coordinates (major cities)
AUSTRALIAN_CBDS = {
    "sydney": (-33.8688, 151.2093),
    "melbourne": (-37.8136, 144.9631),
    "brisbane": (-27.4698, 153.0251),
    "perth": (-31.9505, 115.8605),
    "adelaide": (-34.9285, 138.6007),
    "canberra": (-35.2809, 149.1300),
    "hobart": (-42.8821, 147.3272),
    "darwin": (-12.4634, 130.8444),
    "gold-coast": (-28.0026, 153.4319),
    "newcastle": (-32.9283, 151.7817),
    "wollongong": (-34.4251, 150.8931),
    "geelong": (-38.1499, 144.3617),
    "sunshine-coast": (-26.6513, 153.0935),
    "central-coast": (-33.4251, 151.3431),
}

# State mapping to closest CBD
STATE_TO_CBD = {
    "NSW": "sydney",
    "VIC": "melbourne",
    "QLD": "brisbane",
    "WA": "perth",
    "SA": "adelaide",
    "TAS": "hobart",
    "ACT": "canberra",
    "NT": "darwin",
}

# Australian postcodes state prefixes
POSTCODE_STATE_MAP = {
    "1": "NSW",
    "2": "NSW",
    "25": "NSW",
    "26": "NSW",
    "27": "NSW",
    "28": "NSW",
    "29": "NSW",
    "3": "VIC",
    "38": "VIC",
    "4": "QLD",
    "5": "SA",
    "6": "WA",
    "7": "TAS",
    "08": "NT",
    "09": "NT",
}


def validate_coordinate(latitude: float, longitude: float) -> bool:
    """
    Validate if coordinates are within Australia bounds.

    Args:
        latitude: Latitude value
        longitude: Longitude value

    Returns:
        True if valid Australian coordinates
    """
    # Rough bounding box for Australia
    # Latitude: -44 to -10
    # Longitude: 112 to 154
    return -44 <= latitude <= -10 and 112 <= longitude <= 154


def parse_coordinate(coord_str: str) -> Optional[Tuple[float, float]]:
    """
    Parse a coordinate string into (lat, lon) tuple.

    Handles various formats:
    - "-33.8688,151.2093"
    - "-33.8688, 151.2093"
    - "[-33.8688, 151.2093]"
    - {"lat": -33.8688, "lon": 151.2093}

    Args:
        coord_str: Coordinate string to parse

    Returns:
        Tuple of (latitude, longitude) or None if parsing fails
    """
    if not coord_str:
        return None

    coord_str = coord_str.strip()

    # Try regex patterns
    # Pattern 1: lat,lon (with or without brackets)
    pattern1 = r"\[?(-?\d+\.?\d*)\s*,\s*(-?\d+\.?\d*)\]?"
    match = re.match(pattern1, coord_str)
    if match:
        lat, lon = float(match.group(1)), float(match.group(2))
        if validate_coordinate(lat, lon):
            return (lat, lon)

    # Pattern 2: lat lon (space separated)
    pattern2 = r"(-?\d+\.?\d*)\s+(-?\d+\.?\d*)"
    match = re.match(pattern2, coord_str)
    if match:
        lat, lon = float(match.group(1)), float(match.group(2))
        if validate_coordinate(lat, lon):
            return (lat, lon)

    logger.warning(f"Failed to parse coordinate: '{coord_str}'")
    return None


def calculate_distance_from_cbd(
    latitude: float,
    longitude: float,
    city: Optional[str] = None,
    state: Optional[str] = None,
) -> float:
    """
    Calculate distance from the nearest CBD using Haversine formula.

    Args:
        latitude: Property latitude
        longitude: Property longitude
        city: Specific city CBD to measure from (optional)
        state: State to determine CBD if city not specified

    Returns:
        Distance in kilometers
    """
    # Determine which CBD to use
    if city:
        city_key = city.lower().replace(" ", "-")
        if city_key not in AUSTRALIAN_CBDS:
            logger.warning(f"Unknown city: {city}, defaulting to state CBD")
            city = None

    if not city and state:
        city = STATE_TO_CBD.get(state.upper(), "sydney")
    elif not city:
        city = "sydney"

    cbd_lat, cbd_lon = AUSTRALIAN_CBDS[city.lower()]

    return haversine_distance(latitude, longitude, cbd_lat, cbd_lon)


def haversine_distance(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
    unit: str = "km",
) -> float:
    """
    Calculate the great circle distance between two points on Earth.

    Uses the Haversine formula to calculate distance.

    Args:
        lat1: Latitude of first point
        lon1: Longitude of first point
        lat2: Latitude of second point
        lon2: Longitude of second point
        unit: Distance unit ('km' or 'miles' or 'm')

    Returns:
        Distance in specified unit
    """
    # Convert decimal degrees to radians
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])

    # Haversine formula
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))

    # Radius of Earth in kilometers
    r = 6371

    distance_km = c * r

    if unit == "km":
        return distance_km
    elif unit == "miles":
        return distance_km * 0.621371
    elif unit == "m":
        return distance_km * 1000
    else:
        return distance_km


def estimate_travel_time_km(
    distance_km: float,
    mode: str = "driving",
) -> float:
    """
    Estimate travel time in minutes based on distance.

    Args:
        distance_km: Distance in kilometers
        mode: Mode of transport ('driving', 'public_transport', 'cycling', 'walking')

    Returns:
        Estimated travel time in minutes
    """
    # Average speeds in km/h for Australian cities
    speeds = {
        "driving": 35,  # Urban driving with traffic
        "public_transport": 25,  # Average including waiting
        "cycling": 15,
        "walking": 5,
    }

    speed_kmh = speeds.get(mode, 30)
    time_hours = distance_km / speed_kmh
    return time_hours * 60  # Convert to minutes


def get_state_from_postcode(postcode: str) -> Optional[str]:
    """
    Determine Australian state from postcode.

    Args:
        postcode: Australian postcode (string or int)

    Returns:
        State code or None if not determinable
    """
    postcode_str = str(postcode).strip()

    if not postcode_str:
        return None

    # Try exact matches first
    for prefix, state in POSTCODE_STATE_MAP.items():
        if postcode_str.startswith(prefix):
            return state

    # Fallback to first digit matching
    first_digit = postcode_str[0]
    return POSTCODE_STATE_MAP.get(first_digit)


def normalize_suburb_name(suburb: str) -> str:
    """
    Normalize suburb name for consistent matching.

    Args:
        suburb: Suburb name

    Returns:
        Normalized suburb name
    """
    if not suburb:
        return ""

    # Remove common suffixes
    suffixes = [" NSW", " VIC", " QLD", " WA", " SA", " TAS", " ACT", " NT"]
    for suffix in suffixes:
        if suburb.endswith(suffix):
            suburb = suburb[: -len(suffix)]

    # Standardize spacing and case
    suburb = suburb.strip()
    suburb = " ".join(word.capitalize() for word in suburb.split())

    # Handle common abbreviations
    abbreviations = {
        "Mt": "Mount",
        "St": "Saint",
        "Ft": "Fort",
        "Pt": "Point",
    }

    for abbr, full in abbreviations.items():
        if suburb.startswith(abbr + " "):
            suburb = full + suburb[len(abbr):]

    return suburb


def validate_address_components(
    suburb: str,
    state: str,
    postcode: str,
) -> bool:
    """
    Validate Australian address components.

    Args:
        suburb: Suburb name
        state: State code
        postcode: Postcode

    Returns:
        True if components appear valid
    """
    valid_states = {"NSW", "VIC", "QLD", "WA", "SA", "TAS", "ACT", "NT"}

    # Check state
    if state.upper() not in valid_states:
        return False

    # Check postcode is 4 digits
    postcode_str = str(postcode).strip()
    if not postcode_str.isdigit() or len(postcode_str) != 4:
        return False

    # Check postcode matches state
    inferred_state = get_state_from_postcode(postcode_str)
    if inferred_state and inferred_state != state.upper():
        # Some postcodes cross state borders, so just warn
        logger.debug(
            f"Postcode {postcode} typically in {inferred_state}, not {state}"
        )

    # Check suburb is not empty
    if not suburb or len(suburb.strip()) < 2:
        return False

    return True


def calculate_bounding_box(
    latitude: float,
    longitude: float,
    radius_km: float,
) -> Tuple[float, float, float, float]:
    """
    Calculate a bounding box around a point.

    Args:
        latitude: Center latitude
        longitude: Center longitude
        radius_km: Radius in kilometers

    Returns:
        Tuple of (min_lat, max_lat, min_lon, max_lon)
    """
    # Approximate conversions (varies by latitude)
    lat_delta = radius_km / 111  # ~111 km per degree latitude
    lon_delta = radius_km / (111 * math.cos(math.radians(latitude)))

    min_lat = latitude - lat_delta
    max_lat = latitude + lat_delta
    min_lon = longitude - lon_delta
    max_lon = longitude + lon_delta

    return (min_lat, max_lat, min_lon, max_lon)


def point_in_bounding_box(
    lat: float,
    lon: float,
    min_lat: float,
    max_lat: float,
    min_lon: float,
    max_lon: float,
) -> bool:
    """
    Check if a point is within a bounding box.

    Args:
        lat: Point latitude
        lon: Point longitude
        min_lat: Minimum latitude
        max_lat: Maximum latitude
        min_lon: Minimum longitude
        max_lon: Maximum longitude

    Returns:
        True if point is within bounding box
    """
    return min_lat <= lat <= max_lat and min_lon <= lon <= max_lon
