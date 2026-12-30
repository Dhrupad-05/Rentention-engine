# Retention study

## Decision

Pilot Policy C with a randomized holdout and a 10% contact cap. At a 25% save rate, simulated net profit ranged from $7,025 to $24,267 across four quarters, including $9,073 for 256 September contacts costing $3,840. The largest risk is that customers would respond less often or spend less than assumed.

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

Anonymous activity excluded after deduplication accounts for 13.30% of input revenue. Results apply to identifiable buyers only. The financial ledger retains 3,643 lines worth −£68,225.709 for adjustments, manual entries, carriage, bank charges, commission, discounts, postage and test items. The [exact code audit](artifacts/non_product.csv) records signed totals in thousandths of a pound. Exclude them from merchandise features, churn and spend. This conservative choice may miss legitimate manual sales. Product codes such as SP1002 remain eligible.

## B. Eligibility and leakage checks

June and September 2010 start the expanding training history. Require at least one surviving merchandise order in the 180 days before scoring that is older than 30 days. This allows a return period for the qualifying order. Count orders, units, sales and countries on those older purchases, and credits posted in that earlier period. Use the latest surviving purchase across all 180 days for recency. A buyer who ordered 60 days ago and again yesterday has one settled order and one day of recency.

| Cutoff | Eligible | Only recent purchases, excluded | Later-credited lines, full ledger | Later-credited lines older than 30 days |
|---|---:|---:|---:|---:|
| Dec 2010 | 2,969 | 487 | 766 | 284 |
| Mar 2011 | 3,146 | 184 | 611 | 313 |
| Jun 2011 | 2,371 | 283 | 614 | 340 |
| Sep 2011 | 2,560 | 204 | 549 | 353 |

The first two columns count customers. The last two count distinct ledger sale lines in the 180-day history matched to credits posted after scoring, including partial credits. These are retrospective exposure counts with unequal follow-up, not counts of affected customers. [Buffer comparison](artifacts/late_credits.csv)

**What the tests establish.** Features use transactions strictly before the cutoff. Churn means no remaining merchandise purchase in the next 90 days, including day 89 and excluding day 90. Training outcomes must be complete before the next score. Scaling and baseline rates use training data only.

- `test_recent_purchase_resets_days_but_not_eligibility` checks recent purchases and posted reversals. `test_future_credit_is_not_knowable` contrasts a credit before and after scoring.
- `test_predictions_ignore_future` changes future amounts. `test_reject_leaky_or_incomplete_folds` rejects overlapping or incomplete horizons.
- [Offline replay](src/audit_snapshot.py) removes all later transactions and reconstructs the six saved feature sets and four scored cohorts. This checks the feature cutoff separately from training.

The workbook lacks original invoice references. Match returned units to preceding sales by customer, item and price, newest first. Of 474,878 credited units, 41,307 remain unmatched. Repeated purchases can be misallocated. A future cancellation cannot be known at prediction time. Affected orders can contribute to recency and spend, or even eligibility when older than 30 days. Excluding them using hindsight would leak future information. A guarantee of final settlement requires additional retailer data.

## C. Out-of-time performance

Each pair compares smoothed 15-day recency bins with the preselected L2 logistic model. AP summarizes the precision–recall curve.

| Cutoff | Eligible | Observed churn | AP | ROC AUC | Brier score |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2010-12-01 | 2,969 | 59.9% | 0.746 → 0.795 | 0.700 → 0.754 | 0.260 → 0.236 |
| 2011-03-01 | 3,146 | 57.0% | 0.712 → 0.770 | 0.710 → 0.759 | 0.213 → 0.212 |
| 2011-06-01 | 2,371 | 48.4% | 0.645 → 0.691 | 0.704 → 0.756 | 0.218 → 0.199 |
| 2011-09-01 | 2,560 | 38.4% | 0.539 → 0.590 | 0.687 → 0.737 | 0.229 → 0.208 |

Mean AP was 0.7115, ROC-AUC 0.7518 and Brier 0.2138. The [notebook](Experimentation.ipynb) selects settings from earlier dates only. Spline logistic regression achieved AP 0.7121 and mean simulated profit $12,446 versus $12,311 for production. Boosting led ROC-AUC at 0.7540 and Brier at 0.2125. Keep the simpler linear model until a new quarter confirms an advantage. The four test dates have been inspected repeatedly.

## D. Campaign results in USD

Use 10% of eligible customers, $15 per contact, 30% margin and a 25% save assumption. Estimate spend from the previous 90 days of signed merchandise transactions floored at zero at $1.50 per £1. Rank before using any future outcome. Forecast net uses risk × spend × margin × save rate less cost. Simulation replaces risk with observed churn for the same selected list.

| Prediction date | Eligible | Contacts per policy | A · Recency | B · Risk | C · Value | C · ROI |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2010-12-01 | 2,969 | 296 | −$4,440 | −$3,891 | $24,267 | 546.6% |
| 2011-03-01 | 3,146 | 314 | −$4,710 | −$4,558 | $8,881 | 188.6% |
| 2011-06-01 | 2,371 | 237 | −$3,555 | −$3,451 | $7,025 | 197.6% |
| 2011-09-01 | 2,560 | 256 | −$3,840 | −$3,718 | $9,073 | 236.3% |

| Date | Zero spend A / B | Spend only | Recency risk × value | C forecast | C simulated | C without five largest gains |
|---|---:|---:|---:|---:|---:|---:|
| Dec 2010 | 296 / 223 | $17,921 | $21,131 | $13,195 | $24,267 | $20,007 |
| Mar 2011 | 314 / 292 | $4,648 | $5,478 | $6,815 | $8,881 | $6,607 |
| Jun 2011 | 237 / 219 | $3,735 | $4,597 | $10,513 | $7,025 | $5,386 |
| Sep 2011 | 256 / 226 | $6,665 | $7,550 | $11,329 | $9,073 | $3,546 |

A and B fill the cap even when recent spend is zero. A loses the full contact cost because every pick has zero spend. This proxy may undervalue dormant customers. Spend-only fills the cap by descending spend. The recency value rule substitutes baseline risk into C and keeps only positive values. C beat both stronger rules on every date. Removing the five largest positive net contributions without replacement exposes dependence on a few customers. This stress test uses hindsight only after selection. [Reproducible results](artifacts/benchmarks.csv)

## E. How much confidence to place in the decision

- **Uncertainty.** [1,000 bootstrap draws](artifacts/intervals.csv) resample customer contributions within a cutoff with the original targeting decisions fixed. September's Policy C interval was $3,178–$18,962. It excludes model refitting and uncertainty in save rate. The planner heatmap varies save rate and margin for a fixed contact list.
- **Calibration.** [Platt scaling](artifacts/calibration.csv) on a separate frozen model improved ten-bin ECE in March and September and worsened it in December and June. The production model predicted 48.0% churn in September against 38.4% observed and underpredicted December by 20.4 percentage points. Monitor the gap before committing funds.
- **Customer groups.** September [Brier loss](artifacts/segments.csv) was 0.256 for single-order buyers versus 0.160 for repeat buyers. Track these groups separately in a pilot. UK and international scores were 0.207 and 0.216. The wholesale proxy contains only 22–36 customers per test, too few for confident conclusions.
- **Seasonality.** Only December starts in Q4. The flag is constant in its training data and is excluded from drift statistics. [December versus other cutoffs](artifacts/drift.csv) gives recency PSI 0.204 and KS 0.202. Check recency distributions and calibration before holiday campaigns. Repeat customers and one December limit inference.
- **Explanation.** The planner and notebook show individual linear SHAP values on the log-odds scale. Each equals a coefficient times the standardized difference from its training mean. Adding the baseline and applying the sigmoid reconstructs risk. Correlated inputs can share credit. [Mean absolute contributions](artifacts/shap_global.csv) explain model predictions, not offer effectiveness.

Validate the assumed save rate with a randomized holdout and measure 90-day incremental gross margin after costs.
