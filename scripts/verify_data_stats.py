import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from data.neo4j_driver import get_neo4j_driver

def verify_data():
    print("Connecting to Neo4j...")
    driver = get_neo4j_driver()
    
    print("\n=== DATA QUANTITY CHECK ===")
    stats = driver.get_statistics()
    for key, value in stats.items():
        print(f"{key.replace('_', ' ').title()}: {value}")
        
    print("\n=== ADJUSTER CHECK ===")
    adjuster_count = driver.get_node_count('Adjuster')
    print(f"Total Adjusters: {adjuster_count}")
    
    # Check links
    res = driver.execute_query("MATCH (:Claim)-[r:ASSIGNED_TO]->(:Adjuster) RETURN count(r) as count")
    print(f"Claims Assigned to Adjusters: {res[0]['count']}")
    
    print("\n=== SHARED VIN (CLONING) CHECK ===")
    query = """
    MATCH (v:Vehicle)
    WITH v.vin as vin, count(v) as count, collect(v.vehicle_id) as ids
    WHERE count > 1
    RETURN vin, count, ids
    LIMIT 5
    """
    results = driver.execute_query(query)
    if results:
        print(f"Found {len(results)} examples of Shared VINs (Cloning):")
        for row in results:
            print(f"  VIN {row['vin']}: Shared by {row['count']} vehicles {row['ids']}")
    else:
        print("WARNING: No Shared VINs found!")

    print("\n=== FRAUD RINGS CHECK ===")
    query = """
    MATCH (r:FraudRing)
    RETURN r.pattern_type as type, count(r) as count, avg(r.confidence_score) as avg_conf
    ORDER BY count DESC
    """
    results = driver.execute_query(query)
    for row in results:
        print(f"  {row['type']}: {row['count']} rings (Avg Conf: {row['avg_conf']:.2f})")

if __name__ == "__main__":
    verify_data()
