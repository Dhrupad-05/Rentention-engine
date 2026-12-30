# Retail retention planner

Which customers should receive a retention offer? Compare three targeting rules under the same contact cap. Change the campaign assumptions and inspect a customer's decision.

[Results and limitations](reports.md) · [Experiments](Experimentation.ipynb) · [Test predictions](artifacts/scores.parquet)

## Run the dashboard

Use Python 3.12 from the repository root. These commands use Windows PowerShell.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app/main.py
```

Open http://localhost:8501. The app reads precomputed scores. It requires no workbook or API key.

## Reproduce the study

1. Download [UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii). Extract online_retail_II.xlsx into data/raw/.
2. Run these commands in the same shell.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m src.pipeline
.\.venv\Scripts\python.exe -m src.analysis
.\.venv\Scripts\python.exe -m pytest -q
```

The pipeline creates a customer table for the latest cutoff and a history of snapshots in data/processed/. The analysis writes performance, segment, calibration and uncertainty tables to artifacts/. The notebook is optional. It includes an exploratory forest and editable charts.

## Deploy

Select main, app/main.py and Python 3.12 on Streamlit Community Cloud. Use the root requirements.txt. Verify the date selector, four sliders and customer lookup in a signed-out browser before submission.

## Data credit

Daqing Chen, Online Retail II, UCI Machine Learning Repository, [DOI 10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This project filters, aggregates and scores the original transactions.
