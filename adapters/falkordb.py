"""FalkorDB adapter.

Driver: falkordb (Redis-compatible graph module)
Query Language: openCypher
Connection: host:port (Redis-compatible)
"""

from __future__ import annotations

import csv
import logging
import os
import random
from typing import Any

from adapters.base import BaseAdapter, ResourceInfo

logger = logging.getLogger(__name__)


class FalkorDBAdapter(BaseAdapter):
    """Adapter for FalkorDB graph database."""

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        self._graph = None
        self._client = None
        self._host = os.environ.get("FALKORDB_HOST", "localhost")
        self._port = int(os.environ.get("FALKORDB_PORT", "6380"))
        self._username = os.environ.get("FALKORDB_USER", "")
        self._password = os.environ.get("FALKORDB_PASSWORD", "")

    def connect(self) -> None:
        import falkordb
        self.logger.info("Connecting to FalkorDB at %s:%d ...", self._host, self._port)
        self._client = falkordb.FalkorDB(
            host=self._host, port=self._port, username=self._username, password=self._password
        )
        self._graph = self._client.select_graph("benchmark")
        self._connected = True
        self.logger.info("Connected to FalkorDB successfully.")

    def disconnect(self) -> None:
        self._graph = None
        self._client = None
        self._connected = False
        self.logger.info("Disconnected from FalkorDB.")

    def reset(self) -> None:
        self.logger.info("Resetting FalkorDB database ...")
        if self._graph:
            try:
                self._graph.query("MATCH (n) DETACH DELETE n")
            except Exception:
                pass  # Graph may be empty

    def create_indices(self) -> None:
        """Create indices for better query performance."""
        self.logger.info("Creating indices for FalkorDB ...")
        try:
            self._graph.query("CREATE INDEX ON :Person(id)")
        except Exception:
            pass  # Index may already exist
        try:
            self._graph.query("CREATE INDEX ON :Person(country)")
        except Exception:
            pass

    def load_nodes(self, nodes_path: str) -> int:
        self.logger.info("Loading nodes from %s ...", nodes_path)
        count = 0
        with open(nodes_path, "r") as f:
            reader = csv.DictReader(f)
            batch = []
            for row in reader:
                batch.append({"id": int(row["id"]), "country": row["country"]})
                count += 1
                if len(batch) >= 1000:
                    self._load_node_batch(batch)
                    batch = []
                    self.logger.info("  ... loaded %d nodes", count)
            if batch:
                self._load_node_batch(batch)
        # Create indices after loading nodes
        self.create_indices()
        return count

    def _load_node_batch(self, batch: list[dict]) -> None:
        """Load a batch of nodes using a single query with UNWIND."""
        query = "UNWIND $rows AS row CREATE (n:Person {id: row.id, country: row.country})"
        self._graph.query(query, {"rows": batch})

    def load_relationships(self, relationships_path: str) -> int:
        self.logger.info("Loading relationships from %s ...", relationships_path)
        count = 0
        with open(relationships_path, "r") as f:
            reader = csv.DictReader(f)
            batch = []
            for row in reader:
                batch.append({"source": int(row["source"]), "target": int(row["target"])})
                count += 1
                if len(batch) >= 1000:
                    self._load_rel_batch(batch)
                    batch = []
                    self.logger.info("  ... loaded %d relationships", count)
            if batch:
                self._load_rel_batch(batch)
        return count

    def _load_rel_batch(self, batch: list[dict]) -> None:
        """Load a batch of relationships using a single query with UNWIND."""
        query = """
        UNWIND $rows AS row
        MATCH (a:Person {id: row.source}), (b:Person {id: row.target})
        CREATE (a)-[:KNOWS]->(b)
        """
        self._graph.query(query, {"rows": batch})

    def verify_dataset(self) -> dict[str, int]:
        result = self._graph.query("MATCH (n) RETURN count(n) AS cnt")
        node_count = result.result_set[0][0]
        result = self._graph.query("MATCH ()-[r]->() RETURN count(r) AS cnt")
        rel_count = result.result_set[0][0]
        return {"nodes": node_count, "relationships": rel_count}

    def one_hop(self, start_node: int) -> list[dict[str, Any]]:
        query = "MATCH (a {id: $id})-[:KNOWS]->(b) RETURN b.id AS id, b.country AS country"
        result = self._graph.query(query, {"id": start_node})
        if not result.result_set or len(result.result_set) == 0:
            return []
        columns = result.result_set[0] if result.result_set else []
        return [dict(zip(columns, row)) for row in result.result_set] if columns else []

    def two_hop(self, start_node: int) -> list[dict[str, Any]]:
        query = """
        MATCH (a {id: $id})-[:KNOWS]->()-[:KNOWS]->(b)
        RETURN DISTINCT b.id AS id, b.country AS country
        """
        result = self._graph.query(query, {"id": start_node})
        if not result.result_set or len(result.result_set) == 0:
            return []
        columns = result.result_set[0] if result.result_set else []
        return [dict(zip(columns, row)) for row in result.result_set] if columns else []

    def three_hop(self, start_node: int) -> list[dict[str, Any]]:
        query = """
        MATCH (a {id: $id})-[:KNOWS]->()-[:KNOWS]->()-[:KNOWS]->(b)
        RETURN DISTINCT b.id AS id, b.country AS country
        """
        result = self._graph.query(query, {"id": start_node})
        if not result.result_set or len(result.result_set) == 0:
            return []
        columns = result.result_set[0] if result.result_set else []
        return [dict(zip(columns, row)) for row in result.result_set] if columns else []

    def point_lookup(self, node_id: int) -> dict[str, Any] | None:
        query = "MATCH (n {id: $id}) RETURN n.id AS id, n.country AS country"
        result = self._graph.query(query, {"id": node_id})
        if result.result_set and len(result.result_set) >= 1:
            return dict(zip(result.result_set[0], result.result_set[0]))
        return None

    def indexed_lookup(self, property_name: str, value: str) -> list[dict[str, Any]]:
        """Find nodes where property_name == value. LIMIT 1000 for fairness."""
        query = (
            "MATCH (n:Person {"
            + property_name
            + ": $value}) RETURN n.id AS id, n.country AS country LIMIT 1000"
        )
        result = self._graph.query(query, {"value": value})
        if not result.result_set or len(result.result_set) == 0:
            return []
        columns = result.result_set[0] if result.result_set else []
        return [dict(zip(columns, row)) for row in result.result_set] if columns else []

    def aggregation(self, group_by_property: str) -> list[dict[str, Any]]:
        query = (
            "MATCH (n:Person) RETURN n."
            + group_by_property
            + " AS "
            + group_by_property
            + ", count(n) AS count ORDER BY count DESC"
        )
        result = self._graph.query(query)
        if not result.result_set:
            return []
        return [{"group": row[0], "count": row[1]} for row in result.result_set]

    def write_operation(self, rng: random.Random | None = None) -> bool:
        """Write using specific node IDs."""
        if rng is None:
            rng = random.Random()
        id1 = rng.randint(0, 99999)
        id2 = rng.randint(0, 99999)
        while id2 == id1:
            id2 = rng.randint(0, 99999)

        query = """
        MATCH (a:Person {id: $id1}), (b:Person {id: $id2})
        CREATE (a)-[:KNOWS]->(b)
        RETURN 1 AS created
        """
        try:
            result = self._graph.query(query, {"id1": id1, "id2": id2})
            return len(result.result_set) > 0
        except Exception as e:
            self.logger.error("Write operation failed: %s", e)
            return False

    def get_resource_info(self) -> ResourceInfo:
        return ResourceInfo(
            vcpu="Not directly observable",
            ram_mb="Not directly observable",
            storage_gb="Not directly observable",
            tier="Check FalkorDB hosting",
            region="Check connection details",
            version="Check with: GRAPH.QUERY",
            max_nodes="Depends on available RAM",
            max_relationships="Depends on available RAM",
            connection_limit="Redis connection limit",
            other={"driver": "falkordb (Redis-compatible)", "query_language": "openCypher"},
        )
