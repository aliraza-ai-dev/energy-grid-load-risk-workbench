# Energy Grid & Renewable Load Balancing Risk Workbench

Interactive Streamlit workbench for monitoring substation load, renewable generation share, reserve margins, Z-scores, and MW deficits under stress.

## Key Capabilities
- **Multi-Source Data Audit:** Validates inputs and flags anomalies, missing values, and out-of-range records before computing metrics.
- **Analytics & Diagnostics:** Evaluates net load vs. capacity, rolling intervals, zone/region heatmaps, and grid shock scenarios.
- **Scenario Stress Testing:** Compares baseline performance against interactive shock/what-if scenarios.
- **Structured Workbench Views:** Organized across **Overview**, **Visual Analytics**, **Tables & Audit**, and **Source Code**.

## Run Locally
1. Install dependencies: `pip install -r requirements.txt`
2. Launch Streamlit app: `streamlit run app.py`
