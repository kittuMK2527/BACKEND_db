"""TigerGraph adapter.

Driver: pyTigerGraph (official Python driver)
Query Language: GSQL
Connection: host:port + username + password

NOTE: TigerGraph Community Edition is self-hosted and requires significant
setup. This adapter is provided for completeness. If installation proves
too complex for the benchmark timeframe, an alternative database will be
substituted and documented.
"""

from __future__ import annotations

import os
from typing import Any

from adapters.base import BaseAdapter, ResourceInfo


class TigerGraphAdapter(BaseAdapter):
    """Adapter for TigerGraph graph database."""

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        self._conn = None
        self._host = os.environ.get("TIGERGRAPH_HOST", "localhost")
        self._port = os.environ.get("TIGERGRAPH_PORT", "9000")
        self._username = os.environ.get("TIGERGRAPH_USERNAME", "tigergraph")
        self._password = os.environ.get("TIGERGRAPH_PASSWORD", "")

    def connect(self) -> None:
        import pyTigerGraph as tg
        self.logger.info("Connecting to TigerGraph at %s:%s ...", self._host, self._port)
        self._conn = tg.TigerGraphConnection(
            host=f"http://{self._host}:{self._port}",
            username=self._username,
            password=self._password,
        )
        self._connected = True
        self.logger.info("Connected to TigerGraph successfully.")

    def disconnect(self) -> None:
        self._conn = None
        self._connected = False
        self.logger.info("Disconnected from TigerGraph.")

    def reset(self) -> None:
        self.logger.info("Resetting TigerGraph database ...")
        # TigerGraph requires GSQL for schema changes
        # This is more complex than other databases

    def load_nodes(self, nodes_path: str) -> int:
        self.logger.info("Loading nodes from %s ...", nodes_path)
        # TigerGraph uses GSQL for loading; requires schema setup
        return 0

    def load_relationships(self, relationships_path: str) -> int:
        self.logger.info("Loading relationships from %s ...", relationships_path)
        return 0

    def verify_dataset(self) -> dict[str, int]:
        return {"nodes": 0, "relationships": 0}

    def one_hop(self, start_node: int) -> list[dict[str, Any]]:
        # TigerGraph uses GSQL; traversal queries require installed queries
        return []

    def two_hop(self, start_node: int) -> list[dict[str, Any]]:
        return []

    def three_hop(self, start_node: int) -> list[dict[str, Any]]:
        return []

    def point_lookup(self, node_id: int) -> dict[str, Any] | None:
        return None

    def indexed_lookup(self, property_name: str, value: str) -> list[dict[str, Any]]:
        return []

    def aggregation(self, group_by_property: str) -> list[dict[str, Any]]:
        return []

    def write_operation(self) -> bool:
        return False

    def get_resource_info(self) -> ResourceInfo:
        return ResourceInfo(
            vcpu="Not directly observable",
            ram_mb="Not directly observable",
            storage_gb="Not directly observable",
            tier="Community Edition (self-hosted)",
            region="Local machine",
            version="Check with TigerGraph Studio",
            max_nodes="Depends on hardware",
            max_relationships="Depends on hardware",
            connection_limit="Check TigerGraph docs",
            other={"driver": "pyTigerGraph", "query_language": "GSQL",
                   "note": "Requires GSQL schema definition and query installation"},
        )
