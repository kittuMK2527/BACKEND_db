"""Database adapter registry for graph database benchmarks."""

from adapters.base import BaseAdapter
from adapters.cognodb import CognoDBAdapter
from adapters.neo4j import Neo4jAdapter
from adapters.memgraph import MemgraphAdapter
from adapters.falkordb import FalkorDBAdapter
from adapters.tigergraph import TigerGraphAdapter

ADAPTER_REGISTRY: dict[str, type[BaseAdapter]] = {
    "cognodb": CognoDBAdapter,
    "neo4j": Neo4jAdapter,
    "memgraph": MemgraphAdapter,
    "falkordb": FalkorDBAdapter,
    "tigergraph": TigerGraphAdapter,
}


def get_adapter(platform: str) -> type[BaseAdapter]:
    """Get adapter class by platform name."""
    if platform not in ADAPTER_REGISTRY:
        raise ValueError(
            f"Unknown platform '{platform}'. "
            f"Available: {list(ADAPTER_REGISTRY.keys())}"
        )
    return ADAPTER_REGISTRY[platform]
