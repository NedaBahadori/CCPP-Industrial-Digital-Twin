"""
Integration Tests for CCPP Digital Twin REST API
"""
import pytest
from fastapi.testclient import TestClient
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from src.phase4_api import app

client=TestClient(app)

def test_health_check():
    """Verify health endpoint returns 200 and healthy status."""   
    with TestClient(app) as tc:
        response=tc.get("/health")
        assert response.status_code==200
        data=response.json()
        assert data["status"]=="HEALTHY"
        assert data["model_loaded"] is True

def test_predict_endpoint_valid():
    """Verify prediction endpoint with standard telemetry.""" 
    payload={"AT":15.0, "V":40.0, "AP":1013.25, "RH":60.0}

    with TestClient(app) as tc:
        response=tc.post("/predict", json=payload)
        assert response.status_code==200
        data=response.json()
        assert "expected_pe_mw" in data
        assert 400< data["expected_pe_mw"] <500

def test_diagnose_endpoint():    
    """Verify diagnostic logic for degradation detection."""

    payload={
        "telemetry": {"AT":15.0, "V":40.0, "AP":1013.25, "RH":60.0},
        "actual_pe_mw":440.0}
    
    with TestClient(app) as tc:
        response=tc.post("/diagnose", json=payload)
        assert response.status_code==200
        data=response.json()

        assert data["severity"] in ["GREEN", "YELLOW", "RED"]
        assert "performance_gap_mw" in data
        
    
def test_predict_validation_error():
    """Verify API rejects values outside physical bounds (e.g., negative AP or extreme AT)."""

    invalid_payload={"AT": 100, "V":40, "AP":1013.25, "RH":60.0}     # AT=100 is invalid
    with TestClient(app) as tc:
        response = tc.post("/predict", json=invalid_payload)
        # Pydantic validation rejects it with 422 Unprocessable Entity
        assert response.status_code == 422

def test_what_if_simulation_endpoint():
    """Verify What-If thermodynamic simulation endpoint."""
    payload = {
        "base_telemetry": {"AT": 15.0, "V": 40.0, "AP": 1013.25, "RH": 60.0},
        "param_to_vary": "AT",
        "values_to_test": [10.0, 20.0, 30.0]
    }
    with TestClient(app) as tc:
        response = tc.post("/simulate/what-if", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert len(data["simulation_results"]) == 3
        assert data["simulation_results"][0]["varied_value"] == 10.0


def test_batch_predict_endpoint():
    """Verify batch inference functionality."""
    payload = {
        "records": [
            {"AT": 15.0, "V": 40.0, "AP": 1013.25, "RH": 60.0},
            {"AT": 25.0, "V": 45.0, "AP": 1010.00, "RH": 50.0}
        ]
    }
    with TestClient(app) as tc:
        response = tc.post("/predict/batch", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["total_records"] == 2
        assert len(data["predictions_mw"]) == 2















    