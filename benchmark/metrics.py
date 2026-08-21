"""Metrics calculation module.

All statistics are computed from actual raw measurements. No values are
hard-coded or fabricated.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class LatencyStats:
    """Latency statistics for a set of measurements."""

    count: int = 0
    mean_ms: float = 0.0
    median_ms: float = 0.0
    p50_ms: float = 0.0
    p95_ms: float = 0.0
    min_ms: float = 0.0
    max_ms: float = 0.0
    std_dev_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "count": self.count,
            "mean_ms": round(self.mean_ms, 4),
            "median_ms": round(self.median_ms, 4),
            "p50_ms": round(self.p50_ms, 4),
            "p95_ms": round(self.p95_ms, 4),
            "min_ms": round(self.min_ms, 4),
            "max_ms": round(self.max_ms, 4),
            "std_dev_ms": round(self.std_dev_ms, 4),
        }


@dataclass
class ThroughputStats:
    """Throughput statistics."""

    total_operations: int = 0
    duration_seconds: float = 0.0
    ops_per_second: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_operations": self.total_operations,
            "duration_seconds": round(self.duration_seconds, 4),
            "ops_per_second": round(self.ops_per_second, 4),
        }


@dataclass
class IngestionResult:
    """Ingestion benchmark result."""

    load_time_seconds: float = 0.0
    nodes_loaded: int = 0
    relationships_loaded: int = 0
    nodes_per_second: float = 0.0
    relationships_per_second: float = 0.0
    method: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "load_time_seconds": round(self.load_time_seconds, 4),
            "nodes_loaded": self.nodes_loaded,
            "relationships_loaded": self.relationships_loaded,
            "nodes_per_second": round(self.nodes_per_second, 2),
            "relationships_per_second": round(self.relationships_per_second, 2),
            "method": self.method,
        }


@dataclass
class MixedWorkloadResult:
    """Mixed workload (concurrent read/write) result."""

    total_operations: int = 0
    successful_operations: int = 0
    failed_operations: int = 0
    total_duration_seconds: float = 0.0
    qps: float = 0.0
    read_qps: float = 0.0
    write_qps: float = 0.0
    error_rate: float = 0.0
    client_count: int = 0
    read_ratio: float = 0.7

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_operations": self.total_operations,
            "successful_operations": self.successful_operations,
            "failed_operations": self.failed_operations,
            "total_duration_seconds": round(self.total_duration_seconds, 4),
            "qps": round(self.qps, 2),
            "read_qps": round(self.read_qps, 2),
            "write_qps": round(self.write_qps, 2),
            "error_rate": round(self.error_rate, 4),
            "client_count": self.client_count,
            "read_ratio": self.read_ratio,
        }


@dataclass
class BenchmarkResult:
    """Complete result for a single platform + workload combination."""

    platform: str = ""
    workload: str = ""
    timestamp: str = ""
    raw_latencies_ms: list[float] = field(default_factory=list)
    stats: LatencyStats = field(default_factory=LatencyStats)
    success_count: int = 0
    error_count: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        result = {
            "platform": self.platform,
            "workload": self.workload,
            "timestamp": self.timestamp,
            "stats": self.stats.to_dict(),
            "success_count": self.success_count,
            "error_count": self.error_count,
            "metadata": self.metadata,
        }
        # Include raw latencies if present
        if self.raw_latencies_ms:
            result["raw_latencies_ms"] = self.raw_latencies_ms
        return result


def calculate_latency_stats(latencies_ms: list[float]) -> LatencyStats:
    """Calculate comprehensive latency statistics from raw measurements.

    Args:
        latencies_ms: List of latency values in milliseconds.

    Returns:
        LatencyStats with p50, p95, mean, min, max, std_dev.
    """
    if not latencies_ms:
        return LatencyStats()

    arr = np.array(latencies_ms, dtype=np.float64)

    return LatencyStats(
        count=len(arr),
        mean_ms=float(np.mean(arr)),
        median_ms=float(np.median(arr)),
        p50_ms=float(np.percentile(arr, 50)),
        p95_ms=float(np.percentile(arr, 95)),
        min_ms=float(np.min(arr)),
        max_ms=float(np.max(arr)),
        std_dev_ms=float(np.std(arr)),
    )


def calculate_throughput(total_operations: int, duration_seconds: float) -> ThroughputStats:
    """Calculate throughput from operation count and wall-clock time."""
    if duration_seconds <= 0:
        return ThroughputStats(
            total_operations=total_operations,
            duration_seconds=duration_seconds,
            ops_per_second=0.0,
        )
    return ThroughputStats(
        total_operations=total_operations,
        duration_seconds=duration_seconds,
        ops_per_second=total_operations / duration_seconds,
    )
