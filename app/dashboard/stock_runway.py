from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select, func

from app.loading.schemas.stores_schemas import Issuance


RUNWAY_WINDOW_DAYS = 365


def runway_window(db, window_days=RUNWAY_WINDOW_DAYS):


    latest = db.execute(select(func.max(Issuance.from_date))).scalar()
    if latest is None:
        return None, None, window_days
    return latest - timedelta(days=window_days), latest, window_days


def days_of_stock(available_value, issued_value, window_days=RUNWAY_WINDOW_DAYS):


    if not window_days or issued_value is None or Decimal(issued_value) <= 0:
        return None
    if available_value is None or Decimal(available_value) <= 0:
        return None

    daily = Decimal(issued_value) / Decimal(window_days)
    return round(float(Decimal(available_value) / daily), 1)


def turnover(days):


    if not days:
        return None
    return round(365 / days, 1)


BASIS = "value issued over the last 12 months, ending at the latest issuance in the data"
