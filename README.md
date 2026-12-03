# CCPP Industrial Digital Twin



An AI-powered Digital Twin platform for Combined Cycle Power Plants (CCPP), designed for power prediction, plant performance monitoring, anomaly diagnosis, and thermodynamic What-If simulation.



## Project Overview



This project combines Machine Learning, Industrial AI, and API-based services to support data-driven monitoring and analysis of Combined Cycle Power Plants.



The platform uses plant telemetry data to estimate electrical power output, evaluate performance deviations, and simulate the impact of changing operating conditions.



## Key Features



- **Power Prediction:** Estimate electrical power output using a trained Machine Learning pipeline.

- **Plant Diagnosis:** Compare actual and expected power generation and identify performance deviations.

- **What-If Simulation:** Evaluate how changes in operating conditions affect predicted power.

- **Sensitivity Analysis:** Analyze the model's response to changes in input variables.

- **Batch Prediction:** Process multiple telemetry records in a single request.

- **REST API:** Serve predictions and diagnostics through FastAPI.

- **Interactive Dashboard:** Explore predictions, diagnostics, simulations, and batch results through Streamlit.

- **Monitoring:** Expose application and HTTP performance metrics in Prometheus format.

- **Containerization:** Run the API using Docker.



## Input Features



The model uses four plant operating parameters:



| Feature | Description |

|---|---|

| AT | Ambient Temperature |

| V | Exhaust Vacuum |

| AP | Ambient Pressure |

| RH | Relative Humidity |



## System Architecture



```text

Industrial Telemetry

&#x20;       |

&#x20;       v

Data Processing Pipeline

&#x20;       |

&#x20;       v

Machine Learning Model

&#x20;       |

&#x20;       v

Digital Twin Engine

&#x20;       |

&#x20;       +------------------+

&#x20;       |                  |

&#x20;       v                  v

&#x20;  Power Prediction    Plant Diagnosis

&#x20;       |                  |

&#x20;       +--------+---------+

&#x20;                |

&#x20;                v

&#x20;          FastAPI Service

&#x20;                |

&#x20;                v

&#x20;       Streamlit Dashboard

&#x20;                |

&#x20;                v

&#x20;       Monitoring / Metrics

```



## Technology Stack



- Python

- Pandas

- NumPy

- Scikit-learn

- Statsmodels

- FastAPI

- Pydantic

- Streamlit

- Docker

- Pytest

- Locust

- Prometheus-compatible metrics



## API Endpoints



| Method | Endpoint | Description |

|---|---|---|

| GET | `/health` | Application health status |

| GET | `/metrics` | Monitoring metrics |

| POST | `/predict` | Single-record power prediction |

| POST | `/predict/batch` | Batch power prediction |

| POST | `/diagnose` | Plant performance diagnosis |

| POST | `/simulate/what-if` | What-If simulation |

| POST | `/analyze/sensitivity` | Sensitivity analysis |



Interactive API documentation is available at:



`http://localhost:8000/docs`



## Running the Project



### 1. Run the API with Docker



```bash

docker build -t ccpp-digital-twin:1.0 .

docker run -d --name ccpp-api -p 8000:8000 ccpp-digital-twin:1.0

```



### 2. Check API Health



```bash

curl http://localhost:8000/health

```



### 3. Run the Dashboard



Install dashboard dependencies:



```bash

pip install -r dashboard/requirements-dashboard.txt

```



Start Streamlit:



```bash

streamlit run dashboard/app.py

```



Open:



`http://localhost:8501`



## Testing



Run automated tests:



```bash

python -m pytest -v

```



Latest recorded test result:



- 9 tests passed

- 0 test failures



## Model Evaluation

The selected model is **Tuned_HistGradientBoosting**.

### Dataset

- Training samples: 7,621
- Test samples: 1,906
- Input features: AT, V, AP, RH
- Target variable: PE (Net Electrical Power)

### Final Test Metrics

| Metric | Result |
|---|---:|
| R² Score | 0.9646 |
| RMSE | 3.2236 MW |
| MAE | 2.2217 MW |
| MAPE | 0.4912% |
| Maximum Error | 43.8777 MW |

### Model Benchmark Comparison

| Model | Test RMSE | Test MAE | Test R² |
|---|---:|---:|---:|
| Linear Regression | 4.5875 | 3.6215 | 0.9284 |
| Polynomial Ridge | 4.3460 | 3.4024 | 0.9357 |
| Random Forest | 3.4494 | 2.4174 | 0.9595 |
| Extra Trees | 3.4265 | 2.3838 | 0.9601 |
| HistGradientBoosting | 3.3926 | 2.4133 | 0.9608 |
| **Tuned HistGradientBoosting** | **3.2236** | **2.2217** | **0.9646** |

### Model Diagnostics

The evaluation process includes:

- Actual vs. Predicted analysis
- Residuals vs. Predicted analysis
- Residual distribution analysis
- Permutation Feature Importance

Evaluation artifacts are saved in:

`reports/figures/model_evaluation_diagnostics.png`

`reports/metrics/model_evaluation_metrics.json`

The reported metrics are based on the held-out test dataset. Model predictions and diagnostic alerts are decision-support outputs and should be validated against real plant measurements and engineering knowledge.

## Performance Testing



Locust was used to test the `/predict` and `/diagnose` endpoints.



Recorded test configuration:



- 5 concurrent simulated users

- 1 user spawned per second

- 1-minute test duration



Recorded results:



- 138 total requests

- 0 failures

- Average response time: approximately 59 ms



These results describe the tested workload and do not represent the maximum capacity of the system.



## Monitoring



The application exposes Prometheus-compatible metrics at:



`http://localhost:8000/metrics`



Metrics include:



- HTTP request counts

- HTTP response sizes

- Request duration histograms

- Python garbage collection statistics

- Process memory and CPU information



## Project Status



The following capabilities have been implemented and tested:



- Machine Learning prediction pipeline

- Digital Twin engine

- FastAPI application

- Streamlit dashboard

- Docker-based API deployment

- Automated API and dashboard client tests

- Load testing with Locust

- Prometheus-compatible metrics



## Disclaimer



This project is an AI-based decision-support and simulation platform. Model predictions and diagnostic alerts should be validated against real plant measurements and engineering knowledge before operational use.



## Author



Industrial AI / Machine Learning Project





## Repository Structure



```text

CCPP/

â”œâ”€â”€ config/       # Project configuration

â”œâ”€â”€ dashboard/    # Streamlit dashboard and API client

â”œâ”€â”€ data/         # Project datasets

â”œâ”€â”€ k8s/          # Kubernetes deployment manifests

â”œâ”€â”€ models/       # Trained machine learning models

â”œâ”€â”€ reports/      # Analysis and project reports

â”œâ”€â”€ scripts/      # Utility and execution scripts

â”œâ”€â”€ src/          # Core Industrial AI and Digital Twin modules

â”œâ”€â”€ tests/        # Automated API tests

â””â”€â”€ README.md     # Project documentation

```



### Core Source Modules



- `phase1_pipeline.py`: Data processing pipeline

- `phase2_modeling.py`: Machine Learning model development

- `phase3_digital_twin.py`: Digital Twin engine

- `phase4_api.py`: FastAPI service

- `schemas.py`: API data validation schemas



### Deployment Preparation



The repository includes Docker-based API deployment and Kubernetes manifest files for deployment configuration.



**CCPP Industrial Digital Twin**
