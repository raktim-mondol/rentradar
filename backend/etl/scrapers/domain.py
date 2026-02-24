"""
Domain.com.au Scraper.

Scrapes rental listings and market data from Domain.com.au API.
Implements rate limiting, retry logic, and data normalization.
"""
import asyncio
import logging
from datetime import datetime
from typing import Any, AsyncGenerator, Dict, List, Optional

import httpx

from etl.config import etl_config
from etl.monitoring import ETLLogger
from etl.scrapers.base import BaseScraper, ScrapingResult, ScrapingRequest
from etl.utils.date_utils import parse_australian_date
from etl.utils.geo_utils import calculate_distance_from_cbd

logger = logging.getLogger(__name__)


class DomainScraper(BaseScraper):
    """
    Scraper for Domain.com.au API.

    Domain provides property listings, suburb profiles, and market statistics
    through their API. This scraper handles authentication, rate limiting,
    and data normalization.
    """

    # Domain API endpoints
    ENDPOINTS = {
        "listings": "/v1/listings/residential/_search",
        "suburb": "/v1/suburbs",
        "suburb_profile": "/v1/suburbs",
        "demographics": "/v1/demographics",
        "locations": "/v1/locations",
    }

    # Property type mappings
    PROPERTY_TYPE_MAP = {
        "House": "house",
        "Apartment": "apartment",
        "Unit": "unit",
        "Townhouse": "townhouse",
        "Villa": "villa",
        "Duplex": "duplex",
        "Semi-detached": "semi_detached",
        "Terrace": "terrace",
        "Studio": "studio",
        "Rural": "rural",
        "Acreage": "rural",
        "Farm": "rural",
        "Land": "land",
    }

    def __init__(self):
        """Initialize Domain scraper."""
        super().__init__("domain")

    def _get_auth_headers(self) -> Dict[str, str]:
        """Get authentication headers for API requests."""
        api_key = self.config.api_key or etl_config.sources.domain.api_key

        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        return headers

    async def scrape_listings(
        self,
        suburb: Optional[str] = None,
        state: Optional[str] = None,
        postcode: Optional[str] = None,
        property_type: Optional[str] = None,
        min_price: Optional[int] = None,
        max_price: Optional[int] = None,
        bedrooms: Optional[int] = None,
        limit: int = 100,
    ) -> ScrapingResult:
        """
        Scrape rental listings from Domain.com.au.

        Args:
            suburb: Suburb name filter
            state: State filter (NSW, VIC, etc.)
            postcode: Postcode filter
            property_type: Property type filter
            min_price: Minimum weekly rent
            max_price: Maximum weekly rent
            bedrooms: Number of bedrooms
            limit: Maximum listings to fetch

        Returns:
            ScrapingResult with listing data
        """
        result = ScrapingResult(
            source="domain",
            success=False,
            started_at=datetime.now(),
        )

        try:
            # Build search query
            query = self._build_search_query(
                suburb=suburb,
                state=state,
                postcode=postcode,
                property_type=property_type,
                min_price=min_price,
                max_price=max_price,
                bedrooms=bedrooms,
            )

            request = ScrapingRequest(
                endpoint=self.ENDPOINTS["listings"],
                method="POST",
                headers=self._get_auth_headers(),
                body={
                    "query": query,
                    "pageSize": min(limit, 200),  # Domain max is typically 200
                },
            )

            response = await self.make_request_with_retry(request)
            data = response.json()

            # Extract listings
            listings_data = self._extract_listings_from_response(data)
            result.records_fetched = len(listings_data)

            # Parse and normalize listings
            for listing_data in listings_data:
                try:
                    normalized = self.parse_listing(listing_data)
                    result.data.append(normalized)
                except Exception as e:
                    self.logger.warning(f"Failed to parse listing: {e}")
                    result.errors.append(f"Parse error: {str(e)}")

            # Check if more results available
            result.has_more = data.get("pagedListings", {}).get("hasMore", False)
            result.next_page_token = data.get("pagedListings", {}).get("nextPageKey")

            result.success = True

        except Exception as e:
            self.logger.error(f"Failed to scrape listings: {e}", exc_info=True)
            result.errors.append(str(e))

        finally:
            result.completed_at = datetime.now()

        return result

    async def scrape_suburb_data(
        self,
        suburb: str,
        state: str,
    ) -> ScrapingResult:
        """
        Scrape suburb profile data from Domain.com.au.

        Args:
            suburb: Suburb name
            state: State code

        Returns:
            ScrapingResult with suburb data
        """
        result = ScrapingResult(
            source="domain",
            success=False,
            started_at=datetime.now(),
        )

        try:
            # Search for location
            location_request = ScrapingRequest(
                endpoint=self.ENDPOINTS["locations"],
                method="GET",
                headers=self._get_auth_headers(),
                params={
                    "search": f"{suburb} {state}",
                    "level": "suburb",
                },
            )

            location_response = await self.make_request_with_retry(location_request)
            location_data = location_response.json()

            if not location_data or not location_data.get("results"):
                result.errors.append(f"Suburb not found: {suburb}, {state}")
                result.completed_at = datetime.now()
                return result

            # Get first matching location
            location = location_data["results"][0]
            location_id = location.get("id")

            # Fetch suburb profile
            profile_request = ScrapingRequest(
                endpoint=f"{self.ENDPOINTS['suburb_profile']}/{location_id}",
                method="GET",
                headers=self._get_auth_headers(),
            )

            profile_response = await self.make_request_with_retry(profile_request)
            profile_data = profile_response.json()

            # Parse suburb data
            suburb_info = self._parse_suburb_data(profile_data, location)
            result.data.append(suburb_info)
            result.records_fetched = 1
            result.success = True

        except Exception as e:
            self.logger.error(f"Failed to scrape suburb data: {e}", exc_info=True)
            result.errors.append(str(e))

        finally:
            result.completed_at = datetime.now()

        return result

    async def scrape_market_statistics(
        self,
        suburb: str,
        state: str,
        property_type: str = "all",
    ) -> ScrapingResult:
        """
        Scrape market statistics for a suburb.

        Args:
            suburb: Suburb name
            state: State code
            property_type: Property type (all, house, unit)

        Returns:
            ScrapingResult with market statistics
        """
        result = ScrapingResult(
            source="domain",
            success=False,
            started_at=datetime.now(),
        )

        try:
            # First get location ID
            location_request = ScrapingRequest(
                endpoint=self.ENDPOINTS["locations"],
                method="GET",
                headers=self._get_auth_headers(),
                params={
                    "search": f"{suburb} {state}",
                    "level": "suburb",
                },
            )

            location_response = await self.make_request_with_retry(location_request)
            location_data = location_response.json()

            if not location_data or not location_data.get("results"):
                result.errors.append(f"Suburb not found: {suburb}, {state}")
                return result

            location = location_data["results"][0]
            location_id = location.get("id")

            # Fetch market data
            stats_request = ScrapingRequest(
                endpoint=f"/v1/locations/{location_id}/statistics",
                method="GET",
                headers=self._get_auth_headers(),
                params={
                    "propertyCategory": property_type,
                    "statisticType": "sold,rental",
                },
            )

            stats_response = await self.make_request_with_retry(stats_request)
            stats_data = stats_response.json()

            # Parse statistics
            statistics = self._parse_market_statistics(stats_data, suburb, state)
            result.data.append(statistics)
            result.records_fetched = 1
            result.success = True

        except Exception as e:
            self.logger.error(f"Failed to scrape market statistics: {e}", exc_info=True)
            result.errors.append(str(e))

        finally:
            result.completed_at = datetime.now()

        return result

    def _build_search_query(
        self,
        suburb: Optional[str] = None,
        state: Optional[str] = None,
        postcode: Optional[str] = None,
        property_type: Optional[str] = None,
        min_price: Optional[int] = None,
        max_price: Optional[int] = None,
        bedrooms: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Build Domain search query."""
        query: Dict[str, Any] = {
            "channel": "rent",
        }

        # Build location filter
        location_filters = []

        if suburb and state:
            location_filters.append(f"{suburb} {state}")
        elif state:
            location_filters.append(state)

        if postcode:
            location_filters.append(postcode)

        if location_filters:
            query["locations"] = [{"query": ", ".join(location_filters)}]

        # Property type filter
        if property_type:
            # Reverse map from our internal types to Domain types
            domain_type = self._map_property_type_to_domain(property_type)
            if domain_type:
                query["propertyTypes"] = [domain_type]

        # Price filter
        price_params = {}
        if min_price:
            price_params["min"] = min_price
        if max_price:
            price_params["max"] = max_price

        if price_params:
            query["price"] = price_params

        # Bedrooms filter
        if bedrooms:
            query["bedrooms"] = {"min": bedrooms}

        return query

    def _map_property_type_to_domain(self, property_type: str) -> Optional[str]:
        """Map internal property type to Domain property type."""
        type_map = {v: k for k, v in self.PROPERTY_TYPE_MAP.items()}
        return type_map.get(property_type)

    def _extract_listings_from_response(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract listings from API response."""
        listings = []

        # Domain typically returns data in pagedListings
        if "pagedListings" in data:
            listings = data["pagedListings"].get("results", [])
        elif "listings" in data:
            listings = data["listings"]
        elif isinstance(data, list):
            listings = data

        return listings

    def parse_listing(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parse Domain listing into standard format.

        Args:
            raw_data: Raw listing data from Domain API

        Returns:
            Normalized listing dictionary
        """
        listing_id = raw_data.get("id")
        property_details = raw_data.get("propertyDetails", {})
        media = raw_data.get("media", [])
        listing_card = raw_data.get("listingCard", {})

        # Extract address
        address_data = raw_data.get("address", {})
        address_parts = address_data.get("parts", {})
        street_number = address_parts.get("number", "")
        street_name = address_parts.get("street", "")
        street_type = address_parts.get("streetType", "")
        suburb = address_parts.get("suburb", "")
        state = address_parts.get("state", "")
        postcode = address_parts.get("postcode", "")

        # Build full street address
        street_address = " ".join(filter(None, [street_number, street_name, street_type]))

        # Extract pricing
        price_info = raw_data.get("priceDetails", {})
        price = price_info.get("price")
        price_display = price_info.get("displayPrice")

        # Extract property features
        features = raw_data.get("generalFeatures", {})
        bedrooms = features.get("bedrooms")
        bathrooms = features.get("bathrooms")
        parking_spaces = features.get("carSpaces")
        land_size = property_details.get("landDetails", {}).get("area")

        # Extract coordinates
        lat, lon = None, None
        coords = address_data.get("latlon", {})
        if coords:
            lat = coords.get("lat")
            lon = coords.get("lon")

        # Extract property type
        property_type_raw = raw_data.get("propertyTypes", ["House"])[0]
        property_type = self.PROPERTY_TYPE_MAP.get(
            property_type_raw, property_type_raw.lower()
        )

        # Extract images
        images = []
        for item in media:
            if item.get("type") == "image":
                images.append({
                    "url": item.get("url"),
                    "thumbnail": item.get("item", {}).get("src"),
                })

        # Calculate distance from CBD
        distance_from_cbd = None
        if lat and lon and state:
            distance_from_cbd = calculate_distance_from_cbd(lat, lon, state=state)

        return {
            "external_id": str(listing_id),
            "source": "domain",
            "title": raw_data.get("headline"),
            "description": raw_data.get("description"),
            "property_type": property_type,
            "address_line1": street_address,
            "address_line2": None,
            "suburb": suburb,
            "state": state,
            "postcode": postcode,
            "country": "AU",
            "latitude": lat,
            "longitude": lon,
            "distance_from_cbd_km": distance_from_cbd,
            "price": price,
            "price_display": price_display,
            "bedrooms": bedrooms,
            "bathrooms": bathrooms,
            "parking_spaces": parking_spaces,
            "land_size_sqm": land_size,
            "building_size_sqm": None,
            "features": {
                "air_conditioning": features.get("airConditioning"),
                "pool": features.get("pool"),
                "dishwasher": features.get("dishwasher"),
            },
            "is_furnished": False,
            "is_pet_friendly": raw_data.get("petFriendly", False),
            "available_from": raw_data.get("dateAvailable"),
            "listing_url": raw_data.get("seoUrl"),
            "images": images[:5],  # Limit to first 5
            "agent": {
                "name": raw_data.get("contact", {}).get("name"),
                "phone": raw_data.get("contact", {}).get("phones", [{}])[0].get("number"),
            },
            "scraped_at": datetime.now().isoformat(),
            "raw_data": raw_data,
        }

    def _parse_suburb_data(
        self,
        profile_data: Dict[str, Any],
        location_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Parse suburb profile data."""
        location_id = location_data.get("id")

        # Basic location info
        info = profile_data.get("localityInfo", {})
        geography = info.get("geography", {})
        census = info.get("census", {})

        # Population data
        population_data = census.get("population", {})
        population = population_data.get("value")

        # Age profile
        age_profile = census.get("ageProfile", {})

        # Income data
        income_data = census.get("income", {})

        return {
            "external_id": str(location_id),
            "source": "domain",
            "name": location_data.get("name"),
            "state": location_data.get("state", ""),
            "postcode": location_data.get("postcode", ""),
            "latitude": geography.get("lat"),
            "longitude": geography.get("lon"),
            "population": population,
            "median_age": age_profile.get("median"),
            "median_income": income_data.get("median"),
            "raw_data": profile_data,
        }

    def _parse_market_statistics(
        self,
        stats_data: Dict[str, Any],
        suburb: str,
        state: str,
    ) -> Dict[str, Any]:
        """Parse market statistics data."""
        # Extract rental statistics
        rental_stats = stats_data.get("rental", {})

        # Extract sold statistics
        sold_stats = stats_data.get("sold", {})

        return {
            "suburb": suburb,
            "state": state,
            "source": "domain",
            "rental": {
                "median_price": rental_stats.get("median"),
                "lower_quartile": rental_stats.get("quartileLower"),
                "upper_quartile": rental_stats.get("quartileUpper"),
                "yield": rental_stats.get("yield"),
                "days_on_market": rental_stats.get("daysOnMarket"),
                "clearance_rate": rental_stats.get("clearanceRate"),
            },
            "sales": {
                "median_price": sold_stats.get("median"),
                "clearance_rate": sold_stats.get("clearanceRate"),
                "days_on_market": sold_stats.get("daysOnMarket"),
            },
            "scraped_at": datetime.now().isoformat(),
        }

    async def scrape_all_states_listings(
        self,
        property_types: Optional[List[str]] = None,
        limit_per_state: int = 100,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Scrape listings across all Australian states.

        Args:
            property_types: List of property types to fetch
            limit_per_state: Maximum listings per state

        Yields:
            Normalized listing dictionaries
        """
        states = ["NSW", "VIC", "QLD", "WA", "SA", "TAS", "ACT", "NT"]
        property_types = property_types or ["House", "Apartment"]

        for state in states:
            for prop_type in property_types:
                try:
                    result = await self.scrape_listings(
                        state=state,
                        property_type=prop_type.lower(),
                        limit=limit_per_state,
                    )

                    if result.success:
                        for listing in result.data:
                            yield listing

                        self.logger.info(
                            f"Fetched {result.records_fetched} listings "
                            f"for {prop_type} in {state}"
                        )

                except Exception as e:
                    self.logger.error(
                        f"Failed to scrape {prop_type} in {state}: {e}",
                        exc_info=True,
                    )
