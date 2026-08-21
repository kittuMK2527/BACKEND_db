"""Ingestion workload.

Measures bulk loading of nodes and relationships into a graph database.
Timing excludes dataset download time — only database loading is measured.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from adapters.base import BaseAdapter
from benchmark.metrics import IngestionResult

logger = logging.getLogger(__name__)


def run_ingestion(
    adapter: BaseAdapter,
    nodes_path: str,
    relationships_path: str,
) -> IngestionResult:
    """Execute ingestion benchmark for a single adapter.

    Args:
        adapter: Connected and reset database adapter.
        nodes_path: Path to nodes CSV file.
        relationships_path: Path to relationships CSV file.

    Returns:
        IngestionResult with timing and throughput metrics.
    """
    logger.info("Starting ingestion benchmark ...")

    # Load nodes
    t0 = time.perf_counter()
    nodes_loaded = adapter.load_nodes(nodes_path)
    t1 = time.perf_counter()
    node_time = t1 - t0
    logger.info("Loaded %d nodes in %.2fs", nodes_loaded, node_time)

    # Load relationships
    t0 = time.perf_counter()
    rels_loaded = adapter.load_relationships(relationships_path)
    t1 = time.perf_counter()
    rel_time = t1 - t0
    logger.info("Loaded %d relationships in %.2fs", rels_loaded, rel_time)

    total_time = node_time + rel_time

    result = IngestionResult(
        load_time_seconds=total_time,
        nodes_loaded=nodes_loaded,
        relationships_loaded=rels_loaded,
        nodes_per_second=nodes_loaded / total_time if total_time > 0 else 0,
        relationships_per_second=rels_loaded / total_time if total_time > 0 else 0,
        method="adapter.load_nodes() + adapter.load_relationships()",
    )

    logger.info(
        "Ingestion complete: %d nodes/s, %d rels/s",
        result.nodes_per_second,
        result.relationships_per_second,
    )
    return result
