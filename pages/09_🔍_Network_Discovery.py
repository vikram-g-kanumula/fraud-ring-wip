"""
Network Discovery - Explore entity connections in the fraud network
"""
import streamlit as st
import sys
import os
from streamlit_agraph import agraph, Node, Edge, Config

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from data.neo4j_driver import get_neo4j_driver

st.set_page_config(page_title="Network Discovery", page_icon="🔍", layout="wide")

driver = get_neo4j_driver()

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

# All entity ID property names for consistent extraction
ENTITY_ID_PROPS = [
    'claim_number', 'claimant_id', 'vehicle_id', 'body_shop_id', 'tow_company_id',
    'ring_id', 'provider_id', 'adjuster_id', 'location_id', 'witness_id', 'attorney_id'
]

def get_entity_id(props: dict, fallback: str = None) -> str:
    """Extract the business ID from entity properties"""
    for prop in ENTITY_ID_PROPS:
        if props.get(prop):
            return props[prop]
    return fallback or 'unknown'

def search_entities(entity_type: str, query: str) -> list:
    """Search for entities of a given type. Empty query returns all."""
    label_map = {
        "Claim": "Claim",
        "Claimant": "Claimant", 
        "Vehicle": "Vehicle",
        "Body Shop": "BodyShop",
        "Medical Provider": "MedicalProvider",
        "Fraud Ring": "FraudRing"
    }
    label = label_map.get(entity_type, "Claim")
    
    # If empty query, return all entities of this type
    if not query or query.strip() == "":
        cypher = f"MATCH (n:{label}) RETURN n ORDER BY n.name, n.claim_number LIMIT 50"
        results = driver.execute_query(cypher)
    else:
        cypher = f"""
        MATCH (n:{label})
        WHERE toLower(toString(coalesce(n.name, ''))) CONTAINS toLower($q) 
           OR toLower(toString(coalesce(n.claim_number, ''))) CONTAINS toLower($q)
           OR toLower(toString(coalesce(n.vin, ''))) CONTAINS toLower($q)
           OR toLower(toString(coalesce(n.ring_id, ''))) CONTAINS toLower($q)
        RETURN n LIMIT 15
        """
        results = driver.execute_query(cypher, {'q': query})
    
    entities = []
    for r in results:
        node = r['n']
        props = dict(node)
        
        # Extract ID based on type
        node_id = get_entity_id(props, str(node.element_id))
        
        # Build display name
        if entity_type == "Claim":
            display = f"📄 {props.get('claim_number', 'Unknown')} - ${props.get('total_claim_amount', 0):,.0f}"
        elif entity_type == "Vehicle":
            display = f"🚗 {props.get('year', '')} {props.get('make', '')} {props.get('model', '')} ({props.get('vin', 'N/A')[:8]}...)"
        elif entity_type == "Fraud Ring":
            display = f"🕸️ {props.get('pattern_type', 'Unknown')} Ring"
        else:
            display = f"👤 {props.get('name', 'Unknown')}"
            
        entities.append({"id": node_id, "display": display, "props": props})
    
    return entities


def get_network(center_id: str, hops: int) -> tuple:
    """Get network around a center node, returns (nodes_list, edges_list, node_info_dict)"""
    # Build WHERE clause for all entity types
    id_checks = ' OR '.join([f'center.{prop} = $id' for prop in ENTITY_ID_PROPS])
    
    # Query for paths from center
    query = f"""
    MATCH (center)
    WHERE {id_checks}
    
    OPTIONAL MATCH path = (center)-[*1..{hops}]-(connected)
    
    WITH center, collect(path) as paths
    
    UNWIND (CASE WHEN size(paths) = 0 THEN [null] ELSE paths END) as p
    
    WITH center, 
         CASE WHEN p IS NULL THEN [center] ELSE nodes(p) END as path_nodes,
         CASE WHEN p IS NULL THEN [] ELSE relationships(p) END as path_rels
    
    UNWIND path_nodes as n
    WITH center, collect(DISTINCT n) as all_nodes, collect(DISTINCT path_rels) as all_rels_nested
    
    UNWIND all_rels_nested as rels
    UNWIND rels as r
    
    RETURN all_nodes, collect(DISTINCT r) as all_rels
    """
    
    try:
        results = driver.execute_query(query, {'id': center_id})
    except:
        # Simpler fallback with all entity ID checks
        fallback_checks = ' OR '.join([f'n.{prop} = $id' for prop in ENTITY_ID_PROPS])
        fallback = f"""
        MATCH (n)-[r*1..{hops}]-(m)
        WHERE {fallback_checks}
        RETURN collect(DISTINCT n) + collect(DISTINCT m) as all_nodes, [] as all_rels
        LIMIT 1
        """
        results = driver.execute_query(fallback, {'id': center_id})
    
    if not results:
        return [], [], {}
    
    raw_nodes = results[0].get('all_nodes', []) if results else []
    raw_rels = results[0].get('all_rels', []) if results else []
    
    # Build visualization data
    vis_nodes = []
    vis_edges = []
    node_info = {}  # id -> {labels, props}
    added_ids = set()
    
    for node in raw_nodes:
        if node is None:
            continue
        props = dict(node)
        labels = list(node.labels)
        
        # Get business ID using helper
        b_id = get_entity_id(props, str(node.element_id))
        
        if b_id in added_ids:
            continue
        added_ids.add(b_id)
        
        # Store info for inspector
        node_info[b_id] = {"labels": labels, "props": props}
        
        # Visual styling
        color, size, label = "#97C2FC", 25, b_id
        
        if "Claimant" in labels:
            color, label = "#FFC0CB", f"👤 {props.get('name', 'Person')}"
        elif "Claim" in labels:
            color, label = "#FFA500", f"📄 {props.get('claim_number', 'Claim')}"
        elif "Vehicle" in labels:
            color, label = "#90EE90", f"🚗 {props.get('make', '')} {props.get('model', '')}"
        elif "FraudRing" in labels:
            color, size, label = "#FF0000", 40, f"🕸️ FRAUD RING"
        elif "BodyShop" in labels:
            color, label = "#DDA0DD", f"🔧 {props.get('name', 'Body Shop')}"
        elif "MedicalProvider" in labels:
            color, label = "#00CED1", f"🏥 {props.get('name', 'Medical')}"
        elif "Adjuster" in labels:
            color, label = "#A0522D", f"🕵️ {props.get('name', 'Adjuster')}"
        elif "TowCompany" in labels:
            color, label = "#8B4513", f"🚛 {props.get('name', 'Tow Company')}"
        elif "AccidentLocation" in labels:
            color, label = "#87CEEB", f"📍 {props.get('intersection', 'Location')}"
        elif "Witness" in labels:
            color, label = "#FFB6C1", f"👁️ {props.get('name', 'Witness')}"
        elif "Attorney" in labels:
            color, label = "#DAA520", f"⚖️ {props.get('name', 'Attorney')}"
        
        # Highlight center
        if b_id == center_id:
            color, size = "#2E86C1", 45
        
        vis_nodes.append(Node(id=b_id, label=label, size=size, color=color))
    
    # Build edges
    for rel in raw_rels:
        if rel is None:
            continue
        try:
            s_props = dict(rel.start_node)
            e_props = dict(rel.end_node)
            
            s_id = get_entity_id(s_props, str(rel.start_node.element_id))
            e_id = get_entity_id(e_props, str(rel.end_node.element_id))
            
            if s_id in added_ids and e_id in added_ids:
                vis_edges.append(Edge(source=s_id, target=e_id, label=rel.type))
        except:
            continue
    
    return vis_nodes, vis_edges, node_info


# ============================================================================
# UI LAYOUT
# ============================================================================

st.title("🔍 Network Discovery")
st.caption("Explore connections between entities in the insurance fraud network")

# --- SEARCH SECTION ---
st.markdown("### Step 1: Select an Entity")

col1, col2, col3 = st.columns([1, 2, 1])

with col1:
    entity_type = st.selectbox("Type", ["Claim", "Claimant", "Vehicle", "Body Shop", "Fraud Ring"])

with col3:
    hops = st.slider("Depth", 1, 3, 2, help="How many connections to explore")

# Auto-populate entities based on type
with col2:
    # Fetch entities of selected type (no search filter)
    results = search_entities(entity_type, "")  # Empty query returns all (limited)
    
    if results:
        options = {r['display']: r['id'] for r in results}
        selected_display = st.selectbox("Select entity:", list(options.keys()))
        selected_id = options[selected_display]
    else:
        st.warning("No entities found for this type.")
        selected_id = None

# Explore button
if selected_id:
    if st.button("🚀 Explore Network", type="primary"):
        st.session_state.graph_center = selected_id
        st.session_state.graph_center_display = selected_display  # Store friendly name
        st.session_state.graph_hops = hops
        st.session_state.inspected_node = None
        st.rerun()

st.divider()

# --- GRAPH + INSPECTOR SECTION ---
if 'graph_center' in st.session_state:
    center = st.session_state.graph_center
    current_hops = st.session_state.get('graph_hops', 2)
    
    # Fetch network data
    nodes, edges, node_info = get_network(center, current_hops)
    
    if not nodes:
        st.error(f"Could not find entity: {center}")
    else:
        col_graph, col_inspector = st.columns([3, 1])
        
        with col_graph:
            # Use friendly display name if available, otherwise ID
            center_display = st.session_state.get('graph_center_display', center)
            st.markdown(f"### 🌐 Network centered on: {center_display}")
            st.caption(f"Showing {len(nodes)} entities and {len(edges)} connections")
            
            # Render graph with stable, draggable nodes
            config = Config(
                width="100%",
                height=550,
                directed=True,
                nodeHighlightBehavior=True,
                highlightColor="#FFD700",
                physics={
                    "enabled": True,
                    "stabilization": {
                        "enabled": True,
                        "iterations": 100,
                        "fit": True
                    },
                    "barnesHut": {
                        "gravitationalConstant": -3000,
                        "centralGravity": 0.3,
                        "springLength": 150,
                        "springConstant": 0.02,
                        "damping": 0.5
                    }
                },
                node={"labelProperty": "label"},
                link={"labelProperty": "label", "renderLabel": True}
            )
            agraph(nodes=nodes, edges=edges, config=config)
        
        with col_inspector:
            st.markdown("### 📋 Inspector")
            
            # Node selector dropdown with friendly names
            if node_info:
                # Build display name -> ID mapping
                inspector_options = {}
                for node_id, info in node_info.items():
                    props = info.get('props', {})
                    labels = info.get('labels', [])
                    
                    # Build display name based on entity type
                    if "Claim" in labels:
                        display = f"📄 {props.get('claim_number', node_id)}"
                    elif "Claimant" in labels:
                        display = f"👤 {props.get('name', node_id)}"
                    elif "Vehicle" in labels:
                        display = f"🚗 {props.get('make', '')} {props.get('model', '')}".strip() or node_id
                    elif "BodyShop" in labels:
                        display = f"🔧 {props.get('name', node_id)}"
                    elif "TowCompany" in labels:
                        display = f"🚛 {props.get('name', node_id)}"
                    elif "MedicalProvider" in labels:
                        display = f"🏥 {props.get('name', node_id)}"
                    elif "FraudRing" in labels:
                        display = f"🕸️ {props.get('pattern_type', 'Fraud Ring')}"
                    elif "Adjuster" in labels:
                        display = f"🕵️ {props.get('name', node_id)}"
                    else:
                        display = f"{props.get('name', node_id)}"
                    
                    inspector_options[display] = node_id
                
                # Find default index
                display_list = list(inspector_options.keys())
                id_list = list(inspector_options.values())
                default_idx = 0
                
                if st.session_state.get('inspected_node') in id_list:
                    default_idx = id_list.index(st.session_state.inspected_node)
                elif center in id_list:
                    default_idx = id_list.index(center)
                
                selected_display = st.selectbox(
                    "Select node to inspect:",
                    display_list,
                    index=default_idx,
                    key="inspector_selector"
                )
                
                inspected_id = inspector_options[selected_display]
                
                # Store selection
                st.session_state.inspected_node = inspected_id
                st.session_state.inspected_display = selected_display
                
                # --- Focus on this node section (moved above details) ---
                st.divider()
                st.markdown("**Focus on this node:**")
                pivot_hops = st.slider("Expansion depth:", 1, 3, current_hops, key="pivot_hops")
                
                if inspected_id != center:
                    if st.button("📍 Focus Graph Here", use_container_width=True, type="primary"):
                        st.session_state.graph_center = inspected_id
                        st.session_state.graph_center_display = st.session_state.get('inspected_display', inspected_id)
                        st.session_state.graph_hops = pivot_hops
                        st.session_state.inspected_node = None
                        st.rerun()
                else:
                    # Allow re-expanding with different depth on current center
                    if pivot_hops != current_hops:
                        if st.button("🔄 Refresh with New Depth", use_container_width=True, type="secondary"):
                            st.session_state.graph_hops = pivot_hops
                            st.rerun()
                    else:
                        st.success("✓ Current center node")
                
                # --- Node Details section ---
                st.divider()
                st.markdown("**Node Details:**")
                
                info = node_info.get(inspected_id, {})
                labels = info.get('labels', [])
                props = info.get('props', {})
                
                # Type-specific display
                if "Claim" in labels:
                    st.metric("Risk Score", f"{props.get('risk_score', 0):.1f}")
                    st.metric("Amount", f"${props.get('total_claim_amount', 0):,.0f}")
                    st.write(f"**Type:** {props.get('accident_type', 'N/A')}")
                    st.write(f"**Status:** {props.get('status', 'N/A')}")
                    
                elif "Claimant" in labels:
                    st.write(f"**Name:** {props.get('name', 'N/A')}")
                    st.write(f"**Phone:** {props.get('phone', 'N/A')}")
                    st.write(f"**Email:** {props.get('email', 'N/A')}")
                    
                elif "Vehicle" in labels:
                    st.write(f"**Make/Model:** {props.get('make', '')} {props.get('model', '')}")
                    st.write(f"**Year:** {props.get('year', 'N/A')}")
                    st.write(f"**VIN:** {props.get('vin', 'N/A')}")
                    st.write(f"**Plate:** {props.get('license_plate', 'N/A')}")
                    
                elif "BodyShop" in labels:
                    st.write(f"**Name:** {props.get('name', 'N/A')}")
                    st.write(f"**City:** {props.get('city', 'N/A')}")
                    st.write(f"**Phone:** {props.get('phone', 'N/A')}")
                    
                elif "FraudRing" in labels:
                    st.error("⚠️ FRAUD RING")
                    st.write(f"**Pattern:** {props.get('pattern_type', 'N/A')}")
                    st.write(f"**Members:** {props.get('member_count', 'N/A')}")
                    st.metric("Confidence", f"{props.get('confidence_score', 0)*100:.0f}%")
                    
                else:
                    # Generic display
                    for k, v in list(props.items())[:8]:
                        st.write(f"**{k}:** {v}")

else:
    st.info("👆 Use the search above to find an entity and explore its network.")
