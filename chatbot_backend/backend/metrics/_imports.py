EFFECTIVE_UNIT_PRICE = """
CASE WHEN oi.price_basis = 'weight'
     THEN oi.weight_unit_price * oi.unit_weight
     ELSE oi.unit_price END""".strip()


PRICE_PER_KG = """
CASE WHEN oi.price_basis = 'weight' THEN oi.weight_unit_price
     WHEN oi.unit_of_measurement = 'Kg' THEN oi.unit_price
     WHEN oi.unit_of_measurement = 'Ton' THEN oi.unit_price / 1000
     WHEN oi.unit_weight > 0 THEN oi.unit_price / oi.unit_weight
     END""".strip()

LINE_VALUE = f"(ci.quantity * {EFFECTIVE_UNIT_PRICE})"

NO_RATE_NOTE = (
    "PKR values are approximate: the order's value in its own currency at the "
    "exchange rate booked on the order. A line or consignment whose order has "
    "no booked rate has no PKR value."
)
