"""Unit tests for dataset validation module."""

import csv
import os
import tempfile
import pytest
from benchmark.validation import (
    validate_dataset_files,
    validate_database_counts,
    validate_config,
    DatasetValidationError,
    ConfigValidationError,
)


@pytest.fixture
def sample_csv_files(tmp_path):
    """Create sample CSV files for testing."""
    nodes_path = tmp_path / "nodes.csv"
    with open(nodes_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "country"])
        writer.writerow([1, "SK"])
        writer.writerow([2, "CZ"])
        writer.writerow([3, "US"])

    rels_path = tmp_path / "relationships.csv"
    with open(rels_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["source", "target"])
        writer.writerow([1, 2])
        writer.writerow([2, 3])

    return str(nodes_path), str(rels_path)


class TestValidateDatasetFiles:
    """Tests for validate_dataset_files."""

    def test_valid_files(self, sample_csv_files):
        nodes_path, rels_path = sample_csv_files
        result = validate_dataset_files(nodes_path, rels_path)
        assert result["valid"] is True
        assert result["node_count"] == 3
        assert result["relationship_count"] == 2

    def test_missing_nodes_file(self, tmp_path):
        with pytest.raises(DatasetValidationError, match="not found"):
            validate_dataset_files(str(tmp_path / "missing.csv"), "dummy.csv")

    def test_missing_relationships_file(self, tmp_path):
        nodes_path = tmp_path / "nodes.csv"
        with open(nodes_path, "w") as f:
            f.write("id,country\n1,SK\n")
        with pytest.raises(DatasetValidationError, match="not found"):
            validate_dataset_files(str(nodes_path), str(tmp_path / "missing.csv"))

    def test_expected_count_mismatch(self, sample_csv_files):
        nodes_path, rels_path = sample_csv_files
        with pytest.raises(DatasetValidationError, match="Node count mismatch"):
            validate_dataset_files(nodes_path, rels_path, expected_nodes=999)

    def test_expected_rel_count_mismatch(self, sample_csv_files):
        nodes_path, rels_path = sample_csv_files
        with pytest.raises(DatasetValidationError, match="Relationship count mismatch"):
            validate_dataset_files(nodes_path, rels_path, expected_relationships=999)

    def test_missing_column(self, tmp_path):
        nodes_path = tmp_path / "bad_nodes.csv"
        with open(nodes_path, "w") as f:
            f.write("wrong_col,country\n1,SK\n")
        rels_path = tmp_path / "rels.csv"
        with open(rels_path, "w") as f:
            f.write("source,target\n1,2\n")
        with pytest.raises(DatasetValidationError, match="Missing column"):
            validate_dataset_files(str(nodes_path), str(rels_path))


class TestValidateDatabaseCounts:
    """Tests for validate_database_counts."""

    def test_exact_match(self):
        result = validate_database_counts(
            {"nodes": 100, "relationships": 200},
            {"nodes": 100, "relationships": 200},
        )
        assert result["valid"] is True

    def test_within_tolerance(self):
        result = validate_database_counts(
            {"nodes": 99, "relationships": 199},
            {"nodes": 100, "relationships": 200},
            tolerance=0.05,
        )
        assert result["valid"] is True

    def test_beyond_tolerance(self):
        with pytest.raises(DatasetValidationError, match="count mismatch"):
            validate_database_counts(
                {"nodes": 50, "relationships": 100},
                {"nodes": 100, "relationships": 200},
                tolerance=0.01,
            )

    def test_zero_expected(self):
        result = validate_database_counts(
            {"nodes": 100, "relationships": 0},
            {"nodes": 100, "relationships": 0},
        )
        assert result["valid"] is True


class TestValidateConfig:
    """Tests for validate_config."""

    def test_valid_config(self):
        config = {
            "benchmark": {"seed": 42, "warmup_iterations": 20, "measured_iterations": 100},
            "dataset": {"max_nodes": 100000},
            "platforms": {},
            "workloads": {},
        }
        result = validate_config(config)
        assert result["valid"] is True

    def test_missing_section(self):
        config = {"benchmark": {"seed": 42}, "dataset": {}, "platforms": {}}
        with pytest.raises(ConfigValidationError, match="Missing required section"):
            validate_config(config)

    def test_negative_warmup(self):
        config = {
            "benchmark": {"seed": 42, "warmup_iterations": -1, "measured_iterations": 100},
            "dataset": {"max_nodes": 100000},
            "platforms": {},
            "workloads": {},
        }
        with pytest.raises(ConfigValidationError, match="warmup_iterations must be >= 0"):
            validate_config(config)

    def test_zero_measured(self):
        config = {
            "benchmark": {"seed": 42, "warmup_iterations": 20, "measured_iterations": 0},
            "dataset": {"max_nodes": 100000},
            "platforms": {},
            "workloads": {},
        }
        with pytest.raises(ConfigValidationError, match="measured_iterations must be > 0"):
            validate_config(config)

    def test_small_dataset(self):
        config = {
            "benchmark": {"seed": 42, "warmup_iterations": 20, "measured_iterations": 100},
            "dataset": {"max_nodes": 50},
            "platforms": {},
            "workloads": {},
        }
        with pytest.raises(ConfigValidationError, match="max_nodes should be >= 100000"):
            validate_config(config)
