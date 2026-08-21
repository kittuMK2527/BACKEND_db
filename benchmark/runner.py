"""Benchmark runner.

Orchestrates the full benchmark lifecycle for any platform:
CONNECT -> VERIFY -> LOAD -> VERIFY COUNTS -> WARM-UP -> MEASURE -> SAVE -> REPORT

The runner contains NO database-specific logic. All query syntax lives inside adapters.
"""

from __future__ import annotations

import csv
import json
import logging
import os
import random
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from adapters.base import BaseAdapter
from benchmark.metrics import (
    BenchmarkResult,
    IngestionResult,
    MixedWorkloadResult,
    LatencyStats,
    calculate_latency_stats,
)

logger = logging.getLogger(__name__)


class BenchmarkRunner:
    """Runs the complete benchmark suite against a single platform adapter."""

    def __init__(
        self,
        adapter: BaseAdapter,
        config: dict[str, Any],
        output_base: str = "results",
    ) -> None:
        self.adapter = adapter
        self.config = config
        self.output_base = Path(output_base)
        self.seed = config.get("benchmark", {}).get("seed", 42)
        self.warmup_iterations = config.get("benchmark", {}).get("warmup_iterations", 20)
        self.measured_iterations = config.get("benchmark", {}).get("measured_iterations", 100)
        self.run_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        self._start_nodes: list[int] = []

    # ------------------------------------------------------------------
    # Full lifecycle
    # ------------------------------------------------------------------

    def run_full_benchmark(
        self,
        nodes_path: str,
        relationships_path: str,
    ) -> dict[str, Any]:
        """Execute the complete benchmark lifecycle for one platform.

        Returns a dictionary of all results.
        """
        platform = self.adapter.config.get("platform", "unknown")
        logger.info("=== Starting benchmark for %s ===", platform)
        results: dict[str, Any] = {"platform": platform, "workloads": {}}

        # Step 1: Connect
        logger.info("[%s] Connecting ...", platform)
        self.adapter.connect()

        # Step 2: Reset database
        logger.info("[%s] Resetting database ...", platform)
        self.adapter.reset()

        # Step 3: Load nodes
        logger.info("[%s] Loading nodes ...", platform)
        t0 = time.perf_counter()
        nodes_loaded = self.adapter.load_nodes(nodes_path)
        t1 = time.perf_counter()
        node_load_time = t1 - t0
        logger.info("[%s] Loaded %d nodes in %.2fs", platform, nodes_loaded, node_load_time)

        # Step 4: Load relationships
        logger.info("[%s] Loading relationships ...", platform)
        t0 = time.perf_counter()
        rels_loaded = self.adapter.load_relationships(relationships_path)
        t1 = time.perf_counter()
        rel_load_time = t1 - t0
        logger.info("[%s] Loaded %d relationships in %.2fs", platform, rels_loaded, rel_load_time)

        total_load_time = node_load_time + rel_load_time

        # Step 5: Verify dataset
        logger.info("[%s] Verifying dataset ...", platform)
        db_counts = self.adapter.verify_dataset()
        logger.info("[%s] Database counts: %s", platform, db_counts)

        ingestion = IngestionResult(
            load_time_seconds=total_load_time,
            nodes_loaded=nodes_loaded,
            relationships_loaded=rels_loaded,
            nodes_per_second=nodes_loaded / total_load_time if total_load_time > 0 else 0,
            relationships_per_second=rels_loaded / total_load_time if total_load_time > 0 else 0,
            method="adapter.load_nodes() + adapter.load_relationships()",
        )
        results["ingestion"] = ingestion.to_dict()

        # Step 6: Prepare start nodes (deterministic)
        self._prepare_start_nodes(db_counts.get("nodes", 0))

        # Step 7: Traversal benchmark
        logger.info("[%s] Running traversal benchmark ...", platform)
        traversal_results = self._run_traversal_benchmark()
        results["workloads"]["traversal"] = traversal_results

        # Step 8: Lookup benchmark
        logger.info("[%s] Running lookup benchmark ...", platform)
        lookup_results = self._run_lookup_benchmark()
        results["workloads"]["lookup"] = lookup_results

        # Step 9: Aggregation benchmark
        logger.info("[%s] Running aggregation benchmark ...", platform)
        agg_results = self._run_aggregation_benchmark()
        results["workloads"]["aggregation"] = agg_results

        # Step 10: Mixed workload benchmark
        logger.info("[%s] Running mixed workload benchmark ...", platform)
        mixed_results = self._run_mixed_benchmark()
        results["workloads"]["mixed"] = mixed_results

        # Step 11: Resource info
        results["resource_info"] = self.adapter.get_resource_info().__dict__

        # Step 12: Disconnect
        self.adapter.disconnect()
        logger.info("=== Benchmark complete for %s ===", platform)

        return results

    # ------------------------------------------------------------------
    # Start nodes
    # ------------------------------------------------------------------

    def _prepare_start_nodes(self, node_count: int) -> None:
        """Select deterministic random start nodes."""
        rng = random.Random(self.seed)
        max_id = node_count - 1
        self._start_nodes = sorted(set(rng.randint(0, max_id) for _ in range(100)))
        logger.info("Prepared %d start nodes (seed=%d)", len(self._start_nodes), self.seed)

    # ------------------------------------------------------------------
    # Traversal benchmark
    # ------------------------------------------------------------------

    def _run_traversal_benchmark(self) -> dict[str, Any]:
        """Run 1-hop, 2-hop, 3-hop traversal benchmarks."""
        results: dict[str, Any] = {}
        hops_funcs = {
            1: self.adapter.one_hop,
            2: self.adapter.two_hop,
            3: self.adapter.three_hop,
        }

        for hop_count, func in hops_funcs.items():
            workload_name = f"{hop_count}_hop"
            raw_latencies: list[float] = []
            errors = 0

            # Warm-up
            logger.info("  Warm-up: %s (%d iterations)", workload_name, self.warmup_iterations)
            for i in range(self.warmup_iterations):
                node_idx = i % len(self._start_nodes)
                try:
                    _ = func(self._start_nodes[node_idx])
                except Exception as e:
                    logger.warning("  Warm-up error: %s", e)

            # Measured
            logger.info("  Measuring: %s (%d iterations)", workload_name, self.measured_iterations)
            for i in range(self.measured_iterations):
                node_idx = i % len(self._start_nodes)
                try:
                    t0 = time.perf_counter()
                    _ = func(self._start_nodes[node_idx])
                    t1 = time.perf_counter()
                    raw_latencies.append((t1 - t0) * 1000)  # ms
                except Exception as e:
                    errors += 1
                    logger.error("  Measurement error [%d]: %s", i, e)

            stats = calculate_latency_stats(raw_latencies)
            result = BenchmarkResult(
                platform=self.adapter.config.get("platform", "unknown"),
                workload=workload_name,
                timestamp=datetime.now(timezone.utc).isoformat(),
                raw_latencies_ms=raw_latencies,
                stats=stats,
                success_count=len(raw_latencies),
                error_count=errors,
            )
            results[workload_name] = result.to_dict()
            results[workload_name]["raw_latencies_ms"] = raw_latencies

        return results

    # ------------------------------------------------------------------
    # Lookup benchmark
    # ------------------------------------------------------------------

    def _run_lookup_benchmark(self) -> dict[str, Any]:
        """Run point lookup and indexed lookup benchmarks."""
        results: dict[str, Any] = {}
        indexed_property = self.config.get("workloads", {}).get("lookup", {}).get("indexed_property", "country")

        # Point lookup
        raw_latencies: list[float] = []
        errors = 0

        # Warm-up
        for i in range(min(self.warmup_iterations, len(self._start_nodes))):
            try:
                _ = self.adapter.point_lookup(self._start_nodes[i])
            except Exception:
                pass

        # Measured
        for i in range(min(self.measured_iterations, len(self._start_nodes))):
            try:
                t0 = time.perf_counter()
                _ = self.adapter.point_lookup(self._start_nodes[i])
                t1 = time.perf_counter()
                raw_latencies.append((t1 - t0) * 1000)
            except Exception as e:
                errors += 1
                logger.error("Point lookup error [%d]: %s", i, e)

        stats = calculate_latency_stats(raw_latencies)
        results["point_lookup"] = BenchmarkResult(
            platform=self.adapter.config.get("platform", "unknown"),
            workload="point_lookup",
            timestamp=datetime.now(timezone.utc).isoformat(),
            raw_latencies_ms=raw_latencies,
            stats=stats,
            success_count=len(raw_latencies),
            error_count=errors,
        ).to_dict()
        results["point_lookup"]["raw_latencies_ms"] = raw_latencies

        # Indexed lookup
        raw_latencies = []
        errors = 0
        test_values = ["US", "SK", "CZ", "PL", "HU"]  # common Pokec countries

        for i in range(self.measured_iterations):
            value = test_values[i % len(test_values)]
            try:
                t0 = time.perf_counter()
                _ = self.adapter.indexed_lookup(indexed_property, value)
                t1 = time.perf_counter()
                raw_latencies.append((t1 - t0) * 1000)
            except Exception as e:
                errors += 1
                logger.error("Indexed lookup error [%d]: %s", i, e)

        stats = calculate_latency_stats(raw_latencies)
        results["indexed_lookup"] = BenchmarkResult(
            platform=self.adapter.config.get("platform", "unknown"),
            workload="indexed_lookup",
            timestamp=datetime.now(timezone.utc).isoformat(),
            raw_latencies_ms=raw_latencies,
            stats=stats,
            success_count=len(raw_latencies),
            error_count=errors,
        ).to_dict()
        results["indexed_lookup"]["raw_latencies_ms"] = raw_latencies

        return results

    # ------------------------------------------------------------------
    # Aggregation benchmark
    # ------------------------------------------------------------------

    def _run_aggregation_benchmark(self) -> dict[str, Any]:
        """Run aggregation benchmark."""
        group_by = self.config.get("workloads", {}).get("aggregation", {}).get("group_by_property", "country")
        raw_latencies: list[float] = []
        errors = 0

        # Warm-up
        for _ in range(self.warmup_iterations):
            try:
                _ = self.adapter.aggregation(group_by)
            except Exception:
                pass

        # Measured
        for _ in range(self.measured_iterations):
            try:
                t0 = time.perf_counter()
                _ = self.adapter.aggregation(group_by)
                t1 = time.perf_counter()
                raw_latencies.append((t1 - t0) * 1000)
            except Exception as e:
                errors += 1
                logger.error("Aggregation error: %s", e)

        stats = calculate_latency_stats(raw_latencies)
        return BenchmarkResult(
            platform=self.adapter.config.get("platform", "unknown"),
            workload="aggregation",
            timestamp=datetime.now(timezone.utc).isoformat(),
            raw_latencies_ms=raw_latencies,
            stats=stats,
            success_count=len(raw_latencies),
            error_count=errors,
        ).to_dict()

    # ------------------------------------------------------------------
    # Mixed workload
    # ------------------------------------------------------------------

    def _run_mixed_benchmark(self) -> dict[str, Any]:
        """Run mixed concurrent read/write workload."""
        import threading
        from concurrent.futures import ThreadPoolExecutor, as_completed

        mixed_config = self.config.get("workloads", {}).get("mixed", {})
        client_counts = mixed_config.get("client_counts", [1, 10, 40])
        read_ratio = mixed_config.get("read_ratio", 0.7)
        duration_seconds = mixed_config.get("duration_seconds", 30)
        group_by = self.config.get("workloads", {}).get("aggregation", {}).get("group_by_property", "country")

        all_results: dict[str, Any] = {}

        for client_count in client_counts:
            logger.info("  Mixed workload: %d clients, %.0f%% reads, %ds duration",
                       client_count, read_ratio * 100, duration_seconds)

            total_ops = 0
            successful_ops = 0
            failed_ops = 0
            read_ops = 0
            write_ops = 0
            lock = threading.Lock()
            stop_event = threading.Event()

            def worker() -> None:
                nonlocal total_ops, successful_ops, failed_ops, read_ops, write_ops
                rng = random.Random(self.seed + client_count)
                while not stop_event.is_set():
                    is_read = rng.random() < read_ratio
                    try:
                        if is_read:
                            op_type = rng.choice(["1hop", "point", "indexed", "agg"])
                            if op_type == "1hop":
                                node = rng.choice(self._start_nodes) if self._start_nodes else 0
                                self.adapter.one_hop(node)
                            elif op_type == "point":
                                node = rng.choice(self._start_nodes) if self._start_nodes else 0
                                self.adapter.point_lookup(node)
                            elif op_type == "indexed":
                                self.adapter.indexed_lookup("country", "SK")
                            else:
                                self.adapter.aggregation(group_by)
                            with lock:
                                read_ops += 1
                                successful_ops += 1
                        else:
                            success = self.adapter.write_operation(rng=rng)
                            with lock:
                                if success:
                                    write_ops += 1
                                    successful_ops += 1
                                else:
                                    failed_ops += 1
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

        return all_results

    # ------------------------------------------------------------------
    # Save results
    # ------------------------------------------------------------------

    def save_results(self, results: dict[str, Any]) -> str:
        """Save results to JSON and raw CSV files.

        Returns the path to the results directory.
        """
        platform = results["platform"]
        output_dir = self.output_base / "raw" / self.run_date / platform
        output_dir.mkdir(parents=True, exist_ok=True)

        # Save JSON summary
        json_path = output_dir / "benchmark_results.json"
        with open(json_path, "w") as f:
            json.dump(results, f, indent=2, default=str)

        # Save raw latencies as CSV
        for workload, data in results.get("workloads", {}).items():
            csv_path = output_dir / f"{workload}_raw.csv"
            _save_raw_csv(csv_path, results["platform"], workload, data)

        logger.info("Results saved to %s", output_dir)
        return str(output_dir)


def _save_raw_csv(
    path: Path,
    platform: str,
    workload: str,
    data: dict[str, Any],
) -> None:
    """Save raw latency measurements to CSV.

    Handles both flat workloads (e.g. aggregation with raw_latencies_ms)
    and nested workloads (e.g. traversal with 1_hop/2_hop/3_hop sub-keys,
    lookup with point_lookup/indexed_lookup, mixed with clients_N).
    """
    with open(path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["platform", "workload", "iteration", "latency_ms", "success", "error", "timestamp"])

        def _write_latencies(sub_workload: str, latencies: list[float], timestamp: str = "") -> None:
            for i, lat in enumerate(latencies, 1):
                writer.writerow([platform, sub_workload, i, f"{lat:.4f}", "true", "", timestamp])

        # Flat workload: data has raw_latencies_ms at top level (e.g. aggregation)
        if "raw_latencies_ms" in data:
            _write_latencies(workload, data["raw_latencies_ms"], data.get("timestamp", ""))
        else:
            # Nested workload: iterate sub-keys
            for sub_key, sub_data in data.items():
                if isinstance(sub_data, dict) and "raw_latencies_ms" in sub_data:
                    _write_latencies(sub_key, sub_data["raw_latencies_ms"], sub_data.get("timestamp", ""))
