"""Validation module for dataset integrity and benchmark configuration.

Ensures dataset counts match expected values before and after loading.
"""

from __future__ import annotations

import csv
import logging
import os
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class DatasetValidationError(Exception):
    """Raised when dataset validation fails."""


class ConfigValidationError(Exception):
    """Raised when configuration validation fails."""


def validate_dataset_files(
    nodes_path: str,
    relationships_path: str,
    expected_nodes: int | None = None,
    expected_relationships: int | None = None,
) -> dict[str, Any]:
    """Validate dataset CSV files exist and have expected structure.

    Args:
        nodes_path: Path to nodes CSV file.
        relationships_path: Path to relationships CSV file.
        expected_nodes: Expected number of nodes (None to skip count check).
        expected_relationships: Expected number of relationships (None to skip count check).

    Returns:
        Dictionary with validation results.

    Raises:
        DatasetValidationError: If validation fails.
    """
    results: dict[str, Any] = {"valid": True, "errors": []}

    # Check nodes file
    if not os.path.exists(nodes_path):
        results["valid"] = False
        results["errors"].append(f"Nodes file not found: {nodes_path}")
        raise DatasetValidationError(f"Nodes file not found: {nodes_path}")

    # Check relationships file
    if not os.path.exists(relationships_path):
        results["valid"] = False
        results["errors"].append(f"Relationships file not found: {relationships_path}")
        raise DatasetValidationError(f"Relationships file not found: {relationships_path}")

    # Count nodes
    node_count = _count_csv_rows(nodes_path)
    results["node_count"] = node_count

    # Count relationships
    rel_count = _count_csv_rows(relationships_path)
    results["relationship_count"] = rel_count

    # Validate expected counts
    if expected_nodes is not None and node_count != expected_nodes:
        results["valid"] = False
        results["errors"].append(
            f"Node count mismatch: expected {expected_nodes}, got {node_count}"
        )

    if expected_relationships is not None and rel_count != expected_relationships:
        results["valid"] = False
        results["errors"].append(
            f"Relationship count mismatch: expected {expected_relationships}, got {rel_count}"
        )

    # Validate CSV structure
    _validate_csv_columns(nodes_path, ["id", "country"], results)
    _validate_csv_columns(relationships_path, ["source", "target"], results)

    if not results["valid"]:
        raise DatasetValidationError(
            f"Dataset validation failed: {'; '.join(results['errors'])}"
        )

    logger.info(
        "Dataset validation passed: %d nodes, %d relationships",
        node_count,
        rel_count,
    )
    return results


def validate_database_counts(
    actual_counts: dict[str, int],
    expected_counts: dict[str, int],
    tolerance: float = 0.01,
) -> dict[str, Any]:
    """Validate database counts match expected counts within tolerance.

    Args:
        actual_counts: {"nodes": N, "relationships": M} from database.
        expected_counts: {"nodes": N, "relationships": M} from dataset.
        tolerance: Allowed fractional deviation (0.01 = 1%).

    Returns:
        Dictionary with validation results.

    Raises:
        DatasetValidationError: If counts differ beyond tolerance.
    """
    results: dict[str, Any] = {"valid": True, "errors": []}

    for key in ["nodes", "relationships"]:
        expected = expected_counts.get(key, 0)
        actual = actual_counts.get(key, 0)

        if expected == 0:
            continue

        deviation = abs(actual - expected) / expected
        if deviation > tolerance:
            results["valid"] = False
            results["errors"].append(
                f"{key} count mismatch: expected {expected}, got {actual} "
                f"(deviation: {deviation:.2%})"
            )
        else:
            logger.info(
                "Database %s count validated: %d (expected %d, deviation %.2f%%)",
                key,
                actual,
                expected,
                deviation * 100,
            )

    if not results["valid"]:
        raise DatasetValidationError(
            f"Database count validation failed: {'; '.join(results['errors'])}"
        )

    return results


def validate_config(config: dict[str, Any]) -> dict[str, Any]:
    """Validate benchmark configuration.

    Args:
        config: Parsed YAML configuration dictionary.

    Returns:
        Dictionary with validation results.

    Raises:
        ConfigValidationError: If configuration is invalid.
    """
    results: dict[str, Any] = {"valid": True, "errors": []}

    # Check required sections
    required_sections = ["benchmark", "dataset", "platforms", "workloads"]
    for section in required_sections:
        if section not in config:
            results["valid"] = False
            results["errors"].append(f"Missing required section: {section}")

    # Validate benchmark settings
    bench = config.get("benchmark", {})
    if "seed" not in bench:
        results["errors"].append("Missing 'seed' in benchmark config")

    warmup = bench.get("warmup_iterations", 0)
    measured = bench.get("measured_iterations", 0)
    if warmup < 0:
        results["valid"] = False
        results["errors"].append("warmup_iterations must be >= 0")
    if measured <= 0:
        results["valid"] = False
        results["errors"].append("measured_iterations must be > 0")

    # Validate dataset settings
    ds = config.get("dataset", {})
    if ds.get("max_nodes", 0) < 100000:
        results["valid"] = False
        results["errors"].append("max_nodes should be >= 100000 for meaningful benchmarks")

    if not results["valid"]:
        raise ConfigValidationError(
            f"Configuration validation failed: {'; '.join(results['errors'])}"
        )

    return results


def _count_csv_rows(file_path: str) -> int:
    """Count data rows in a CSV file (excluding header)."""
    with open(file_path, "r") as f:
        reader = csv.reader(f)
        next(reader, None)  # skip header
        return sum(1 for _ in reader)


def _validate_csv_columns(
    file_path: str, expected_columns: list[str], results: dict[str, Any]
) -> None:
    """Validate CSV file has expected column headers."""
    with open(file_path, "r") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if header is None:
            results["valid"] = False
            results["errors"].append(f"Empty CSV file: {file_path}")
            return

        header_lower = [h.strip().lower() for h in header]
        for col in expected_columns:
            if col.lower() not in header_lower:
                results["valid"] = False
                results["errors"].append(
                    f"Missing column '{col}' in {file_path}. Found: {header}"
                )
