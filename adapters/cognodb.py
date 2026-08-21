"""CognoDB Cloud adapter.

Driver: neo4j (official Python driver — same as Neo4j adapter)
Query Language: Cypher
Connection: bolt+s:// URI + username + password

CognoDB Cloud is accessed via the Bolt protocol. We use the official
neo4j Python driver because CognoDB implements the Bolt wire protocol.

Cloud databases do not support LOAD CSV, so we use parameterized UNWIND
batches for ingestion instead.
"""

from __future__ import annotations

import csv
import logging
import os
import random
from typing import Any

from adapters.base import BaseAdapter, ResourceInfo

logger = logging.getLogger(__name__)

# Batch size for bulk operations (tuned for cloud instance limits)
_LOAD_BATCH_SIZE = 500


class CognoDBAdapter(BaseAdapter):
    """Adapter for CognoDB Cloud graph database via Bolt protocol."""

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        self._driver = None
        self._uri: str = os.environ.get("COGNODB_URI", "")
        self._username: str = os.environ.get("COGNODB_USERNAME", "")
        self._password: str = os.environ.get("COGNODB_PASSWORD", "")

    # ------------------------------------------------------------------
    # Connection lifecycle
    # ------------------------------------------------------------------

    def _create_driver(self) -> Any:
        """Create a new neo4j driver instance with configured URI."""
        from neo4j import GraphDatabase

        uri = self._uri
        if not uri.startswith("bolt+s://"):
            if "://" in uri:
                uri = "bolt+s://" + uri.split("://", 1)[1]
            else:
                uri = "bolt+s://" + uri
            self.logger.info("Adjusted URI to bolt+s scheme: %s", uri)

        self.logger.info("Connecting to CogODB Cloud ...")
        driver = GraphDatabase.driver(
            uri,
            auth=(self._username, self._password),
            max_connection_pool_size=100,
            connection_timeout=30,
        )
        driver.verify_connectivity()
        return driver

    def _ensure_connected(self) -> None:
        """Reconnect if the connection has gone defunct."""
        try:
            with self._driver.session() as session:
                session.run("RETURN 1").single()
        except Exception:
            self.logger.warning("Connection lost, reconnecting ...")
            try:
                self._driver.close()
            except Exception:
                pass
            self._driver = self._create_driver()
            self.logger.info("Reconnected to CogODB Cloud.")

    def connect(self) -> None:
        """Establish connection to CogODB Cloud via Bolt protocol."""
        if not self._uri:
            raise ConnectionError(
                "COGNODB_URI environment variable is not set. "
                "Add it to your .env file."
            )
        if not self._username or not self._password:
            raise ConnectionError(
                "COGNODB_USERNAME and COGNODB_PASSWORD must be set. "
                "Add them to your .env file."
            )

        self._driver = self._create_driver()
        self._connected = True
        self.logger.info("Connected to CogODB Cloud successfully.")

    def disconnect(self) -> None:
        """Close the Bolt connection cleanly."""
        if self._driver:
            self._driver.close()
            self._connected = False
            self.logger.info("Disconnected from CogODB Cloud.")

    def reset(self) -> None:
        """Delete all data from the database."""
        self._ensure_connected()
        self.logger.info("Resetting CogODB Cloud database ...")
        with self._driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")
        self.logger.info("Database reset complete.")

    # ------------------------------------------------------------------
    # Dataset loading (UNWIND batches — no LOAD CSV in cloud)
    # ------------------------------------------------------------------

    def load_nodes(self, nodes_path: str) -> int:
        """Load nodes from CSV using batched UNWIND.

        Args:
            nodes_path: Path to nodes CSV with columns: id, country

        Returns:
            Number of nodes created.
        """
        self.logger.info("Loading nodes from %s (batch_size=%d) ...", nodes_path, _LOAD_BATCH_SIZE)

        # Create index for efficient lookups (idempotent)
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

        # Flush remaining
        if batch:
            total_created += self._create_node_batch(batch)

        self.logger.info("Loaded %d nodes into CognoDB.", total_created)
        return total_created

    def _create_node_batch(self, batch: list[dict[str, Any]]) -> int:
        """Create a batch of Person nodes via UNWIND."""
        query = """
        UNWIND $nodes AS node
        CREATE (n:Person {id: node.id, country: node.country})
        """
        with self._driver.session() as session:
            result = session.run(query, nodes=batch)
            summary = result.consume()
        return summary.counters.nodes_created

    def load_relationships(self, relationships_path: str) -> int:
        """Load relationships from CSV using batched UNWIND.

        Args:
            relationships_path: Path to relationships CSV with columns: source, target

        Returns:
            Number of relationships created.
        """
        self.logger.info(
            "Loading relationships from %s (batch_size=%d) ...",
            relationships_path, _LOAD_BATCH_SIZE,
        )

        total_created = 0
        batch: list[dict[str, Any]] = []

        with open(relationships_path, "r") as f:
            reader = csv.DictReader(f)
            for row in reader:
                batch.append({"source": int(row["source"]), "target": int(row["target"])})

                if len(batch) >= _LOAD_BATCH_SIZE:
                    total_created += self._create_rel_batch(batch)
                    batch.clear()

        # Flush remaining
        if batch:
            total_created += self._create_rel_batch(batch)

        self.logger.info("Loaded %d relationships into CognoDB.", total_created)
        return total_created

    def _create_rel_batch(self, batch: list[dict[str, Any]]) -> int:
        """Create a batch of KNOWS relationships via UNWIND."""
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
        """Return current node and relationship counts."""
        self._ensure_connected()
        with self._driver.session() as session:
            node_count = session.run(
                "MATCH (n) RETURN count(n) AS cnt"
            ).single()["cnt"]
            rel_count = session.run(
                "MATCH ()-[r]->() RETURN count(r) AS cnt"
            ).single()["cnt"]
        self.logger.info(
            "CogODB dataset: %d nodes, %d relationships",
            node_count, rel_count,
        )
        return {"nodes": node_count, "relationships": rel_count}

    # ------------------------------------------------------------------
    # Traversal queries
    # ------------------------------------------------------------------

    def one_hop(self, start_node: int) -> list[dict[str, Any]]:
        """Return nodes reachable in exactly 1 hop."""
        self._ensure_connected()
        query = "MATCH (a {id: $id})-[:KNOWS]->(b) RETURN b.id AS id, b.country AS country"
        with self._driver.session() as session:
            return [dict(r) for r in session.run(query, id=start_node)]

    def two_hop(self, start_node: int) -> list[dict[str, Any]]:
        """Return nodes reachable in exactly 2 hops."""
        self._ensure_connected()
        query = """
        MATCH (a {id: $id})-[:KNOWS]->()-[:KNOWS]->(b)
        RETURN DISTINCT b.id AS id, b.country AS country
        """
        with self._driver.session() as session:
            return [dict(r) for r in session.run(query, id=start_node)]

    def three_hop(self, start_node: int) -> list[dict[str, Any]]:
        """Return nodes reachable in exactly 3 hops."""
        self._ensure_connected()
        query = """
        MATCH (a {id: $id})-[:KNOWS]->()-[:KNOWS]->()-[:KNOWS]->(b)
        RETURN DISTINCT b.id AS id, b.country AS country
        """
        with self._driver.session() as session:
            return [dict(r) for r in session.run(query, id=start_node)]

    # ------------------------------------------------------------------
    # Lookup queries
    # ------------------------------------------------------------------

    def point_lookup(self, node_id: int) -> dict[str, Any] | None:
        """Find a single node by its unique ID."""
        self._ensure_connected()
        query = "MATCH (n {id: $id}) RETURN n.id AS id, n.country AS country"
        with self._driver.session() as session:
            result = session.run(query, id=node_id).single()
            return dict(result) if result else None

    def indexed_lookup(self, property_name: str, value: str) -> list[dict[str, Any]]:
        """Find nodes where property_name == value (uses an index).

        LIMIT 1000 is applied for benchmark fairness — returning all
        matching nodes (potentially 10k+) would measure data transfer
        speed rather than query performance.
        """
        self._ensure_connected()
        query = (
            "MATCH (n:Person {"
            + property_name
            + ": $value}) RETURN n.id AS id, n.country AS country LIMIT 1000"
        )
        with self._driver.session() as session:
            return [dict(r) for r in session.run(query, value=value)]

    # ------------------------------------------------------------------
    # Aggregation
    # ------------------------------------------------------------------

    def aggregation(self, group_by_property: str) -> list[dict[str, Any]]:
        """COUNT nodes grouped by a property."""
        self._ensure_connected()
        query = (
            "MATCH (n:Person) RETURN n."
            + group_by_property
            + " AS "
            + group_by_property
            + ", count(n) AS count ORDER BY count DESC"
        )
        with self._driver.session() as session:
            return [dict(r) for r in session.run(query)]

    # ------------------------------------------------------------------
    # Write operations
    # ------------------------------------------------------------------

    def write_operation(self, rng: random.Random | None = None) -> bool:
        """Perform a single write: create a relationship between two specific nodes.

        Uses two random node IDs instead of a cartesian product query,
        which would be impossibly slow on 100k+ nodes.

        Args:
            rng: Optional RNG for reproducibility. Uses a new RNG if None.

        Returns:
            True on success, False on failure.
        """
        self._ensure_connected()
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

    # ------------------------------------------------------------------
    # Resource info
    # ------------------------------------------------------------------

    def get_resource_info(self) -> ResourceInfo:
        """Return CogODB Cloud resource information.

        The C0 tier provides 0.5 vCPU, 256 MB RAM, 1 GB disk.
        These values come from the assignment specification.
        """
        version = "unknown"
        try:
            with self._driver.session() as session:
                result = session.run("CALL dbms.components()").single()
                if result and "versions" in result:
                    version = result["versions"][0] if result["versions"] else "unknown"
        except Exception:
            pass

        return ResourceInfo(
            vcpu="0.5",
            ram_mb="256",
            storage_gb="1",
            tier="C0 (assignment baseline)",
            region="Verify with CogODB Cloud dashboard",
            version=version,
            max_nodes="Verify with CogODB Cloud documentation",
            max_relationships="Verify with CogODB Cloud documentation",
            connection_limit="Verify with CogODB Cloud documentation",
            other={
                "driver": "neo4j (official Python driver)",
                "protocol": "bolt+s",
                "query_language": "Cypher",
                "batch_size": str(_LOAD_BATCH_SIZE),
                "ingestion_method": "parameterized UNWIND batches",
            },
        )
