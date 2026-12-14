from pathlib import Path
from time import monotonic

import pandas as pd
import streamlit as st

from simulation_models import Estimates
from simulation_map import draw_routes
from simulation_scenarios import MAX_DELIVERY_KM, MENU, PRESETS, make_order, sample_order
from simulator import LIFE_CYCLE, START_HOUR, Simulation, compare_staffing

st.set_page_config(page_title="Food Delivery Simulator", page_icon="🚲", layout="wide")


@st.cache_resource
def load_estimates():
    return Estimates(Path(__file__).resolve().parent / "models")


def clock_text(minutes):
    total = START_HOUR * 3600 + round(minutes * 60)
    day, seconds = divmod(total, 86400)
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)
    suffix = f" +{day}d" if day else ""
    return f"{hours:02}:{minutes:02}:{seconds:02}{suffix}"


def start_scenario(riders, busy, busy_minutes, seed):
    st.session_state.sim = Simulation(riders, busy, seed, load_estimates(), busy_minutes)
    st.session_state.running = False
    st.session_state.last_tick = monotonic()
    st.session_state.comparison = None
    st.session_state.sample_order_index = 0


if "sim" not in st.session_state:
    start_scenario(*PRESETS["Quiet period"], seed=42)

st.title("Food Delivery Simulator")
st.caption("Place an order, press Start, and watch the riders move.")

with st.sidebar:
    st.header("Scenario")
    preset = st.selectbox("Workload preset", list(PRESETS))
    preset_riders, preset_busy, preset_minutes = PRESETS[preset]
    configured_riders = st.number_input(
        "Riders at start", 0, 40, preset_riders, key=f"riders_{preset}"
    )
    configured_busy = st.number_input(
        "Riders already busy", 0, 40, preset_busy, key=f"busy_{preset}"
    )
    configured_minutes = st.number_input(
        "First busy rider frees up after (min)", 1, 90, preset_minutes,
        key=f"busy_minutes_{preset}",
    )
    seed = st.number_input("Simulation seed", 0, 1_000_000, 42)

    if st.button("Apply preset and reset"):
        if configured_busy > configured_riders:
            st.error("Busy riders cannot exceed the rider count.")
        else:
            start_scenario(configured_riders, configured_busy, configured_minutes, seed)
    if st.button("Add a rider now"):
        st.session_state.sim.add_rider()

    st.divider()
    st.caption(load_estimates().model_note)
    st.caption("Menus, kitchen times, rider schedules and actual arrivals are simulated.")

live_tab, compare_tab = st.tabs(["Live simulator", "Compare staffing"])

with live_tab:
    order_panel, monitor_panel = st.columns([0.28, 0.72], gap="large")
    with order_panel:
        st.header("Place an order")
        if st.button("Place a sample order", type="primary"):
            index = st.session_state.get("sample_order_index", 0)
            request = sample_order(index)
            order = st.session_state.sim.place_order(request)
            st.session_state.sample_order_index = index + 1
            st.success(f"Order #{order.number} · {request.restaurant} · {request.distance:g} km")
        restaurant = st.selectbox("Restaurant", list(MENU))
        with st.form("place_order"):
            items = []
            for item in MENU[restaurant]:
                quantity = st.number_input(item, 0, 10, 0, key=f"{restaurant}:{item}")
                if quantity:
                    items.append((item, quantity))
            distance = st.slider("Delivery distance (km)", 0.5, MAX_DELIVERY_KM, 2.5, 0.1)
            with st.expander("Order settings"):
                promise = st.number_input("Promise after ordering (min)", 10, 120, 35)
            place = st.form_submit_button("Place custom order")
            if place and not items:
                st.warning("Choose at least one item.")
            if place and items:
                request = make_order(restaurant, items, distance, promise)
                order = st.session_state.sim.place_order(request)
                st.success(f"Order #{order.number} placed. Simulated kitchen time: {request.prep_minutes} min.")

    with monitor_panel:
        @st.fragment(run_every=1 if st.session_state.running else None)
        def live_monitor():
            sim = st.session_state.sim
            now = monotonic()
            with st.expander("Clock speed"):
                speed = st.select_slider("Simulated minutes per second", [1, 2, 4, 8], value=2)
            if st.session_state.running:
                sim.advance(sim.now + (now - st.session_state.last_tick) * speed)
            st.session_state.last_tick = now

            start, pause, step = st.columns(3)
            if start.button("Start", disabled=st.session_state.running):
                st.session_state.running = True
                st.session_state.last_tick = monotonic()
                st.rerun()
            if pause.button("Pause", disabled=not st.session_state.running):
                st.session_state.running = False
                st.rerun()
            if step.button("Next event", disabled=not sim.events):
                sim.next_event()
                st.session_state.running = False
                st.rerun()

            clock, waiting, available = st.columns(3)
            clock.metric("Simulated time", clock_text(sim.now))
            waiting.metric("Waiting orders", len(sim.queue))
            available.metric("Available riders", sum(r.status == "Available" for r in sim.riders.values()))

            st.subheader("Live rider routes")
            st.pyplot(draw_routes(sim))
            st.caption("Fictional map. Rider numbers match the rider board.")

            st.subheader("Rider board")
            if sim.riders:
                st.dataframe(pd.DataFrame([
                    {
                        "Rider": f"Rider {r.number}",
                        "Status": r.status,
                        "Order": f"#{r.current_order}" if r.current_order is not None
                        else ("Existing delivery" if r.status == "Delivering" else "—"),
                        "Next event": f"{r.next_event} · {clock_text(r.next_at)}" if r.next_at is not None else "—",
                        "Free in": f"{max(0, r.free_at - sim.now):.1f} min",
                    }
                    for r in sim.riders.values()
                ]), hide_index=True)
            else:
                st.info("No riders are working. Use “Add a rider now” to assign a waiting order.")

            if sim.queue:
                st.write("**Waiting queue**")
                st.dataframe(pd.DataFrame([
                    {"Order": f"#{number}", "Restaurant": sim.orders[number].request.restaurant,
                     "Waiting so far": f"{sim.now - sim.orders[number].placed:.1f} min"}
                    for number in sim.queue
                ]), hide_index=True)
                if sim.riders:
                    first = min(sim.riders.values(), key=lambda r: r.free_at)
                    st.info(f"Rider {first.number} frees up first in "
                            f"{max(0, first.free_at - sim.now):.1f} min on the simulated schedule.")

            st.subheader("Order timeline")
            if not sim.orders:
                st.write("Place an order to see its timeline.")
                return

            number = st.selectbox("Order", list(reversed(sim.orders)),
                                  format_func=lambda item: f"Order #{item}")
            order = sim.orders[number]
            timeline = dict(order.timeline)
            st.write(f"**{order.request.restaurant}** · "
                     + ", ".join(f"{qty} × {item}" for item, qty in order.request.items))
            st.caption(f"{order.request.distance:g} km · Simulated preparation {order.request.prep_minutes:g} min")
            st.dataframe(pd.DataFrame([
                {"Stage": stage, "Simulated time": clock_text(timeline[stage]) if stage in timeline else "—"}
                for stage in LIFE_CYCLE
            ]), hide_index=True)

            arrival = timeline.get("Delivered")
            rows = [{"Measure": "Promised time", "Value": clock_text(order.promise), "Source": "Scenario input"}]
            for label, (value, source) in order.estimates.items():
                formatted = clock_text(value) if label.endswith("ETA") else (
                    f"{value:.1f} min" if label == "Pickup in" else f"{value:.0%}"
                )
                rows.append({"Measure": label, "Value": formatted, "Source": source})
            if arrival is not None:
                rows.append({"Measure": "Actual arrival", "Value": clock_text(arrival), "Source": "Simulation"})
                rows.append({"Measure": "Late", "Value": "Yes" if arrival > order.promise else "No",
                             "Source": "Simulation vs. promise"})
                for label in ("Initial ETA", "Updated ETA"):
                    estimate = order.estimates.get(label)
                    if estimate:
                        rows.append({"Measure": f"{label} absolute error",
                                     "Value": f"{abs(estimate[0] - arrival):.1f} min",
                                     "Source": "Estimate vs. simulated arrival"})
            st.dataframe(pd.DataFrame(rows), hide_index=True)

        live_monitor()

with compare_tab:
    st.header("Compare staffing")
    st.write("Replay the orders placed so far with the same arrival times, menus, distances, and travel draws.")
    st.caption("Each replay starts with idle riders and excludes any pre-existing deliveries in the live scenario.")
    st.caption("Utilization is the share of rider time spent busy, from the start of the replay to its last event.")
    sim = st.session_state.sim
    if not sim.requests:
        st.info("Place one or more orders first.")
    else:
        low, high = st.columns(2)
        first_count = low.number_input("First rider count", 0, 40, 1)
        second_count = high.number_input("Second rider count", 0, 40, 3)
        if st.button("Replay orders", type="primary"):
            st.session_state.comparison = compare_staffing(
                sim.requests, [first_count, second_count], sim.seed
            )
        if st.session_state.comparison is not None:
            st.dataframe(pd.DataFrame(st.session_state.comparison), hide_index=True)
            st.caption("Average wait and late deliveries are measured on completed orders. Unassigned orders are shown separately.")
