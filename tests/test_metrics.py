"""Unit tests for metrics calculation module."""

import math
import pytest
from benchmark.metrics import (
    LatencyStats,
    calculate_latency_stats,
    calculate_throughput,
)


class TestCalculateLatencyStats:
    """Tests for calculate_latency_stats function."""

    def test_empty_list(self):
        stats = calculate_latency_stats([])
        assert stats.count == 0
        assert stats.mean_ms == 0.0

    def test_single_value(self):
        stats = calculate_latency_stats([5.0])
        assert stats.count == 1
        assert stats.mean_ms == 5.0
        assert stats.min_ms == 5.0
        assert stats.max_ms == 5.0

    def test_known_values(self):
        # 10 values: 1.0 through 10.0
        data = list(range(1, 11))
        stats = calculate_latency_stats([float(x) for x in data])
        assert stats.count == 10
        assert stats.mean_ms == pytest.approx(5.5)
        assert stats.min_ms == 1.0
        assert stats.max_ms == 10.0
        assert stats.median_ms == pytest.approx(5.5)

    def test_p50_p95_ordering(self):
        # p50 <= p95 always
        data = [float(x) for x in range(100)]
        stats = calculate_latency_stats(data)
        assert stats.p50_ms <= stats.p95_ms

    def test_std_dev_zero_for_identical_values(self):
        data = [3.0] * 10
        stats = calculate_latency_stats(data)
        assert stats.std_dev_ms == 0.0

    def test_std_dev_positive_for_varying_values(self):
        data = [1.0, 2.0, 3.0, 4.0, 5.0]
        stats = calculate_latency_stats(data)
        assert stats.std_dev_ms > 0.0

    def test_to_dict(self):
        stats = calculate_latency_stats([1.0, 2.0, 3.0])
        d = stats.to_dict()
        assert "p50_ms" in d
        assert "p95_ms" in d
        assert "mean_ms" in d
        assert isinstance(d["p50_ms"], float)


class TestCalculateThroughput:
    """Tests for calculate_throughput function."""

    def test_zero_duration(self):
        tp = calculate_throughput(100, 0)
        assert tp.ops_per_second == 0.0

    def test_normal_throughput(self):
        tp = calculate_throughput(1000, 10.0)
        assert tp.ops_per_second == 100.0
        assert tp.total_operations == 1000

    def test_negative_duration(self):
        tp = calculate_throughput(100, -1.0)
        assert tp.ops_per_second == 0.0

    def test_to_dict(self):
        tp = calculate_throughput(500, 5.0)
        d = tp.to_dict()
        assert d["total_operations"] == 500
        assert d["ops_per_second"] == 100.0


class TestLatencyStatsDataclass:
    """Tests for LatencyStats dataclass."""

    def test_defaults(self):
        stats = LatencyStats()
        assert stats.count == 0
        assert stats.mean_ms == 0.0

    def test_to_dict_rounding(self):
        stats = LatencyStats(p50_ms=1.23456789)
        d = stats.to_dict()
        assert d["p50_ms"] == 1.2346  # rounded to 4 decimal places
