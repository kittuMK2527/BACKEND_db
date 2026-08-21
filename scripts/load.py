#!/usr/bin/env python3
"""Load the benchmark dataset into a specific database platform.

Usage:
    python scripts/load.py --platform neo4j
    python scripts/load.py --platform memgraph
    python scripts/load.py --all
"""

import argparse
import logging
import sys
import yaml
from pathlib import Path
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent.parent))

from adapters import get_adapter, ADAPTER_REGISTRY
from benchmark.validation import validate_dataset_files, validate_database_counts

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def load_config() -> dict:
    config_path = Path(__file__).parent.parent / "config" / "benchmark.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def load_platform(platform: str, config: dict) -> None:
    """Load dataset into a single platform."""
    nodes_path = "data/benchmark/nodes.csv"
    rels_path = "data/benchmark/relationships.csv"

    # Validate dataset files exist
    validate_dataset_files(nodes_path, rels_path)

    adapter_cls = get_adapter(platform)
    adapter_config = {"platform": platform, **config.get("platforms", {}).get(platform, {})}
    adapter = adapter_cls(adapter_config)

    logger.info("Loading dataset into %s ...", platform)
    adapter.connect()

    try:
        adapter.reset()

        logger.info("Loading nodes ...")
        nodes_loaded = adapter.load_nodes(nodes_path)
        logger.info("Loaded %d nodes", nodes_loaded)

        logger.info("Loading relationships ...")
        rels_loaded = adapter.load_relationships(rels_path)
        logger.info("Loaded %d relationships", rels_loaded)

        # Verify
        db_counts = adapter.verify_dataset()
        logger.info("Database counts: %s", db_counts)

        import json
        info_path = Path("data/benchmark/dataset_info.json")
        if info_path.exists():
            with open(info_path) as f:
                ds_info = json.load(f)
            expected = {
                "nodes": ds_info["benchmark_nodes"],
                "relationships": ds_info["benchmark_relationships"],
            }
            validate_database_counts(db_counts, expected)
            logger.info("Dataset validation passed for %s", platform)
    finally:
        adapter.disconnect()


def main() -> None:
    parser = argparse.ArgumentParser(description="Load dataset into a graph database")
    parser.add_argument("--platform", choices=list(ADAPTER_REGISTRY.keys()), help="Platform to load into")
    parser.add_argument("--all", action="store_true", help="Load into all enabled platforms")
    args = parser.parse_args()

    config = load_config()

    if args.all:
        for platform in ADAPTER_REGISTRY:
            try:
                load_platform(platform, config)
            except NotImplementedError as e:
                logger.warning("Skipping %s: %s", platform, e)
            except Exception as e:
                logger.error("Failed to load %s: %s", platform, e)
    elif args.platform:
        load_platform(args.platform, config)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
