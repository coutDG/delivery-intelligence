"""Draw fictional rider routes from the simulator's current state."""
from math import cos, pi, sin
from random import Random

from matplotlib.figure import Figure
from matplotlib.lines import Line2D

RESTAURANTS = {
    "Bamboo Bowl": (6, 19),
    "Oven & Olive": (17, 23),
    "Lantern Noodles": (12, 9),
    "Ember Grill": (25, 16),
    "Curry Leaf Kitchen": (5, 5),
    "Harbor Sushi": (23, 5),
}
DEPOT = (0, 0)
TO_RESTAURANT = "#2962a8"
TO_CUSTOMER = "#008475"
WAITING = "#9c590c"


def customer_point(order):
    rng = Random(order.number)
    angle = rng.uniform(0, 2 * pi)
    radius = order.request.distance
    x, y = RESTAURANTS[order.request.restaurant]
    return x + radius * cos(angle), y + radius * sin(angle)


def interpolate(start, end, now, start_time, end_time):
    fraction = min(1, max(0, (now - start_time) / max(end_time - start_time, 0.001)))
    return tuple(a + (b - a) * fraction for a, b in zip(start, end))


def draw_routes(sim):
    fig = Figure(figsize=(11, 7), layout="constrained", facecolor="#f5f8fa")
    ax = fig.subplots()
    ax.set_facecolor("#f5f8fa")
    points = [(-2, -2), (29, 27)]
    points.extend(customer_point(order) for order in sim.orders.values() if order.rider is not None)
    xs, ys = zip(*points)
    ax.set_xlim(min(xs) - 3, max(xs) + 3)
    ax.set_ylim(min(ys) - 3, max(ys) + 3)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)

    ax.scatter(*DEPOT, marker="s", s=85, color="#687988")
    idle = sum(rider.status == "Available" for rider in sim.riders.values())
    ax.annotate(f"Available · {idle}", DEPOT, xytext=(10, -3), textcoords="offset points")
    for name, point in RESTAURANTS.items():
        ax.scatter(*point, marker="s", s=105, color="#203d53", zorder=5)
        ax.annotate(name, point, xytext=(0, 12), textcoords="offset points",
                    ha="center", color="#203d53", weight="bold", fontsize=9)

    for rider in sim.riders.values():
        if rider.status == "Available":
            continue
        if rider.current_order is None:
            # Existing jobs are in progress when the scenario begins.
            start, end = (21, 1), (28, 4 + 1.45 * (rider.number % 13))
            started = 0
            color = TO_CUSTOMER
        else:
            order = sim.orders[rider.current_order]
            restaurant = RESTAURANTS[order.request.restaurant]
            destination = customer_point(order)
            timeline = dict(order.timeline)
            ax.scatter(*destination, s=48, marker="D", facecolors="white",
                       edgecolors=TO_CUSTOMER, zorder=3)
            if rider.status == "Heading to restaurant":
                # Give each departure a separate starting lane close to the depot.
                start = (DEPOT[0] + 0.7 * ((rider.number - 1) % 5), DEPOT[1])
                end, started, color = restaurant, timeline["Assigned"], TO_RESTAURANT
            elif rider.status == "Waiting for food":
                x, y = restaurant
                start = end = (x + 0.7 + 0.8 * ((rider.number - 1) % 5),
                               y - 1.7 - 1.1 * (((rider.number - 1) // 5) % 4))
                started, color = sim.now, WAITING
            else:
                start, end = restaurant, destination
                started, color = timeline["Picked up"], TO_CUSTOMER

        ax.plot(*zip(start, end), color=color, alpha=0.4, linewidth=2, linestyle="--")
        position = interpolate(start, end, sim.now, started, rider.next_at)
        ax.scatter(*position, color=color, edgecolors="white", linewidth=1.4, s=245, zorder=6)
        ax.text(*position, str(rider.number), ha="center", va="center",
                color="white", fontsize=8, weight="bold", zorder=7)

    ax.legend(handles=[
        Line2D([], [], marker="o", linestyle="none", color=TO_RESTAURANT, label="To restaurant"),
        Line2D([], [], marker="o", linestyle="none", color=WAITING, label="Waiting"),
        Line2D([], [], marker="o", linestyle="none", color=TO_CUSTOMER, label="To customer"),
        Line2D([], [], marker="D", linestyle="none", markerfacecolor="white",
               color=TO_CUSTOMER, label="Drop-off"),
    ], loc="upper center", ncol=4, frameon=False, fontsize=9)
    return fig
