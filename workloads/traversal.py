"""Traversal workload.

Measures 1-hop, 2-hop, and 3-hop traversal performance.
Uses identical logical traversal semantics across all databases.
"""

from __future__ import annotations

import logging
import random
import time
from typing import Any

from adapters.base import BaseAdapter
from benchmark.metrics import BenchmarkResult, LatencyStats, calculate_latency_stats

logger = logging.getLogger(__name__)


def run_traversal(
    adapter: BaseAdapter,
    start_nodes: list[int],
    warmup_iterations: int = 20,
    measured_iterations: int = 100,
) -> dict[str, dict[str, Any]]:
    """Run 1-hop, 2-hop, 3-hop traversal benchmarks.

    Args:
        adapter: Connected database adapter with data loaded.
        start_nodes: Deterministic list of start node IDs.
        warmup_iterations: Number of warm-up iterations (not measured).
        measured_iterations: Number of measured iterations.

    Returns:
        Dictionary mapping workload names to result dicts.
    """
    results: dict[str, dict[str, Any]] = {}
    platform = adapter.config.get("platform", "unknown")

    hops_funcs = {
        1: adapter.one_hop,
        2: adapter.two_hop,
        3: adapter.three_hop,
    }

    for hop_count, func in hops_funcs.items():
        workload_name = f"{hop_count}_hop"
        logger.info("Running %s benchmark ...", workload_name)

        # Warm-up (not included in results)
        for i in range(warmup_iterations):
            node = start_nodes[i % len(start_nodes)]
            try:
                _ = func(node)
            except Exception as e:
                logger.warning("Warm-up error [%s/%d]: %s", workload_name, i, e)

        # Measured iterations
        raw_latencies: list[float] = []
        errors = 0

        for i in range(measured_iterations):
            node = start_nodes[i % len(start_nodes)]
            try:
                t0 = time.perf_counter()
                _ = func(node)
                t1 = time.perf_counter()
                raw_latencies.append((t1 - t0) * 1000)
            except Exception as e:
                errors += 1
                logger.error("Measurement error [%s/%d]: %s", workload_name, i, e)

        stats = calculate_latency_stats(raw_latencies)
        result = BenchmarkResult(
            platform=platform,
            workload=workload_name,
            raw_latencies_ms=raw_latencies,
            stats=stats,
            success_count=len(raw_latencies),
            error_count=errors,
        )
        results[workload_name] = result.to_dict()
        results[workload_name]["raw_latencies_ms"] = raw_latencies

        logger.info(
            "%s: p50=%.2fms, p95=%.2fms, n=%d, errors=%d",
            workload_name,
            stats.p50_ms,
            stats.p95_ms,
            stats.count,
            errors,
        )

    return results
