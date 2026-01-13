import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from data.neo4j_driver import get_neo4j_driver

def find_test_case():
    driver = get_neo4j_driver()
    
    print("Searching for a generic shared entity scenario (Body Shop or Medical Provider)...")
    
    # query for a body shop with multiple claims
    query = """
    MATCH (c1:Claim)-[:REPAIRED_AT]->(b:BodyShop)<-[:REPAIRED_AT]-(c2:Claim)
    WHERE c1 <> c2
    RETURN c1.claim_number as start_claim, b.name as pivot_node, b.body_shop_id as pivot_id, c2.claim_number as hidden_claim
    LIMIT 1
    """
    
    results = driver.execute_query(query)
    
    if results:
        r = results[0]
        print("\nFOUND TEST CASE:")
        print(f"1. Search for Claim: {r['start_claim']}")
        print(f"2. You will see it connects to Body Shop: '{r['pivot_node']}'")
        print(f"3. Select the Body Shop node.")
        print(f"4. Click 'Focus Graph Here'.")
        print(f"5. Result: You should see a NEW connection to Claim: {r['hidden_claim']}")
        return

    print("No simple body shop links found. Trying shared vehicle (VIN)...")
    
    query_vin = """
    MATCH (c1:Claim)-[:INVOLVES_VEHICLE]->(v:Vehicle)<-[:INVOLVES_VEHICLE]-(c2:Claim)
    WHERE c1 <> c2
    RETURN c1.claim_number as start_claim, v.vin as pivot_node, v.vehicle_id as pivot_id, c2.claim_number as hidden_claim
    LIMIT 1
    """
    
    results = driver.execute_query(query_vin)
    
    if results:
        r = results[0]
        print("\nFOUND TEST CASE (VIN SHARING):")
        print(f"1. Search for Claim: {r['start_claim']}")
        print(f"2. You will see it connects to Vehicle VIN: '{r['pivot_node']}'")
        print(f"3. Select the Vehicle node.")
        print(f"4. Click 'Focus Graph Here'.")
        print(f"5. Result: You should see a NEW connection to Claim: {r['hidden_claim']}")
        return
        
    print("No suitable test case found. Ensure data is loaded.")

if __name__ == "__main__":
    find_test_case()
