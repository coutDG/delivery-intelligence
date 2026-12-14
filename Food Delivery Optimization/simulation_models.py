"""Prediction adapter. Simulation schedules never use these estimates."""
import json
import math
from pathlib import Path

from simulator import START_HOUR

RULE = "Simulator rule"
PICKUP_MODEL = "Trained pickup XGBoost · synthetic inputs"


class Estimates:
    def __init__(self, model_dir):
        self.pickup_model = None
        self.feature_columns = []
        self.model_note = "Pickup model files unavailable. The app uses a pickup rule."
        model_dir = Path(model_dir)
        artifact = model_dir / "pickup_duration_xgboost.json"
        metadata = model_dir / "pickup_duration_xgboost_metadata.json"
        if artifact.is_file() and metadata.is_file():
            try:
                from xgboost import XGBRegressor

                self.feature_columns = json.loads(metadata.read_text(encoding="utf-8"))[
                    "feature_columns_in_order"
                ]
                model = XGBRegressor()
                model.load_model(str(artifact))
                if model.get_booster().feature_names != self.feature_columns:
                    raise ValueError("Model and metadata feature names differ.")
                self.pickup_model = model
                self.model_note = "Saved pickup XGBoost uses explicitly synthetic history and distance inputs."
            except (ImportError, ValueError, KeyError, OSError, RuntimeError) as error:
                self.model_note = f"Pickup model could not be loaded. Using the pickup rule. {error}"

    def at_assignment(self, order, sim):
        restaurant = order.request.restaurant
        backlog = sum(
            other.request.restaurant == restaurant and other.status == "Assigned"
            and other.number != order.number
            for other in sim.orders.values()
        )
        waiting_prep = max(0, order.placed + order.request.prep_minutes - sim.now)
        pickup = max(5.0, waiting_prep) + 1
        pickup_source = RULE

        if self.pickup_model is not None:
            import pandas as pd

            angle = 2 * math.pi * ((START_HOUR * 60 + sim.now) % 1440) / 1440
            features = {
                # Fixed fictional context, not measured rider positioning or history.
                "grab_to_restaurant_km": 0.6,
                "grab_time_sin": math.sin(angle),
                "grab_time_cos": math.cos(angle),
                "minutes_since_push": sim.now - order.placed,
                "is_prebook": 0,
                "restaurant_prior_pickups": 100,
                "restaurant_prior_median_min": 9.0,
                "restaurant_backlog": backlog,
                # The simulator assigns only idle riders, one order per rider.
                "rider_pending_pickups": 0,
                "rider_pending_deliveries": 0,
            }
            if set(features) == set(self.feature_columns):
                frame = pd.DataFrame([features], columns=self.feature_columns)
                prediction = float(self.pickup_model.predict(frame)[0])
                if math.isfinite(prediction):
                    pickup = max(0, prediction)
                    pickup_source = PICKUP_MODEL

        initial_eta = sim.now + pickup + self.travel_estimate(order)
        slack = order.promise - initial_eta
        heuristic_risk = 1 / (1 + math.exp(max(-50, min(50, slack / 5))))
        return {
            "Pickup in": (pickup, pickup_source),
            "Initial ETA": (initial_eta, f"{pickup_source} + travel rule"),
            "Late-risk indicator": (heuristic_risk, RULE),
            "Rejection-risk indicator": (min(0.35, 0.06 + 0.025 * order.request.distance), RULE),
        }

    def at_pickup(self, order, sim):
        return {"Updated ETA": (sim.now + self.travel_estimate(order), RULE)}

    @staticmethod
    def travel_estimate(order):
        return 3 + 3.5 * order.request.distance
