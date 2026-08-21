"""Neo4j adapter (AuraDB or self-hosted).

Driver: neo4j (official Python driver)
Query Language: Cypher
Connection: bolt:// URI + username + password
"""

from __future__ import annotations

import csv
import logging
import os
import random
from typing import Any

from adapters.base import BaseAdapter, ResourceInfo

logger = logging.getLogger(__name__)

_LOAD_BATCH_SIZE = 500


class Neo4jAdapter(BaseAdapter):
    """Adapter for Neo4j graph database."""

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        self._driver = None
        self._uri = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
        self._username = os.environ.get("NEO4J_USERNAME", "neo4j")
        self._password = os.environ.get("NEO4J_PASSWORD", "")

    def connect(self) -> None:
        from neo4j import GraphDatabase
        self.logger.info("Connecting to Neo4j at %s ...", self._uri)
        self._driver = GraphDatabase.driver(
            self._uri, auth=(self._username, self._password),
            max_connection_pool_size=100,
        )
        self._driver.verify_connectivity()
        self._connected = True
        self.logger.info("Connected to Neo4j successfully.")

    def disconnect(self) -> None:
        if self._driver:
            self._driver.close()
            self._connected = False
            self.logger.info("Disconnected from Neo4j.")

    def reset(self) -> None:
        self.logger.info("Resetting Neo4j database ...")
        with self._driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")

    def load_nodes(self, nodes_path: str) -> int:
        """Load nodes using UNWIND batches (works with both local and cloud)."""
        self.logger.info("Loading nodes from %s (batch_size=%d) ...", nodes_path, _LOAD_BATCH_SIZE)

        # Create indexes (idempotent)
        with self._driver.session() as session:
            session.run("CREATE INDEX IF NOT EXISTS FOR (n:Person) ON (n.id)")
            session.run("CREATE INDEX IF NOT EXISTS FOR (n:Person) ON (n.country)")

        total_created = 0
        batch: list[dict[str, Any]] = []

        with open(nodes_path, "r") as f:
            reader = csv.DictReader(f)
            for row in reader:
                batch.append({"id": int(row["id"]), "country": row["country"]})
                if len(batch) >= _LOAD_BATCH_SIZE:
                    total_created += self._create_node_batch(batch)
                    batch.clear()

        if batch:
            total_created += self._create_node_batch(batch)

        self.logger.info("Loaded %d nodes into Neo4j.", total_created)
        return total_created

    def _create_node_batch(self, batch: list[dict[str, Any]]) -> int:
        query = """
        UNWIND $nodes AS node
        CREATE (n:Person {id: node.id, country: node.country})
        """
        with self._driver.session() as session:
            result = session.run(query, nodes=batch)
            summary = result.consume()
        return summary.counters.nodes_created

    def load_relationships(self, relationships_path: str) -> int:
        """Load relationships using UNWIND batches."""
        self.logger.info("Loading relationships from %s (batch_size=%d) ...", relationships_path, _LOAD_BATCH_SIZE)

        total_created = 0
        batch: list[dict[str, Any]] = []

        with open(relationships_path, "r") as f:
            reader = csv.DictReader(f)
            for row in reader:
                batch.append({"source": int(row["source"]), "target": int(row["target"])})
                if len(batch) >= _LOAD_BATCH_SIZE:
                    total_created += self._create_rel_batch(batch)
                    batch.clear()

        if batch:
            total_created += self._create_rel_batch(batch)

        self.logger.info("Loaded %d relationships into Neo4j.", total_created)
        return total_created

    def _create_rel_batch(self, batch: list[dict[str, Any]]) -> int:
        query = """
        UNWIND $rels AS rel
        MATCH (a:Person {id: rel.source})
        MATCH (b:Person {id: rel.target})
        CREATE (a)-[:KNOWS]->(b)
        """
        with self._driver.session() as session:
            result = session.run(query, rels=batch)
            summary = result.consume()
        return summary.counters.relationships_created

    def verify_dataset(self) -> dict[str, int]:
        with self._driver.session() as session:
            node_count = session.run("MATCH (n) RETURN count(n) AS cnt").single()["cnt"]
            rel_count = session.run("MATCH ()-[r]->() RETURN count(r) AS cnt").single()["cnt"]
        return {"nodes": node_count, "relationships": rel_count}

    def one_hop(self, start_node: int) -> list[dict[str, Any]]:
        query = "MATCH (a {id: $id})-[:KNOWS]->(b) RETURN b.id AS id, b.country AS country"
        with self._driver.session() as session:
            return [dict(r) for r in session.run(query, id=start_node)]

    def two_hop(self, start_node: int) -> list[dict[str, Any]]:
        query = """
        MATCH (a {id: $id})-[:KNOWS]->()-[:KNOWS]->(b)
        RETURN DISTINCT b.id AS id, b.country AS country
        """
        with self._driver.session() as session:
            return [dict(r) for r in session.run(query, id=start_node)]

    def three_hop(self, start_node: int) -> list[dict[str, Any]]:
        query = """
        MATCH (a {id: $id})-[:KNOWS]->()-[:KNOWS]->()-[:KNOWS]->(b)
        RETURN DISTINCT b.id AS id, b.country AS country
        """
        with self._driver.session() as session:
            return [dict(r) for r in session.run(query, id=start_node)]

    def point_lookup(self, node_id: int) -> dict[str, Any] | None:
        query = "MATCH (n {id: $id}) RETURN n.id AS id, n.country AS country"
        with self._driver.session() as session:
            result = session.run(query, id=node_id).single()
            return dict(result) if result else None

    def indexed_lookup(self, property_name: str, value: str) -> list[dict[str, Any]]:
        """Find nodes where property_name == value. LIMIT 1000 for fairness."""
        query = (
            "MATCH (n:Person {"
            + property_name
            + ": $value}) RETURN n.id AS id, n.country AS country LIMIT 1000"
        )
        with self._driver.session() as session:
            return [dict(r) for r in session.run(query, value=value)]

    def aggregation(self, group_by_property: str) -> list[dict[str, Any]]:
        query = (
            "MATCH (n:Person) RETURN n."
            + group_by_property
            + " AS "
            + group_by_property
            + ", count(n) AS count ORDER BY count DESC"
        )
        with self._driver.session() as session:
            return [dict(r) for r in session.run(query)]

    def write_operation(self, rng: random.Random | None = None) -> bool:
        """Write using specific node IDs (not cartesian product)."""
        if rng is None:
            rng = random.Random()
        id1 = rng.randint(0, 99999)
        id2 = rng.randint(0, 99999)
        while id2 == id1:
            id2 = rng.randint(0, 99999)

        query = """
        MATCH (a:Person {id: $id1}), (b:Person {id: $id2})
        MERGE (a)-[r:KNOWS]->(b)
        RETURN type(r) AS rel_type
        """
        try:
            with self._driver.session() as session:
                result = session.run(query, id1=id1, id2=id2).single()
                return result is not None
        except Exception as e:
            self.logger.error("Write operation failed: %s", e)
            return False

    def get_resource_info(self) -> ResourceInfo:
        return ResourceInfo(
            vcpu="Not directly observable",
            ram_mb="Not directly observable",
            storage_gb="Not directly observable",
            tier="Check AuraDB console",
            region="Check connection URI",
            version="Check with: CALL dbms.components()",
            max_nodes="Depends on tier",
            max_relationships="Depends on tier",
            connection_limit="Check AuraDB docs",
            other={"driver": "neo4j 5.x", "query_language": "Cypher"},
        )
