# Retail Retention Engine

**[Open the live Streamlit dashboard](https://rentention-engine.streamlit.app/)** · [Read the evaluation report](reports.md) · [Explore the notebook](Experimentation.ipynb) · [Run locally](#run-the-dashboard)

A retailer can afford to contact only a fraction of its customers. Who should get an offer? This project estimates the probability that each eligible customer will make no purchase in the next 90 days, then compares three ways to allocate a fixed contact budget.

In the September 2011 backtest, all three policies contacted 256 customers at a cost of $3,840. Ranking by expected value produced **$9,073 in simulated net profit**. Ranking by churn probability alone lost $3,718.

> These are historical simulations. The transaction records show who returned, but cannot tell us who would have returned because of an offer. The assumed save rate drives the estimated benefit.

## Try the decision in under a minute

1. [Open the dashboard](https://rentention-engine.streamlit.app/) and select **2011-09-01** in the sidebar.
2. Keep the 10% customer cap, $15 contact cost, 30% gross margin and 25% save rate. Compare contacts, cost, profit and ROI across the three policies.
3. Search for a customer ID. Check their churn probability, recent spend and expected net value. A profitable customer can still fall outside the cap.
4. Lower the save rate. Watch the target list change, then open the break-even heatmap to examine a fixed list under different assumptions.

## What makes a customer worth contacting?

For each customer, the engine estimates the margin an offer could recover and subtracts the cost of making contact.

```text
Expected net value = P(churn) × save rate × gross margin × expected spend − contact cost
```

For example, at the default settings, a customer with 90% churn risk and $100 in spend has an expected value of **−$8.25**. A customer with 60% risk and $1,000 in spend has an expected value of **+$30**. A risk-only ranking puts the first customer ahead of the second.

| Policy | Ranking | Selection rule |
| --- | --- | --- |
| A · Recency | Most days since the last qualifying purchase | Fill the cap |
| B · Churn risk | Highest predicted probability of inactivity | Fill the cap |
| C · Expected value | Highest expected net value | Stop at the cap or when value reaches zero |

The cap is a percentage of eligible customers, rounded down. Ties go to the lower customer ID. Expected spend is the last 90 days of signed merchandise transactions, floored at zero. The workbook records sterling. The simulation uses a fixed **$1.50 per £1** scenario rate to put spend and offer costs in the same currency.

### Historical campaign results

We select customers before evaluating their outcomes. For each selected customer, we substitute the observed churn indicator for predicted risk in the formula above. Every contact incurs a cost. Only observed churners contribute potential recovered margin. ROI is simulated net profit divided by total contact cost.

| Prediction date | Eligible | Contacts per policy | A · Recency | B · Risk | C · Value | C · ROI |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2010-12-01 | 2,969 | 296 | −$4,440 | −$3,891 | $24,267 | 546.6% |
| 2011-03-01 | 3,146 | 314 | −$4,710 | −$4,558 | $8,881 | 188.6% |
| 2011-06-01 | 2,371 | 237 | −$3,555 | −$3,451 | $7,025 | 197.6% |
| 2011-09-01 | 2,560 | 256 | −$3,840 | −$3,718 | $9,073 | 236.3% |

Policy A picks the least recent buyers. All its picks had zero net 90-day spend. Policy B also pays to contact many people with zero recent spend, including 226 of 256 in September. The spending proxy gives these customers zero recoverable margin even if they once spent heavily. The [stronger comparisons](reports.md) rank by spending alone and substitute recency probabilities into the value formula.

In September, Policy C forecast $11,329 before outcomes were known. Its simulation fell to $3,546 when we removed the five largest gains. A few large orders can change the business case.

## How the system works

```mermaid
flowchart TD
    A[Two Excel worksheets] --> B[Reconcile sales and credits]
    B --> C[Build customer snapshots at each cutoff]
    C --> D[Train on completed 90-day outcomes]
    D --> E[Score the next customer cohort]
    E --> F[Save predictions in Parquet]
    E --> G[Evaluate performance and uncertainty]
    F --> H[Streamlit dashboard]
    G --> H
    H --> I[Recalculate rankings, profit and ROI]
```

Training and evaluation run offline. The dashboard loads precomputed predictions and recalculates the campaign when a slider changes. This keeps the million-row workbook out of the web server and lets the dashboard and backtest share the [same policy code](src/policies.py).

### 1. Reconcile the transaction ledger

The two worksheets contain **1,067,371 transaction lines**. Their date ranges overlap in December 2010. Simply appending both sheets double-counts sales. Removing every identical line could also erase genuine repeat items.

[The cleaning pipeline](src/data.py) matches all eight source fields plus each line's occurrence number within its worksheet. It assigns each excluded row a single reason, then checks row counts and signed amounts in thousandths of a pound.

| Ledger step | Rows | Signed amount |
| --- | ---: | ---: |
| Original workbook | 1,067,371 | £19,287,250.568 |
| Remove cross-sheet matches | 22,523 | £377,488.450 |
| Exclude remaining anonymous rows | 235,287 | £2,566,093.080 |
| Exclude remaining nonpositive prices | 70 | £0.000 |
| **Retained sales and credits** | **809,491** | **£16,343,669.038** |

The retained ledger contains 791,045 sales lines and 18,446 credits. Anonymous transactions remain visible in the [audit](artifacts/audit.csv) because excluding them changes the revenue covered by the model.

Anonymous rows account for 13.30% of original signed revenue after overlap removal. The ledger also retains [3,643 non-product or ambiguous lines](artifacts/non_product.csv) with net value −£68,225.709. Exclude these from model inputs, spending and labels so a postage charge cannot count as a return visit. The audit reports amounts in thousandths of a pound in its source CSV.

### 2. Reconstruct what was known on each prediction date

- **Eligibility.** Require at least one qualifying purchase in the 180-day history, excluding the most recent 30 days. The delay allows time for credits to arrive. Customers whose only orders are newer than 30 days fall outside this analysis.
- **Recency.** Use the latest surviving merchandise purchase anywhere in the 180 days, including yesterday. Orders, geography, sales, units and credit counts use older activity. The [report](reports.md) quantifies the customers excluded by the eligibility rule.
- **Credits.** A C-prefixed invoice or negative quantity signals a cancellation or return. Allocate credit quantities against earlier sales at the same price for the same customer and item, newest first. Keep remaining units. Repeated purchases can still be misattributed.
- **Late cancellations.** A credit posted after scoring cannot retroactively change a feature. The 30-day delay reduces exposure but cannot exclude every order that will eventually be cancelled. Recent posted cash flows still inform the separate 90-day spend estimate.
- **Customer identity.** Keep one row per ID at each cutoff. Use the latest qualifying country and count distinct countries so cross-border shoppers remain one customer.
- **Churn.** Label a customer as churned if no qualifying purchase occurs from the cutoff up to, but excluding, day 90. This measures inactivity over a fixed period. A shopper may return later.

### 3. Test on later periods

The [rolling backtest](src/pipeline.py) starts with June and September 2010 training cohorts. Each subsequent quarterly cutoff adds only cohorts whose outcomes are fully known. The four evaluation periods each span 90 days and never overlap. A random customer split would fail to test how the model handles changing shopping patterns over time.

The baseline estimates churn rates in 15-day recency bands, smoothing sparse groups toward the training average. The L2-regularized logistic model uses recency, order count, sales, credits, units, country count and a fourth-quarter flag. Log transforms reduce the influence of extreme purchases. Scaling is fitted on training rows only.

| Cutoff | Eligible | Observed churn | AP | ROC AUC | Brier score |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2010-12-01 | 2,969 | 59.9% | 0.746 → 0.795 | 0.700 → 0.754 | 0.260 → 0.236 |
| 2011-03-01 | 3,146 | 57.0% | 0.712 → 0.770 | 0.710 → 0.759 | 0.213 → 0.212 |
| 2011-06-01 | 2,371 | 48.4% | 0.645 → 0.691 | 0.704 → 0.756 | 0.218 → 0.199 |
| 2011-09-01 | 2,560 | 38.4% | 0.539 → 0.590 | 0.687 → 0.737 | 0.229 → 0.208 |

Each metric pair shows **baseline → logistic regression**. Higher average precision (AP, the precision-recall summary) and ROC AUC indicate better ranking. Lower Brier scores indicate smaller probability errors. The dashboard includes reliability plots for both models.

Logistic regression improved all three metrics in every window. The [notebook](Experimentation.ipynb) compares 16 configurations using earlier validation dates. Spline logistic regression achieved mean AP 0.7121 versus 0.7115 for the preselected linear model. The four reviewed test windows cannot confirm such a small gain.

### 4. Check where the recommendation could fail

| Question | Method and finding |
| --- | --- |
| Can we trust the probabilities? | [Platt scaling](artifacts/calibration.csv) used an earlier validation cohort. Ten-bin expected calibration error improved in two windows and worsened in two. The dashboard keeps the original logistic scores. |
| Does performance vary by customer type? | [Segment audits](artifacts/segments.csv) compare single and repeat buyers, UK and international customers, and retail and high-volume buyers. In September, 53.6% of single buyers churned versus 23.0% of repeat buyers. The high-volume group contained just 24 customers. |
| How sensitive is profit to the customer sample? | [1,000 paired bootstrap resamples](artifacts/intervals.csv) gave a September 95% interval of $3,178–$18,962 for Policy C. The selected lists stay fixed. The interval excludes uncertainty about offer effectiveness and model retraining. |
| Will holiday performance repeat? | Only the December cutoff falls in Q4. The indicator describes the cutoff date, not the entire forecast horizon. Its training history had no variation in the Q4 indicator, so the first December forecast could not learn a holiday effect from that feature. |

**Recommended next experiment.** Randomly withhold offers from a subset of eligible high-value customers. Compare 90-day gross margin after contact costs between offered and withheld groups. This would measure the incremental effect of the campaign and help replace the assumed save rate.

## Repository guide

| Path | Purpose |
| --- | --- |
| [src/data.py](src/data.py) | Ledger reconciliation, customer snapshots and churn labels |
| [src/pipeline.py](src/pipeline.py) | Model fitting, temporal evaluation and prediction export |
| [src/policies.py](src/policies.py) | Shared ranking, budget and ROI calculations |
| [src/analysis.py](src/analysis.py) | Calibration experiments, customer slices and bootstrap intervals |
| [app/](app/) | Streamlit entry point, dashboard and reliability calculations |
| [artifacts/](artifacts/) | Compact predictions and evaluation tables used by the app |
| [tests/](tests/) | Reconciliation, time boundaries, future-data checks, policy behavior and dashboard interactions |
| [Experimentation.ipynb](Experimentation.ipynb) | Optional Colab walkthrough, charts and model comparisons |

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
.\.venv\Scripts\python.exe -m src.audit_snapshot
.\.venv\Scripts\python.exe -m pytest -q
```

The pipeline creates a customer table at `data/processed/customers.csv` and a history at `data/processed/snapshots.csv`. The audit command rebuilds all six cutoffs without later transactions and refreshes the artifact checksums. The analysis writes performance, segment, calibration and uncertainty tables to artifacts/. The notebook is optional. It includes an exploratory forest and editable charts.

## Deploy

Select main, app/main.py and Python 3.12 on Streamlit Community Cloud. Use the root requirements.txt. Verify the date selector, four sliders, customer lookup, explanations, Model Performance and Data Quality Audit in a signed-out browser before submission.

## Data credit

Daqing Chen, Online Retail II, UCI Machine Learning Repository, [DOI 10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This project filters, aggregates and scores the original transactions.
