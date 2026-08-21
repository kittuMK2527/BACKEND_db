"""Dataset preparation module.

Cleans the raw soc-Pokec dataset, creates a benchmark subset,
and outputs CSV files suitable for database loading.

All transformations are deterministic (seed=42).
"""

from __future__ import annotations

import csv
import logging
import random
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def prepare_dataset(
    raw_dir: str = "data/raw",
    output_dir: str = "data/benchmark",
    max_nodes: int = 100_000,
    max_relationships: int = 200_000,
    seed: int = 42,
) -> dict[str, Any]:
    """Prepare benchmark dataset from raw soc-Pokec files.

    Steps:
    1. Parse raw profiles and extract (id, country)
    2. Parse raw relationships
    3. Sample max_nodes profiles
    4. Filter relationships to only include sampled nodes
    5. If relationships exceed max_relationships, randomly sample
    6. Output CSV files: nodes.csv, relationships.csv
    7. Output metadata: dataset_info.json

    Args:
        raw_dir: Directory containing raw soc-Pokec files.
        output_dir: Directory for output CSV files.
        max_nodes: Maximum number of nodes in benchmark.
        max_relationships: Maximum number of relationships.
        seed: Random seed for reproducibility.

    Returns:
        Dictionary with preparation statistics.
    """
    rng = random.Random(seed)
    raw_path = Path(raw_dir)
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    # Step 1: Parse profiles
    logger.info("Parsing profiles ...")
    profiles = _parse_profiles(raw_path / "soc-pokec-traits.txt")
    logger.info("Parsed %d profiles", len(profiles))

    # Step 2: Parse relationships
    logger.info("Parsing relationships ...")
    relationships = _parse_relationships(raw_path / "soc-pokec-relationships.txt")
    logger.info("Parsed %d relationships", len(relationships))

    # Step 3: Sample nodes
    if len(profiles) > max_nodes:
        sampled_ids = set(rng.sample(list(profiles.keys()), max_nodes))
        logger.info("Sampled %d nodes from %d", max_nodes, len(profiles))
    else:
        sampled_ids = set(profiles.keys())
        logger.info("Using all %d nodes (below max_nodes=%d)", len(profiles), max_nodes)

    # Step 4: Filter relationships
    filtered_rels = [
        (src, tgt) for src, tgt in relationships
        if src in sampled_ids and tgt in sampled_ids
    ]
    logger.info("Filtered to %d relationships (between sampled nodes)", len(filtered_rels))

    # Step 5: Sample relationships if needed
    if len(filtered_rels) > max_relationships:
        filtered_rels = rng.sample(filtered_rels, max_relationships)
        logger.info("Sampled down to %d relationships", max_relationships)

    # Step 6: Write nodes CSV
    nodes_path = out_path / "nodes.csv"
    with open(nodes_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "country"])
        for node_id in sorted(sampled_ids):
            country = profiles.get(node_id, {}).get("country", "unknown")
            writer.writerow([node_id, country])

    # Write relationships CSV
    rels_path = out_path / "relationships.csv"
    with open(rels_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["source", "target"])
        for src, tgt in filtered_rels:
            writer.writerow([src, tgt])

    # Step 7: Write metadata
    stats = {
        "source": "soc-Pokec (SNAP)",
        "source_url": "https://snap.stanford.edu/data/soc-Pokec.html",
        "license": "Publicly available for research (SNAP)",
        "original_profiles": len(profiles),
        "original_relationships": len(relationships),
        "benchmark_nodes": len(sampled_ids),
        "benchmark_relationships": len(filtered_rels),
        "max_nodes": max_nodes,
        "max_relationships": max_relationships,
        "sampling_method": "random_subset",
        "random_seed": seed,
        "output_files": {
            "nodes": str(nodes_path),
            "relationships": str(rels_path),
        },
    }

    import json
    info_path = out_path / "dataset_info.json"
    with open(info_path, "w") as f:
        json.dump(stats, f, indent=2)

    logger.info("Dataset prepared: %d nodes, %d relationships", stats["benchmark_nodes"], stats["benchmark_relationships"])
    return stats


def _parse_profiles(filepath: Path) -> dict[int, dict[str, str]]:
    """Parse soc-pokec-traits.txt into {id: {country: ...}}."""
    profiles: dict[int, dict[str, str]] = {}

    if not filepath.exists():
        logger.warning("Profiles file not found: %s", filepath)
        return profiles

    with open(filepath, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) < 1:
                continue
            try:
                node_id = int(parts[0])
                attrs: dict[str, str] = {}
                if len(parts) >= 2:
                    # Check format: either key=value pairs (SNAP) or plain values
                    if "=" in parts[1]:
                        # SNAP format: id\tkey1=val1\tkey2=val2
                        for part in parts[1:]:
                            if "=" in part:
                                key, _, val = part.partition("=")
                                attrs[key.strip()] = val.strip()
                    else:
                        # Simple format: id\tcountry
                        attrs["country"] = parts[1].strip()
                profiles[node_id] = attrs
            except (ValueError, IndexError):
                continue

    return profiles


def _parse_relationships(filepath: Path) -> list[tuple[int, int]]:
    """Parse soc-pokec-relationships.txt into list of (source, target)."""
    relationships: list[tuple[int, int]] = []

    if not filepath.exists():
        logger.warning("Relationships file not found: %s", filepath)
        return relationships

    with open(filepath, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) >= 2:
                try:
                    src = int(parts[0])
                    tgt = int(parts[1])
                    relationships.append((src, tgt))
                except (ValueError, IndexError):
                    continue

    return relationships
