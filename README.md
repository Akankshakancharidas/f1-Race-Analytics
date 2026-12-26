![tests](https://github.com/Akankshakancharidas/f1-Race-Analytics/actions/workflows/tests.yml/badge.svg)
# 🏎️ F1 Race Analytics — Motorsport Data Intelligence Dashboard

**An interactive Formula 1 race analytics application for analysing driver performance, lap-time consistency, tyre strategies, tyre degradation and season pace using historical race data.**

[Live Dashboard](https://f1-race-analytics-k8msbsgz2bhfr9snxsbijc.streamlit.app/) · [GitHub Repository](https://github.com/Akankshakancharidas/f1-Race-Analytics)

## Project Overview

F1 Race Analytics is a Python-based motorsport analytics application designed to transform raw Formula 1 race data into meaningful performance insights.

The application processes historical race datasets, performs data-quality validation, verifies file integrity using SHA-256 checksums and presents interactive driver comparisons through a Streamlit dashboard.

The objective is to explore how data engineering and analytical techniques can support a deeper understanding of race performance.

## Key Features

### 1. Driver Performance Comparison

- Compare two drivers within a selected Grand Prix.
- Analyse best and median clean lap times.
- Evaluate lap-by-lap performance consistency.
- Visualise pit-stop events alongside lap-time trends.

### 2. Tyre Strategy Analysis

- Explore tyre compound usage across stints.
- Compare stint lengths and tyre strategies.
- Analyse tyre performance trends.

### 3. Tyre Degradation Analysis

- Examine lap-time changes across tyre stints.
- Explore degradation trends using adjustable analytical assumptions.

### 4. Season Pace Analysis

- Compare driver performance across multiple race weekends.
- Explore season-wide pace patterns.

### 5. Data Quality and Integrity

- Automated validation of race datasets.
- Identification of drivers without recorded laps.
- Detection of missing or inconsistent data.
- SHA-256 checksum verification to identify unexpected file changes.
- Automated regression tests using pytest.

## Technology Stack

| Category               | Technologies              |
| ---------------------- | ------------------------- |
| Programming            | Python                    |
| Data processing        | Pandas, NumPy             |
| Data visualisation     | Plotly                    |
| Dashboard              | Streamlit                 |
| Data source            | FastF1                    |
| Integrity verification | SHA-256                   |
| Testing                | Pytest                    |
| Version control        | Git, GitHub               |
| Deployment             | Streamlit Community Cloud |

## Data Coverage

The current dataset contains nine 2026 Grand Prix race weekends:

1. Australian Grand Prix
2. Chinese Grand Prix
3. Japanese Grand Prix
4. Miami Grand Prix
5. Canadian Grand Prix
6. Monaco Grand Prix
7. Spanish Grand Prix (Barcelona)
8. Austrian Grand Prix
9. British Grand Prix

The data is collected and stored locally as CSV files for reproducible analysis.

## System Architecture

```mermaid
flowchart TD
    A[FastF1 Data Source] --> B[Data Ingestion]
    B --> C[Raw CSV Storage]
    C --> D[Data Validation]
    C --> E[SHA-256 Integrity Verification]
    D --> F[Validated Race Data]
    E --> F
    F --> G[Pandas Data Processing]
    G --> H[Analytical Models]
    H --> I[Streamlit Dashboard]
    I --> J[Interactive Driver Comparisons]
    I --> K[Tyre and Season Analysis]
```

## Data Integrity and Testing

Data reliability is an important part of this project.

The application implements SHA-256 checksums to verify that stored datasets match their recorded integrity hashes.

To ensure cross-platform consistency, line endings are normalised before hashing, allowing verification across Windows and Linux environments.

**Current verification results:**

- 9 race datasets verified.
- 18 raw CSV files passed integrity verification.
- No checksum mismatches across the nine races.
- Automated test suite implemented using pytest.

## Running Locally

Clone the repository:

```bash
git clone https://github.com/Akankshakancharidas/f1-Race-Analytics.git
cd f1-Race-Analytics
```

Create and activate a virtual environment:

```bash
python -m venv .venv
```

Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the application:

```bash
streamlit run app.py
```

Run automated tests:

```bash
python -m pytest -q
```

Verify dataset integrity:

```bash
python ingest.py --verify
```

## Dashboard Preview

### Driver Performance and Lap-Time Comparison

<img width="1378" height="402" alt="image" src="https://github.com/user-attachments/assets/02579ad0-7fd3-47a2-9beb-c31e9ce73680" />
<img width="1427" height="567" alt="image" src="https://github.com/user-attachments/assets/b7a3134d-1278-4bba-9577-4e0b7c95f032" />


### Tyre Strategy and Stint Analysis
<img width="1467" height="841" alt="image" src="https://github.com/user-attachments/assets/44da8f40-3406-4d4d-9925-3dcb61f53373" />



### Season Pace Analysis
<img width="1522" height="687" alt="image" src="https://github.com/user-attachments/assets/db17e829-d13c-4a6a-a230-13ad0ca88327" />



## Future Improvements

- Advanced driver-style modelling across different circuits.
- Machine learning-based tyre degradation estimation.
- Cross-circuit driver performance generalisation.
- Corner-level telemetry analysis.

## Author

**Akanksha Kancharidas**

Computer Science Engineering | Motorsport Analytics | Data Engineering

[GitHub](https://github.com/Akankshakancharidas) · [LinkedIn](https://www.linkedin.com/in/akanksha-kancharidas-59825a237/)

*Built to explore the intersection of motorsport, data engineering and analytical intelligence.*
