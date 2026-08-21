"""Aggregation workload.

Measures aggregation performance (e.g., COUNT nodes grouped by property).
The exact syntax may differ between platforms, but the logical workload
must remain equivalent.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from adapters.base import BaseAdapter
from benchmark.metrics import BenchmarkResult, calculate_latency_stats

logger = logging.getLogger(__name__)


def run_aggregation(
    adapter: BaseAdapter,
    group_by_property: str = "country",
    warmup_iterations: int = 20,
    measured_iterations: int = 100,
) -> dict[str, Any]:
    """Run aggregation benchmark.

    Args:
        adapter: Connected database adapter with data loaded.
        group_by_property: Property to group aggregation by.
        warmup_iterations: Warm-up iterations (not measured).
        measured_iterations: Measured iterations.

    Returns:
        Benchmark result dictionary.
    """
    platform = adapter.config.get("platform", "unknown")
    logger.info("Running aggregation benchmark (group_by=%s) ...", group_by_property)

    # Warm-up
    for _ in range(warmup_iterations):
        try:
            _ = adapter.aggregation(group_by_property)
        except Exception:
            pass

    # Measured
    raw_latencies: list[float] = []
    errors = 0

    for _ in range(measured_iterations):
        try:
            t0 = time.perf_counter()
            _ = adapter.aggregation(group_by_property)
            t1 = time.perf_counter()
            raw_latencies.append((t1 - t0) * 1000)
        except Exception as e:
            errors += 1
            logger.error("Aggregation error: %s", e)

    stats = calculate_latency_stats(raw_latencies)
    result = BenchmarkResult(
        platform=platform,
        workload="aggregation",
        raw_latencies_ms=raw_latencies,
        stats=stats,
        success_count=len(raw_latencies),
        error_count=errors,
    ).to_dict()

    logger.info("aggregation: p50=%.2fms, p95=%.2fms", stats.p50_ms, stats.p95_ms)
    return result
