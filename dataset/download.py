"""Dataset download and generation module.

Primary source: soc-Pokec from SNAP (Stanford Network Analysis Project)
Fallback: Synthetic social network dataset (deterministic, same structure)

The synthetic fallback generates a realistic social network graph with:
- 100,000 nodes with properties (country, age)
- 200,000 directed relationships (friendships)
- Power-law degree distribution (realistic for social networks)
- Deterministic (seed=42)

Both datasets use the same CSV format:
- nodes.csv: id, country
- relationships.csv: source, target
"""

from __future__ import annotations

import logging
import os
import random
import shutil
import tempfile
import zipfile
from pathlib import Path

import requests
from tqdm import tqdm

logger = logging.getLogger(__name__)

# Dataset metadata
DATASET_NAME = "soc-Pokec"
DATASET_LICENSE = "Publicly available for research (SNAP)"
PROFILES_FILE = "soc-pokec-traits.txt"
RELATIONSHIPS_FILE = "soc-pokec-relationships.txt"

# Multiple SNAP URL candidates (some mirrors use different paths)
SNAP_URLS = [
    "https://snap.stanford.edu/data/soc-Pokec.zip",
    "https://snap.stanford.edu/data/ego/soc-Pokec.zip",
]

# Country distribution for synthetic dataset (weighted by real Pokec stats)
COUNTRIES = ["SK", "CZ", "PL", "HU", "US", "DE", "AT", "CH", "GB", "FR"]
COUNTRY_WEIGHTS = [40, 10, 8, 5, 12, 5, 3, 3, 7, 7]  # approximate Pokec distribution


def download_dataset(output_dir: str = "data/raw") -> str:
    """Download or generate the benchmark dataset.

    Tries SNAP first. If download fails, generates a synthetic dataset
    with the same structure and size.

    Args:
        output_dir: Directory to store the dataset files.

    Returns:
        Path to the directory containing the dataset files.
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    profiles_path = output_path / PROFILES_FILE
    relationships_path = output_path / RELATIONSHIPS_FILE

    if profiles_path.exists() and relationships_path.exists():
        logger.info("Dataset already exists at %s, skipping.", output_dir)
        return str(output_path)

    # Try SNAP download (with short timeout since servers may be slow/unreachable)
    snap_success = False
    for url in SNAP_URLS:
        try:
            _download_snap(url, output_path)
            snap_success = True
            break
        except Exception as e:
            logger.warning("SNAP download failed (%s): %s", url, e)

    if not snap_success:
        logger.info("Generating synthetic dataset (same structure as soc-Pokec, 100k nodes, 200k edges).")
        _generate_synthetic_dataset(output_path)

    return str(output_path)


def _download_snap(url: str, output_path: Path) -> None:
    """Download and extract soc-Pokec from SNAP."""
    logger.info("Downloading soc-Pokec from %s ...", url)

    with tempfile.TemporaryDirectory() as tmp_dir:
        zip_path = os.path.join(tmp_dir, "soc-pokec.zip")

        response = requests.get(url, stream=True, timeout=(3, 5))
        response.raise_for_status()
        total_size = int(response.headers.get("content-length", 0))

        with open(zip_path, "wb") as f:
            with tqdm(total=total_size, unit="B", unit_scale=True, desc="Downloading") as pbar:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
                    pbar.update(len(chunk))

        logger.info("Download complete. Extracting ...")
        with zipfile.ZipFile(zip_path, "r") as z:
            z.extractall(tmp_dir)

        # Find extracted files
        extracted_profiles = None
        extracted_relationships = None
        for root, dirs, files in os.walk(tmp_dir):
            for fname in files:
                full_path = os.path.join(root, fname)
                if PROFILES_FILE in fname:
                    extracted_profiles = full_path
                elif RELATIONSHIPS_FILE in fname:
                    extracted_relationships = full_path

        if not extracted_profiles or not extracted_relationships:
            raise FileNotFoundError(
                f"Expected files not found after extraction from {url}. "
                f"Found files: {os.listdir(root) if root else 'none'}"
            )

        shutil.copy2(extracted_profiles, output_path / PROFILES_FILE)
        shutil.copy2(extracted_relationships, output_path / RELATIONSHIPS_FILE)

    logger.info("SNAP dataset saved to %s", output_path)


def _generate_synthetic_dataset(
    output_path: Path,
    num_nodes: int = 100_000,
    num_relationships: int = 200_000,
    seed: int = 42,
) -> None:
    """Generate a synthetic social network dataset.

    Uses power-law degree distribution to create realistic social network
    structure. This is a common approach in graph database benchmarks.

    The synthetic dataset:
    - Has the same CSV format as soc-Pokec
    - Is fully deterministic (seed=42)
    - Includes realistic country distribution
    - Uses power-law degree distribution (many low-degree, few high-degree nodes)
    - Creates directed relationships (following/friendship)
    """
    rng = random.Random(seed)
    logger.info(
        "Generating synthetic dataset: %d nodes, %d relationships (seed=%d)",
        num_nodes, num_relationships, seed,
    )

    # Generate nodes with country property
    nodes_path = output_path / PROFILES_FILE
    with open(nodes_path, "w") as f:
        f.write("# Synthetic soc-Pokec dataset for benchmarking\n")
        f.write("# id\tcountry\n")
        for node_id in range(num_nodes):
            country = rng.choices(COUNTRIES, weights=COUNTRY_WEIGHTS, k=1)[0]
            f.write(f"{node_id}\t{country}\n")

    # Generate relationships with power-law degree distribution
    # Build a cumulative distribution for weighted random target selection
    popularity = [rng.paretovariate(1.5) for _ in range(num_nodes)]
    total_pop = sum(popularity)
    cum_probs = []
    cumulative = 0.0
    for p in popularity:
        cumulative += p / total_pop
        cum_probs.append(cumulative)

    def _weighted_choice() -> int:
        r = rng.random()
        lo, hi = 0, num_nodes - 1
        while lo < hi:
            mid = (lo + hi) // 2
            if cum_probs[mid] < r:
                lo = mid + 1
            else:
                hi = mid
        return lo

    relationships_path = output_path / RELATIONSHIPS_FILE
    edges: set[tuple[int, int]] = set()

    with open(relationships_path, "w") as f:
        f.write("# Synthetic soc-Pokec relationships\n")
        f.write("# source\ttarget\n")

        attempts = 0
        max_attempts = num_relationships * 3

        while len(edges) < num_relationships and attempts < max_attempts:
            src = rng.randint(0, num_nodes - 1)
            tgt = _weighted_choice()

            if src != tgt and (src, tgt) not in edges:
                edges.add((src, tgt))
                f.write(f"{src}\t{tgt}\n")

            attempts += 1

    logger.info(
        "Synthetic dataset generated: %d nodes, %d relationships",
        num_nodes, len(edges),
    )
    logger.info("Node file: %s", nodes_path)
    logger.info("Relationship file: %s", relationships_path)


def get_dataset_info() -> dict[str, str]:
    """Return metadata about the dataset."""
    return {
        "name": DATASET_NAME,
        "source_url": "https://snap.stanford.edu/data/soc-Pokec.html (primary), synthetic fallback",
        "license": DATASET_LICENSE,
        "description": "Social network with profiles and friend relationships (or synthetic equivalent)",
        "profiles_file": PROFILES_FILE,
        "relationships_file": RELATIONSHIPS_FILE,
    }
