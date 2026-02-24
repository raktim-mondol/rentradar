"""
ML module main entry point.

Allows running the module directly with:
    python -m ml
"""
from .cli import main

if __name__ == "__main__":
    import sys

    sys.exit(main())
