#!/usr/bin/env python3
"""Run the benchmark suite for a specific platform or all platforms.

Usage:
    python scripts/benchmark.py --platform neo4j
    python scripts/benchmark.py --platform memgraph
    python scripts/benchmark.py --all
"""

import argparse
import json
import logging
import random
import sys
import yaml
from pathlib import Path
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent.parent))

from adapters import get_adapter, ADAPTER_REGISTRY
from benchmark.runner import BenchmarkRunner
from benchmark.validation import validate_dataset_files

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def load_config() -> dict:
    config_path = Path(__file__).parent.parent / "config" / "benchmark.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def run_benchmark(platform: str, config: dict) -> dict:
    """Run the complete benchmark for a single platform."""
    nodes_path = "data/benchmark/nodes.csv"
    rels_path = "data/benchmark/relationships.csv"

    # Validate dataset files exist
    validate_dataset_files(nodes_path, rels_path)

    # Set random seed
    seed = config.get("benchmark", {}).get("seed", 42)
    random.seed(seed)

    adapter_cls = get_adapter(platform)
    adapter_config = {"platform": platform, **config.get("platforms", {}).get(platform, {})}
    adapter = adapter_cls(adapter_config)

    runner = BenchmarkRunner(
        adapter=adapter,
        config=config,
        output_base=config.get("benchmark", {}).get("output_base", "results"),
    )

    results = runner.run_full_benchmark(nodes_path, rels_path)

    # Save results
    output_dir = runner.save_results(results)

    # Save summary
    summary_path = Path(output_dir) / "benchmark_summary.json"
    with open(summary_path, "w") as f:
        json.dump(results, f, indent=2, default=str)

    logger.info("Benchmark complete for %s. Results saved to %s", platform, output_dir)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Run graph database benchmarks")
    parser.add_argument("--platform", choices=list(ADAPTER_REGISTRY.keys()), help="Platform to benchmark")
    parser.add_argument("--all", action="store_true", help="Benchmark all enabled platforms")
    args = parser.parse_args()

    config = load_config()

    if args.all:
        all_results = {}
        for platform in ADAPTER_REGISTRY:
            try:
                results = run_benchmark(platform, config)
                all_results[platform] = results
            except NotImplementedError as e:
                logger.warning("Skipping %s: %s", platform, e)
            except Exception as e:
                logger.error("Failed to benchmark %s: %s", platform, e)

        # Save combined results
        output_base = Path(config.get("benchmark", {}).get("output_base", "results"))
        combined_path = output_base / "all_platforms_results.json"
        with open(combined_path, "w") as f:
            json.dump(all_results, f, indent=2, default=str)
        logger.info("Combined results saved to %s", combined_path)

    elif args.platform:
        run_benchmark(args.platform, config)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
