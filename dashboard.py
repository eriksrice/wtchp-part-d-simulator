import streamlit as st
import requests
 
# 1. Configuration
API_URL = "http://127.0.0.1:8000/api/v1/simulate"
 
st.set_page_config(page_title="WTCHP 2026 Part D Simulator", layout="wide")
st.title("Medicare Part D Redesign & Liability Simulator")
st.markdown("Agentic coordination of benefits simulation for the Zadroga Act and IRA redesign.")
 
# 2. Sidebar Inputs
st.sidebar.header("Beneficiary Parameters")
member_id = st.sidebar.text_input("Member ID", value="911S_ERIK")
member_type = st.sidebar.selectbox("Member Classification", ["Survivor", "Responder"])
initial_troop = st.sidebar.number_input("Current YTD TrOOP ($)", min_value=0.0, value=0.0, step=100.0)
 
st.sidebar.header("Claim Entry")
product_id = st.sidebar.text_input("NDC (Product ID)", value="00002-3235-01")
cost = st.sidebar.number_input("Claim Cost ($)", min_value=0.0, value=10000.0, step=100.0)
 
# 3. Execution & Visualization
if st.sidebar.button("Run Simulation"):
    payload = {
        "member_id": member_id,
        "member_type": member_type,
        "claims": [{"product_id": product_id, "cost": cost}],
        "initial_troop": initial_troop
    }
    with st.spinner("Executing Agentic LangGraph Simulation..."):
        try:
            response = requests.post(API_URL, json=payload)
            response.raise_for_status()
            data = response.json()
            if data.get("status") == "success":
                result = data["data"]
                breakdown = result["liability_breakdown"]
                st.success(f"Simulation Complete for Thread ID: {data['thread_id']}")
                # Top-Level Financial Metrics
                st.subheader("2026 Liability Breakdown")
                col1, col2, col3 = st.columns(3)
                col1.metric("WTCHP Secondary Payment", f"${breakdown['wtchp_payment']:,.2f}")
                col2.metric("Enrollee Out-of-Pocket", f"${breakdown['enrollee_oop']:,.2f}")
                col3.metric("Final TrOOP Balance", f"${breakdown['final_troop_balance']:,.2f}")
                # FISMA Audit Trail
                st.subheader("Execution Audit Trail")
                for entry in result["audit_trail"]:
                    st.code(entry, language="plaintext")
        except requests.exceptions.RequestException as e:
            st.error(f"API Connection Error: {e}. Ensure Uvicorn is running on port 8000.")