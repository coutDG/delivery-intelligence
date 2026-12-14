# Food Delivery Intelligence — Feature feasibility audit

## Verdict

The Meituan release supports rider acceptance on **recorded assignments**, pickup duration at acceptance, remaining ETA at acceptance and pickup, late-delivery risk at both stages, and quantile ETA. The strongest first modeling task is **ETA at pickup**. It has a clear prediction point, 568,545 usable labels before splitting, and a distance proxy whose median duration rises from 5.9 to 22.9 minutes across observed distance quintiles. Build pickup duration and ETA at acceptance next, then late risk and quantile ETA. Run assignment acceptance as a separate track once its pre-response feature set is validated.

| System | Prediction point and label | Usable before splits | Candidate inputs |
|---|---|---:|---|
| Rider acceptance | `dispatch_time`; `is_courier_grabbed == 1` per waybill | 654,342 | Calendar, assigned rider history, order age, relative restaurant-to-customer distance. Validate workload and promise at dispatch. |
| Pickup duration | `grab_time`; `(fetch_time - grab_time) / 60` | 568,546 | Grab-to-restaurant distance, restaurant pickup history, rider workload, restaurant backlog, prebook status. |
| Delivery ETA | At pickup: `(arrive_time - fetch_time) / 60`. At acceptance: `(arrive_time - grab_time) / 60`. | 568,545 each | Restaurant-to-customer distance, calendar, rider history, workload. Actual pickup duration is available at pickup. |
| Late-delivery risk | Acceptance and pickup; `arrive_time > estimate_arrived_time` | 568,545 each | Remaining promise if known, workload, distance, and chronological out-of-fold ETA and slack. |
| Quantile ETA | Start at pickup; same remaining-duration label as pickup ETA | 568,545 | Same prediction-time inputs as pickup ETA. Estimate P10, P50, and P90 later. |

Acceptance has 568,545 positives and 85,797 negatives with a positive dispatch timestamp. The published data descriptor defines the flag as the outcome of a recorded assignment. The release does not identify every potential candidate or break down response reasons. One accepted assignment has no usable dispatch time. The next dispatch for the same order provides a conservative upper bound for rejection timing on all observed rejected assignments.

Late delivery has 85,328 positives (15.01%) and 483,217 negatives, including 278 exact ties. The published descriptor defines the estimate as the promised delivery time. Confirm version availability before using it as a predictor. One order has pickup but no recorded arrival, so it is excluded from arrival-based labels.

## Tables and joins

| Table | Rows | Columns | Observed grain |
|---|---:|---:|---|
| Waybill | 654,343 | 24 | One assignment attempt per waybill ID |
| Dispatch rider | 62,044 | 7 | Candidate rider at a selected decision epoch |
| Dispatch waybill | 15,921 | 4 | Order in a selected decision epoch |
| Courier wave | 206,748 | 6 | Courier wave, documented key is date, courier ID, and wave ID |

Default CSV parsing found no missing values. Zero encodes unavailable event timestamps in the waybill file. No duplicate records were observed, including when excluding the exported index. There are 568,546 orders, 57,770 with multiple waybills, and exactly one accepted waybill per observed order.

Joining dispatch orders to waybills by order ID expands 15,921 rows to 21,692. An exact order ID and dispatch timestamp match exists for only one dispatch order. A timestamp-only join of the two snapshot tables would create 41,171,726 pairs across 24 decision epochs. These are candidate combinations, not observed assignments.

```mermaid
flowchart LR
    O["Order ID"] -->|"One or more"| W["Waybill ID"]
    S["Dispatch order snapshot"] -->|"Order ID"| O
    S ---|"Decision epoch groups rows"| R["Dispatch rider snapshot"]
    R -->|"Listed order ID + courier ID"| W
    C["Courier wave"] -->|"Listed order ID + courier ID"| W
```

Wave memberships matched on order and courier for all 568,545 listed orders. Of those, 553 matched two waybills. Rider snapshot memberships had 539 unmatched and 135 ambiguous matches. Resolve ambiguity with the intended event and stage before attaching timestamps.

## Lifecycle and duration checks

```mermaid
flowchart LR
    A["Order placed<br/>platform_order_time"] --> B["Dispatch entry<br/>order_push_time"]
    B --> C["Assignment<br/>dispatch_time"]
    C --> D["Acceptance<br/>grab_time"]
    C --> R["Rejection<br/>response time unavailable"]
    R --> C
    D --> E["Pickup<br/>fetch_time"]
    E --> F["Delivery<br/>arrive_time"]
```

The file also stores an estimated meal-ready timestamp and the promised delivery time. Actual meal readiness and rider arrival at the merchant have no direct field. For the accepted waybill cohort, no negative adjacent lifecycle intervals occurred among positive timestamp pairs. There were 7,271 dispatch-entry/assignment ties and five assignment/acceptance ties. One dispatch timestamp and one arrival timestamp were zero.

| Duration in minutes | Mean | Median | P90 | P99 | Maximum |
|---|---:|---:|---:|---:|---:|
| Acceptance to pickup | 10.26 | 9.03 | 18.40 | 30.48 | 614.95 |
| Pickup to delivery | 15.46 | 13.45 | 28.62 | 43.55 | 625.18 |
| Acceptance to delivery | 25.72 | 24.18 | 40.12 | 56.32 | 652.10 |

Keep the long durations visible. All 30 pickup intervals above two hours were marked prebooked, and 29 had no positive meal estimate. Crossing midnight occurred on 1,150 acceptance-to-pickup intervals, 1,731 pickup-to-arrival intervals, and 2,881 acceptance-to-arrival intervals.

## Chronological evaluation

Use Asia/Shanghai as the working calendar timezone. It matches the recorded date for 99.79% of push times. October 17–24 show near-full-day event coverage. October 25 is partial and can close earlier orders. The data represents one observed weekend.

| Cohort | Training Oct 17–21 | Validation Oct 22 | Test Oct 23–24 |
|---|---:|---:|---:|
| Pickup duration | 345,600 | 77,471 | 145,068 |
| ETA at acceptance or pickup | 345,355 | 77,230 | 145,068 |
| Acceptance assignments | 398,244 | 88,800 | 167,219 |

For the tested duration split, assign cohorts by grab date and require outcomes to be known before training or validation ends. When using a common cutoff across stages, apply that cutoff to pickup-time predictions too. For acceptance, group all assignments by an order's first observed dispatch and hold back out-of-window attempts and unresolved labels. Test predictions can be scored once observed late outcomes arrive. Use strict-before cutoffs for simultaneous timestamps.

Update historical features progressively in evaluation only with events that would already be observed at each prediction. Keep model fitting, calibration, and chronological out-of-fold stacking on their own training cutoffs.

## Feature evidence and limitations

- **Rider workload** had a median of one active order at acceptance. Event-based counts matched direct counts on 35 checks. It agreed on counts in 96.62% of rider snapshots and on actual ID sets in 96.57%. This is observed workload, with imperfect coverage.
- **Restaurant history and workload** are engineerable. The grab-time historical pickup mean had no prior observations for 6,105 orders. The observed restaurant pickup backlog was zero for 53.26% of orders. Backlog describes accepted orders waiting for pickup and only approximates kitchen workload.
- **Cold start** affected 1.78–1.89% of validation and test orders for riders with fewer than five observed completed deliveries at the split cutoff, and 0.82–0.91% for restaurants. Carry the history count and use prior-only pooled or smoothed estimates when observations are sparse.
- **Relative distances** carry signal. Coordinates are shifted and the microdegree scale was inferred from the raw ranges. Use straight-line spatial proxies. The release lacks historical road distances and riding times.
- **Marketplace features** can count earlier order pushes in the observed file. The dispatch snapshots cover selected decision epochs and candidate riders. Full local supply, availability, and a marketplace-wide demand-to-supply ratio are unverified.
- **Leakage controls** exclude acceptance coordinates and grab timestamps from dispatch features, actual pickup duration before pickup, current-order arrival from every pre-delivery feature, and final wave size throughout. A deadline or meal estimate requires stage-specific version evidence. Rejection history requires a conservative time bound.

The registry documents 15 candidate features or feature groups, including one feature excluded for leakage. Six are approximation-only. Model-specific final feature counts depend on confirming timing and expanding groups into individual inputs.

## Baselines and first evaluation

| System | Baseline and later candidates | Metrics |
|---|---|---|
| Acceptance | Global acceptance rate, smoothed rider prior, logistic regression, then LightGBM or CatBoost | PR-AUC, ROC-AUC, log loss, Brier score, calibration |
| Pickup duration | Global and restaurant prior medians, then linear regression and gradient boosting | MAE, RMSE, WMAPE, median and P90 absolute error |
| ETA | Prior median and distance-band median, then linear regression and gradient boosting | Pickup metrics plus share within 5 and 10 minutes |
| Late risk | Global late rate and deadline-slack rule, then logistic regression and gradient boosting | PR-AUC, ROC-AUC, precision, recall, F1, Brier score, precision and recall at capacity, warning lead time |
| Quantile ETA | Empirical quantiles overall and by distance band, then LightGBM quantile regression | Pinball loss, P10–P90 coverage and width, calibration, crossing rate |

Report performance by weekday/weekend, peak/off-peak, active workload, distance band, rider and merchant history, merchant backlog, district, deadline slack, and prebook status where applicable. Start the next phase with simple pickup-time ETA baselines and point-in-time feature construction once the split and feature availability checks are finalized.

## Audit artifacts

- [Audit notebook](../notebooks/02_feature_feasibility_audit.ipynb)
- [Data dictionary](data_dictionary.csv)
- [Feature registry](feature_registry.csv)
- [Feature availability matrix](feature_availability_matrix.csv)
- [Target feasibility](target_feasibility.csv)

Source definitions come from Wang et al., Sections 3–4 and Appendix A, and the Meituan challenge data report. [Official dataset and bundled documentation](https://github.com/meituan/Meituan-INFORMS-TSL-Research-Challenge)
