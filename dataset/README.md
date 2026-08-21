# Dataset: soc-Pokec

## Source

- **Name:** soc-Pokec
- **Source:** SNAP (Stanford Network Analysis Project)
- **URL:** https://snap.stanford.edu/data/soc-Pokec.html
- **Download URL:** https://snap.stanford.edu/data/soc-Pokec.zip
- **License:** Publicly available for research purposes (SNAP)

## Description

Pokec is the most popular Slovak social networking service, with over 1.6 million profiles.
This dataset contains anonymized profile data and friendship relationships.

## Original Dataset

- **Profiles:** ~1,632,803
- **Relationships:** ~30,622,564 (directed)

## Benchmark Subset

- **Nodes:** max 100,000
- **Relationships:** max 200,000
- **Sampling method:** Random subset (seed=42)
- **Purpose:** Small enough for free-tier database limits while still meaningful

## Attributes Used

- **id:** Unique profile identifier
- **country:** Country of the user (used for indexed lookups and aggregations)

## Preparation

```bash
python scripts/download_dataset.py
python scripts/prepare_dataset.py
```

## Output Files

- `data/benchmark/nodes.csv` — Columns: `id, country`
- `data/benchmark/relationships.csv` — Columns: `source, target`
- `data/benchmark/dataset_info.json` — Metadata and statistics
