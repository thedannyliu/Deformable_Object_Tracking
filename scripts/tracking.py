#!/usr/bin/env python3
"""Public tracking CLI. Implementation lives in tracking_benchmark/."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tracking_benchmark.cli import main

if __name__ == '__main__':
    try:
        main()
    except (ValueError, FileNotFoundError, RuntimeError) as error:
        sys.exit(str(error))
