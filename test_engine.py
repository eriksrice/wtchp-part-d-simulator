import pytest
from main import profile_member_node, regulatory_audit_node, calculate_liability_node
 
def test_profile_survivor_classification():
    """Verifies Zadroga Survivor classification logic."""
    initial_state = {"member_id": "911S_TEST", "audit_trail": []}
    result = profile_member_node(initial_state)
    assert result["member_type"] == "Survivor"
 
def test_profile_responder_classification():
    """Verifies standard Responder classification logic."""
    initial_state = {"member_id": "911R_TEST", "audit_trail": []}
    result = profile_member_node(initial_state)
    assert result["member_type"] == "Responder"
 
def test_regulatory_audit_selected_drug():
    """Verifies the IRA 10% CMS subsidy flag for high-cost drugs."""
    state = {
        "current_claims": [{"product_id": "00002-3235-01", "cost": 1000.0}], 
        "audit_trail": []
    }
    result = regulatory_audit_node(state)
    assert result["is_sre_eligible"] is True
    assert any("2026 Selected Drug" in msg for msg in result["audit_trail"])
 
def test_catastrophic_cap_math():
    """Strict evaluation of the $2,100 TrOOP cap for Survivors."""
    state = {
        "member_type": "Survivor",
        "accumulated_troop": 0.0,
        "current_claims": [{"product_id": "00002-3235-01", "cost": 10000.0}],
        "audit_trail": []
    }
    result = calculate_liability_node(state)
    breakdown = result["liability_breakdown"]
    assert breakdown["wtchp_payment"] == 2100.0
    assert breakdown["enrollee_oop"] == 0.0
    assert breakdown["final_troop_balance"] == 2100.0