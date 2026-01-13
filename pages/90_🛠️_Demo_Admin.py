import streamlit as st
import sys
import os
import subprocess
import time
import pandas as pd
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from data.neo4j_driver import get_neo4j_driver

st.set_page_config(
    page_title="Demo Admin Panel",
    page_icon="🛠️",
    layout="wide"
)

st.title("🛠️ Demo Admin Panel")
st.markdown("Use this panel to manage the demo lifecycle: **Reset** environment -> **Load** raw data -> **Detect** fraud.")

# --- Helper Functions ---

def run_script(script_name, args=None):
    """Run a python script and capture output"""
    cmd = [sys.executable, f"scripts/{script_name}"]
    if args:
        cmd.extend(args)
    
    with st.spinner(f"Running {script_name}..."):
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
        )
    return result

def get_db_stats():
    """Get current database statistics"""
    driver = get_neo4j_driver()
    try:
        stats = driver.get_statistics()
        return stats
    except Exception as e:
        return None

# --- Main Interface ---

col1, col2 = st.columns([1, 1])

with col1:
    st.markdown("### 1. Environment Control")
    
    # RESET
    st.markdown("#### 🗑️ Step 1: Clear Database")
    st.info("Removes ALL nodes and relationships. Prepares a clean slate.")
    if st.button("Reset Environment", type="primary"):
        res = run_script("setup_database.py", ["--clear", "--force"])
        if res.returncode == 0:
            st.success("Database cleared successfully!")
            st.code(res.stdout)
        else:
            st.error("Failed to clear database.")
            st.error(res.stderr)
            
    st.divider()

    # LOAD
    st.markdown("#### 📥 Step 2: Load Base Data")
    st.info("Loads synthetic claims, policies, and entities. **NO Fraud Rings** are explicitly labeled yet.")
    if st.button("Load Simulation Data"):
        res = run_script("load_sample_data.py")
        if res.returncode == 0:
            st.success("Data loaded successfully!")
            st.code(res.stdout[-2000:]) # Show last 2000 chars
        else:
            st.error("Failed to load data.")
            st.error(res.stderr)
            
    st.divider()

    # DETECT
    st.markdown("#### 🕵️ Step 3: Run Detection")
    st.info("Executes graph algorithms to discover and label **Fraud Rings**.")
    if st.button("Run Fraud Detection Algorithms"):
        res = run_script("run_detection.py")
        if res.returncode == 0:
            output = res.stdout
            st.success("Detection complete!")
            
            # Extract number of rings found
            if "Detected" in output:
                st.balloons()
            
            st.code(output)
        else:
            st.error("Detection failed.")
            st.error(res.stderr)

with col2:
    st.markdown("### 📊 Database Status")
    
    if st.button("Refresh Stats"):
        st.rerun()
        
    stats = get_db_stats()
    
    if stats:
        # Key Metrics
        m1, m2, m3 = st.columns(3)
        m1.metric("Details", f"{stats['claimants']} Claimants")
        m2.metric("Claims", stats['claims'])
        
        # Fraud Rings Logic
        ring_count = stats.get('fraud_rings', 0)
        delta_color = "off"
        if ring_count > 0:
            delta_color = "inverse" # Red if rings exist (bad!) or Green (good detection)? Context dependent.
            
        m3.metric("Fraud Rings Found", ring_count)
        
        st.markdown("#### Entity Breakdown")
        df_stats = pd.DataFrame([
            {"Entity": "Adjusters", "Count": stats.get('adjusters', "N/A - (Need Driver Update)")}, 
            {"Entity": "Vehicles", "Count": stats['vehicles']},
            {"Entity": "Body Shops", "Count": stats['body_shops']},
            {"Entity": "Medical Providers", "Count": stats['medical_providers']},
            {"Entity": "Attorneys", "Count": stats['attorneys']},
        ])
        st.dataframe(df_stats, hide_index=True, use_container_width=True)
        
        st.markdown("#### Relationship Breakdown")
        st.json({k:v for k,v in stats.items() if '_relationships' in k or 'involves' in k or 'repaired' in k})
        
    else:
        st.warning("Could not connect to Neo4j Database.")

st.markdown("---")
st.caption("Auto Insurance Fraud Detection Demo | v2.0 | Powered by Neo4j & Streamlit")
