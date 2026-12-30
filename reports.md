# Retention study

## Decision

Pilot Policy C with a randomized holdout and a 10% contact cap. In September 2011, 256 contacts cost $3,840 and generated an estimated $5,096 net benefit at the assumed 25% save rate. The largest risk is that customers would respond less often or spend less than assumed.

## A. Reconciliation

Each row gets one reason, in the order shown. The ledger preserves signed quantities at £0.001 precision.

| Group | Lines | GBP |
|---|---:|---:|
| Input | 1,067,371 | 19,287,250.568 |
| Remove cross-sheet overlap | 22,523 | 377,488.450 |
| Exclude anonymous activity | 235,287 | 2,566,093.080 |
| Exclude nonpositive prices still present | 70 | 0 |
| Keep sales | 791,045 | 17,431,551.178 |
| Keep credits | 18,446 | −1,087,882.140 |
| Net retained | 809,491 | 16,343,669.038 |

Both sheets contain early December 2010. Match all eight columns and the occurrence number within each sheet. This preserves repeated lines within one sheet. Of 243,007 anonymous lines, 7,720 were already removed as overlap. Keep credits on their posting dates. Treat negative quantities and C invoices as credits.

Use one ID across countries. Take the latest eligible country and count distinct countries. Keep large buyers, log-transform features and audit customers at or above the historical 99th percentile of units. Wholesale status is inferred.

## B. Backtest

Start with June and September 2010. Expand training by one quarter per test. Only use training labels that end by the new cutoff. Each prediction covers [cutoff, cutoff + 90 days). No test periods overlap.

Require one qualifying purchase in the previous 180 days, excluding the newest 30 days. This gives infrequent buyers time to return and allows credits to arrive. It excludes recent-only buyers. One eligible invoice means single, more means repeat. Churn means zero qualifying purchases in the outcome period.

The workbook lacks an original invoice link for each credit. Allocate credit quantities against earlier sales at the same price for the same customer and item, newest first. Keep remaining units. Repeated purchases can still be misattributed. A later credit outside the period cannot change the snapshot. The 30-day delay reduces exposure but cannot guarantee exclusion of every order cancelled later. Using future credit status would leak outcomes.

The tests remove future rows, alter their amounts, check the cutoff and day 90, and compare features and predictions. Fit scaling, recency rates and model parameters on training rows only.

## C. Out-of-time performance

Use smoothed 15-day recency bins and L2 logistic regression. AP is the average-precision summary of the precision-recall curve. Each pair shows recency first and logistic second.

| Cutoff | N | Churn | AP | ROC AUC | Brier |
|---|---:|---:|---:|---:|---:|
| Dec 2010 | 2,982 | 59.9% | .706 / .775 | .636 / .734 | .268 / .237 |
| Mar 2011 | 3,155 | 57.0% | .685 / .753 | .675 / .740 | .226 / .221 |
| Jun 2011 | 2,372 | 48.4% | .605 / .672 | .652 / .741 | .233 / .204 |
| Sep 2011 | 2,562 | 38.3% | .520 / .582 | .659 / .729 | .234 / .210 |

The dashboard plots observed versus predicted churn in ten probability bands. December has the highest churn and worst logistic Brier score. Only one Q4 test exists. The Q4 indicator has no variation before that first December. Avoid projecting holiday performance across the year.

## D. Simulated net profit in USD

| Cutoff | A · Days since purchase | B · Risk | C · Value |
|---|---:|---:|---:|
| Dec 2010 | −1,711 | −2,706 | 25,450 |
| Mar 2011 | −3,821 | −4,225 | 8,070 |
| Jun 2011 | −2,814 | −3,131 | 7,415 |
| Sep 2011 | −2,980 | −3,636 | 5,096 |

Use the last 90 days of posted net spend, floored at zero. Assume $1.50 per £1 for comparability. This is a scenario rate. All policies rank descending and break ties by ascending ID. Round the contact cap down.

C selects only positive values. Value equals risk × 25% saved × 30% margin × spend minus $15. Lock selections before replacing risk with the observed churn indicator to estimate profit. Divide by contact cost for ROI. No causal effect is measured.

## Additional checks

- [Calibration](artifacts/calibration.csv) freezes a separate earlier model and fits Platt scaling on the next completed fold. Ten-bin weighted absolute calibration error improved in March and September and worsened in December and June. Keep the original scores.
- [Segments](artifacts/segments.csv) show September single buyers churned at 53.5%, compared with 23.2% for repeat buyers. The wholesale proxy includes only 24 customers that month.
- [Intervals](artifacts/intervals.csv) use 1,000 paired customer resamples per window, seed 42, with fixed policy decisions. September C spans $2,644 to $7,737 at 95%. These intervals exclude uncertainty in offer effectiveness and retraining. The dashboard varies margin and save rate for a fixed contact list.

## Branch comparison with main at 90aa98d

The model family, seven inputs, regularization, training dates, settlement buffer and policy functions remain fixed. Each distinct training prefix is fitted once. The earlier model scores both the calibration cohort and its following evaluation cohort. Platt scaling is diagnostic only. No test-window tuning or model selection was performed. These cohorts have been examined previously, so they cannot establish performance on a new unseen period.

| Cutoff | Eligible, main → branch | ROC AUC, main → branch | Simulated C profit, main → branch |
|---|---:|---:|---:|
| December | 2,979 → 2,982 | .7339 → .7337 | $25,241 → $25,450 |
| March | 3,154 → 3,155 | .7413 → .7399 | $8,045 → $8,070 |
| June | 2,366 → 2,372 | .7424 → .7415 | $7,628 → $7,415 |
| September | 2,558 → 2,562 | .7294 → .7289 | $5,049 → $5,096 |

The corrected quantities change eligibility, labels and spending mix. This is an accounting improvement with a small ranking trade-off. Do not interpret differences in simulated profit as incremental treatment effects.

### Audit trail

- [Credit allocation](artifacts/returns.csv) reconciles 474,878 units. 41,307 units lacked an eligible earlier match. They remain in posted cash flows. 9,117 sale lines were partially returned. The full ledger uses source row offsets and stays under data/processed/. It is diagnostic only. Feature and label periods each match independently.
- [Late credits](artifacts/late_credits.csv) compares four buffer lengths after scoring. Under the fixed 30-day buffer, 284, 313, 340 and 353 historical lines respectively had later credits. Follow-up length varies across dates. Never use these counts to filter features or select the buffer. Removing future rows produced identical snapshots at all six cutoffs. Literal exclusion of every future cancellation remains impossible without a final settlement guarantee.
- [Monthly ledger](artifacts/monthly.csv) includes signed amounts in thousandths of GBP. December 2011 is incomplete.
- [Calibration](artifacts/calibration.csv) distinguishes the rolling model's ECE from the frozen model's paired before/after ECE and Brier scores. See [reliability bins](artifacts/reliability.csv) for counts and means. December's rolling forecast averaged 40.8% versus 59.9% observed.
- [Drift](artifacts/drift.csv) compares each cohort with earlier history and the preceding quarter. PSI uses reference quantiles with duplicate cuts removed and 0.5 pseudocounts. KS records the maximum empirical CDF gap. Treat both as descriptive because customers recur. The pooled Q4 comparison is retrospective only. Skip the calendar flag when interpreting seasonal differences. Recency PSI was .168 and KS .198. Only one Q4 cutoff is available.
- [Global SHAP](artifacts/shap_global.csv) reports mean absolute contributions by fold. The notebook reads individual shap_ columns in scores.parquet. For this linear model the exact interventional contribution is the coefficient times the difference between standardized feature value and training mean. Add contributions to base_log_odds and apply the sigmoid to recover risk. Features can be correlated. These values explain the score, not treatment effects.
