# Phase 10 experiment dashboard

**Three-gNB reference** displays the recorded Phase 14 experiment. Choose a case and report to see the measured UE position, gNB coordinates and both neighbour RSRP indices. The transaction table covers the entire selected case. Link failure and connection establishment are shown separately from RRC handover completions.

The [Streamlit app](../dashboard/streamlit_app.py) reads saved SecureAI-HO artifacts from the workspace. In **Simulation runs**, select a dataset and a recorded run to inspect final serving cell, UDP delivery, handover counts and gate denials. The report slider replays the available RSRP measurements and corresponding decisions. Dataset summaries compare UDP delivery by credential scenario. The app exports visible events, visible denials and run summaries as CSV.

In **Research results**, the dashboard displays the radio-only credential evaluation, its held-out predictions and Random Forest SHAP values, the synthetic behavior pilot, and the local PQC benchmark. Each panel downloads its original JSON report. These reports keep their original data scope and are independent of the selected simulation run.

The simulation view uses the Phase 6 schema. It displays recorded gNB candidates and final serving state. Continuous UE positions, live radio state, trust scores and online ML risk values are unavailable in these saved artifacts.

## Run in Windows PowerShell

From the repository root:

```powershell
py -3.11 -m venv dashboard/.venv
.\dashboard\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r dashboard/requirements-win-py311.txt
.\dashboard\.venv\Scripts\python.exe -m pip check
.\dashboard\.venv\Scripts\python.exe -m streamlit run dashboard/streamlit_app.py
```

The server binds to localhost. Open `http://127.0.0.1:8501` if the browser does not open automatically.

The application discovers complete datasets under `datasets/generated`. Use the [dataset generator](dataset.md) if that directory is empty. The research view reads `phase7-negative-control.json`, `phase7-behavior-pilot-final.json` or `phase7-behavior-pilot.json`, and `phase9-pqc.json` from `results/runs`. Use the [ML](ml-evaluation.md) and [PQC](pqc.md) instructions to generate missing reports.

## Verification

Streamlit 1.67.0 AppTest exercised saved accepted and denied runs, changed the replay window, checked CSV and JSON export controls, rendered all three research panels, and tested missing and malformed artifacts. The accepted run showed cell 2 and 799 of 800 UDP packets. The denied run showed cell 1 and five gate denials.
