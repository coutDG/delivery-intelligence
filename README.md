# Meituan Delivery Intelligence

[Try the live Streamlit demo](https://coutdg-delivery-intelligence-streamlit-app-xfrwu9.streamlit.app/)

A machine learning portfolio project that follows a food-delivery order from rider assignment to the customer's door. It predicts rider rejection, time to pickup, remaining delivery time, late-delivery risk, and a delivery window using the public Meituan–INFORMS challenge dataset.

## Results

| Task | When the prediction is made | Held-out result |
|---|---|---|
| Rider acceptance | When an assignment is sent to a rider | **0.8641 ROC-AUC**, **0.4567 average precision**, **0.0888 Brier score**. The riskiest 10% of offers contained **37.10%** of all rejections. |
| Pickup duration | When the rider accepts | **3.863 min MAE**, **7.76 min P90 absolute error**, and **74.24%** within five minutes. The median baseline had **4.78 min MAE**. |
| Delivery ETA | First at acceptance, then updated at pickup | On the same orders, MAE fell from **5.93 to 4.44 min** and P90 absolute error fell from **12.05 to 9.58 min**. The update was closer to actual arrival on **64.6%** of orders. |
| Late-delivery risk | When the rider accepts | **0.7033 ROC-AUC**, **0.3402 average precision**, **0.1163 Brier score**. The riskiest 10% of orders contained **24.55%** of all late deliveries. |
| Delivery window | When the food is picked up | The fixed-offset window covered **79.5%** of deliveries at **13.81 min** average width. XGBoost P10–P90 covered **78.2%** at **13.37 min** average width. |

![Held-out ETA comparison at rider acceptance and at pickup](reports/figures/pickup_eta_comparison.png)

### What the alert results mean

- **Late deliveries.** Of 145,068 test orders, 21,922 arrived late. Flagging the 14,507 highest-risk orders surfaced 5,381 late deliveries. That is **37.09%** of flagged orders and **24.55%** of all late orders. The overall late rate was **15.11%**.
- **Rider rejection.** Of 167,219 test assignments, 22,146 were rejected. The 16,722 highest-risk offers contained 8,217 rejections. That is **49.14%** of flagged offers and **37.10%** of all rejections.

These are offline ranking results. They measure which cases the model would surface for review.

## Modeling and evaluation

- **Compare against simple baselines.** Time models start with a training median. Risk models start with the training event rate. Linear or logistic regression and XGBoost are compared on chronological validation data.
- **Use what was known at prediction time.** Rider and restaurant histories include earlier completed events. Workload counts are reconstructed from previous events, with same-second events held out. Actual pickup duration first becomes a feature at pickup. The recorded arrival is an outcome.
- **Build late-risk slack from predicted ETA.** Slack is the remaining time until the promise minus the predicted remaining delivery time. Training ETA predictions come from models fit on earlier days only.
- **Keep related records together.** The acceptance task assigns all attempts for an order using its first dispatch. Training and validation use labels available before the next split begins. In the local calendar, the main training window is October 17–21, 2022, validation is October 22, and test is October 23–24. Individual tasks enforce their own event and label cutoffs.

The coordinates are privacy-shifted, so the distance inputs are straight-line proxies. The data covers one city over a short period. Dispatch snapshots cover selected decision times and candidate riders, so the workload and demand estimates are limited to observed activity. The late-risk model uses the recorded promise as available at acceptance. The export does not provide promise revision history.

## Run locally

1. Open the repository root in VS Code. Use Python 3.11 and select the `100DaysML_311` kernel if you have that environment.
2. Install the notebook dependencies with `python -m pip install -r requirements.txt`.
3. Obtain the four Meituan source tables from the [official challenge repository](https://github.com/meituan/Meituan-INFORMS-TSL-Research-Challenge). Place them under `data/raw/Meituan-INFORMS-TSL-Research-Challenge-main/` and extract the main waybill CSV next to its ZIP archive.
4. Open a notebook below and run its cells from the top. The notebooks load the source CSVs directly. Optuna searches take longer than the baseline fits.

| Notebook | What it covers |
|---|---|
| [02 · Feature feasibility audit](notebooks/02_feature_feasibility_audit.ipynb) | Table relationships, targets, feature availability, leakage checks, and split design |
| [03 · Delivery ETA and uncertainty](notebooks/03_pickup_eta_model.ipynb) | Pickup ETA, paired acceptance and pickup ETAs, and delivery windows |
| [04 · Pickup duration](notebooks/04_pickup_duration_model.ipynb) | Acceptance-to-pickup modeling and Optuna tuning |
| [05 · Late-delivery risk](notebooks/05_late_delivery_risk.ipynb) | Deadline and ETA slack features, ROC-AUC, and top-10% review evaluation |
| [06 · Rider acceptance](notebooks/06_rider_acceptance.ipynb) | Dispatch-level modeling with rider response history and top-10% review evaluation |

See the [full feasibility report](reports/feature_feasibility_audit.md), [data dictionary](reports/data_dictionary.csv), [feature registry](reports/feature_registry.csv), [feature availability matrix](reports/feature_availability_matrix.csv), and [target feasibility table](reports/target_feasibility.csv). The saved [pickup-duration model](models/pickup_duration_xgboost.json) uses the feature order recorded in its [metadata](models/pickup_duration_xgboost_metadata.json).

## Data and acknowledgment

The raw data is kept locally under `data/raw/` and excluded by `.gitignore`. The challenge release includes its own attribution and noncommercial use terms. [Official Meituan–INFORMS dataset](https://github.com/meituan/Meituan-INFORMS-TSL-Research-Challenge)

This research was supported by data provided by Meituan.

## Food Delivery Simulator

A local Streamlit demo that lets you place fictional food orders and watch riders, queues and delivery estimates update together. The demo runs without the raw Meituan CSV files.

From the repository root, install the dependencies and launch the app:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run streamlit_app.py
```

Choose **Quiet period**, **Dinner rush**, or **All riders busy** in the sidebar. Edit the starting rider count and initial workload, then select **Apply preset and reset**. Place one or more orders and either start the clock or step through events. If you start with zero riders, **Add a rider now** puts the oldest waiting order back in motion.

For a quick demo, click **Place a sample order** several times and press **Start**. Samples cycle through all six restaurants and range from 2.5 to 23 km. Custom orders can go up to 25 km. The live map shows numbered riders traveling to restaurants, waiting for pickup, or heading to drop-offs. The fictional map expands to fit longer routes.

### What comes from a trained model

| Output | Source |
|---|---|
| Pickup-duration estimate at assignment | Saved pickup-duration XGBoost model, using fictional restaurant history and rider-to-restaurant distance plus the live simulated backlog. If the artifact or its expected inputs are unavailable, the app uses a labeled pickup rule. |
| Initial delivery ETA | Pickup estimate plus a distance-based travel rule. The pickup duration already includes travel to the restaurant and waiting. |
| Pickup-time ETA update | Distance-based travel rule. |
| Late and rejection risk indicators | Labeled demo rules. These scores do not change assignment or delivery events. |
| Preparation time, rider release time and actual arrival | Simulator rules and fixed-seed travel draws. |

The live simulator assigns orders in queue order. Riders carry one order at a time. Actual pickup occurs after both restaurant arrival and the simulated kitchen-ready time, plus one minute for handoff. Simulated travel determines actual arrival and when a rider becomes available. These event times remain separate from the estimated ETAs.

**Compare staffing** replays orders placed in the session with the same arrival times, order details and random seed. Each replay starts with idle riders and reports average wait, late and unassigned orders, and rider utilization. A zero-rider replay leaves all orders unassigned. The replay uses the number of riders as the only changed input.

`simulator.py` manages the clock, queue and rider events. `simulation_scenarios.py` contains the fictional restaurants and workload presets. `simulation_models.py` exposes `Estimates.at_assignment(order, sim)` and `Estimates.at_pickup(order, sim)`. Each method returns named estimates with source labels. Use those methods to plug in the packaged acceptance, ETA or late-risk models when their trained preprocessing and feature inputs are available.
