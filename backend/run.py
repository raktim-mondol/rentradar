#!/usr/bin/env python3
"""
Development server runner for RentRadar API.

Usage:
    python run.py          # Run development server
    python run.py --prod   # Run production server
"""
import sys

import uvicorn

from app.core.config import settings


def main() -> None:
    """Run the FastAPI server."""
    if "--prod" in sys.argv or settings.environment == "production":
        # Production settings
        uvicorn.run(
            "app.main:app",
            host=settings.host,
            port=settings.port,
            reload=False,
            workers=4,
            log_level=settings.log_level.lower(),
            access_log=True,
        )
    else:
        # Development settings
        uvicorn.run(
            "app.main:app",
            host=settings.host,
            port=settings.port,
            reload=True,
            log_level="debug",
        )


if __name__ == "__main__":
    main()
