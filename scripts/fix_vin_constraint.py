import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from data.neo4j_driver import get_neo4j_driver

def fix_constraints():
    print("Connecting to Neo4j...")
    driver = get_neo4j_driver()
    
    print("Checking constraints...")
    results = driver.execute_query("SHOW CONSTRAINTS YIELD name, labelsOrTypes, properties")
    
    vin_constraints = []
    for row in results:
        labels = row.get('labelsOrTypes', [])
        props = row.get('properties', [])
        if 'Vehicle' in labels and 'vin' in props:
            vin_constraints.append(row['name'])
            
    if vin_constraints:
        print(f"Found {len(vin_constraints)} constraints on Vehicle.vin: {vin_constraints}")
        for name in vin_constraints:
            print(f"Dropping constraint: {name}")
            driver.execute_write(f"DROP CONSTRAINT {name}")
        print("[OK] Dropped all VIN constraints.")
    else:
        print("No constraints on Vehicle.vin found.")

if __name__ == "__main__":
    fix_constraints()
