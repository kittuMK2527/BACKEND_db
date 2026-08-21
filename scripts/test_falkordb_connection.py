#!/usr/bin/env python3
"""FalkorDB Cloud connectivity test.

Runs a simple RETURN 1 test, then verifies node/relationship count queries.
Does NOT run the full benchmark.

Usage:
    python scripts/test_falkordb_connection.py
"""

import os
import sys
import logging
from pathlib import Path
from dotenv import load_dotenv

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

load_dotenv()
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("falkordb_test")


def main() -> None:
    # ---------------------------------------------------------------
    # 1. Check environment variables
    # ---------------------------------------------------------------
    host = os.environ.get("FALKORDB_HOST", "localhost")
    port = int(os.environ.get("FALKORDB_PORT", "6380"))
    username = os.environ.get("FALKORDB_USER", "")
    password = os.environ.get("FALKORDB_PASSWORD", "")

    print("=" * 60)
    print("FalkorDB Cloud Connectivity Test")
    print("=" * 60)

    # Show what's set (never show password)
    print(f"  FALKORDB_HOST:     {'SET (' + host[:30] + '...)' if host != 'localhost' else host}")
    print(f"  FALKORDB_PORT:     {port}")
    print(f"  FALKORDB_PASSWORD: {'SET' if password else 'NOT SET'}")
    print()

    if not password:
        print("ERROR: Missing password. Add it to your .env file:")
        print("  FALKORDB_HOST=your-instance.example.com")
        print("  FALKORDB_PORT=6380")
        print("  FALKORDB_PASSWORD=your_password")
        sys.exit(1)

    # ---------------------------------------------------------------
    # 2. Connect and run RETURN 1 test
    # ---------------------------------------------------------------
    print("-" * 60)
    print("Test 1: Basic connectivity (falkordb.Graph)")
    print("-" * 60)

    try:
        import falkordb

        print(f"  Connecting to {host}:{port} ...")
        client = falkordb.FalkorDB(
            host=host,
            port=port,
            username=username,
            password=password,
        )
        graph = client.select_graph("test")
        print("  ✓ Connection established")

        # Simple query test
        result = graph.query("RETURN 1 AS test")
        value = result.result_set[0][0]
        print(f"  ✓ RETURN 1 returned: {value}")
        assert value == 1, f"Expected 1, got {value}"

        print("  ✓ PASSED\n")

    except Exception as e:
        print(f"  ✗ FAILED: {type(e).__name__}: {e}")
        print()
        print("  Common fixes:")
        print("  - Check FALKORDB_HOST and FALKORDB_PORT are correct")
        print("  - Check password is correct")
        print("  - Check the instance is running and accessible")
        print("  - Check firewall/network allows the port")
        sys.exit(1)

    # ---------------------------------------------------------------
    # 3. Test node/relationship count queries
    # ---------------------------------------------------------------
    print("-" * 60)
    print("Test 2: MATCH (n) RETURN count(n) AS cnt")
    print("-" * 60)

    try:
        result = graph.query("MATCH (n) RETURN count(n) AS cnt")
        node_count = result.result_set[0][0]
        print(f"  ✓ Node count query returned: {node_count}")

        print("  ✓ PASSED\n")

    except Exception as e:
        print(f"  ✗ FAILED: {type(e).__name__}: {e}")
        sys.exit(1)

    print("-" * 60)
    print("Test 3: MATCH ()-[r]->() RETURN count(r) AS cnt")
    print("-" * 60)

    try:
        result = graph.query("MATCH ()-[r]->() RETURN count(r) AS cnt")
        rel_count = result.result_set[0][0]
        print(f"  ✓ Relationship count query returned: {rel_count}")

        print("  ✓ PASSED\n")

    except Exception as e:
        print(f"  ✗ FAILED: {type(e).__name__}: {e}")
        sys.exit(1)

    # ---------------------------------------------------------------
    # 4. Test parameterized query
    # ---------------------------------------------------------------
    print("-" * 60)
    print("Test 4: Parameterized query (id lookup)")
    print("-" * 60)

    try:
        result = graph.query(
            "MATCH (n {id: $id}) RETURN n.id AS id, n.country AS country",
            {"id": 0},
        )
        if result.result_set and len(result.result_set) > 0:
            row = result.result_set[0]
            print(f"  ✓ Found node: id={row[0]}, country={row[1]}")
        else:
            print(f"  ✓ No node with id=0 (database is empty — this is expected)")
        print("  ✓ PASSED\n")

    except Exception as e:
        print(f"  ✗ FAILED: {type(e).__name__}: {e}")
        sys.exit(1)

    # ---------------------------------------------------------------
    # 5. Test CREATE and DELETE (write permission check)
    # ---------------------------------------------------------------
    print("-" * 60)
    print("Test 5: Write permission (CREATE + DELETE)")
    print("-" * 60)

    try:
        # Create a temporary test node
        graph.query(
            "CREATE (n:__test_node__ {id: -1, country: 'test'})"
        )
        # Verify it exists
        result = graph.query(
            "MATCH (n:__test_node__ {id: -1}) RETURN count(n) AS cnt"
        )
        cnt = result.result_set[0][0]
        assert cnt == 1, f"Expected 1 test node, found {cnt}"
        print(f"  ✓ CREATE succeeded (found {cnt} test node)")

        # Delete it
        graph.query("MATCH (n:__test_node__) DETACH DELETE n")
        result = graph.query(
            "MATCH (n:__test_node__ {id: -1}) RETURN count(n) AS cnt"
        )
        cnt = result.result_set[0][0]
        assert cnt == 0, f"Expected 0 after delete, found {cnt}"
        print(f"  ✓ DETACH DELETE succeeded")

        print("  ✓ PASSED\n")

    except Exception as e:
        print(f"  ✗ FAILED: {type(e).__name__}: {e}")
        print("  This may mean the FalkorDB instance is read-only.")
        sys.exit(1)

    # ---------------------------------------------------------------
    # Cleanup
    # ---------------------------------------------------------------
    print("=" * 60)
    print("ALL TESTS PASSED ✓")
    print("=" * 60)
    print()
    print("Your FalkorDB Cloud connection is working correctly.")
    print("You can now run the full benchmark with:")
    print("  python scripts/load.py --platform falkordb")
    print("  python scripts/benchmark.py --platform falkordb")


if __name__ == "__main__":
    main()
