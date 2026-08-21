"""Lookup workload.

Measures point lookup (by unique ID) and indexed/filtered lookup performance.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from adapters.base import BaseAdapter
from benchmark.metrics import BenchmarkResult, calculate_latency_stats

logger = logging.getLogger(__name__)

# Common Pokec dataset countries for indexed lookup testing
TEST_COUNTRIES = ["SK", "CZ", "PL", "HU", "US"]


def run_lookup(
    adapter: BaseAdapter,
    start_nodes: list[int],
    indexed_property: str = "country",
    warmup_iterations: int = 20,
    measured_iterations: int = 100,
) -> dict[str, dict[str, Any]]:
    """Run point lookup and indexed lookup benchmarks.

    Args:
        adapter: Connected database adapter with data loaded.
        start_nodes: Deterministic list of start node IDs.
        indexed_property: Property name for indexed lookup.
        warmup_iterations: Warm-up iterations (not measured).
        measured_iterations: Measured iterations.

    Returns:
        Dictionary with point_lookup and indexed_lookup results.
    """
    results: dict[str, dict[str, Any]] = {}
    platform = adapter.config.get("platform", "unknown")

    # --- Point Lookup ---
    logger.info("Running point_lookup benchmark ...")
    raw_latencies: list[float] = []
    errors = 0

    for i in range(warmup_iterations):
        node = start_nodes[i % len(start_nodes)]
        try:
            _ = adapter.point_lookup(node)
        except Exception:
            pass

    for i in range(measured_iterations):
        node = start_nodes[i % len(start_nodes)]
        try:
            t0 = time.perf_counter()
            _ = adapter.point_lookup(node)
            t1 = time.perf_counter()
            raw_latencies.append((t1 - t0) * 1000)
        except Exception as e:
            errors += 1
            logger.error("Point lookup error [%d]: %s", i, e)

    stats = calculate_latency_stats(raw_latencies)
    results["point_lookup"] = BenchmarkResult(
        platform=platform,
        workload="point_lookup",
        raw_latencies_ms=raw_latencies,
        stats=stats,
        success_count=len(raw_latencies),
        error_count=errors,
    ).to_dict()
    results["point_lookup"]["raw_latencies_ms"] = raw_latencies

    logger.info("point_lookup: p50=%.2fms, p95=%.2fms", stats.p50_ms, stats.p95_ms)

    # --- Indexed Lookup ---
    logger.info("Running indexed_lookup benchmark ...")
    raw_latencies = []
    errors = 0

    for i in range(measured_iterations):
        value = TEST_COUNTRIES[i % len(TEST_COUNTRIES)]
        try:
            t0 = time.perf_counter()
            _ = adapter.indexed_lookup(indexed_property, value)
            t1 = time.perf_counter()
            raw_latencies.append((t1 - t0) * 1000)
        except Exception as e:
            errors += 1
            logger.error("Indexed lookup error [%d]: %s", i, e)

    stats = calculate_latency_stats(raw_latencies)
    results["indexed_lookup"] = BenchmarkResult(
        platform=platform,
        workload="indexed_lookup",
        raw_latencies_ms=raw_latencies,
        stats=stats,
        success_count=len(raw_latencies),
        error_count=errors,
    ).to_dict()
    results["indexed_lookup"]["raw_latencies_ms"] = raw_latencies

    logger.info("indexed_lookup: p50=%.2fms, p95=%.2fms", stats.p50_ms, stats.p95_ms)

    return results
