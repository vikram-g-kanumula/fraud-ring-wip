import streamlit as st
import sys
import os
import random
from streamlit_agraph import agraph, Node, Edge, Config

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from data.neo4j_driver import get_neo4j_driver

st.set_page_config(
    page_title="Incoming Claim Investigation",
    page_icon="📋",
    layout="wide"
)

driver = get_neo4j_driver()

# --- State ---
if 'check_results' not in st.session_state:
    st.session_state.check_results = None

# --- Helpers ---

def quick_search(label):
    # Simulated Autocomplete source
    query = f"MATCH (n:{label}) RETURN n.name as name, n.{label.lower()}_id as id LIMIT 20"
    results = driver.execute_query(query)
    return {f"{r['name']} ({r['id']})": r['id'] for r in results}

def check_fraud_risk(data):
    """Simulate a real-time fraud check"""
    score = 0
    flags = []
    
    # 1. Check Claimant
    claimant_id = data.get('claimant_id')
    if claimant_id:
        # Check if in fraud ring
        q = "MATCH (c:Claimant {claimant_id: $id})-[:MEMBER_OF]->(r:FraudRing) RETURN r.ring_id, r.pattern_type"
        res = driver.execute_query(q, {'id': claimant_id})
        if res:
            score += 50
            flags.append(f"🔴 Claimant is member of Fraud Ring ({res[0]['pattern_type']})")
        
        # Check claim history
        q = "MATCH (c:Claimant {claimant_id: $id})-[:FILED]->(cl:Claim) RETURN count(cl) as count"
        res = driver.execute_query(q, {'id': claimant_id})
        if res and res[0]['count'] > 3:
            score += 10
            flags.append(f"🟡 Claimant has {res[0]['count']} prior claims")

    # 2. Check Vehicle
    vehicle_id = data.get('vehicle_id')
    if vehicle_id:
        # Check accidents
        q = "MATCH (v:Vehicle {vehicle_id: $id})<-[:INVOLVES_VEHICLE]-(cl:Claim) RETURN count(cl) as count"
        res = driver.execute_query(q, {'id': vehicle_id})
        if res and res[0]['count'] > 2:
            score += 20
            flags.append(f"🟠 Vehicle involved in {res[0]['count']} prior accidents")

    # 3. Check Body Shop
    shop = data.get('body_shop_id')
    if shop:
        # Simple random check or real data check
        if "Body" in shop: # Dummy check
            pass

    # Normalize
    score = min(score, 100)
    
    return {
        'score': score,
        'flags': flags,
        'recommendation': "Assign to SIU" if score > 40 else "Standard Processing"
    }

# --- UI ---

st.title("📋 Incoming Claim Investigation")
st.markdown("Enter claim details to perform a real-time fraud check.")

col_form, col_results = st.columns([1, 1])

with col_form:
    st.subheader("Claim Details")
    
    # Fetch options for dropdowns to make demo smoother
    claimants = quick_search("Claimant")
    vehicles = quick_search("Vehicle")
    level = "Standard"
    
    with st.form("claim_form"):
        c_choice = st.selectbox("Claimant", options=claimants.keys())
        v_choice = st.selectbox("Vehicle", options=vehicles.keys())
        
        col1, col2 = st.columns(2)
        col1.date_input("Accident Date")
        col2.time_input("Accident Time")
        
        location = st.text_input("Location", "Main St & 4th Ave")
        description = st.text_area("Description", "Rear-end collision at intersection.")
        
        submitted = st.form_submit_button("Run Fraud Check 🕵️")
        
        if submitted:
            # Extract IDs
            c_id = claimants[c_choice]
            v_id = vehicles[v_choice]
            
            # Run simulation
            with st.spinner("Analyzing graph connections..."):
                results = check_fraud_risk({'claimant_id': c_id, 'vehicle_id': v_id})
                st.session_state.check_results = results
                st.session_state.check_inputs = {'c_id': c_id, 'v_id': v_id, 'c_name': c_choice, 'v_name': v_choice}

with col_results:
    st.subheader("Investigation Results")
    
    if st.session_state.check_results:
        res = st.session_state.check_results
        inputs = st.session_state.check_inputs
        
        # Score Gauge
        st.markdown(f"### Fraud Potential Score: **{res['score']}/100**")
        if res['score'] > 75:
            st.error("🚨 HIGH RISK DETECTED")
        elif res['score'] > 40:
            st.warning("⚠️ MEDIUM RISK")
        else:
            st.success("✅ LOW RISK")
            
        st.info(f"Recommendation: **{res['recommendation']}**")
        
        st.divider()
        st.markdown("#### 🚩 Red Flags Identified")
        for flag in res['flags']:
            st.write(flag)
        if not res['flags']:
            st.write("No specific red flags found.")
            
        st.divider()
        st.markdown("#### 🕸️ Connection Preview")
        
        # Mini Graph Preview
        nodes = []
        edges = []
        
        # Add Input Nodes
        nodes.append(Node(id="NEW_CLAIM", label="New Claim", size=25, color="#FFA500", symbolType="star"))
        nodes.append(Node(id=inputs['c_id'], label=inputs['c_name'].split('(')[0], size=20, color="#FFC0CB"))
        nodes.append(Node(id=inputs['v_id'], label=inputs['v_name'].split('(')[0], size=20, color="#90EE90"))
        
        edges.append(Edge(source=inputs['c_id'], target="NEW_CLAIM", label="FILED"))
        edges.append(Edge(source="NEW_CLAIM", target=inputs['v_id'], label="INVOLVES"))
        
        config = Config(width="100%", height=300, directed=True, nodeHighlightBehavior=True, highlightColor="#F7A7A6")
        agraph(nodes=nodes, edges=edges, config=config)
        
    else:
        st.info("Submit the claim form to see real-time investigation results.")
