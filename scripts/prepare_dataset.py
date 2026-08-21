#!/usr/bin/env python3
"""Prepare the benchmark dataset from raw soc-Pokec files."""

import sys
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from dataset.prepare import prepare_dataset

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def main() -> None:
    stats = prepare_dataset(
        raw_dir="data/raw",
        output_dir="data/benchmark",
        max_nodes=100_000,
        max_relationships=200_000,
        seed=42,
    )
    logger.info("Preparation complete:")
    logger.info("  Benchmark nodes: %d", stats["benchmark_nodes"])
    logger.info("  Benchmark relationships: %d", stats["benchmark_relationships"])
    logger.info("  Output: %s", stats["output_files"])


if __name__ == "__main__":
    main()
