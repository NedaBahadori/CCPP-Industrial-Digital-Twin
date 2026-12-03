from __future__ import annotations

"""
===============================================================================
CCPP Digital Twin Engine - Phase 3 Core Module
===============================================================================
Author: Senior AI/ML Industrial Systems Engineer
Description: 
    Implements the core Digital Twin logic for Combined Cycle Power Plant (CCPP).
    Provides physical constraint validation, expected power generation tracking,
    performance gap diagnostics, dynamic sensitivity analysis, and What-If 
    thermodynamic simulation capabilities.
===============================================================================
"""

import sys
import logging
from pathlib import Path
from typing import Dict, Any, List, Tuple
import yaml
import joblib
import numpy as np
import pandas as pd


class CCPPDigitalTwinEngine:
    """
    Production-Grade Digital Twin Engine for Combined Cycle Power Plant (CCPP).
    Encapsulates model inference, thermodynamic constraint validation, degradation
    tracking, and scenario simulation.
    """

    def __init__(self, config_path:str="../config/config.yaml")->None:
        """
        Initialize the Digital Twin Core Engine.
        
        Args:
            config_path (str): Path to unified configuration file.
        """

        
        self.config_path=Path(config_path)
        self.config=self._load_config()

        self.paths=self.config.get("paths", {})

        self.data_contract=self.config.get("data_contract", {})
        self.dt_config=self.config.get("digital_twin", {})

        # Setup Logging
        self.logger=self._setup_logging()

        # Physical Operating Envelope Limits (Default bounds if not in config)

        self.feature_bounds=self.dt_config.get("physical_bounds", {
                                               "AT": {"min":1.95, "max": 37.11, "unit": "°C"},
                                                "V": {"min": 25.36, "max": 81.56, "unit": "cm Hg"},
                                                "AP": {"min": 992.89, "max": 1033.30, "unit": "mbar"},
                                                "RH": {"min": 25.56, "max": 100.16, "unit": "%"}
                                                })
        self.warning_threshold_mw=self.dt_config.get("warning_threshold_mw", 5.0)
        self.critical_threshold_mw=self.dt_config.get("critical_threshold_mw", 12.0)

        # Load Pipeline Artifact

        self.pipeline=self._load_model_pipeline()
        self.logger.info("CCPP Digital Twin Engine initialized successfully.")


    def _load_config(self)->Dict[str, Any]:
        """Loads YAML configuration safely."""
        if not self.config_path.exists():
            raise FileNotFoundError(f"Configuration file not found at: {self.config_path}")

        with open(self.config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def _setup_logging(self)->logging.Logger:
        
        """Configures modular logging for Digital Twin operation."""
        logs_dir=Path(self.paths.get("logs_dir", "logs"))
        
        logs_dir.mkdir(parents=True, exist_ok=True)
        log_file=logs_dir/"phase3_digital_twin.log"

        logger=logging.getLogger("CCPPDigitalTwinEngine")
        logger.setLevel(logging.INFO)

        if not logger.handlers:
            c_handler=logging.StreamHandler(sys.stdout)
            f_handler=logging.FileHandler(log_file, encoding="utf-8")

            formatter=logging.Formatter("[%(asctime)s] [%(levelname)s] [%(name)s]: %(message)s")
            c_handler.setFormatter(formatter)
            f_handler.setFormatter(formatter)

            logger.addHandler(c_handler)
            logger.addHandler(f_handler)

        return logger


    def _load_model_pipeline(self)->Any:
        """Loads trained ML Pipeline artifact from Phase 2."""
        model_path = Path(self.paths.get("best_model_path", "models/ccpp_best_pipeline.joblib"))

        if not model_path.exists():
            self.logger.error(f"Model artifact not found at {model_path}. Run Phase 2 first!")
            raise FileNotFoundError(f"Missing model artifact: {model_path}")

        pipeline=joblib.load(model_path)    
        self.logger.info(f"Loaded ML Pipeline artifact from: {model_path}")
        return pipeline

    def validate_operating_conditions(self, telemetry:Dict[str, float])->Tuple[bool, list[str]]:
        """
        Validates input telemetry against physical thermodynamic limits.

        Args:
            telemetry (Dict[str, float]): Dictionary containing AT, V, AP, RH.

        Returns:
            Tuple[bool, List[str]]: (is_valid, list_of_violations)
        """

        violations=[]
        for feature, bounds in self.feature_bounds.items():
            val=telemetry.get(feature)
            if val is None:
                violations.append(f"Missing required feature:{feature}")
                continue

            if val < bounds['min'] or val > bounds['max']:
                violations.append(f"out of physical bounds for {feature}: {val} {bounds['unit']}"
                                  f"(valid_range: [{bounds['min']}, {bounds['max']}])"
                                 )

        is_valid=len(violations)==0
        
        return is_valid, violations

    def predict_expected_power(self, telemetry: Dict[str, float])->float:
        
        """
        Calculates expected Net Hourly Electrical Energy Output (PE_expected).

        Args:
            telemetry (Dict[str, float]): Input features (AT, V, AP, RH).

        Returns:
            float: Predicted power in MW.
        """

        is_valid, violations=self.validate_operating_conditions(telemetry)
        if not is_valid:
            self.logger.warning(f"Telemetry out of bounds warning: {violations}")

        features_df=pd.DataFrame([{
                            "AT": telemetry['AT'],
                            "V": telemetry["V"],
                            "AP": telemetry["AP"],
                            "RH": telemetry["RH"]
                              }])

        pe_pred=float(self.pipeline.predict(features_df)[0])

        return round(pe_pred, 4)

    def diagnose_performance_gap(self, telemetry:Dict[str, float], actual_pe:float)->Dict[str, Any]:
        """
        Calculates degradation and monitors power performance gap (T0/T2 Level).

        Args:
            telemetry (Dict[str, float]): Ambient/Process variables.
            actual_pe (float): Measured power output from plant SCADA (MW).

        Returns:
            Dict[str, Any]: Health status diagnosis report.
        """

        expected_pe=self.predict_expected_power(telemetry)
        
        # Residual = Actual - Expected (Negative means underperforming)
        gap_mw=round(actual_pe - expected_pe, 4)
        abs_gap=abs(gap_mw)

        if abs_gap <= self.warning_threshold_mw:
            status= "HEALTHY(NORMAL)"
            severity= "GREEN"
            recommendation = "Plant operating within expected thermodynamic efficiency parameters."    

        elif abs_gap <= self.critical_threshold_mw:   
            status= "DEGRADATION_WARNING"
            severity= "YELLOW"
            recommendation = (
                f"Significant efficiency deviation observed ({gap_mw:.2f} MW). "
                "Schedule filter inspection and condenser vacuum leak check."
            )
        else:
            status = "CRITICAL_ANOMALY"
            severity = "RED"
            recommendation = (
                f"Severe efficiency loss detected ({gap_mw:.2f} MW)! "
                "Immediate engineering diagnostic recommended for heat exchanger fouling or turbine issue."
            )
            
        return {
            "telemetry": telemetry,
            "actual_pe_mw": actual_pe,
            "expected_pe_mw": expected_pe,
            "performance_gap_mw": abs_gap,
            "status": status,
            "severity": severity,
            "recommendation": recommendation
        }

    def simulate_what_if_scenario(self, base_telemetry:Dict[str, float], param_to_vary:str, 
                                 value_range:List[float])-> pd.DataFrame:

        """
        Simulates plant output change across a sweep of single thermodynamic parameter.

        Args:
            base_telemetry (Dict[str, float]): Baseline plant operating point.
            param_to_vary (str): Feature to vary ('AT', 'V', 'AP', or 'RH').
            value_range (List[float]): List or array of values to test.

        Returns:
            pd.DataFrame: Simulation table with varied input vs predicted PE.
        """

        if param_to_vary not in self.feature_bounds:
            raise ValueError(f"invalid_parameter: {param_to_vary} must be AT, V, AP, or RH")

        results=[]
        base_pe=self.predict_expected_power(base_telemetry)

        for val in value_range:
            temp_telemetry=base_telemetry.copy()
            temp_telemetry[param_to_vary]=val

            pe_pred=self.predict_expected_power(temp_telemetry)

            # Record change from baseline

            delta_pe=pe_pred-base_pe
            results.append({
                            param_to_vary: val,
                           "predicted_pe_mw": pe_pred,
                           "delta_pe_mw": delta_pe})
        return pd.DataFrame(results)    
           
    def calculate_ambient_sensitivity(self, base_telemetry:Dict[str, float], at_step:float=1.0)->Dict[str, float]:
        
        """
        Computes local derivative / sensitivity (MW change per unit change in AT/AP).

        Args:
            base_telemetry (Dict[str, float]): Current telemetry point.
            at_step (float): Step size for numerical derivative.

        Returns:
            Dict[str, float]: Sensitivity coefficients (dPE/dAT, dPE/dV, etc.).
        """
        
        base_pe=self.predict_expected_power(base_telemetry)

        sensitivities={}

        for feature in ["AT", "V", "AP", "RH"]:
            perturbed=base_telemetry.copy()
            perturbed[feature]+= at_step
            pe_purturbed=self.predict_expected_power(perturbed)

            # Finite difference derivative: dPE / dX         
            derivative=(pe_purturbed-base_pe)/at_step

            sensitivities[f"dPE_d{feature}"]=round(derivative, 4)

        return sensitivities 

# =============================================================================
# CLI & Verification Entrypoint
# =============================================================================

if __name__=="__main__":
    print("--- Testing CCPP Digital Twin Core Engine (Phase 3) ---")

    # Initialize Engine
    dt_engine=CCPPDigitalTwinEngine()

    # 1. Baseline Telemetry (Normal Operating Point)
    sample_telemetry={"AT": 15.0, "V": 40.0, "AP":1013.25, "RH": 60.0}

    expected_mw=dt_engine.predict_expected_power(sample_telemetry)

    print(f"\n[1] Baseline Prediction: {sample_telemetry} -> Expected PE: {expected_mw} MW")

    # 2. Performance Gap Diagnosis (Simulation of actual SCADA feedback)

    actual_scada_mw=445.0 #MW (Underperforming example)

    diagnosis = dt_engine.diagnose_performance_gap(sample_telemetry, actual_scada_mw)

    print("\n[2] Performance Gap Diagnostic:")
    print(f"    - Actual MW: {diagnosis['actual_pe_mw']}")
    print(f"    - Expected MW: {diagnosis['expected_pe_mw']}")
    print(f"    - Gap: {diagnosis['performance_gap_mw']} MW")
    print(f"    - Status: {diagnosis['status']} [{diagnosis['severity']}]")
    print(f"    - Recommendation: {diagnosis['recommendation']}")


    # 3. What-If Scenario Simulation (Ambient Temperature Sweep from 5°C to 35°C)
    at_range = list(np.linspace(5.0, 35.0, 7))
    what_if_df = dt_engine.simulate_what_if_scenario(sample_telemetry, "AT", at_range)
    print("\n[3] What-If Simulation (Varying Ambient Temperature AT):")
    print(what_if_df.to_string(index=False))

    # 4. Sensitivity Analysis
    sensitivities = dt_engine.calculate_ambient_sensitivity(sample_telemetry)
    print("\n[4] Local Thermodynamic Sensitivity Coefficients:")
    for k, v in sensitivities.items():
        print(f"    - {k}: {v} MW per unit change")












        


