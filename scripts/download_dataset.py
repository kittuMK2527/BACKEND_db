#!/usr/bin/env python3
"""Download the soc-Pokec dataset from SNAP."""

import sys
import logging
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dataset.download import download_dataset, get_dataset_info

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def main() -> None:
    info = get_dataset_info()
    logger.info("Dataset: %s", info["name"])
    logger.info("Source: %s", info["source_url"])
    logger.info("License: %s", info["license"])

    output_dir = "data/raw"
    download_dataset(output_dir)
    logger.info("Dataset downloaded to %s", output_dir)


if __name__ == "__main__":
    main()
