# Retail Retention Engine

**[Open the live Streamlit dashboard](https://rentention-engine.streamlit.app/)** · [Read the evaluation report](reports.md) · [Explore the notebook](Experimentation.ipynb) · [Run locally](#run-the-dashboard)

A retailer can afford to contact only a fraction of its customers. Who should get an offer? This project estimates the probability that each eligible customer will make no purchase in the next 90 days, then compares three ways to allocate a fixed contact budget.

In the September 2011 backtest, all three policies contacted 255 customers at a cost of $3,825. Ranking by expected value produced **$5,049 in simulated net profit**. Ranking by churn probability alone lost $3,617.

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

The cap is a percentage of eligible customers, rounded down. Ties go to the lower customer ID. Expected spend is the last 90 days of signed net transactions, floored at zero. The workbook records sterling. The simulation uses a fixed **$1.50 per £1** scenario rate to put spend and offer costs in the same currency.

### Historical campaign results

We select customers before evaluating their outcomes. For each selected customer, we substitute the observed churn indicator for predicted risk in the formula above. Every contact incurs a cost. Only observed churners contribute potential recovered margin. ROI is simulated net profit divided by total contact cost.

| Prediction date | Eligible | Contacts per policy | A · Recency | B · Risk | C · Value | C · ROI |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2010-12-01 | 2,979 | 297 | −$1,696 | −$2,622 | $25,241 | 567% |
| 2011-03-01 | 3,154 | 315 | −$3,821 | −$4,155 | $8,045 | 170% |
| 2011-06-01 | 2,366 | 236 | −$2,799 | −$3,116 | $7,628 | 215% |
| 2011-09-01 | 2,558 | 255 | −$2,965 | −$3,617 | $5,049 | 132% |

Value-based targeting earned a positive simulated return in all four windows. The December estimate was about five times the September estimate. A retailer planning a pilot should examine that range before budgeting against the holiday result.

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

### 2. Reconstruct what was known on each prediction date

- **Eligibility.** Require at least one qualifying purchase in the 180-day history, excluding the most recent 30 days. The delay allows time for credits to arrive. Customers whose only orders are newer than 30 days fall outside this analysis.
- **Credits.** A C-prefixed invoice or negative quantity signals a cancellation or return. Within each period, suppress earlier purchase lines matching a credit by customer, product and price. The workbook lacks a reliable original-invoice reference, so this can remove too much when returns are partial or items repeat.
- **Late cancellations.** A credit posted after scoring cannot retroactively change a feature. The 30-day delay reduces exposure but cannot exclude every order that will eventually be cancelled. Recent posted cash flows still inform the separate 90-day spend estimate.
- **Customer identity.** Keep one row per ID at each cutoff. Use the latest qualifying country and count distinct countries so cross-border shoppers remain one customer.
- **Churn.** Label a customer as churned if no qualifying purchase occurs from the cutoff up to, but excluding, day 90. This measures inactivity over a fixed period. A shopper may return later.

### 3. Test on later periods

The [rolling backtest](src/pipeline.py) starts with June and September 2010 training cohorts. Each subsequent quarterly cutoff adds only cohorts whose outcomes are fully known. The four evaluation periods each span 90 days and never overlap. A random customer split would fail to test how the model handles changing shopping patterns over time.

The baseline estimates churn rates in 15-day recency bands, smoothing sparse groups toward the training average. The L2-regularized logistic model uses recency, order count, sales, credits, units, country count and a fourth-quarter flag. Log transforms reduce the influence of extreme purchases. Scaling is fitted on training rows only.

| Cutoff | Observed churn | AP | ROC AUC | Brier score |
| --- | ---: | ---: | ---: | ---: |
| Dec 2010 | 59.9% | .706 → .776 | .635 → .734 | .268 → .237 |
| Mar 2011 | 57.0% | .686 → .755 | .676 → .741 | .226 → .221 |
| Jun 2011 | 48.4% | .605 → .673 | .651 → .742 | .234 → .203 |
| Sep 2011 | 38.4% | .522 → .584 | .661 → .729 | .233 → .210 |

Each cell shows **baseline → logistic regression**. Higher average precision (AP, the precision-recall summary) and ROC AUC indicate better ranking. Lower Brier scores indicate smaller probability errors. The dashboard includes reliability plots for both models.

Logistic regression improved all three metrics in every window. An exploratory random forest also trailed logistic regression on both ranking metrics in every window. The [notebook](Experimentation.ipynb) includes that comparison so readers can reproduce it.

### 4. Check where the recommendation could fail

| Question | Method and finding |
| --- | --- |
| Can we trust the probabilities? | [Platt scaling](artifacts/calibration.csv) used an earlier validation cohort. Ten-bin expected calibration error improved in two windows and worsened in two. The dashboard keeps the original logistic scores. |
| Does performance vary by customer type? | [Segment audits](artifacts/segments.csv) compare single and repeat buyers, UK and international customers, and retail and high-volume buyers. In September, 53.5% of single buyers churned versus 23.2% of repeat buyers. The high-volume group contained just 23 customers. |
| How sensitive is profit to the customer sample? | [1,000 paired bootstrap resamples](artifacts/intervals.csv) gave a September 95% interval of $2,498–$7,733 for Policy C. The selected lists stay fixed. The interval excludes uncertainty about offer effectiveness and model retraining. |
| Will holiday performance repeat? | Only one Q4 test window is available. Its training history had no variation in the Q4 indicator, so the first December forecast could not learn a holiday effect from that feature. |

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
.\.venv\Scripts\python.exe -m pytest -q
```

The pipeline creates a customer table for the latest cutoff and a history of snapshots in data/processed/. The analysis writes performance, segment, calibration and uncertainty tables to artifacts/. The notebook is optional. It includes an exploratory forest and editable charts.

## Deploy

Select main, app/main.py and Python 3.12 on Streamlit Community Cloud. Use the root requirements.txt. Verify the date selector, four sliders and customer lookup in a signed-out browser before submission.

## Data credit

Daqing Chen, Online Retail II, UCI Machine Learning Repository, [DOI 10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This project filters, aggregates and scores the original transactions.
