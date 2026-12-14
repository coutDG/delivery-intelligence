"""Deterministic food-order event simulation. All times are minutes after 18:00."""
from dataclasses import dataclass, field
from heapq import heappop, heappush
from random import Random
from statistics import mean

START_HOUR = 18
LIFE_CYCLE = ("Placed", "Waiting for rider", "Assigned", "Picked up", "Delivered")


@dataclass(frozen=True)
class OrderRequest:
    restaurant: str
    items: tuple
    distance: float
    prep_minutes: float
    promise_minutes: float = 35


@dataclass
class Order:
    number: int
    request: OrderRequest
    placed: float
    status: str = "Placed"
    rider: int | None = None
    timeline: list = field(default_factory=list)
    estimates: dict = field(default_factory=dict)

    @property
    def promise(self):
        return self.placed + self.request.promise_minutes

    def record(self, status, now):
        self.status = status
        self.timeline.append((status, now))


@dataclass
class Rider:
    number: int
    status: str = "Available"
    current_order: int | None = None
    next_event: str | None = None
    next_at: float | None = None
    free_at: float = 0


class Simulation:
    def __init__(self, riders, busy=0, seed=42, estimates=None, busy_minutes=12):
        self.now = 0.0
        self.seed = seed
        self.estimates = estimates
        self.riders = {}
        self.orders = {}
        self.requests = []
        self.queue = []
        self.events = []
        self.rider_minutes = 0.0
        self.busy_minutes = 0.0
        for index in range(riders):
            rider = self.add_rider()
            if index < busy:
                rider.free_at = busy_minutes + index * 3
                self.schedule_rider(rider, "Delivering", "Finish existing delivery", rider.free_at)

    def add_rider(self):
        rider = Rider(len(self.riders) + 1)
        self.riders[rider.number] = rider
        self.assign_waiting()
        return rider

    def schedule_rider(self, rider, status, event, time):
        rider.status = status
        rider.next_event = event
        rider.next_at = time
        heappush(self.events, (time, rider.number))

    def place_order(self, request):
        order = Order(len(self.orders) + 1, request, self.now)
        self.orders[order.number] = order
        self.requests.append((self.now, request))
        order.record("Placed", self.now)
        order.record("Waiting for rider", self.now)
        self.queue.append(order.number)
        self.assign_waiting()
        return order

    def assign_waiting(self):
        for rider in self.riders.values():
            if not self.queue:
                break
            if rider.status != "Available":
                continue

            order = self.orders[self.queue.pop(0)]
            order.rider = rider.number
            order.record("Assigned", self.now)
            rider.current_order = order.number

            # Draw once per order so adding riders doesn't change the order's travel times.
            random = Random(self.seed + order.number)
            approach = random.uniform(2.5, 7)
            travel = 3 + order.request.distance * random.uniform(3.0, 4.5)
            restaurant_arrival = self.now + approach
            ready_at = order.placed + order.request.prep_minutes
            pickup = max(restaurant_arrival, ready_at) + 1
            rider.free_at = pickup + travel

            if self.estimates is not None:
                order.estimates.update(self.estimates.at_assignment(order, self))
            self.schedule_rider(rider, "Heading to restaurant", "Reach restaurant", restaurant_arrival)

    def advance(self, time):
        if time < self.now:
            raise ValueError("Simulation time cannot go backwards.")
        while self.events and self.events[0][0] <= time:
            at, number = heappop(self.events)
            self.move_clock(at)
            rider = self.riders[number]
            event = rider.next_event
            if event == "Finish existing delivery" or event == "Deliver order":
                if rider.current_order is not None:
                    self.orders[rider.current_order].record("Delivered", self.now)
                rider.status = "Available"
                rider.current_order = rider.next_event = rider.next_at = None
                rider.free_at = self.now
            elif event == "Reach restaurant":
                order = self.orders[rider.current_order]
                pickup = max(self.now, order.placed + order.request.prep_minutes) + 1
                self.schedule_rider(rider, "Waiting for food", "Pick up order", pickup)
            else:
                order = self.orders[rider.current_order]
                order.record("Picked up", self.now)
                if self.estimates is not None:
                    order.estimates.update(self.estimates.at_pickup(order, self))
                self.schedule_rider(rider, "Delivering", "Deliver order", rider.free_at)

            # Handle simultaneous events before sending the next waiting order.
            if not self.events or self.events[0][0] != self.now:
                self.assign_waiting()
        self.move_clock(time)

    def move_clock(self, time):
        elapsed = time - self.now
        self.rider_minutes += len(self.riders) * elapsed
        busy_count = sum(rider.status != "Available" for rider in self.riders.values())
        self.busy_minutes += busy_count * elapsed
        self.now = time

    def next_event(self):
        if self.events:
            self.advance(self.events[0][0])

    def finish(self):
        while self.events:
            self.next_event()


def compare_staffing(requests, rider_counts, seed):
    """Replay the same arrival times, order details and travel draws with idle riders."""
    rows = []
    for count in rider_counts:
        sim = Simulation(count, seed=seed)
        for at, request in requests:
            sim.advance(at)
            sim.place_order(request)
        sim.finish()

        delivered = [order for order in sim.orders.values() if order.status == "Delivered"]
        waits = [dict(order.timeline)["Assigned"] - order.placed for order in delivered]
        rows.append({
            "Riders": count,
            "Delivered": len(delivered),
            "Unassigned": len(sim.queue),
            "Average rider wait (min)": round(mean(waits), 1) if waits else None,
            "Late orders": sum(dict(order.timeline)["Delivered"] > order.promise for order in delivered),
            "Rider utilization (%)": round(100 * sim.busy_minutes / sim.rider_minutes, 1)
            if sim.rider_minutes else None,
        })
    return rows
