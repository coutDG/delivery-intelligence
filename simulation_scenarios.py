"""Fictional menus and workload presets for the demo."""
from simulator import OrderRequest

# Item values are simulated preparation minutes.
MENU = {
    "Bamboo Bowl": {"Sesame chicken bowl": 9, "Miso tofu bowl": 8, "Edamame": 4},
    "Oven & Olive": {"Margherita pizza": 12, "Mushroom flatbread": 11, "Garlic knots": 6},
    "Lantern Noodles": {"Chili noodles": 8, "Dumplings": 10, "Cucumber salad": 4},
    "Ember Grill": {"Grilled chicken wrap": 11, "Charred corn": 7, "Halloumi plate": 9},
    "Curry Leaf Kitchen": {"Chickpea curry": 10, "Butter chicken": 13, "Garlic naan": 5},
    "Harbor Sushi": {"Salmon roll": 12, "Avocado roll": 8, "Miso soup": 4},
}
MAX_DELIVERY_KM = 25.0
SAMPLE_ORDERS = (
    ("Bamboo Bowl", "Miso tofu bowl", 2.5, 35),
    ("Oven & Olive", "Margherita pizza", 5.5, 45),
    ("Lantern Noodles", "Chili noodles", 8.0, 50),
    ("Ember Grill", "Grilled chicken wrap", 12.0, 65),
    ("Curry Leaf Kitchen", "Chickpea curry", 17.5, 80),
    ("Harbor Sushi", "Salmon roll", 23.0, 105),
)
PRESETS = {
    "Quiet period": (3, 0, 8),
    "Dinner rush": (4, 3, 12),
    "All riders busy": (3, 3, 15),
}


def make_order(restaurant, items, distance, promise):
    # The kitchen prepares items in parallel, with a small extra batch allowance.
    prep = max(MENU[restaurant][item] for item, _ in items)
    prep += max(0, sum(quantity for _, quantity in items) - 1) * 2
    return OrderRequest(restaurant, tuple(items), distance, prep, promise)


def sample_order(index):
    restaurant, item, distance, promise = SAMPLE_ORDERS[index % len(SAMPLE_ORDERS)]
    return make_order(restaurant, [(item, 1)], distance, promise)
