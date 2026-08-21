"""Reporting module.

Generates Markdown tables and charts from raw benchmark results.
No values are fabricated — all output comes from actual CSV/JSON measurements.
"""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def generate_markdown_report(
    results_dir: str,
    output_path: str | None = None,
) -> str:
    """Generate a Markdown report from raw results.

    Args:
        results_dir: Directory containing per-platform result JSONs.
        output_path: Optional path to write the Markdown file.

    Returns:
        The generated Markdown string.
    """
    results_path = Path(results_dir)
    all_results: dict[str, dict[str, Any]] = {}

    # Load all platform results
    for platform_dir in sorted(results_path.iterdir()):
        if not platform_dir.is_dir():
            continue
        json_file = platform_dir / "benchmark_results.json"
        if json_file.exists():
            with open(json_file) as f:
                all_results[platform_dir.name] = json.load(f)

    if not all_results:
        logger.warning("No results found in %s", results_dir)
        return "# No Results Found\n\nNo benchmark results were found in the specified directory."

    lines: list[str] = []
    lines.append("# Graph Database Cloud Benchmark — Results\n")

    # Ingestion table
    lines.append("## Ingestion Performance\n")
    lines.append("| Platform | Load Time (s) | Nodes/sec | Relationships/sec | Method |")
    lines.append("|----------|--------------|-----------|-------------------|--------|")
    for platform, data in all_results.items():
        ing = data.get("ingestion", {})
        lines.append(
            f"| {platform} "
            f"| {ing.get('load_time_seconds', 'N/A')} "
            f"| {ing.get('nodes_per_second', 'N/A')} "
            f"| {ing.get('relationships_per_second', 'N/A')} "
            f"| {ing.get('method', 'N/A')} |"
        )
    lines.append("")

    # Traversal table
    lines.append("## Traversal Latency\n")
    lines.append("| Platform | 1-hop p50 (ms) | 1-hop p95 (ms) | 2-hop p50 (ms) | 2-hop p95 (ms) | 3-hop p50 (ms) | 3-hop p95 (ms) |")
    lines.append("|----------|----------------|----------------|----------------|----------------|----------------|----------------|")
    for platform, data in all_results.items():
        workloads = data.get("workloads", {})
        traversal = workloads.get("traversal", {})
        cells = [platform]
        for hop in ["1_hop", "2_hop", "3_hop"]:
            stats = traversal.get(hop, {}).get("stats", {})
            cells.append(str(stats.get("p50_ms", "N/A")))
            cells.append(str(stats.get("p95_ms", "N/A")))
        lines.append("| " + " | ".join(cells) + " |")
    lines.append("")

    # Lookup table
    lines.append("## Lookup Latency\n")
    lines.append("| Platform | Point p50 (ms) | Point p95 (ms) | Indexed p50 (ms) | Indexed p95 (ms) |")
    lines.append("|----------|----------------|----------------|------------------|------------------|")
    for platform, data in all_results.items():
        workloads = data.get("workloads", {})
        lookup = workloads.get("lookup", {})
        point = lookup.get("point_lookup", {}).get("stats", {})
        indexed = lookup.get("indexed_lookup", {}).get("stats", {})
        lines.append(
            f"| {platform} "
            f"| {point.get('p50_ms', 'N/A')} "
            f"| {point.get('p95_ms', 'N/A')} "
            f"| {indexed.get('p50_ms', 'N/A')} "
            f"| {indexed.get('p95_ms', 'N/A')} |"
        )
    lines.append("")

    # Aggregation table
    lines.append("## Aggregation Latency\n")
    lines.append("| Platform | p50 (ms) | p95 (ms) | Mean (ms) | Errors |")
    lines.append("|----------|----------|----------|-----------|--------|")
    for platform, data in all_results.items():
        stats = data.get("workloads", {}).get("aggregation", {}).get("stats", {})
        error_count = data.get("workloads", {}).get("aggregation", {}).get("error_count", "N/A")
        lines.append(
            f"| {platform} "
            f"| {stats.get('p50_ms', 'N/A')} "
            f"| {stats.get('p95_ms', 'N/A')} "
            f"| {stats.get('mean_ms', 'N/A')} "
            f"| {error_count} |"
        )
    lines.append("")

    # Mixed workload table
    lines.append("## Mixed Workload (Concurrent Read/Write)\n")
    lines.append("| Platform | Clients | QPS | Read QPS | Write QPS | Error Rate |")
    lines.append("|----------|---------|-----|----------|-----------|------------|")
    for platform, data in all_results.items():
        mixed = data.get("workloads", {}).get("mixed", {})
        for clients_key, client_data in sorted(mixed.items()):
            if clients_key.startswith("clients_"):
                lines.append(
                    f"| {platform} "
                    f"| {client_data.get('client_count', 'N/A')} "
                    f"| {client_data.get('qps', 'N/A')} "
                    f"| {client_data.get('read_qps', 'N/A')} "
                    f"| {client_data.get('write_qps', 'N/A')} "
                    f"| {client_data.get('error_rate', 'N/A')} |"
                )
    lines.append("")

    # Resource footprint table
    lines.append("## Resource Footprint\n")
    lines.append("| Platform | vCPU | RAM | Storage | Other |")
    lines.append("|----------|------|-----|---------|-------|")
    for platform, data in all_results.items():
        res = data.get("resource_info", {})
        other = res.get("other", {})
        other_str = ", ".join(f"{k}={v}" for k, v in other.items()) if other else "N/A"
        lines.append(
            f"| {platform} "
            f"| {res.get('vcpu', 'N/A')} "
            f"| {res.get('ram_mb', 'N/A')} MB "
            f"| {res.get('storage_gb', 'N/A')} GB "
            f"| {other_str} |"
        )
    lines.append("")

    report = "\n".join(lines)

    if output_path:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w") as f:
            f.write(report)
        logger.info("Report written to %s", output_path)

    return report


def generate_charts(results_dir: str, charts_dir: str | None = None) -> list[str]:
    """Generate charts from raw CSV results.

    Returns list of chart file paths created.
    """
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
        import pandas as pd
    except ImportError:
        logger.warning("matplotlib/pandas not installed. Skipping chart generation.")
        return []

    results_path = Path(results_dir)
    charts_path = Path(charts_dir or results_dir).parent / "charts"
    charts_path.mkdir(parents=True, exist_ok=True)
    created_charts: list[str] = []

    # Collect all platform data
    platform_data: dict[str, dict[str, Any]] = {}
    for platform_dir in sorted(results_path.iterdir()):
        if not platform_dir.is_dir():
            continue
        json_file = platform_dir / "benchmark_results.json"
        if json_file.exists():
            with open(json_file) as f:
                platform_data[platform_dir.name] = json.load(f)

    if not platform_data:
        logger.warning("No results to chart.")
        return []

    platforms = list(platform_data.keys())

    # Chart 1: Ingestion throughput
    fig, ax = plt.subplots(figsize=(10, 6))
    x = np.arange(len(platforms))
    width = 0.35
    nodes_sec = [platform_data[p].get("ingestion", {}).get("nodes_per_second", 0) for p in platforms]
    rels_sec = [platform_data[p].get("ingestion", {}).get("relationships_per_second", 0) for p in platforms]
    ax.bar(x - width / 2, nodes_sec, width, label="Nodes/sec")
    ax.bar(x + width / 2, rels_sec, width, label="Relationships/sec")
    ax.set_xlabel("Platform")
    ax.set_ylabel("Throughput")
    ax.set_title("Ingestion Throughput by Platform")
    ax.set_xticks(x)
    ax.set_xticklabels(platforms, rotation=45)
    ax.legend()
    plt.tight_layout()
    path = str(charts_path / "ingestion_throughput.png")
    fig.savefig(path)
    plt.close(fig)
    created_charts.append(path)

    # Chart 2: Traversal latency (p50)
    fig, ax = plt.subplots(figsize=(10, 6))
    hops = ["1_hop", "2_hop", "3_hop"]
    x = np.arange(len(platforms))
    width = 0.25
    for i, hop in enumerate(hops):
        p50s = [platform_data[p].get("workloads", {}).get("traversal", {}).get(hop, {}).get("stats", {}).get("p50_ms", 0) for p in platforms]
        ax.bar(x + i * width, p50s, width, label=f"{hop.replace('_', '-')} p50")
    ax.set_xlabel("Platform")
    ax.set_ylabel("Latency (ms)")
    ax.set_title("Traversal Latency (p50) by Platform")
    ax.set_xticks(x + width)
    ax.set_xticklabels(platforms, rotation=45)
    ax.legend()
    plt.tight_layout()
    path = str(charts_path / "traversal_latency.png")
    fig.savefig(path)
    plt.close(fig)
    created_charts.append(path)

    # Chart 3: Lookup latency
    fig, ax = plt.subplots(figsize=(10, 6))
    x = np.arange(len(platforms))
    width = 0.35
    point_p50 = [platform_data[p].get("workloads", {}).get("lookup", {}).get("point_lookup", {}).get("stats", {}).get("p50_ms", 0) for p in platforms]
    indexed_p50 = [platform_data[p].get("workloads", {}).get("lookup", {}).get("indexed_lookup", {}).get("stats", {}).get("p50_ms", 0) for p in platforms]
    ax.bar(x - width / 2, point_p50, width, label="Point Lookup p50")
    ax.bar(x + width / 2, indexed_p50, width, label="Indexed Lookup p50")
    ax.set_xlabel("Platform")
    ax.set_ylabel("Latency (ms)")
    ax.set_title("Lookup Latency (p50) by Platform")
    ax.set_xticks(x)
    ax.set_xticklabels(platforms, rotation=45)
    ax.legend()
    plt.tight_layout()
    path = str(charts_path / "lookup_latency.png")
    fig.savefig(path)
    plt.close(fig)
    created_charts.append(path)

    # Chart 4: Concurrency vs QPS
    fig, ax = plt.subplots(figsize=(10, 6))
    client_counts = set()
    for pdata in platform_data.values():
        mixed = pdata.get("workloads", {}).get("mixed", {})
        for key in mixed:
            if key.startswith("clients_"):
                client_counts.add(mixed[key].get("client_count", 0))
    client_counts = sorted(client_counts)
    for platform in platforms:
        mixed = platform_data[platform].get("workloads", {}).get("mixed", {})
        qs = []
        for cc in client_counts:
            for key, val in mixed.items():
                if key.startswith("clients_") and val.get("client_count") == cc:
                    qs.append(val.get("qps", 0))
                    break
            else:
                qs.append(0)
        ax.plot(client_counts, qs, marker="o", label=platform)
    ax.set_xlabel("Concurrent Clients")
    ax.set_ylabel("QPS")
    ax.set_title("Concurrency vs QPS by Platform")
    ax.legend()
    plt.tight_layout()
    path = str(charts_path / "concurrency_qps.png")
    fig.savefig(path)
    plt.close(fig)
    created_charts.append(path)

    logger.info("Generated %d charts in %s", len(created_charts), charts_path)
    return created_charts
