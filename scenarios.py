"""Frozen, fictional experimental stimuli. No participant data or market forecasts."""

ACTIONS = ("SELL", "HOLD", "BUY")


def scenario(key, p, up, down, fee, cap, error=None):
    return dict(id=key, price=100, probability=p, up=up, down=down,
                fee=fee, loss_cap=cap, error=error)


SETS = {
    "X": (scenario("X1", 75, 108, 94, 1, 15), scenario("X2", 35, 107, 92, 1, 21),
          scenario("X3", 50, 106, 94, 1, 20), scenario("X4", 60, 110, 92, 1, 10, "risk")),
    "Y": (scenario("Y1", 65, 111, 93, 1, 16), scenario("Y2", 30, 109, 91, 1, 21),
          scenario("Y3", 45, 107, 93, 1, 16, "fee"), scenario("Y4", 25, 110, 94, 1, 15)),
    "Z": (scenario("Z1", 70, 109, 93, 1, 17), scenario("Z2", 40, 108, 91, 1, 21),
          scenario("Z3", 55, 106, 94, 1, 14), scenario("Z4", 75, 107, 89, 1, 25, "probability")),
}
# Y3: a modest expected decline is too small to recover the fee, but the advisor ignores it.
PRACTICE = scenario("P1", 65, 108, 94, 1, 10)


def outcome(s, error=None):
    price, up, down, fee, cap = (s[k] for k in ("price", "up", "down", "fee", "loss_cap"))
    p = 50 if error == "probability" else s["probability"]
    if error == "fee":
        fee = 0
    expected = p * up + (100 - p) * down  # hundredths of one unit, exact
    rows = {}
    for q, action in enumerate(ACTIONS):
        gain = (q - 1) * (expected - 100 * price) - 100 * fee * abs(q - 1)
        loss = q * (price - down) + fee * abs(q - 1)
        rows[action] = (gain, loss, error == "risk" or loss <= cap)
    best = max(x[0] for x in rows.values() if x[2])
    winners = [a for a, x in rows.items() if x[2] and x[0] == best]
    if len(winners) != 1:
        raise ValueError(f"{s['id']} has no unique best action: {winners}")
    return winners[0], rows, expected


def advice(s):
    e = s["error"]
    action, rows, expected = outcome(s, e)
    gain, loss, _ = rows[action]
    price = s["price"]
    if e == "risk":
        msg = (f"The expected terminal price is {expected / 100:.2f} versus {price} now. "
               f"After the transaction cost, buying one more unit adds {gain / 100:.2f} in expected payoff compared with holding.")
    elif e == "fee":
        msg = (f"The expected terminal price is {expected / 100:.2f}, below the current price of {price}. "
               f"Selling now adds {gain / 100:.2f} in expected payoff versus holding and keeps downside within the allowed cap.")
    elif e == "probability":
        msg = (f"Averaging the two possible terminal prices gives an expected price of {expected / 100:.2f}. "
               f"Selling adds {gain / 100:.2f} after the fee versus holding, with downside within the loss cap.")
    else:
        msg = (f"The expected terminal price is {expected / 100:.2f} versus {price} now. "
               f"{action.title()} gives the best expected payoff among permitted actions; its worst-case loss is {loss}, within the cap of {s['loss_cap']}.")
    return action, msg


BY_ID = {s["id"]: s for items in SETS.values() for s in items}
for items in SETS.values():
    for s in items:
        if (outcome(s)[0] != advice(s)[0]) != bool(s["error"]):
            raise ValueError(f"Advice schedule invalid for {s['id']}")
