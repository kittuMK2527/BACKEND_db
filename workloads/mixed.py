"""Mixed workload.

Implements concurrent read/write benchmarking with configurable
client counts (1, 10, 40). Read/write ratio is configurable (default 70/30).
"""

from __future__ import annotations

import logging
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from adapters.base import BaseAdapter
from benchmark.metrics import MixedWorkloadResult

logger = logging.getLogger(__name__)


def run_mixed(
    adapter: BaseAdapter,
    start_nodes: list[int],
    client_counts: list[int] | None = None,
    read_ratio: float = 0.7,
    duration_seconds: int = 30,
    seed: int = 42,
    group_by_property: str = "country",
) -> dict[str, dict[str, Any]]:
    """Run mixed concurrent read/write workload.

    Args:
        adapter: Connected database adapter with data loaded.
        start_nodes: Deterministic list of start node IDs.
        client_counts: List of concurrent client counts to test.
        read_ratio: Fraction of operations that are reads (0.0 - 1.0).
        duration_seconds: How long each client count test runs.
        seed: Random seed for reproducibility.
        group_by_property: Property for aggregation queries.

    Returns:
        Dictionary mapping "clients_N" to MixedWorkloadResult dicts.
    """
    if client_counts is None:
        client_counts = [1, 10, 40]

    platform = adapter.config.get("platform", "unknown")
    all_results: dict[str, dict[str, Any]] = {}

    for client_count in client_counts:
        logger.info(
            "Mixed workload: %d clients, %.0f%% reads, %ds duration",
            client_count,
            read_ratio * 100,
            duration_seconds,
        )

        stop_event = threading.Event()
        lock = threading.Lock()
        total_ops = 0
        successful_ops = 0
        failed_ops = 0
        read_ops = 0
        write_ops = 0

        def worker() -> None:
            nonlocal total_ops, successful_ops, failed_ops, read_ops, write_ops
            rng = random.Random(seed + client_count)
            while not stop_event.is_set():
                is_read = rng.random() < read_ratio
                try:
                    if is_read:
                        op_type = rng.choice(["1hop", "point", "indexed", "agg"])
                        if op_type == "1hop" and start_nodes:
                            node = rng.choice(start_nodes)
                            adapter.one_hop(node)
                        elif op_type == "point" and start_nodes:
                            node = rng.choice(start_nodes)
                            adapter.point_lookup(node)
                        elif op_type == "indexed":
                            adapter.indexed_lookup("country", "SK")
                        else:
                            adapter.aggregation(group_by_property)
                        with lock:
                            read_ops += 1
                    else:
                        adapter.write_operation()
                        with lock:
                            write_ops += 1
                    with lock:
                        successful_ops += 1
                except Exception:
                    with lock:
                        failed_ops += 1
                with lock:
                    total_ops += 1

        t0 = time.perf_counter()
        with ThreadPoolExecutor(max_workers=client_count) as executor:
            futures = [executor.submit(worker) for _ in range(client_count)]
            time.sleep(duration_seconds)
            stop_event.set()
            for f in futures:
                f.result()
        t1 = time.perf_counter()

        total_duration = t1 - t0
        result = MixedWorkloadResult(
            total_operations=total_ops,
            successful_operations=successful_ops,
            failed_operations=failed_ops,
            total_duration_seconds=total_duration,
            qps=successful_ops / total_duration if total_duration > 0 else 0,
            read_qps=read_ops / total_duration if total_duration > 0 else 0,
            write_qps=write_ops / total_duration if total_duration > 0 else 0,
            error_rate=failed_ops / total_ops if total_ops > 0 else 0,
            client_count=client_count,
            read_ratio=read_ratio,
        )
        all_results[f"clients_{client_count}"] = result.to_dict()

        logger.info(
            "  clients=%d: QPS=%.1f, Read QPS=%.1f, Write QPS=%.1f, Errors=%d (%.2f%%)",
            client_count,
            result.qps,
            result.read_qps,
            result.write_qps,
            failed_ops,
            result.error_rate * 100,
        )

    return all_results
