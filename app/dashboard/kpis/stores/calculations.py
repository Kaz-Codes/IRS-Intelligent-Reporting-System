from app.dashboard.stock_runway import days_of_stock
from app.dashboard.whole.calculations import stock_turnover


def share(part, whole):
    if not whole:
        return None
    return round(float(part) / float(whole) * 100, 1)


def runway(available, consumed, effective_days):

    d = days_of_stock(available, consumed, effective_days)
    return d, stock_turnover(d)
