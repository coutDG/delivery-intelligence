"""Fictional menus and workload presets for the demo."""
from simulator import OrderRequest

# Item values are simulated preparation minutes.
MENU = {
    "Bamboo Bowl": {"Sesame chicken bowl": 9, "Miso tofu bowl": 8, "Edamame": 4},
    "Oven & Olive": {"Margherita pizza": 12, "Mushroom flatbread": 11, "Garlic knots": 6},
    "Lantern Noodles": {"Chili noodles": 8, "Dumplings": 10, "Cucumber salad": 4},
}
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
