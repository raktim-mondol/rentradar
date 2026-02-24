"""
Data Scrapers for ETL Pipeline.

Base scraper classes and implementations for various data sources.
"""
from .base import BaseScraper, ScrapingResult
from .domain import DomainScraper
from .realestate import RealEstateScraper
from .abs import ABSScraper

__all__ = [
    "BaseScraper",
    "ScrapingResult",
    "DomainScraper",
    "RealEstateScraper",
    "ABSScraper",
]
