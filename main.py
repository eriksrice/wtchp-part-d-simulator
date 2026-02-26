import os
import json
import sqlite3
import pandas as pd
import numpy as np
from typing import TypedDict, Optional, List
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.sqlite import SqliteSaver
from pydantic import BaseModel
from fastapi import FastAPI, HTTPException
import uvicorn
from dotenv import load_dotenv
 
# --- Load Environment Variables ---
load_dotenv()
 
# 1. Configuration & Pathing
OUTPUT_PATH = "./data"
os.makedirs(OUTPUT_PATH, exist_ok=True)
 
class SimulationState(TypedDict):
    member_id: str
    member_type: Optional[str] 
    current_claims: List[dict]
    accumulated_troop: float
    is_sre_eligible: bool 
    audit_trail: List[str]
    liability_breakdown: dict
 
def ingest_data_node(state: SimulationState):
    """
    Dynamic ETL: Reads the synthetic CSV from the local path.
    Filters by member_id to simulate a production database query.
    """
    print(f"--- Querying PDE Records for Member: {state['member_id']} ---")
    file_path = os.path.join(OUTPUT_PATH, "synthetic_pde_2026.csv")
    if not os.path.exists(file_path):
        return {"current_claims": [], "audit_trail": ["Error: Synthetic data file missing."]}
    # Load and filter
    df = pd.read_csv(file_path)
    # Mapping CSV columns back to our state schema
    member_data = df[df['BENE_ID'] == state['member_id']]
    if member_data.empty:
        # Fallback for testing if BENE_ID doesn't exist in CSV
        return {"current_claims": state.get("current_claims", []), "audit_trail": ["Using injected test claims."]}
 
    batch_claims = []
    for _, row in member_data.iterrows():
        batch_claims.append({
            "product_id": row["PROD_SRVC_ID"],
            "cost": row["TOT_RX_CST_AMT"],
            "previous_troop": row["TrOOP_ACMLTR"]
        })
    return {
        "current_claims": batch_claims,
        "audit_trail": state["audit_trail"] + [f"Ingested {len(batch_claims)} PDE records."]
    }
 
def profile_member_node(state: SimulationState):
    """Zadroga Act compliance check."""
    print("--- Identifying Member Classification ---")
    # Updated logic: strictly checks the prefix
    m_type = "Survivor" if state["member_id"].startswith("911S") else "Responder"
    return {"member_type": m_type, "audit_trail": state["audit_trail"] + [f"Member typed as {m_type}"]}
 
def regulatory_audit_node(state: SimulationState):
    """Applied AI Scientist Layer: Cross-references NDC with 2026 Selected Drug list."""
    print("--- Auditing NDC Codes for 2026 Selected Status ---")
    SELECTED_DRUGS_2026 = {
        "00002-3235-01": "Eliquis",
        "59572-0631-06": "Jardiance",
        "00006-0006-06": "Januvia",
        "50458-0579-01": "Xarelto",
        "00003-0589-11": "Enbrel"
    }
    audit_results = []
    is_any_selected = False
    for claim in state["current_claims"]:
        ndc_code = claim["product_id"]
        if ndc_code in SELECTED_DRUGS_2026:
            is_any_selected = True
            msg = f"NDC {ndc_code} ({SELECTED_DRUGS_2026[ndc_code]}): 2026 Selected Drug. 10% CMS Subsidy applies."
        else:
            msg = f"NDC {ndc_code}: Standard Part D logic applies."
        audit_results.append(msg)
    return {
        "is_sre_eligible": is_any_selected,
        "audit_trail": state["audit_trail"] + audit_results
    }
 
def calculate_liability_node(state: SimulationState):
    """
    Iterative Liability Engine: Processes a batch of claims chronologically
    to simulate the progression through 2026 Part D phases.
    """
    print("--- Running Longitudinal Liability Simulation ---")
    DEDUCTIBLE_LIMIT = 615.0
    TROOP_CAP = 2100.0
    # Start with the member's current year-to-date TrOOP
    running_troop = state['accumulated_troop']
    total_wtchp_outlay = 0.0
    total_enrollee_oop = 0.0
    detailed_results = []
    for claim in state['current_claims']:
        cost = claim['cost']
        claim_enrollee_pay = 0.0
        # 1. Deductible Phase
        if running_troop < DEDUCTIBLE_LIMIT:
            space = DEDUCTIBLE_LIMIT - running_troop
            charge = min(cost, space)
            claim_enrollee_pay += charge
            running_troop += charge
            cost -= charge
        # 2. Initial Coverage Phase (25% Enrollee)
        if cost > 0 and running_troop < TROOP_CAP:
            troop_space = TROOP_CAP - running_troop
            cost_in_initial = min(cost, troop_space / 0.25)
            claim_enrollee_pay += (cost_in_initial * 0.25)
            running_troop += (cost_in_initial * 0.25)
            cost -= cost_in_initial
        # Determine WTCHP share vs actual Enrollee share based on Zadroga logic
        wtchp_share = claim_enrollee_pay if state['member_type'] == "Survivor" else 0.0
        actual_enrollee_pay = 0.0 if state['member_type'] == "Survivor" else claim_enrollee_pay
        total_wtchp_outlay += wtchp_share
        total_enrollee_oop += actual_enrollee_pay
        detailed_results.append({
            "product_id": claim['product_id'],
            "wtchp_paid": wtchp_share,
            "new_troop_total": running_troop
        })
    return {
        "liability_breakdown": {
            "wtchp_payment": total_wtchp_outlay,
            "enrollee_oop": total_enrollee_oop,
            "final_troop_balance": running_troop,
            "claim_history": detailed_results
        },
        "accumulated_troop": running_troop,
        "audit_trail": state["audit_trail"] + [f"Processed year-end reconciliation for {len(detailed_results)} claims."]
    }
 
# 3. Graph Assembly with SQLite Persistence
workflow = StateGraph(SimulationState)
workflow.add_node("ingest", ingest_data_node)
workflow.add_node("profile", profile_member_node)
workflow.add_node("audit", regulatory_audit_node)
workflow.add_node("calculate", calculate_liability_node)
workflow.set_entry_point("ingest")
workflow.add_edge("ingest", "profile")
workflow.add_edge("profile", "audit")
workflow.add_edge("audit", "calculate")
workflow.add_edge("calculate", END)
 
# Initialize the SQLite Checkpointer
# This creates a local 'state_db.sqlite' file in your downloads folder
db_path = os.path.join(OUTPUT_PATH, "state_db.sqlite")
conn = sqlite3.connect(db_path, check_same_thread=False)
memory = SqliteSaver(conn)
# Compile the graph WITH the checkpointer
app = workflow.compile(checkpointer=memory)
 
# 4. Utilities and Exports
def generate_2026_synthetic_pde(rows=100):
    """Creates mock data in your downloads folder."""
    data = {
        "BENE_ID": [f"BENE_{i:04d}" for i in range(rows)],
        "TGCDC_ACMLTR": np.random.uniform(0, 10000, rows),
        "TrOOP_ACMLTR": np.random.uniform(0, 3000, rows),
        "OTHR_TROOP_AMT": np.random.uniform(0, 500, rows),
        "PROD_SRVC_ID": [f"NDC-{np.random.randint(10000, 99999)}" for _ in range(rows)],
        "TOT_RX_CST_AMT": np.random.uniform(50, 2000, rows)
    }
    df = pd.DataFrame(data)
    file_path = os.path.join(OUTPUT_PATH, "synthetic_pde_2026.csv")
    df.to_csv(file_path, index=False)
    print(f"--- Synthetic PDE Saved to: {file_path} ---")
 
def run_simulation_logic(input_data: dict):
    """Executes the graph with thread-level persistence and exports results."""
    initial_state = {
        "member_id": input_data.get("member_id"),
        "member_type": input_data.get("member_type"),
        "current_claims": input_data.get("claims", []),
        "accumulated_troop": input_data.get("initial_troop", 0.0),
        "audit_trail": []
    }
    # This config dictionary is what the ValueError was asking for.
    # We use the member_id so every patient gets their own isolated memory thread.
    config = {"configurable": {"thread_id": input_data.get("member_id", "default_thread")}}
    # Notice we are passing config=config here now
    final_output = app.invoke(initial_state, config=config)
    # Export results
    report_path = os.path.join(OUTPUT_PATH, f"report_{input_data['member_id']}.json")
    with open(report_path, 'w') as f:
        json.dump(final_output, f, indent=4)
    print(f"--- Simulation Report Saved to: {report_path} ---")
    return final_output
 
# 5. REST API Deployment (FastAPI)
api = FastAPI(
    title="WTCHP 2026 Part D Liability Simulation Engine",
    description="Agentic coordination of benefits simulation for the Zadroga Act and IRA redesign.",
    version="1.0.0"
)
 
class SimulationRequest(BaseModel):
    member_id: str
    member_type: Optional[str] = "Survivor"
    claims: List[dict] = []
    initial_troop: float = 0.0
 
@api.post("/api/v1/simulate")
async def simulate_liability(request: SimulationRequest):
    """
    REST endpoint to trigger a stateful LangGraph liability simulation.
    """
    try:
        # Translating the API payload into our LangGraph execution helper
        payload = {
            "member_id": request.member_id,
            "member_type": request.member_type,
            "claims": request.claims,
            "initial_troop": request.initial_troop
        }
        result = run_simulation_logic(payload)
        return {
            "status": "success", 
            "thread_id": request.member_id, # Proves SQLite state tracking
            "data": result
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
 
if __name__ == "__main__":
    print("--- Starting WTCHP Simulation API ---")
    # uvicorn runs the FastAPI server locally on port 8000
    uvicorn.run(api, host="127.0.0.1", port=8000)