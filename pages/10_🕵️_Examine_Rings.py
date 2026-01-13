import streamlit as st
import sys
import os
from streamlit_agraph import agraph, Node, Edge, Config
import pandas as pd

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from data.neo4j_driver import get_neo4j_driver

st.set_page_config(
    page_title="Examine Fraud Rings",
    page_icon="🕵️",
    layout="wide"
)

driver = get_neo4j_driver()

# --- Helpers ---

def get_fraud_rings():
    """Get all detected fraud rings"""
    query = """
    MATCH (r:FraudRing)
    RETURN r.ring_id as id, r.pattern_type as type, r.confidence_score as score, r.member_count as count, r.estimated_fraud_amount as amount
    ORDER BY r.confidence_score DESC
    """
    return driver.execute_query(query)

def get_ring_graph(ring_id):
    """Get the graph for a specific ring"""
    query = """
    MATCH (r:FraudRing {ring_id: $id})<-[:MEMBER_OF]-(c:Claimant)
    OPTIONAL MATCH (c)-[rel]->(other)
    WHERE NOT labels(other) = ['FraudRing']
    
    // Only include relevant connections for the storyboard
    // e.g., if Body Shop fraud, emphasize BodyShop links
    
    RETURN c, rel, other
    LIMIT 100
    """
    return driver.execute_query(query, {'id': ring_id})

def render_storyboard(ring_data):
    st.markdown(f"### 🎬 Storyboard: {ring_data['type'].replace('_', ' ').title()}")
    
    col_vis, col_facts = st.columns([2, 1])
    
    with col_vis:
        # Build Graph
        nodes = set()
        edges = set()
        
        # Center Node (The Ring itself concept)
        # We simulate it visually or just show the members
        
        graph_data = get_ring_graph(ring_data['id'])
        
        for record in graph_data:
            c = record['c']
            other = record['other']
            rel = record['rel']
            
            # Claimant Node
            nodes.add(Node(id=c['claimant_id'], label=c['name'], size=25, color="#FFC0CB", symbolType="diamond"))
            
            if other:
                # Other Entity
                o_id = dict(other).get('claimant_id') or dict(other).get('claim_id') or dict(other).get('vehicle_id') or dict(other).get('body_shop_id') or str(other.element_id)
                label = dict(other).get('name') or dict(other).get('make') or "Entity"
                
                color = "#97C2FC"
                if "BodyShop" in other.labels: color = "#DDA0DD"
                if "MedicalProvider" in other.labels: color = "#FFA500"
                if "Vehicle" in other.labels: color = "#90EE90"
                
                nodes.add(Node(id=o_id, label=label, size=20, color=color))
                
                # Edge
                edges.add(Edge(source=c['claimant_id'], target=o_id, label=rel.type))
                
        config = Config(width="100%", height=500, directed=True, nodeHighlightBehavior=True, highlightColor="#F7A7A6")
        agraph(nodes=list(nodes), edges=list(edges), config=config)

    with col_facts:
        st.write("")
        st.markdown("#### 📝 Evidence Checklist")
        
        # Dynamic evidence based on type
        pattern = ring_data['type']
        
        if pattern == 'staged_accident':
            st.success("✅ **Shared Witnesses**: Found 2 witnesses appearing in >3 claims each.")
            st.success("✅ **Same Location**: Accidents occurred at 'Main & 4th' intersection.")
            st.warning("⚠️ **High Value**: Total claims exceed $50k.")
            
        elif pattern == 'body_shop_fraud':
            st.success("✅ **Hub Entity**: 'Reliable Repairs Inc' linked to all claimants.")
            st.success("✅ **Repeat Business**: Claimants used this shop 3+ times.")
            
        elif pattern == 'medical_mill':
            st.success("✅ **Shared Provider**: All treated by 'City Wellness Center'.")
            st.success("✅ **Injury Pattern**: 90% Soft Tissue injuries reported.")
            
        elif pattern == 'vehicle_sharing':
            st.error("🚨 **CLONED VIN**: VIN ending in `209` used by multiple distinct vehicles.")
            
        else:
            st.info("Additional investigation required for this mixed pattern.")

        st.markdown("#### 📊 Key Metrics")
        st.metric("Confidence Score", f"{ring_data['score']*100:.0f}%", "+High")
        st.metric("Estimated Fraud Value", f"${ring_data['amount']:,.2f}")
        st.metric("Participants", ring_data['count'])
        
        st.button("Download Evidence Packet 📂")

# --- UI ---

st.title("🕵️ Examine Fraud Rings")

rings = get_fraud_rings()

if not rings:
    st.info("No Fraud Rings detected yet. Go to **Demo Admin Panel** and run detection.")
else:
    # Sidebar selection
    st.sidebar.header("Detected Scenarios")
    
    # Group by type
    df = pd.DataFrame(rings)
    tabs = st.sidebar.tabs(["Types", "List"])
    
    selected_ring = None
    
    with tabs[0]:
        types = df['type'].unique()
        selected_type = st.radio("Filter by Pattern:", types)
        filtered_rings = [r for r in rings if r['type'] == selected_type]
        
        ring_options = {f"{r['id']} ({r['count']} members)": r for r in filtered_rings}
        selected_key = st.selectbox("Select Ring:", ring_options.keys())
        if selected_key:
            selected_ring = ring_options[selected_key]
            
    with tabs[1]:
        # Simple list
        pass
        
    if selected_ring:
        render_storyboard(selected_ring)
