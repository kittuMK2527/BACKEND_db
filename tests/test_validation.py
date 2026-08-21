"""Unit tests for validation and mock adapter for testing."""

import pytest
from adapters.base import BaseAdapter, ResourceInfo


class MockAdapter(BaseAdapter):
    """Mock graph database adapter for testing benchmark logic without real databases."""

    def __init__(self, config=None):
        super().__init__(config or {"platform": "mock"})
        self._nodes: dict[int, dict] = {}
        self._relationships: list[tuple[int, int]] = []
        self._connected = False

    def connect(self) -> None:
        self._connected = True

    def disconnect(self) -> None:
        self._connected = False

    def reset(self) -> None:
        self._nodes.clear()
        self._relationships.clear()

    def load_nodes(self, nodes_path: str) -> int:
        import csv
        count = 0
        with open(nodes_path, "r") as f:
            reader = csv.DictReader(f)
            for row in reader:
                node_id = int(row["id"])
                self._nodes[node_id] = {"id": node_id, "country": row.get("country", "unknown")}
                count += 1
        return count

    def load_relationships(self, relationships_path: str) -> int:
        import csv
        count = 0
        with open(relationships_path, "r") as f:
            reader = csv.DictReader(f)
            for row in reader:
                src = int(row["source"])
                tgt = int(row["target"])
                self._relationships.append((src, tgt))
                count += 1
        return count

    def verify_dataset(self) -> dict[str, int]:
        return {"nodes": len(self._nodes), "relationships": len(self._relationships)}

    def one_hop(self, start_node: int) -> list[dict]:
        return [self._nodes[tgt] for src, tgt in self._relationships if src == start_node and tgt in self._nodes]

    def two_hop(self, start_node: int) -> list[dict]:
        first_hop = {tgt for src, tgt in self._relationships if src == start_node}
        second_hop = set()
        for node in first_hop:
            for src, tgt in self._relationships:
                if src == node and tgt in self._nodes:
                    second_hop.add(tgt)
        return [self._nodes[n] for n in second_hop]

    def three_hop(self, start_node: int) -> list[dict]:
        first_hop = {tgt for src, tgt in self._relationships if src == start_node}
        second_hop = set()
        for node in first_hop:
            for src, tgt in self._relationships:
                if src == node:
                    second_hop.add(tgt)
        third_hop = set()
        for node in second_hop:
            for src, tgt in self._relationships:
                if src == node and tgt in self._nodes:
                    third_hop.add(tgt)
        return [self._nodes[n] for n in third_hop]

    def point_lookup(self, node_id: int) -> dict | None:
        return self._nodes.get(node_id)

    def indexed_lookup(self, property_name: str, value: str) -> list[dict]:
        return [n for n in self._nodes.values() if n.get(property_name) == value]

    def aggregation(self, group_by_property: str) -> list[dict]:
        counts: dict[str, int] = {}
        for node in self._nodes.values():
            key = node.get(group_by_property, "unknown")
            counts[key] = counts.get(key, 0) + 1
        return [{"group": k, "count": v} for k, v in sorted(counts.items())]

    def write_operation(self) -> bool:
        if len(self._nodes) >= 2:
            ids = list(self._nodes.keys())
            self._relationships.append((ids[0], ids[1]))
            return True
        return False

    def get_resource_info(self) -> ResourceInfo:
        return ResourceInfo(vcpu="mock", ram_mb="mock", storage_gb="mock")


class TestMockAdapter:
    """Tests using the mock adapter."""

    @pytest.fixture
    def mock_adapter(self):
        adapter = MockAdapter()
        adapter.connect()
        return adapter

    def test_connect_disconnect(self):
        adapter = MockAdapter()
        assert adapter._connected is False
        adapter.connect()
        assert adapter._connected is True
        adapter.disconnect()
        assert adapter._connected is False

    def test_context_manager(self):
        with MockAdapter() as adapter:
            assert adapter._connected is True
        assert adapter._connected is False

    def test_load_nodes(self, mock_adapter, tmp_path):
        nodes_path = tmp_path / "nodes.csv"
        with open(nodes_path, "w") as f:
            f.write("id,country\n1,SK\n2,CZ\n3,US\n")
        count = mock_adapter.load_nodes(str(nodes_path))
        assert count == 3
        assert len(mock_adapter._nodes) == 3

    def test_load_relationships(self, mock_adapter, tmp_path):
        # First load nodes
        nodes_path = tmp_path / "nodes.csv"
        with open(nodes_path, "w") as f:
            f.write("id,country\n1,SK\n2,CZ\n")
        mock_adapter.load_nodes(str(nodes_path))

        rels_path = tmp_path / "rels.csv"
        with open(rels_path, "w") as f:
            f.write("source,target\n1,2\n")
        count = mock_adapter.load_relationships(str(rels_path))
        assert count == 1
        assert len(mock_adapter._relationships) == 1

    def test_verify_dataset(self, mock_adapter):
        result = mock_adapter.verify_dataset()
        assert result["nodes"] == 0
        assert result["relationships"] == 0

    def test_one_hop(self, mock_adapter, tmp_path):
        nodes_path = tmp_path / "nodes.csv"
        with open(nodes_path, "w") as f:
            f.write("id,country\n1,SK\n2,CZ\n3,US\n")
        mock_adapter.load_nodes(str(nodes_path))

        rels_path = tmp_path / "rels.csv"
        with open(rels_path, "w") as f:
            f.write("source,target\n1,2\n1,3\n")
        mock_adapter.load_relationships(str(rels_path))

        result = mock_adapter.one_hop(1)
        assert len(result) == 2

    def test_point_lookup(self, mock_adapter, tmp_path):
        nodes_path = tmp_path / "nodes.csv"
        with open(nodes_path, "w") as f:
            f.write("id,country\n42,SK\n")
        mock_adapter.load_nodes(str(nodes_path))

        result = mock_adapter.point_lookup(42)
        assert result is not None
        assert result["id"] == 42

    def test_point_lookup_missing(self, mock_adapter):
        result = mock_adapter.point_lookup(999)
        assert result is None

    def test_indexed_lookup(self, mock_adapter, tmp_path):
        nodes_path = tmp_path / "nodes.csv"
        with open(nodes_path, "w") as f:
            f.write("id,country\n1,SK\n2,CZ\n3,SK\n")
        mock_adapter.load_nodes(str(nodes_path))

        result = mock_adapter.indexed_lookup("country", "SK")
        assert len(result) == 2

    def test_aggregation(self, mock_adapter, tmp_path):
        nodes_path = tmp_path / "nodes.csv"
        with open(nodes_path, "w") as f:
            f.write("id,country\n1,SK\n2,CZ\n3,SK\n")
        mock_adapter.load_nodes(str(nodes_path))

        result = mock_adapter.aggregation("country")
        assert len(result) == 2
        counts = {r["group"]: r["count"] for r in result}
        assert counts["SK"] == 2
        assert counts["CZ"] == 1

    def test_write_operation(self, mock_adapter, tmp_path):
        nodes_path = tmp_path / "nodes.csv"
        with open(nodes_path, "w") as f:
            f.write("id,country\n1,SK\n2,CZ\n")
        mock_adapter.load_nodes(str(nodes_path))

        initial_rels = len(mock_adapter._relationships)
        result = mock_adapter.write_operation()
        assert result is True
        assert len(mock_adapter._relationships) == initial_rels + 1

    def test_reset(self, mock_adapter, tmp_path):
        nodes_path = tmp_path / "nodes.csv"
        with open(nodes_path, "w") as f:
            f.write("id,country\n1,SK\n")
        mock_adapter.load_nodes(str(nodes_path))
        assert len(mock_adapter._nodes) == 1

        mock_adapter.reset()
        assert len(mock_adapter._nodes) == 0
        assert len(mock_adapter._relationships) == 0

    def test_resource_info(self, mock_adapter):
        info = mock_adapter.get_resource_info()
        assert info.vcpu == "mock"
