"""
Listing Transformer.

Transforms rental listing data from various sources into a standardized format.
"""
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from etl.transformers.base import BaseTransformer, TransformResult
from etl.utils.date_utils import parse_australian_date
from etl.utils.geo_utils import (
    calculate_distance_from_cbd,
    validate_address_components,
)

logger = logging.getLogger(__name__)


class ListingTransformer(BaseTransformer):
    """
    Transformer for property rental listings.

    Normalizes listing data from Domain, RealEstate.com.au, and other sources
    into a consistent format for database insertion.
    """

    VALID_PROPERTY_TYPES = {
        "house",
        "apartment",
        "unit",
        "townhouse",
        "villa",
        "duplex",
        "terrace",
        "semi_detached",
        "studio",
        "land",
        "rural",
        "commercial",
        "other",
    }

    def __init__(self, strict_mode: bool = False):
        """Initialize listing transformer."""
        super().__init__(strict_mode)

    def transform(self, raw_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Transform a raw listing into standard format.

        Args:
            raw_data: Raw listing data from source

        Returns:
            Transformed listing or None if invalid
        """
        try:
            # Extract and validate source
            source = self.normalize_source(raw_data.get("source"))
            if not source:
                return None

            # Extract external ID
            external_id = self.clean_string(raw_data.get("external_id"))
            if not external_id:
                external_id = f"{source}_{hash(str(raw_data))}"

            # Extract address components
            address = self._extract_address(raw_data)

            # Validate address
            if not validate_address_components(
                address.get("suburb", ""),
                address.get("state", ""),
                address.get("postcode", ""),
            ):
                self.logger.warning(f"Invalid address for listing {external_id}")

            # Extract pricing
            pricing = self._extract_pricing(raw_data)

            # Extract property details
            details = self._extract_property_details(raw_data)

            # Extract coordinates
            coordinates = self._extract_coordinates(raw_data, address.get("state"))

            # Extract features
            features = self._extract_features(raw_data)

            # Extract agent info
            agent = self._extract_agent(raw_data)

            # Extract images
            images = self._extract_images(raw_data)

            # Build transformed listing
            transformed = {
                # Identifiers
                "external_id": external_id,
                "external_source": source,
                # Address
                "title": self.clean_string(raw_data.get("title")),
                "description": self.clean_string(raw_data.get("description")),
                "address_line1": address.get("street", ""),
                "address_line2": address.get("line2"),
                "suburb": address.get("suburb", ""),
                "state": address.get("state", ""),
                "postcode": address.get("postcode", ""),
                "country": "AU",
                # Coordinates
                "latitude": coordinates.get("latitude"),
                "longitude": coordinates.get("longitude"),
                "distance_from_cbd_km": coordinates.get("distance_from_cbd"),
                # Pricing
                "price": pricing.get("price"),
                "price_display": pricing.get("display"),
                "price_type": pricing.get("type", "weekly"),
                # Property details
                "property_type": details.get("property_type", "other"),
                "bedrooms": details.get("bedrooms"),
                "bathrooms": details.get("bathrooms"),
                "parking_spaces": details.get("parking_spaces"),
                "land_size_sqm": details.get("land_size"),
                "building_size_sqm": details.get("building_size"),
                "year_built": details.get("year_built"),
                # Features
                "features": features,
                "is_furnished": self.clean_bool(raw_data.get("is_furnished")),
                "is_pet_friendly": self.clean_bool(raw_data.get("is_pet_friendly")),
                # Availability
                "available_from": raw_data.get("available_from"),
                "lease_duration_months": raw_data.get("lease_duration_months"),
                # Contact
                "agent_name": agent.get("name"),
                "agent_email": agent.get("email"),
                "agent_phone": agent.get("phone"),
                "agency_name": agent.get("agency"),
                # URLs
                "listing_url": raw_data.get("listing_url"),
                "images": images,
                # Status and tracking
                "status": self._determine_status(raw_data),
                "scraped_at": raw_data.get("scraped_at", datetime.now().isoformat()),
                # Keep raw data for reference
                "_raw": raw_data if not self.strict_mode else None,
            }

            return transformed

        except Exception as e:
            self.logger.error(f"Failed to transform listing: {e}", exc_info=True)
            if self.strict_mode:
                raise
            return None

    def normalize_source(self, source: Optional[str]) -> Optional[str]:
        """Normalize source identifier."""
        if not source:
            return None

        source_map = {
            "domain.com.au": "domain",
            "domain": "domain",
            "realestate.com.au": "realestate",
            "realestate": "realestate",
            "rea": "realestate",
        }

        normalized = source.lower().strip()
        return source_map.get(normalized, normalized)

    def _extract_address(self, raw_data: Dict[str, Any]) -> Dict[str, str]:
        """Extract address components."""
        return {
            "street": self.clean_string(
                raw_data.get("address_line1") or raw_data.get("street_address", "")
            ),
            "line2": self.clean_string(raw_data.get("address_line2")),
            "suburb": self.normalize_suburb_name(
                raw_data.get("suburb") or self.safe_get(raw_data, "address", "suburb", "")
            ),
            "state": self.normalize_state(
                raw_data.get("state") or self.safe_get(raw_data, "address", "state", "")
            ),
            "postcode": self.normalize_postcode(
                raw_data.get("postcode") or self.safe_get(raw_data, "address", "postcode")
            ),
        }

    def _extract_pricing(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract pricing information."""
        price = raw_data.get("price")
        price_display = raw_data.get("price_display")

        # If no direct price, try to extract from display
        if price is None and price_display:
            price = self.extract_price(price_display)

        # Normalize price to weekly
        weekly_price = price
        if price:
            price_type = raw_data.get("price_type", "").lower()
            if "month" in price_type or "monthly" in str(price_display).lower():
                weekly_price = int(price / 4.33)
            elif "year" in price_type or "yearly" in str(price_display).lower():
                weekly_price = int(price / 52)
            else:
                weekly_price = int(price)

        return {
            "price": self.clean_int(weekly_price),
            "display": self.clean_string(price_display),
            "type": "weekly",
        }

    def _extract_property_details(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract property details."""
        property_type = raw_data.get("property_type", "other").lower()

        # Normalize property type
        if property_type not in self.VALID_PROPERTY_TYPES:
            property_type = "other"

        return {
            "property_type": property_type,
            "bedrooms": self.clean_int(raw_data.get("bedrooms"), min_value=0, max_value=20),
            "bathrooms": self.clean_int(raw_data.get("bathrooms"), min_value=0, max_value=15),
            "parking_spaces": self.clean_int(raw_data.get("parking_spaces"), min_value=0, max_value=10),
            "land_size": self.clean_float(raw_data.get("land_size_sqm")),
            "building_size": self.clean_float(raw_data.get("building_size_sqm")),
            "year_built": self.clean_int(raw_data.get("year_built"), min_value=1800, max_value=2030),
        }

    def _extract_coordinates(
        self,
        raw_data: Dict[str, Any],
        state: Optional[str],
    ) -> Dict[str, Any]:
        """Extract coordinates and calculate distance from CBD."""
        lat = self.clean_float(raw_data.get("latitude"))
        lon = self.clean_float(raw_data.get("longitude"))

        distance = None
        if lat and lon:
            distance = calculate_distance_from_cbd(lat, lon, state=state)

        return {
            "latitude": lat,
            "longitude": lon,
            "distance_from_cbd": distance,
        }

    def _extract_features(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract property features."""
        features_data = raw_data.get("features", {})

        if not isinstance(features_data, dict):
            features_data = {}

        return {
            "air_conditioning": self.clean_bool(features_data.get("air_conditioning")),
            "pool": self.clean_bool(features_data.get("pool")),
            "dishwasher": self.clean_bool(features_data.get("dishwasher")),
            "balcony": self.clean_bool(features_data.get("balcony")),
            "garden": self.clean_bool(features_data.get("garden")),
            "garage": self.clean_bool(features_data.get("garage")),
            "alarm": self.clean_bool(features_data.get("alarm")),
            "intercom": self.clean_bool(features_data.get("intercom")),
        }

    def _extract_agent(self, raw_data: Dict[str, Any]) -> Dict[str, Optional[str]]:
        """Extract agent information."""
        agent_data = raw_data.get("agent", {})

        if not isinstance(agent_data, dict):
            agent_data = {}

        return {
            "name": self.clean_string(agent_data.get("name")),
            "email": self.clean_string(agent_data.get("email")),
            "phone": self.clean_string(agent_data.get("phone")),
            "agency": self.clean_string(agent_data.get("agency")),
        }

    def _extract_images(self, raw_data: Dict[str, Any]) -> List[Dict[str, str]]:
        """Extract image URLs."""
        images_data = raw_data.get("images", [])

        if not isinstance(images_data, list):
            return []

        images = []
        for i, img in enumerate(images_data[:10]):  # Limit to 10 images
            if isinstance(img, dict):
                url = img.get("url") or img.get("src")
                if url:
                    images.append({
                        "url": url,
                        "thumbnail": img.get("thumbnail"),
                        "caption": img.get("caption"),
                        "position": i,
                        "is_primary": i == 0,
                    })
            elif isinstance(img, str):
                images.append({
                    "url": img,
                    "position": i,
                    "is_primary": i == 0,
                })

        return images

    def _determine_status(self, raw_data: Dict[str, Any]) -> str:
        """Determine listing status."""
        status_raw = raw_data.get("status", "").lower()

        if "rented" in status_raw or "leased" in status_raw:
            return "rented"
        elif "for_rent" in status_raw or "available" in status_raw:
            return "for_rent"
        elif "off_market" in status_raw or "withdrawn" in status_raw:
            return "off_market"
        else:
            return "for_rent"  # Default assumption

    def calculate_affordability_score(
        self,
        price: Optional[int],
        suburb_median: Optional[int],
    ) -> Optional[float]:
        """
        Calculate affordability score based on price comparison.

        Args:
            price: Listing price
            suburb_median: Median price for suburb

        Returns:
            Score 0-100 or None
        """
        if not price or not suburb_median:
            return None

        # Score relative to median (100 = at median, higher = more affordable)
        if suburb_median > 0:
            ratio = suburb_median / price
            return min(max(ratio * 100, 0), 200)

        return None

    def detect_duplicates(
        self,
        listings: List[Dict[str, Any]],
        threshold: float = 0.9,
    ) -> List[List[int]]:
        """
        Detect potential duplicate listings.

        Args:
            listings: List of transformed listings
            threshold: Similarity threshold

        Returns:
            List of duplicate groups (indices)
        """
        from difflib import SequenceMatcher

        duplicates = []

        for i, listing_a in enumerate(listings):
            for j, listing_b in enumerate(listings[i + 1:], i + 1):
                # Check if same suburb and similar price
                if (listing_a.get("suburb") == listing_b.get("suburb") and
                    listing_a.get("state") == listing_b.get("state")):

                    # Compare addresses
                    address_a = listing_a.get("address_line1", "")
                    address_b = listing_b.get("address_line1", "")

                    similarity = SequenceMatcher(None, address_a, address_b).ratio()

                    if similarity >= threshold:
                        duplicates.append([i, j])

        return duplicates
