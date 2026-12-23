# PROJECT 57: Daily Price Estimation from Monthly Observations. Technical Recommendation

Status: investigation and recommendation only. **The daily estimation method is not implemented.** The recommendation needs owner review and approval before any implementation. No model was trained. The only calculations are descriptive diagnostics on `wfp_food_prices_uga.csv`, produced by `docs/audit/daily_estimation_diagnostics.py` (standard library only; it implements no part of the system).

Labels: **[CONFIRMED]** owner decision; **[VERIFIED]** recomputed from the dataset; **[RECOMMENDED]** my proposal, untested; **[ASSUMPTION]**; **[NOT DOCUMENTED]**.

---

## 1. Requirement and what it changes

**[CONFIRMED]** Farmers can select any calendar date and receive an estimated price. Different dates inside the same month must be able to give different estimates (example: 5 January 2027 and 25 January 2027).

This requirement **replaces the working specification O1** in `docs/PROJECT_REQUIREMENTS.md` (section 4.5), the roadmap (section 3.1), the README and the date assessment report (section 7.1), which currently say the estimate is one value per month. Those documents are **not edited in this task**, so the recommendation can be reviewed first. Section 9 lists what to change after approval.

## 2. Summary of the recommendation

1. The model's real task stays **monthly**. The data holds one value per series per month, always dated the 15th, so the model can only learn monthly price levels. It cannot learn day-to-day movement.
2. Add a thin, deterministic **date-mapping layer** on top of the monthly estimates: the estimate for a date is a **linear interpolation in log price between the model's own monthly estimates at the two surrounding 15th-of-month anchors**.
3. The anchors are the model's estimates, not recorded prices. Historical dates therefore remain model estimates, as required.
4. Shape-preserving cubic interpolation (PCHIP) is an acceptable refinement, but the evidence shows no meaningful gain over linear (section 5), so linear is the default for simplicity and predictability.
5. The daily value is an **assumption-based smooth path, not a measured or learned daily price**. It must be labelled as such, and its intra-month shape cannot be validated with this dataset. The monthly estimate at each 15th is fully evaluable.

## 3. What the data can and cannot support

- **[VERIFIED]** All 31,940 records are dated the 15th. Each series has at most one value per month.
- **[VERIFIED]** There is no daily, weekly or intra-month information in the file.
- **[NOT DOCUMENTED]** Whether each value is a single observation on or near the 15th, or a summary (for example an average) of the month. This changes how the path should be built (section 4, option D).
- Consequence: the shape of the price path **inside** a month is not identifiable. Any method that gives different values for 5 and 25 January is imposing an assumption (smoothness, a trend, or a stochastic model). Those assumptions can be tested only at the month scale.
- No method can be validated against true daily prices. No daily prices exist in the repository, and none may be invented.

## 4. Approaches considered

| # | Approach | How it works | Advantages | Weaknesses | Evaluation possible with this data | Verdict |
|---|---|---|---|---|---|---|
| A | **Step (monthly level held constant)** | Every day in a month gets that month's value | Honest about resolution; trivial | Violates the requirement (same value all month). Jumps at month boundaries | Month scale only | Baseline for comparison only |
| B | **Linear interpolation between mid-month anchors** (in level or in log price) | Day value is a weighted average of the two nearest 15th anchors | Simple, deterministic, exact at the 15th, continuous across months, never overshoots the anchors. Log form keeps prices positive and treats percentage moves evenly. Equals the posterior mean of a random walk between two observations (a Brownian bridge) | Imposes a straight path inside the interval. Cannot show an intra-month peak. Smooths real jumps | Hidden-month tests at fractional positions (section 5) | **Recommended default** |
| C | **Shape-preserving cubic (PCHIP)** or other splines | Smooth curve through the anchors, using neighbouring anchors for slopes | Smooth slopes across months, no overshoot (PCHIP) | Needs two further anchors (more forecast leads). Natural cubic splines can overshoot. No measurable gain here | Same as B | Optional refinement |
| D | **Mean-preserving disaggregation** (Denton-type, or cubic constrained so the monthly mean equals the monthly value) | Daily path whose average over the month equals the monthly value | Correct if the monthly value is a monthly average | Only appropriate if values are averages, which is **[NOT DOCUMENTED]**. More complex. The path no longer passes through the value at the 15th | Not testable until semantics known | Only if the owner establishes the semantics |
| E | **Trend-based estimation** (local linear trend, Holt, slope from the model's own month-to-month change) | Day value follows a trend line from the nearest anchor | Natural for dates after the last anchor in a forecast | Extrapolating a local trend inside a month is the same as B for bracketed dates. Slope estimates from noisy months are unstable. Can overshoot | Month scale | Not recommended as a separate method. Trend is already part of the monthly model |
| F | **Time-series state-space or Gaussian-process smoothing in continuous time** (random-walk level plus seasonal, observed at the 15ths) | Posterior mean and variance at any date | Principled; handles missing months and irregular times; gives intra-month uncertainty. With a random-walk level, the in-between mean is linear interpolation | Per-series, short series, many parameters. The uncertainty it reports inside the month is model-implied, not observed. Adds complexity for the same mean path | Month-scale tests only | Use as a **comparator for the monthly layer**, not as the date mapping |
| G | **Machine learning with day-level features** (day of month, day of year, fractional month) | Tree or regression model with date features | Fits the "ML model" framing | **Cannot learn intra-month variation**: day of month is constant (15) in all training rows. Trees give a step function; linear terms impose an arbitrary slope. Would present noise or an artefact as learned knowledge | None | Rejected |
| H | **Disaggregation with an indicator series** (Chow-Lin and similar) | Uses a related daily series to shape the path | Can recover genuine intra-month shape | Needs daily indicator data. None exists, and external data is not required | Would be testable if such data existed | Not applicable now |
| I | **Stochastic path simulation** (sample random-walk bridges) | Generates sample daily paths | Shows plausible variation | Different answers on each call unless seeded. Mean equals B. Invents variation | None | Rejected for point estimates |

## 5. Evidence

Diagnostics from `daily_estimation_diagnostics.py`, run on the food-scope series (all price types, original units). Method: for each series, take two recorded anchors 2, 3 or 4 months apart (with their outer neighbours also recorded), hide the recorded months in between, and reconstruct them with each rule. The error is the absolute percentage difference from the hidden recorded value. Cases: 18,063 windows (2 months), 17,062 (3), 16,151 (4).

| Anchors | Hidden position | Step: previous (median / mean %) | Step: nearest (median / mean %) | Linear, log (median / mean %) | PCHIP, log (median / mean %) |
|---|---|---|---|---|---|
| 2 months | 1/2 | 5.88 / 19.61 | 5.88 / 19.61 | 4.77 / 13.59 | 4.71 / 13.65 |
| 3 months | 1/3 | 5.96 / 19.98 | 5.96 / 19.98 | 5.83 / 15.51 | 5.69 / 15.92 |
| 3 months | 2/3 | 9.49 / 24.38 | 5.82 / 16.49 | 5.75 / 14.77 | 5.63 / 14.91 |
| 4 months | 1/4 | 5.96 / 20.37 | 5.96 / 20.37 | 6.20 / 16.55 | 5.99 / 17.42 |
| 4 months | 1/2 | 9.54 / 24.80 | 9.54 / 24.80 | 7.58 / 17.44 | 7.58 / 17.76 |
| 4 months | 3/4 | 11.98 / 24.84 | 5.87 / 13.46 | 6.03 / 12.31 | 5.81 / 12.58 |

Linear interpolation in level (not shown in the table; it is in the script output) is within 0.1 points of the log form on the median and within about 0.6 points on the mean in every row, and is slightly better on the mean.

Reading the evidence:
- Interpolating between anchors beats holding a value constant, most clearly in the middle of an interval and in the mean error (about 13.6% against 19.6% at the midpoint of a two-month span).
- Near the earlier anchor (positions 1/3 and 1/4) the median advantage disappears, and for 1/4 linear is slightly worse than holding the earlier value on the median (6.20% against 5.96%) while better on the mean.
- Linear and PCHIP are close. PCHIP is better on the median by at most about 0.2 points, and worse on the mean in every row of the table. Neither is a clear winner, so the simpler linear rule is preferred.
- Implied size of the within-month difference: the median month-to-month step is 5.63%, so two dates 20 days apart on a linear path differ by about 3.7% (median step) and about 19% for a 90th-percentile step (30%).
- Monthly prices are noisy (median error of the best rule is about 5% to 8% even at the month scale), so day-level differences from a straight path are small compared with typical monthly uncertainty in most months.

Limits of this evidence **[VERIFIED reasoning]**: it validates smoothness at the scale of whole months. It does not and cannot show that prices move smoothly inside a month, or that real prices on 5 January differ from those on 25 January in the way a linear path implies.

## 6. Recommended design **[RECOMMENDED, not implemented]**

### 6.1 Two layers
1. **Monthly price-level model** (the evaluated machine-learning core, architecture decided by experiment). It outputs an estimate for the 15th of any month in the allowed range. It is trained and evaluated on monthly records only.
2. **Date-mapping layer** (deterministic, no training). For a selected date d in month m:
   - If d is on or after the 15th: anchors are the 15th of month m and the 15th of month m+1, with weight w = (d − 15th of m) / (days between the two anchors).
   - If d is before the 15th: anchors are the 15th of month m−1 and the 15th of month m.
   - Estimate(d) = exp((1 − w) × ln E(anchor 1) + w × ln E(anchor 2)), where E is the model's monthly estimate.
   - Exactly at the 15th the result equals the monthly estimate.

### 6.2 Consequences and rules
- **Historical dates stay model estimates**: the anchors are model outputs, never recorded prices.
- **Different dates in one month give different estimates**, as required. A date's value depends on the two monthly estimates around it.
- **Window edge:** a date after the 15th of the sixth month ahead needs the following month's estimate, one month beyond the six-month window. This extends the evaluated distance by one month and is allowed because it is only an anchor.
- **Series start:** dates before the 15th of the month of a series' first record have no earlier anchor. The working earliest date becomes the 15th of that month (a small change to the working rule O4). Extrapolating backwards is not recommended.
- **Series end and gaps:** nothing changes. The monthly model supplies anchors in gaps and after the last record, and its reliability labels apply to both anchors. The reliability label of a daily estimate is the weaker of its two anchors.
- **Uncertainty:** the monthly model's interval at each anchor is interpolated in the same way. No separate intra-month uncertainty is claimed, because none can be estimated from the data. The interface says the within-month path is an interpolation.
- **Anomalies:** a monthly estimate that is distorted by an anomalous record affects the half-months on both sides. The anomaly handling in the data preparation stage applies.

### 6.3 Required wording **[RECOMMENDED]**
Next to a daily estimate: "Estimate for 25 January 2027, interpolated between monthly estimates for 15 January and 15 February. WFP prices are recorded monthly, so day-to-day movement within a month is not observed." This keeps the requirement (different dates, different values) and does not present the path as measured daily data.

### 6.4 When to reconsider
- If the owner establishes that each monthly value is a **monthly average**, use a mean-preserving path (option D) so that the daily path averages to the monthly value.
- If **higher-frequency price data** for even a few markets exists and the owner chooses to use it (it is not required), the intra-month shape could finally be validated, and a data-driven method (options F or H) could be tested.
- If evaluation shows that monthly estimates at long distances are no better than a seasonal naive value, the day-level path adds nothing there, and the labelling should say so.

## 7. How to evaluate the daily layer

| Check | Method | Gives |
|---|---|---|
| Anchor accuracy | The monthly model's metrics at the 15th (MAE, RMSE, R², and others, per date case and distance) | The only direct accuracy evidence |
| Month-scale proxy | Hide recorded months at fractional positions as in section 5, reconstruct from the **model's** estimates, compare linear, PCHIP and step | Whether the mapping choice matters at the month scale |
| Property tests | Equals the monthly estimate at the 15th; continuous across month boundaries; always between the two anchors (linear); positive; deterministic; no stored value is a recorded price relabelled as an estimate | Correct implementation |
| Sensitivity | Compare the daily output of linear and PCHIP, and of log and level forms | Size of the arbitrary choice |
| Non-claims | Documented statement that intra-month accuracy is not measured | Honest academic reporting |

## 8. Limitations and risks

| # | Limitation | Mitigation |
|---|---|---|
| 1 | Intra-month path is an assumption and cannot be validated | Label as interpolated; report only anchor accuracy |
| 2 | False precision: two dates may differ by a few percent, which is smaller than the typical monthly error | State the error at the anchors beside the result |
| 3 | Real jumps and peaks are smoothed | Disclosed; PCHIP does not change this |
| 4 | Meaning of the monthly value is undocumented | Owner to clarify; option D if averages |
| 5 | Forecast daily values inherit all monthly forecast errors, and the edge month extends the distance by one | Reliability label from the weaker anchor |
| 6 | Series with sparse records have long interpolation spans | Gap-length reliability labels |
| 7 | Users may read daily estimates as daily market quotes | Disclaimer; the wording in section 6.3 |

## 9. Documents to update after approval (not changed now)

| Document | Change |
|---|---|
| `docs/PROJECT_REQUIREMENTS.md` section 4.5, 13.3 (O1) | Replace the monthly-level working specification with the date-mapping layer |
| `docs/PROJECT_REQUIREMENTS.md` section 13.3 (O4) | Earliest date becomes the 15th of the first record's month |
| `docs/TECHNICAL_IMPLEMENTATION_ROADMAP.md` section 3.1, 9 | Add the date-mapping layer and its property tests |
| `docs/audit/DATE_BASED_PRICE_ESTIMATION_RECOMMENDATIONS.md` section 7.1, 7.5 | Remove the monthly-level working specification and the O3 remark |
| `README.md` | Remove "the estimate describes that month's price level" |

## 10. Decisions needed from the owner

1. Approve linear interpolation in log price between mid-month anchors as the daily estimation method (or choose PCHIP).
2. Do the monthly values represent a point observation near the 15th or a monthly average? (If unknown, state it as a limitation and keep the point interpretation.)
3. Accept that intra-month accuracy cannot be measured, and that the interface labels daily values as interpolated.
4. Accept the earliest selectable date as the 15th of a series' first month.
5. Is any higher-frequency price data available to the project for validation? (Not required.)
