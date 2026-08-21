# Graph Database Cloud Benchmark — Results

## Ingestion Performance

| Platform | Load Time (s) | Nodes/sec | Relationships/sec | Method |
|----------|--------------|-----------|-------------------|--------|
| cognodb | 244.9432 | 408.26 | 816.52 | adapter.load_nodes() + adapter.load_relationships() |
| falkordb | 125.3101 | 798.02 | 1596.04 | adapter.load_nodes() + adapter.load_relationships() |
| memgraph | 4.648 | 21514.49 | 43028.98 | adapter.load_nodes() + adapter.load_relationships() |
| neo4j | 9.9154 | 10085.32 | 20170.65 | adapter.load_nodes() + adapter.load_relationships() |

## Traversal Latency

| Platform | 1-hop p50 (ms) | 1-hop p95 (ms) | 2-hop p50 (ms) | 2-hop p95 (ms) | 3-hop p50 (ms) | 3-hop p95 (ms) |
|----------|----------------|----------------|----------------|----------------|----------------|----------------|
| cognodb | 865.6972 | 1027.4073 | 871.4983 | 1014.9883 | 911.8766 | 1024.2854 |
| falkordb | 76.6217 | 99.7114 | 80.0695 | 107.2498 | 78.5002 | 114.9967 |
| memgraph | 9.6104 | 10.1076 | 9.5388 | 9.9497 | 9.3286 | 9.6945 |
| neo4j | 14.5025 | 20.5363 | 13.2691 | 14.8815 | 13.0878 | 15.052 |

## Lookup Latency

| Platform | Point p50 (ms) | Point p95 (ms) | Indexed p50 (ms) | Indexed p95 (ms) |
|----------|----------------|----------------|------------------|------------------|
| cognodb | 819.2255 | 934.1699 | 922.1488 | 1244.26 |
| falkordb | 80.3751 | 175.5774 | 90.1363 | 182.8959 |
| memgraph | 9.1052 | 9.4035 | 12.0725 | 12.9531 |
| neo4j | 13.6405 | 18.3741 | 13.6572 | 26.2054 |

## Aggregation Latency

| Platform | p50 (ms) | p95 (ms) | Mean (ms) | Errors |
|----------|----------|----------|-----------|--------|
| cognodb | 907.6818 | 1024.967 | 902.9894 | 0 |
| falkordb | 87.5459 | 144.8124 | 93.1962 | 0 |
| memgraph | 17.9744 | 18.5173 | 18.0538 | 0 |
| neo4j | 14.6532 | 20.78 | 15.5239 | 0 |

## Mixed Workload (Concurrent Read/Write)

| Platform | Clients | QPS | Read QPS | Write QPS | Error Rate |
|----------|---------|-----|----------|-----------|------------|
| cognodb | 1 | 1.18 | 0.78 | 0.39 | 0.0 |
| cognodb | 10 | 4.24 | 2.98 | 1.26 | 0.0 |
| cognodb | 40 | 5.13 | 2.88 | 2.25 | 0.0 |
| falkordb | 1 | 12.25 | 8.7 | 3.55 | 0.0 |
| falkordb | 10 | 63.99 | 47.5 | 16.49 | 0.0 |
| falkordb | 40 | 10.1 | 6.35 | 3.75 | 0.0 |
| memgraph | 1 | 77.08 | 53.19 | 23.89 | 0.0 |
| memgraph | 10 | 266.32 | 246.09 | 20.23 | 0.6317 |
| memgraph | 40 | 1144.35 | 1132.78 | 11.57 | 0.3064 |
| neo4j | 1 | 78.34 | 54.08 | 24.26 | 0.0 |
| neo4j | 10 | 200.42 | 140.2 | 60.23 | 0.0 |
| neo4j | 40 | 152.18 | 92.71 | 59.48 | 0.0 |

## Resource Footprint

| Platform | vCPU | RAM | Storage | Other |
|----------|------|-----|---------|-------|
| cognodb | 0.5 | 256 MB | 1 GB | driver=neo4j (official Python driver), protocol=bolt+s, query_language=Cypher, batch_size=500, ingestion_method=parameterized UNWIND batches |
| falkordb | Not directly observable | Not directly observable MB | Not directly observable GB | driver=falkordb (Redis-compatible), query_language=openCypher |
| memgraph | Not directly observable | Not directly observable MB | Not directly observable GB | driver=neo4j-compat bolt, query_language=openCypher |
| neo4j | Not directly observable | Not directly observable MB | Not directly observable GB | driver=neo4j 5.x, query_language=Cypher |
