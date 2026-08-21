#!/usr/bin/env python3
"""CognoDB Cloud connectivity test.

Runs a simple RETURN 1 test, then verifies node/relationship count queries.
Does NOT run the full benchmark.

Usage:
    python scripts/test_cognodb_connection.py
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
logger = logging.getLogger("cognodb_test")


def main() -> None:
    # ---------------------------------------------------------------
    # 1. Check environment variables
    # ---------------------------------------------------------------
    uri = os.environ.get("COGNODB_URI", "")
    username = os.environ.get("COGNODB_USERNAME", "")
    password = os.environ.get("COGNODB_PASSWORD", "")

    print("=" * 60)
    print("CognoDB Cloud Connectivity Test")
    print("=" * 60)

    # Show what's set (never show password)
    print(f"  COGNODB_URI:      {'SET' if uri else 'NOT SET'}")
    print(f"  COGNODB_USERNAME: {'SET' if username else 'NOT SET'}")
    print(f"  COGNODB_PASSWORD: {'SET' if password else 'NOT SET'}")
    print()

    if not uri or not username or not password:
        print("ERROR: Missing credentials. Add them to your .env file:")
        print("  COGNODB_URI=bolt+s://your-instance.example.com:7687")
        print("  COGNODB_USERNAME=your_username")
        print("  COGNODB_PASSWORD=your_password")
        sys.exit(1)

    # ---------------------------------------------------------------
    # 2. Connect and run RETURN 1 test
    # ---------------------------------------------------------------
    print("-" * 60)
    print("Test 1: RETURN 1 (basic connectivity)")
    print("-" * 60)

    try:
        from neo4j import GraphDatabase

        # Build URI with bolt+s scheme
        connect_uri = uri
        if not connect_uri.startswith("bolt+s://"):
            if "://" in connect_uri:
                connect_uri = "bolt+s://" + connect_uri.split("://", 1)[1]
            else:
                connect_uri = "bolt+s://" + connect_uri

        print(f"  URI (scheme forced to bolt+s): bolt+s://...")
        print(f"  Connecting ...")

        driver = GraphDatabase.driver(connect_uri, auth=(username, password))
        driver.verify_connectivity()
        print("  ✓ Connection established")

        with driver.session() as session:
            result = session.run("RETURN 1 AS test")
            record = result.single()
            value = record["test"]
            print(f"  ✓ RETURN 1 returned: {value}")
            assert value == 1, f"Expected 1, got {value}"

        print("  ✓ PASSED\n")

    except Exception as e:
        print(f"  ✗ FAILED: {type(e).__name__}: {e}")
        print()
        print("  Common fixes:")
        print("  - Check COGNODB_URI uses bolt+s:// scheme")
        print("  - Check username/password are correct")
        print("  - Check the instance is running and accessible")
        print("  - Check firewall/network allows port 7687")
        sys.exit(1)

    # ---------------------------------------------------------------
    # 3. Test node/relationship count queries
    # ---------------------------------------------------------------
    print("-" * 60)
    print("Test 2: MATCH (n) RETURN count(n) AS cnt")
    print("-" * 60)

    try:
        with driver.session() as session:
            result = session.run("MATCH (n) RETURN count(n) AS cnt")
            record = result.single()
            node_count = record["cnt"]
            print(f"  ✓ Node count query returned: {node_count}")

        print("  ✓ PASSED\n")

    except Exception as e:
        print(f"  ✗ FAILED: {type(e).__name__}: {e}")
        driver.close()
        sys.exit(1)

    print("-" * 60)
    print("Test 3: MATCH ()-[r]->() RETURN count(r) AS cnt")
    print("-" * 60)

    try:
        with driver.session() as session:
            result = session.run("MATCH ()-[r]->() RETURN count(r) AS cnt")
            record = result.single()
            rel_count = record["cnt"]
            print(f"  ✓ Relationship count query returned: {rel_count}")

        print("  ✓ PASSED\n")

    except Exception as e:
        print(f"  ✗ FAILED: {type(e).__name__}: {e}")
        driver.close()
        sys.exit(1)

    # ---------------------------------------------------------------
    # 4. Test parameterized query
    # ---------------------------------------------------------------
    print("-" * 60)
    print("Test 4: Parameterized query (id lookup)")
    print("-" * 60)

    try:
        with driver.session() as session:
            result = session.run(
                "MATCH (n {id: $id}) RETURN n.id AS id, n.country AS country",
                id=0,
            )
            record = result.single()
            if record:
                print(f"  ✓ Found node: id={record['id']}, country={record.get('country', 'N/A')}")
            else:
                print(f"  ✓ No node with id=0 (database is empty — this is expected)")
        print("  ✓ PASSED\n")

    except Exception as e:
        print(f"  ✗ FAILED: {type(e).__name__}: {e}")
        driver.close()
        sys.exit(1)

    # ---------------------------------------------------------------
    # 5. Test CREATE and DELETE (write permission check)
    # ---------------------------------------------------------------
    print("-" * 60)
    print("Test 5: Write permission (CREATE + DETACH DELETE)")
    print("-" * 60)

    try:
        with driver.session() as session:
            # Create a temporary test node
            session.run(
                "CREATE (n:__test_node__ {id: -1, country: 'test'})"
            )
            # Verify it exists
            result = session.run(
                "MATCH (n:__test_node__ {id: -1}) RETURN count(n) AS cnt"
            )
            cnt = result.single()["cnt"]
            assert cnt == 1, f"Expected 1 test node, found {cnt}"
            print(f"  ✓ CREATE succeeded (found {cnt} test node)")

            # Delete it
            session.run("MATCH (n:__test_node__) DETACH DELETE n")
            result = session.run(
                "MATCH (n:__test_node__ {id: -1}) RETURN count(n) AS cnt"
            )
            cnt = result.single()["cnt"]
            assert cnt == 0, f"Expected 0 after delete, found {cnt}"
            print(f"  ✓ DETACH DELETE succeeded")

        print("  ✓ PASSED\n")

    except Exception as e:
        print(f"  ✗ FAILED: {type(e).__name__}: {e}")
        print("  This may mean the CognoDB instance is read-only.")
        driver.close()
        sys.exit(1)

    # ---------------------------------------------------------------
    # Cleanup
    # ---------------------------------------------------------------
    driver.close()
    print("=" * 60)
    print("ALL TESTS PASSED ✓")
    print("=" * 60)
    print()
    print("Your CognoDB Cloud connection is working correctly.")
    print("You can now run the full benchmark with:")
    print("  python scripts/load.py --platform cognodb")
    print("  python scripts/benchmark.py --platform cognodb")


if __name__ == "__main__":
    main()
