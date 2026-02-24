"""
RealEstate.com.au Scraper.

Scrapes rental listings and market data from RealEstate.com.au API.
This source is also known as REA (realestate.com.au).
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


class RealEstateScraper(BaseScraper):
    """
    Scraper for RealEstate.com.au (REA) API.

    REA provides property listings, market data, and suburb statistics.
    """

    # REA API endpoints
    ENDPOINTS = {
        "search": "/v1/search",
        "listings": "/v1/listings",
        "property": "/v1/property",
        "suburb_profile": "/v1/suburbs",
        "market_data": "/v1/marketdata",
    }

    # REA property type mappings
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
        "Acreage": "rural",
        "Rural": "rural",
        "Land": "land",
        "Farm": "rural",
        "Lifestyle": "rural",
    }

    def __init__(self):
        """Initialize RealEstate.com.au scraper."""
        super().__init__("realestate")

    def _get_auth_headers(self) -> Dict[str, str]:
        """Get authentication headers for API requests."""
        api_key = self.config.api_key or etl_config.sources.realestate.api_key

        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "RentRadar ETL/1.0",
        }

        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
            headers["X-API-Key"] = api_key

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
        Scrape rental listings from RealEstate.com.au.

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
            source="realestate",
            success=False,
            started_at=datetime.now(),
        )

        try:
            # Build search parameters
            params = self._build_search_params(
                suburb=suburb,
                state=state,
                postcode=postcode,
                property_type=property_type,
                min_price=min_price,
                max_price=max_price,
                bedrooms=bedrooms,
            )

            request = ScrapingRequest(
                endpoint=self.ENDPOINTS["search"],
                method="GET",
                headers=self._get_auth_headers(),
                params=params,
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

            # Check pagination
            result.has_more = self._has_more_pages(data)
            result.next_page_token = data.get("pagination", {}).get("next_page_key")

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
        Scrape suburb profile data from RealEstate.com.au.

        Args:
            suburb: Suburb name
            state: State code

        Returns:
            ScrapingResult with suburb data
        """
        result = ScrapingResult(
            source="realestate",
            success=False,
            started_at=datetime.now(),
        )

        try:
            # REA uses a location ID system
            # First search for the suburb
            location_request = ScrapingRequest(
                endpoint="/v1/locations/search",
                method="GET",
                headers=self._get_auth_headers(),
                params={
                    "query": f"{suburb} {state}",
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
            location_id = location.get("location_id")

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

    async def scrape_market_trends(
        self,
        suburb: str,
        state: str,
        property_type: str = "all",
    ) -> ScrapingResult:
        """
        Scrape market trends for a suburb.

        Args:
            suburb: Suburb name
            state: State code
            property_type: Property type filter

        Returns:
            ScrapingResult with market trends data
        """
        result = ScrapingResult(
            source="realestate",
            success=False,
            started_at=datetime.now(),
        )

        try:
            # Get location ID
            location_request = ScrapingRequest(
                endpoint="/v1/locations/search",
                method="GET",
                headers=self._get_auth_headers(),
                params={
                    "query": f"{suburb} {state}",
                    "level": "suburb",
                },
            )

            location_response = await self.make_request_with_retry(location_request)
            location_data = location_response.json()

            if not location_data or not location_data.get("results"):
                result.errors.append(f"Suburb not found: {suburb}, {state}")
                return result

            location = location_data["results"][0]
            location_id = location.get("location_id")

            # Fetch market trends
            trends_request = ScrapingRequest(
                endpoint=f"/v1/locations/{location_id}/trends",
                method="GET",
                headers=self._get_auth_headers(),
                params={
                    "category": "rental",
                    "type": property_type,
                },
            )

            trends_response = await self.make_request_with_retry(trends_request)
            trends_data = trends_response.json()

            # Parse trends
            trends = self._parse_market_trends(trends_data, suburb, state)
            result.data.append(trends)
            result.records_fetched = 1
            result.success = True

        except Exception as e:
            self.logger.error(f"Failed to scrape market trends: {e}", exc_info=True)
            result.errors.append(str(e))

        finally:
            result.completed_at = datetime.now()

        return result

    async def scrape_median_prices(
        self,
        suburb: str,
        state: str,
    ) -> ScrapingResult:
        """
        Scrape median rental prices for a suburb.

        Args:
            suburb: Suburb name
            state: State code

        Returns:
            ScrapingResult with median price data
        """
        result = ScrapingResult(
            source="realestate",
            success=False,
            started_at=datetime.now(),
        )

        try:
            # Get location ID
            location_request = ScrapingRequest(
                endpoint="/v1/locations/search",
                method="GET",
                headers=self._get_auth_headers(),
                params={
                    "query": f"{suburb} {state}",
                    "level": "suburb",
                },
            )

            location_response = await self.make_request_with_retry(location_request)
            location_data = location_response.json()

            if not location_data or not location_data.get("results"):
                result.errors.append(f"Suburb not found: {suburb}, {state}")
                return result

            location = location_data["results"][0]
            location_id = location.get("location_id")

            # Fetch median prices
            prices_request = ScrapingRequest(
                endpoint=f"/v1/locations/{location_id}/medianPrices",
                method="GET",
                headers=self._get_auth_headers(),
            )

            prices_response = await self.make_request_with_retry(prices_request)
            prices_data = prices_response.json()

            # Parse prices
            prices = self._parse_median_prices(prices_data, suburb, state)
            result.data.append(prices)
            result.records_fetched = 1
            result.success = True

        except Exception as e:
            self.logger.error(f"Failed to scrape median prices: {e}", exc_info=True)
            result.errors.append(str(e))

        finally:
            result.completed_at = datetime.now()

        return result

    def _build_search_params(
        self,
        suburb: Optional[str] = None,
        state: Optional[str] = None,
        postcode: Optional[str] = None,
        property_type: Optional[str] = None,
        min_price: Optional[int] = None,
        max_price: Optional[int] = None,
        bedrooms: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Build search parameters for API request."""
        params = {
            "channel": "rental",
            "pageSize": 100,
        }

        # Location
        if suburb and state:
            params["location"] = f"{suburb}, {state}"
        elif state:
            params["state"] = state
        if postcode:
            params["postcode"] = postcode

        # Property type
        if property_type:
            rea_type = self._map_property_type_to_rea(property_type)
            if rea_type:
                params["propertyType"] = rea_type

        # Price range
        if min_price:
            params["minPrice"] = min_price
        if max_price:
            params["maxPrice"] = max_price

        # Bedrooms
        if bedrooms:
            params["bedrooms"] = bedrooms

        return params

    def _map_property_type_to_rea(self, property_type: str) -> Optional[str]:
        """Map internal property type to REA property type."""
        type_map = {v: k for k, v in self.PROPERTY_TYPE_MAP.items()}
        return type_map.get(property_type)

    def _extract_listings_from_response(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract listings from API response."""
        listings = []

        # REA typically returns data in different structures
        if "data" in data and isinstance(data["data"], list):
            listings = data["data"]
        elif "listings" in data and isinstance(data["listings"], list):
            listings = data["listings"]
        elif "results" in data and isinstance(data["results"], list):
            listings = data["results"]
        elif isinstance(data, list):
            listings = data

        return listings

    def _has_more_pages(self, data: Dict[str, Any]) -> bool:
        """Check if there are more pages to fetch."""
        pagination = data.get("pagination", {})
        return pagination.get("has_next", False) or pagination.get("hasMore", False)

    def parse_listing(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parse REA listing into standard format.

        Args:
            raw_data: Raw listing data from REA API

        Returns:
            Normalized listing dictionary
        """
        listing_id = raw_data.get("listing_id") or raw_data.get("id")

        # Extract address
        address_data = raw_data.get("address", {})
        street_address = address_data.get("street_address", "")
        suburb = address_data.get("suburb", "")
        state = address_data.get("state", "")
        postcode = address_data.get("postcode", "")

        # Extract pricing
        price_info = raw_data.get("pricing", {})
        price = price_info.get("price")
        price_display = price_info.get("display_price")
        price_range = price_info.get("price_range")

        # Extract property features
        features = raw_data.get("features", {})
        bedrooms = features.get("bedrooms")
        bathrooms = features.get("bathrooms")
        parking_spaces = features.get("parking_spaces")
        land_size = raw_data.get("land_size")

        # Extract coordinates
        lat = raw_data.get("latitude")
        lon = raw_data.get("longitude")

        # Extract property type
        property_type_raw = raw_data.get("property_type", "House")
        property_type = self.PROPERTY_TYPE_MAP.get(
            property_type_raw, property_type_raw.lower()
        )

        # Extract images
        images = []
        media = raw_data.get("media", [])
        for item in media:
            if item.get("type") == "photo":
                images.append({
                    "url": item.get("url"),
                    "thumbnail": item.get("thumbnail_url"),
                })

        # Calculate distance from CBD
        distance_from_cbd = None
        if lat and lon and state:
            distance_from_cbd = calculate_distance_from_cbd(lat, lon, state=state)

        # Agent information
        agent_data = raw_data.get("agent", {})
        agent = {
            "name": agent_data.get("name"),
            "email": agent_data.get("email"),
            "phone": agent_data.get("phone"),
            "agency": agent_data.get("agency_name"),
        }

        return {
            "external_id": str(listing_id),
            "source": "realestate",
            "title": raw_data.get("title"),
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
            "price_range": price_range,
            "bedrooms": bedrooms,
            "bathrooms": bathrooms,
            "parking_spaces": parking_spaces,
            "land_size_sqm": land_size,
            "building_size_sqm": raw_data.get("building_size"),
            "features": {
                "air_conditioning": features.get("air_conditioning"),
                "pool": features.get("pool"),
                "dishwasher": features.get("dishwasher"),
                "balcony": features.get("balcony"),
            },
            "is_furnished": features.get("furnished", False),
            "is_pet_friendly": raw_data.get("pet_friendly", False),
            "available_from": raw_data.get("available_date"),
            "listing_url": raw_data.get("url"),
            "images": images[:5],
            "agent": agent,
            "scraped_at": datetime.now().isoformat(),
            "raw_data": raw_data,
        }

    def _parse_suburb_data(
        self,
        profile_data: Dict[str, Any],
        location_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Parse suburb profile data."""
        location_id = location_data.get("location_id")

        # Basic info
        geography = profile_data.get("geography", {})
        demographics = profile_data.get("demographics", {})
        market = profile_data.get("market", {})

        return {
            "external_id": str(location_id),
            "source": "realestate",
            "name": location_data.get("name"),
            "state": location_data.get("state", ""),
            "postcode": location_data.get("postcode", ""),
            "latitude": geography.get("latitude"),
            "longitude": geography.get("longitude"),
            "population": demographics.get("population"),
            "median_age": demographics.get("median_age"),
            "median_income": demographics.get("median_income"),
            "raw_data": profile_data,
        }

    def _parse_market_trends(
        self,
        trends_data: Dict[str, Any],
        suburb: str,
        state: str,
    ) -> Dict[str, Any]:
        """Parse market trends data."""
        rental_trends = trends_data.get("rental", {})
        historical = rental_trends.get("history", [])

        return {
            "suburb": suburb,
            "state": state,
            "source": "realestate",
            "current_median": rental_trends.get("median_price"),
            "trend": rental_trends.get("trend", "stable"),
            "change_percent": rental_trends.get("change_percent"),
            "historical": historical[:12],  # Last 12 months
            "scraped_at": datetime.now().isoformat(),
        }

    def _parse_median_prices(
        self,
        prices_data: Dict[str, Any],
        suburb: str,
        state: str,
    ) -> Dict[str, Any]:
        """Parse median price data."""
        return {
            "suburb": suburb,
            "state": state,
            "source": "realestate",
            "house": {
                "rent": prices_data.get("house_median_rent"),
                "sale": prices_data.get("house_median_sale"),
            },
            "unit": {
                "rent": prices_data.get("unit_median_rent"),
                "sale": prices_data.get("unit_median_sale"),
            },
            "townhouse": {
                "rent": prices_data.get("townhouse_median_rent"),
                "sale": prices_data.get("townhouse_median_sale"),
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
        property_types = property_types or ["house", "apartment"]

        for state in states:
            for prop_type in property_types:
                try:
                    result = await self.scrape_listings(
                        state=state,
                        property_type=prop_type,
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
