# Graph Database Cloud Benchmark

## Executive Summary

This project provides a **fair, reproducible, and honest** technical comparison of graph database cloud platforms. It benchmarks CognoDB Cloud against Neo4j, Memgraph, FalkorDB, and TigerGraph using identical datasets, workloads, and measurement methodology.

**Important:** The purpose of this benchmark is NOT to prove that any single database wins. The goal is to produce transparent, reproducible results that allow informed technical decisions.

## Objective

Build a professional, reproducible benchmark comparing graph database platforms on:
- **Ingestion throughput** (nodes/sec, relationships/sec)
- **Traversal latency** (1-hop, 2-hop, 3-hop)
- **Lookup latency** (point lookup, indexed lookup)
- **Aggregation performance**
- **Concurrent mixed workloads** (read/write)

## Databases Tested

| Database | Query Language | Driver | Selection Rationale |
|----------|---------------|--------|---------------------|
| CognoDB Cloud | openCypher/Gremlin | cognodb-sdk | Assignment requirement |
| Neo4j | Cypher | neo4j (official) | Industry standard graph DB |
| Memgraph | openCypher | neo4j-compat bolt | In-memory graph, Cypher-compatible |
| FalkorDB | openCypher | falkordb | Redis-compatible, lightweight |
| TigerGraph | GSQL | pyTigerGraph | Distributed graph analytics |

## Why These Databases?

- **Neo4j:** Most widely deployed graph database; provides a strong industry baseline
- **Memgraph:** In-memory graph database with openCypher compatibility; strong performance contender
- **FalkorDB:** Lightweight, Redis-compatible graph database; represents the "lean" category
- **TigerGraph:** Distributed graph analytics platform; represents the "analytics" category
- **CognoDB Cloud:** The focus of this benchmark (assignment requirement)

If TigerGraph proves too complex to set up within the timeframe, the adapter stubs document this limitation clearly.

## Environment

- **Client machine:** Single machine running all benchmarks
- **OS:** macOS/Linux
- **Python:** 3.10+
- **Network:** Same region where practical (documented per platform)

## Resource Fairness

| Platform | vCPU | RAM | Storage | Tier | Notes |
|----------|------|-----|---------|------|-------|
| CognoDB Cloud | 0.5 | 256 MB | 1 GB | Assignment baseline | As specified |
| Neo4j Aura | N/A | N/A | N/A | Free tier | Resources not directly observable |
| Memgraph Cloud | N/A | N/A | N/A | Free tier | Resources not directly observable |
| FalkorDB | N/A | N/A | N/A | Self-hosted | Resources depend on host machine |
| TigerGraph | N/A | N/A | N/A | Community Edition | Self-hosted |

**Fairness Note:** Exact resource parity is often impossible with managed services that don't expose hardware configuration. All differences are documented here rather than hidden. Managed-tier comparisons should be interpreted with this in mind.

## Dataset

- **Source:** soc-Pokec (SNAP - Stanford Network Analysis Project)
- **URL:** https://snap.stanford.edu/data/soc-Pokec.html
- **License:** Publicly available for research (SNAP)
- **Original size:** ~1.6M profiles, ~30.6M relationships
- **Benchmark size:** 100,000 nodes, 200,000 relationships (max)
- **Sampling:** Random subset with seed=42
- **Purpose:** Small enough for free-tier limits while remaining meaningful

## Dataset Preparation

```bash
# Download raw dataset
python scripts/download_dataset.py

# Prepare benchmark subset
python scripts/prepare_dataset.py
```

Output files:
- `data/benchmark/nodes.csv` — Columns: `id, country`
- `data/benchmark/relationships.csv` — Columns: `source, target`
- `data/benchmark/dataset_info.json` — Metadata

## Benchmark Methodology

### Lifecycle

```
CONNECT → VERIFY → LOAD → VERIFY COUNTS → WARM-UP → MEASURE → SAVE → REPORT
```

### Warm-up Strategy

- **Warm-up iterations:** 20 (configurable)
- **Measured iterations:** 100 (configurable)
- Warm-up measurements are **excluded** from final results
- Cold-start testing (if implemented) is reported separately

### Measurement

- All latencies measured in **milliseconds**
- Wall-clock timing using `time.perf_counter()`
- Deterministic start nodes (seed=42)
- Raw measurements saved as CSV

## Workloads

### 1. Ingestion
- Bulk load nodes and relationships
- Measure: wall-clock time, nodes/sec, relationships/sec

### 2. Traversal
- 1-hop, 2-hop, 3-hop from random start nodes
- Deterministic start nodes (same for all platforms)
- Measure: latency per iteration

### 3. Lookup
- **Point lookup:** Find node by unique ID
- **Indexed lookup:** Find nodes where country = X
- Measure: latency per iteration

### 4. Aggregation
- COUNT nodes grouped by country
- Measure: latency per iteration

### 5. Mixed Workload
- Concurrent reads (70%) and writes (30%)
- Client counts: 1, 10, 40
- Duration: 30 seconds per client count
- Measure: QPS, error rate

## Metrics

### Latency Workloads
- p50, p95, mean, median, min, max, standard deviation (ms)

### Throughput Workloads
- nodes/sec, relationships/sec, queries/sec

### Concurrent Workloads
- Successful QPS, failed operations, error rate

## Results

Results are automatically generated from actual benchmark runs. Charts are created from raw CSV data.

See `results/processed/benchmark_report.md` for the full report.

## Charts

Charts are generated from real CSV results:
1. Ingestion throughput
2. 1/2/3-hop traversal latency
3. Lookup latency
4. Concurrency vs QPS

## Analysis

Analysis is based **only** on real benchmark results. We discuss:
- Lowest p50 and p95 latencies
- Highest throughput
- Latency variance
- Ingestion performance
- Lookup performance
- Traversal scaling behavior
- Aggregation behavior
- Concurrency behavior
- Resource constraints

**Cautious language is used throughout:**
- "One possible explanation is..."
- "This may be influenced by..."
- "This result should be interpreted cautiously because..."

## Limitations

1. **Resource parity:** Managed services don't expose identical hardware configurations
2. **TigerGraph setup:** Community Edition requires significant setup; may not be included
3. **Dataset size:** Limited to fit smallest practical tier
4. **Single region:** All platforms may not be testable from the same region
5. **Driver maturity:** Some drivers (e.g., CognoDB) may be less mature

## Reproducibility

```bash
# Setup
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your credentials

# Dataset
python scripts/download_dataset.py
python scripts/prepare_dataset.py

# Load and benchmark a single platform
python scripts/load.py --platform neo4j
python scripts/benchmark.py --platform neo4j

# Or run all platforms
python scripts/benchmark.py --all

# Generate report
python scripts/report.py
```

## Installation

```bash
git clone <repo-url>
cd graph-db-cloud-benchmark
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## Configuration

All settings are in `config/benchmark.yaml` and overridable via environment variables.

Key settings:
- `seed`: Random seed (default: 42)
- `warmup_iterations`: Warm-up count (default: 20)
- `measured_iterations`: Measured count (default: 100)
- `max_nodes`: Dataset node limit (default: 100,000)
- `max_relationships`: Dataset relationship limit (default: 200,000)

## Security

- **Never** commit `.env` files
- **Never** hard-code credentials
- **Never** print passwords in logs
- **Never** put credentials in result files
- All credentials loaded from environment variables

## Dataset Source

- **Name:** soc-Pokec
- **Source:** SNAP (Stanford Network Analysis Project)
- **URL:** https://snap.stanford.edu/data/soc-Pokec.html
- **License:** Publicly available for research

## License

MIT License — see [LICENSE](LICENSE).
