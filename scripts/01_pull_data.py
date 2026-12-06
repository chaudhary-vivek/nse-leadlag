"""Pull NSE bhavcopies (cash + F&O) for the full project date range.

Usage:
    uv run python scripts/01_pull_data.py                    # 2015-01-01 to today
    uv run python scripts/01_pull_data.py --start 2024-01-01 # partial re-pull
    uv run python scripts/01_pull_data.py --discover          # find UDiFF cut-over date
"""

import argparse
import logging
from datetime import date
from pathlib import Path

from leadlag.data.download import discover_cutover, download_range

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

parser = argparse.ArgumentParser()
parser.add_argument("--start", default="2015-01-01")
parser.add_argument("--end", default=str(date.today()))
parser.add_argument("--raw-dir", default="data/raw")
parser.add_argument("--delay", type=float, default=0.75)
parser.add_argument("--discover", action="store_true")
args = parser.parse_args()

raw_dir = Path(args.raw_dir)

if args.discover:
    discover_cutover(raw_dir)
else:
    download_range(
        start=date.fromisoformat(args.start),
        end=date.fromisoformat(args.end),
        raw_dir=raw_dir,
        delay=args.delay,
    )
