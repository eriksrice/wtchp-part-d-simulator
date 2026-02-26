# WTCHP Medicare Part D Liability Simulation Engine
 
## Executive Summary
This project is a stateful, agentic microservice designed to simulate the coordination of benefits for the World Trade Center Health Program (WTCHP). It models the complex intersection of the **Zadroga Act** (Payer of Last Resort mandates) and the **Inflation Reduction Act (IRA) 2026 Medicare Part D Redesign**.
 
Built for a highly regulated federal environment, the system utilizes an AI-driven directed acyclic graph (DAG) to process synthetic Prescription Drug Event (PDE) data, calculate True Out-of-Pocket (TrOOP) accumulation, and output strict federal liability metrics.
 
 
## Core Architecture
This project implements a strict separation of concerns, decoupling the calculation engine from the user interface to align with DevSecOps best practices.
 
* **Backend Engine (LangGraph + SQLite):** A stateful DAG processes claims through specialized nodes (`Ingest`, `Profile`, `Audit`, `Calculate`). Thread-level persistence via SQLite enables human-in-the-loop auditing and fault tolerance.
* **Microservice Layer (FastAPI):** Exposes the LangGraph engine as a deployable REST API, allowing secure payloads without exposing the underlying database or compliance logic.
* **Frontend UI (Streamlit):** A decoupled visualization layer that securely queries the FastAPI backend to render longitudinal TrOOP accumulation and execution audit trails.
 
## Business Logic & Compliance Constraints
The simulation engine strictly adheres to the following 2026 federal constraints:
* **Deductible & Coinsurance:** Enforces the \$615 deductible and 25% initial coverage phase liability.
* **Catastrophic TrOOP Cap:** Caps annual out-of-pocket costs at exactly \$2,100.
* **Zadroga Act Coordination:** Dynamically shifts enrollee liability to the WTCHP for certified "Survivors," while billing "Responders" as primary.
* **IRA Subsidy Auditing:** Cross-references NDC codes to apply mandatory 10% CMS subsidies for high-cost "Selected Drugs" (e.g., Eliquis).
* **Data Governance:** Processes strictly synthetic data mapped to ResDAC RIF schemas to ensure zero Protected Health Information (PHI) exposure.
 
## Local Setup & Execution
 
### Prerequisites
* Python 3.11+
* (Optional but recommended) Docker or Podman
 
### 1. Installation
Clone the repository and install the strict dependencies:
```bash
git clone <repository_url>
cd wtchp_simulator
pip install -r requirements.txt