"""Base adapter interface for graph database benchmarks.

Every database adapter must implement this interface. The benchmark runner
contains NO database-specific logic — all query syntax lives inside adapters.
"""

from __future__ import annotations

import abc
import logging
import random
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class ResourceInfo:
    """Hardware/resource information for a database instance."""

    vcpu: str = "Not observable"
    ram_mb: str = "Not observable"
    storage_gb: str = "Not observable"
    tier: str = "Not observable"
    region: str = "Not observable"
    version: str = "Not observable"
    max_nodes: str = "Not observable"
    max_relationships: str = "Not observable"
    connection_limit: str = "Not observable"
    other: dict[str, str] = field(default_factory=dict)


class BaseAdapter(abc.ABC):
    """Abstract base class for graph database adapters.

    Subclasses must implement every abstract method. The benchmark runner
    interacts only through this interface, keeping database-specific Cypher /
    GQL / openCypher syntax inside the adapter.
    """

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.logger = logging.getLogger(self.__class__.__name__)
        self._connected = False

    # ------------------------------------------------------------------
    # Connection lifecycle
    # ------------------------------------------------------------------

    @abc.abstractmethod
    def connect(self) -> None:
        """Establish a connection to the database."""

    @abc.abstractmethod
    def disconnect(self) -> None:
        """Close the connection cleanly."""

    @abc.abstractmethod
    def reset(self) -> None:
        """Delete all data and reset the database to an empty state."""

    # ------------------------------------------------------------------
    # Dataset loading
    # ------------------------------------------------------------------

    @abc.abstractmethod
    def load_nodes(self, nodes_path: str) -> int:
        """Load nodes from a CSV/JSONL file. Returns the count loaded."""

    @abc.abstractmethod
    def load_relationships(self, relationships_path: str) -> int:
        """Load relationships from a CSV/JSONL file. Returns the count loaded."""

    @abc.abstractmethod
    def verify_dataset(self) -> dict[str, int]:
        """Return counts of nodes and relationships currently in the database.
        Example: {"nodes": 50000, "relationships": 120000}
        """

    # ------------------------------------------------------------------
    # Traversal queries
    # ------------------------------------------------------------------

    @abc.abstractmethod
    def one_hop(self, start_node: int) -> list[dict[str, Any]]:
        """Return nodes reachable in exactly 1 hop from start_node."""

    @abc.abstractmethod
    def two_hop(self, start_node: int) -> list[dict[str, Any]]:
        """Return nodes reachable in exactly 2 hops from start_node."""

    @abc.abstractmethod
    def three_hop(self, start_node: int) -> list[dict[str, Any]]:
        """Return nodes reachable in exactly 3 hops from start_node."""

    # ------------------------------------------------------------------
    # Lookup queries
    # ------------------------------------------------------------------

    @abc.abstractmethod
    def point_lookup(self, node_id: int) -> dict[str, Any] | None:
        """Find a single node by its unique ID."""

    @abc.abstractmethod
    def indexed_lookup(self, property_name: str, value: str) -> list[dict[str, Any]]:
        """Find nodes where property_name == value (uses an index)."""

    # ------------------------------------------------------------------
    # Aggregation
    # ------------------------------------------------------------------

    @abc.abstractmethod
    def aggregation(self, group_by_property: str) -> list[dict[str, Any]]:
        """Return COUNT grouped by a property. E.g. [{"country": "US", "count": 1234}, ...]"""

    # ------------------------------------------------------------------
    # Write operations
    # ------------------------------------------------------------------

    @abc.abstractmethod
    def write_operation(self, rng: random.Random | None = None) -> bool:
        """Perform a single write (e.g. create or update a relationship).
        Returns True on success, False on failure.

        Args:
            rng: Optional random.Random for reproducibility.
        """

    # ------------------------------------------------------------------
    # Resource info
    # ------------------------------------------------------------------

    @abc.abstractmethod
    def get_resource_info(self) -> ResourceInfo:
        """Return observed resource information for the database instance."""

    # ------------------------------------------------------------------
    # Utility
    # ------------------------------------------------------------------

    def __enter__(self) -> "BaseAdapter":
        self.connect()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.disconnect()
