"""
Compatibility wrapper for the legacy enhanced entrypoint.

Use `python app.py` as the canonical startup command. This file remains
so older scripts and commands keep working without changes.
"""

from app import create_app, main


if __name__ == "__main__":
    main()
