# Retention study

## Decision

Pilot Policy C with a randomized holdout and a 10% contact cap. In September 2011, 255 contacts cost $3,825 and generated an estimated $5,049 net benefit at the assumed 25% save rate. The largest risk is that customers would respond less often or spend less than assumed.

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

The workbook lacks an original invoice link for each credit. Within each period, suppress earlier lines matching a credit by ID, product and price. This can over-remove repeat or partially returned items. A later credit outside the period cannot change the snapshot. The 30-day delay reduces exposure but cannot guarantee exclusion of every order cancelled later. Using future credit status would leak outcomes.

The tests remove future rows, alter their amounts, check the cutoff and day 90, and compare features and predictions. Fit scaling, recency rates and model parameters on training rows only.

## C. Out-of-time performance

Use smoothed 15-day recency bins and L2 logistic regression. AP is the average-precision summary of the precision-recall curve. Each pair shows recency first and logistic second.

| Cutoff | N | Churn | AP | ROC AUC | Brier |
|---|---:|---:|---:|---:|---:|
| Dec 2010 | 2,979 | 59.9% | .706 / .776 | .635 / .734 | .268 / .237 |
| Mar 2011 | 3,154 | 57.0% | .686 / .755 | .676 / .741 | .226 / .221 |
| Jun 2011 | 2,366 | 48.4% | .605 / .673 | .651 / .742 | .234 / .203 |
| Sep 2011 | 2,558 | 38.4% | .522 / .584 | .661 / .729 | .233 / .210 |

The dashboard plots observed versus predicted churn in ten probability bands. December has the highest churn and worst logistic Brier score. Only one Q4 test exists. The Q4 indicator has no variation before that first December. Avoid projecting holiday performance across the year.

## D. Simulated net profit in USD

| Cutoff | A · Days since purchase | B · Risk | C · Value |
|---|---:|---:|---:|
| Dec 2010 | −1,696 | −2,622 | 25,241 |
| Mar 2011 | −3,821 | −4,155 | 8,045 |
| Jun 2011 | −2,799 | −3,116 | 7,628 |
| Sep 2011 | −2,965 | −3,617 | 5,049 |

Use the last 90 days of posted net spend, floored at zero. Assume $1.50 per £1 for comparability. This is a scenario rate. All policies rank descending and break ties by ascending ID. Round the contact cap down.

C selects only positive values. Value equals risk × 25% saved × 30% margin × spend minus $15. Lock selections before replacing risk with the observed churn indicator to estimate profit. Divide by contact cost for ROI. No causal effect is measured.

## Additional checks

- [Calibration](artifacts/calibration.csv) freezes a separate earlier model and fits Platt scaling on the next completed fold. Ten-bin weighted absolute calibration error improved in March and September and worsened in December and June. Keep the original scores.
- [Segments](artifacts/segments.csv) show September single buyers churned at 53.5%, compared with 23.2% for repeat buyers. The wholesale proxy includes only 23 customers that month.
- [Intervals](artifacts/intervals.csv) use 1,000 paired customer resamples per window, seed 42, with fixed policy decisions. September C spans $2,498 to $7,733 at 95%. These intervals exclude uncertainty in offer effectiveness and retraining. The dashboard varies margin and save rate for a fixed contact list.
