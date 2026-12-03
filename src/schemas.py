"""
===============================================================================
CCPP Industrial API - Schemas Module (Pydantic V2)
===============================================================================
Author: Senior AI/ML Industrial Systems Engineer
Description:
    Defines request, response, and telemetry contracts with physical validations.
===============================================================================
"""

from typing import List, Dict, Literal
from pydantic import BaseModel, Field, ConfigDict

class PlantTelemetryInput(BaseModel):
    """Real-time sensor telemetry contract for CCPP."""

    AT: float = Field(..., ge=1.0, le=45.0, description="Ambient Temperature at oC", examples=[15.0])

    V: float = Field(..., ge=20.0, le=90.0, description="Exhaust Vacuum in cm Hg", examples=[40.0]) 

    AP: float = Field(..., ge=980.0, le=1050.0, description="Ambient Pressure in mbar", examples=[1013.25])

    RH: float = Field(..., ge=10.0, le=105.0, description="Relative Humidity in %", examples=[60.0])

    model_config=ConfigDict(json_schema_extra={"example": {"AT": 14.96, "V": 41.76, "AP": 1024.07, "RH": 73.17}})


class PowerPredictionResponse(BaseModel):
    """Output contract for power generation prediction."""
    status: Literal["SUCCESS", "PHYSICAL_WARNING"]
    expected_pe_mw: float= Field(..., description="Expected Net Power Output (MW)")
    warnings: List[str]= Field(default_factory=list)

class DiagnosticRequest(BaseModel):
    """Input contract for plant degradation & gap analysis."""
    
    telemetry: PlantTelemetryInput
    actual_pe_mw: float=Field(..., ge=350.0, le=550.0, description="Actual Measured Power from SCADA (MW)")

class DiagnosticResponse(BaseModel):
    """Output contract for degradation diagnosis report."""
    actual_pe_mw: float
    expected_pe_mw: float
    performance_gap_mw: float
    status: str
    severity: Literal["GREEN", "YELLOW", "RED"]
    recommendation: str

class WhatIfSimulationRequest(BaseModel):
    """Input contract for running What-If thermodynamic scenarios."""
    base_telemetry: PlantTelemetryInput
    param_to_vary: Literal["AT", "V", "AP", "RH"]
    values_to_test: List[float]=Field(..., min_length=2, max_length=20, 
                                      description="List of values to evaluate for the selected parameter.")

class SimulationPointResult(BaseModel):
    varied_value: float
    predicted_pe_mw: float
    delta_pe_mw: float

class WhatIfSimulationResponse(BaseModel):   
    parameter_varied: str
    simulation_results: List[SimulationPointResult]
    
class SensitivityResponse(BaseModel):
    """Output contract for sensitivity coefficients."""

    base_telemetry: Dict[str, float]
    sensitivities: Dict[str, float]

class SystemHealthResponse(BaseModel):
    """Health check contract."""
    status: Literal["HEALTHY", "DEGRADED", "UNHEALTHY"]
    service_name: str
    version: str
    model_loaded: bool
    digital_twin_engine: str

class BatchPlantTelemetryInput(BaseModel):
    """Batch input contract for historical SCADA windows."""
    
    records: List[PlantTelemetryInput]= Field(..., min_length=1, max_length=500,
                                          description="Array of telemetry records for batch processing.")

class BatchPredictionResponse(BaseModel):
    """Batch output contract."""
    total_records: int
    predictions_mw: List[float]
    processing_time_ms: float




























    
