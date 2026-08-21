#!/usr/bin/env python3
"""Generate reports and charts from benchmark results.

Usage:
    python scripts/report.py
    python scripts/report.py --results-dir results/raw/2026-08-20
"""

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from benchmark.reporting import generate_markdown_report, generate_charts

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def find_latest_results(base_dir: Path) -> Path:
    """Find the most recent results directory.

    Handles both structures:
    - results/raw/<date>/<platform>/benchmark_results.json
    - results/raw/<platform>/benchmark_results.json
    """
    # Check for date-based subdirectories first
    date_dirs = sorted([d for d in base_dir.iterdir() if d.is_dir()])
    if date_dirs:
        # Check if the most recent dir contains platform subdirs with results
        latest = date_dirs[-1]
        for child in latest.iterdir():
            if child.is_dir() and (child / "benchmark_results.json").exists():
                return latest
        # If not, check deeper
        for date_dir in reversed(date_dirs):
            for child in date_dir.iterdir():
                if child.is_dir() and (child / "benchmark_results.json").exists():
                    return date_dir

    # Fall back to base_dir itself
    return base_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate benchmark reports")
    parser.add_argument("--results-dir", default="results/raw", help="Directory containing raw results")
    parser.add_argument("--output", default="results/processed/benchmark_report.md", help="Output Markdown path")
    args = parser.parse_args()

    results_dir = Path(args.results_dir)

    if not results_dir.exists():
        logger.error("Results directory not found: %s", results_dir)
        sys.exit(1)

    results_dir = find_latest_results(results_dir)
    logger.info("Generating report from %s ...", results_dir)

    # Generate Markdown report
    report = generate_markdown_report(str(results_dir), args.output)
    logger.info("Report generated: %s", args.output)
    print("\n" + report)

    # Generate charts
    charts = generate_charts(str(results_dir))
    if charts:
        logger.info("Charts generated:")
        for chart in charts:
            logger.info("  %s", chart)
    else:
        logger.warning("No charts generated (check matplotlib installation)")


if __name__ == "__main__":
    main()
