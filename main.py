#!/usr/bin/env python3
"""Convenience entry point for running the Bronze to Silver Log Checker."""

import sys
from pathlib import Path

# Add src directory to pythonpath
src_dir = Path(__file__).resolve().parent / "src"
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

from bronze_to_silver_log_check.cli import main

if __name__ == "__main__":
    sys.exit(main())
