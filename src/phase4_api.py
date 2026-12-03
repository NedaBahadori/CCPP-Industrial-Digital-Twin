"""
===============================================================================
CCPP Digital Twin Production REST API - Phase 4
===============================================================================
Author: Senior AI/ML Industrial Systems Engineer
Description:
    Production FastAPI service exposing Digital Twin simulation, monitoring,
    and prediction endpoints for SCADA/DCS integration.
===============================================================================
"""
import time
import sys
import pandas as pd

from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from prometheus_fastapi_instrumentator import Instrumentator

# اضافه کردن ریشه به مسیر پایتون برای ایمپورت ایمن

sys.path.append(str(Path(__file__).resolve().parent.parent))

from src.phase3_digital_twin import CCPPDigitalTwinEngine

from src.schemas import (
                            PlantTelemetryInput,
                            PowerPredictionResponse,
                            DiagnosticRequest,
                            DiagnosticResponse,
                            WhatIfSimulationRequest,
                            WhatIfSimulationResponse,
                            SimulationPointResult,
                            SensitivityResponse,
                            SystemHealthResponse      )


digital_twin_engine: CCPPDigitalTwinEngine= None


@asynccontextmanager
async def lifespan(app:FastAPI):

    """
    Lifespan context manager: Runs on server startup and shutdown.
    Ensures model and digital twin engine are pre-loaded in memory.
    """
    global digital_twin_engine
    
    print("[INFO] Starting CCPP Digital Twin API Server...")

    try:
        digital_twin_engine = CCPPDigitalTwinEngine(config_path="config/config.yaml")
        print("[INFO] Digital Twin Engine loaded successfully.")
    except Exception as e:
        print(f"[ERROR] Failed to initialize Digital Twin Engine: {e}")
        raise e

    yield   # سرور آماده دریافت درخواست‌ها است
    print("[INFO] Shutting down CCPP Digital Twin API Server...")

# ساخت اپلیکیشن FastAPI

app=FastAPI(title="CCPP Digital Twin Production API",
            description="Industrial API for Combined Cycle Power Plant Performance Monitoring & What-If Simulation.",
            version="1.0.0",
            docs_url="/docs",
            redoc_url="/redoc",
            lifespan=lifespan)


# Prometheus Monitoring
Instrumentator().instrument(app).expose(
    app,
    endpoint="/metrics"
)


# تنظیم CORS برای دسترسی امن داشبوردهای وب و فرانت‌اند

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True,
                                   allow_methods=["*"], allow_headers=["*"],)


@app.middleware("http")
async def app_process_time_and_logging(request:Request, call_next):
    """Middleware to log request latency and add X-Process-Time header."""
    start_time=time.time()
    response=await call_next(request)
    process_time=(time.time() - start_time)*1000    # Milli second
    response.headers["X-Process-Time-MS"]=f"{process_time:.2f}"
    return response
    
# =============================================================================
# API Endpoints
# =============================================================================

@app.get("/health", response_model=SystemHealthResponse, tags=["Monitoring"])
async def health_check():
    """Liveness and Readiness probe for container orchestrators (Kubernetes/Docker)."""
    is_ready= digital_twin_engine is not None and digital_twin_engine.pipeline is not None
    return SystemHealthResponse(
    status= "HEALTHY" if is_ready else "DEGRADED",
    service_name= "CCPP-Digital-Twin-API",
    version="1.0.0",
    model_loaded= is_ready,
    digital_twin_engine="CCPPDigitalTwinEngine Active" if is_ready else "Offline"
    )
    
@app.post("/predict", response_model=PowerPredictionResponse, tags=["Digital Twin Inference"])
async def predict_expected_power(telemetry:PlantTelemetryInput):
    """
    Computes expected baseline power generation (PE in MW) based on current thermodynamic state.
    """

    if digital_twin_engine is None:
        raise HTTPException(status_code=503, detail="Digital Twin Engine is not ready.")

    telemetry_dict=telemetry.model_dump()
    is_valid, violations=digital_twin_engine.validate_operating_conditions(telemetry_dict)

    predicted_mw=digital_twin_engine.predict_expected_power(telemetry_dict)

    return PowerPredictionResponse(
        status="SUCCESS" if is_valid else "PHYSICAL_WARNING",
        expected_pe_mw=predicted_mw, 
        warnings=violations)

@app.post("/diagnose", response_model=DiagnosticResponse, tags=["Health & Diagnostics"])
async def diagnose_plant_performance(payload: DiagnosticRequest):
    """
    Evaluates real-time performance gap: Actual SCADA Power vs Expected Digital Twin Power.
    Generates operational recommendations based on degradation level.
    """
    if digital_twin_engine is None:
        raise HTTPException(status_code=503, detail="Digital Twin Engine is not ready.")

    telemetry_dict=payload.telemetry.model_dump()
    diagnosis=digital_twin_engine.diagnose_performance_gap(telemetry= telemetry_dict, actual_pe= payload.actual_pe_mw)
    return DiagnosticResponse(**diagnosis)


@app.post("/simulate/what-if", response_model=WhatIfSimulationResponse, tags=["Simulation & Planning"])
async def simulate_what_if_scenario(payload: WhatIfSimulationRequest):
    """
    Simulates plant response across a sweep of a single operating parameter (What-If analysis).
    """
    if digital_twin_engine is None:
        raise HTTPException(status_code=503, detail="Digital Twin Engine is not ready.")

    telemetry_dict = payload.base_telemetry.model_dump()

    try:
        sim_df=digital_twin_engine.simulate_what_if_scenario(
            base_telemetry=telemetry_dict,
            param_to_vary=payload.param_to_vary,
            value_range=payload.values_to_test
        )


        results = [
            SimulationPointResult(
                varied_value=row[payload.param_to_vary],
                predicted_pe_mw=row["predicted_pe_mw"],
                delta_pe_mw=row["delta_pe_mw"]
            )
            for _, row in sim_df.iterrows()
        ]


        
        return WhatIfSimulationResponse(parameter_varied=payload.param_to_vary, simulation_results=results)

    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Simulation error: {str(e)}")


@app.post("/analyze/sensitivity", response_model= SensitivityResponse, tags=["Engineering Analytics"])
async def analyze_sensitivity(telemetry: PlantTelemetryInput):
    """
    Calculates partial derivatives (dPE/dAT, dPE/dV, dPE/dAP, dPE/dRH) at the current operating point.
    """
    if digital_twin_engine is None:
        raise HTTPException(status_code=503, detail="Digital Twin Engine is not ready.")

    telemetry_dict = telemetry.model_dump()
    sensitivities = digital_twin_engine.calculate_ambient_sensitivity(telemetry_dict)

    return SensitivityResponse(base_telemetry=telemetry_dict, sensitivities=sensitivities)

################### تكميلي

# ایمپورت‌های جدید مورد نیاز در بالای src/phase4_api.py:
from src.schemas import BatchPlantTelemetryInput, BatchPredictionResponse


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catches unhandled errors and returns sanitized industrial JSON error response."""    

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "status": "SERVER_ERROR",
            "message": "An internal error occurred in the Digital Twin Engine.",
            "error_detail": str(exc),
            "path": str(request.url)
        }
    )


# ۲. اندپوینت پیش‌بینی گروهی (Batch Processing Endpoint)
@app.post("/predict/batch", response_model=BatchPredictionResponse, tags=["Digital Twin Inference"])
async def predict_expected_power_batch(batch: BatchPlantTelemetryInput):
    """
    High-throughput batch inference for historical SCADA buffers (up to 500 points).
    """
    if digital_twin_engine is None:
        raise HTTPException(status_code=503, detail="Digital Twin Engine is not ready.")

    t0=time.time()
    # تبدیل به دیتافریم برای پردازش فوق سریع وکتورایز

    df_batch=pd.DataFrame([item.model_dump() for item in batch.records])
    predictions = digital_twin_engine.pipeline.predict(df_batch)
    elapsed_ms = (time.time() - t0) * 1000

    return BatchPredictionResponse(
        total_records=len(predictions),
        predictions_mw=[round(float(p), 4) for p in predictions],
        processing_time_ms=round(elapsed_ms, 2)
    )

# =============================================================================
# CLI Entrypoint for Local Development
# =============================================================================
if __name__ == "__main__":
    import uvicorn
    # اجرای مستقیم سرور در محیط لوکال
    uvicorn.run("src.phase4_api:app", host="0.0.0.0", port=8000, reload=True)




















