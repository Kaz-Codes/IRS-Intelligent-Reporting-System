def money(value):

    if value is None:
        return "—"
    v = float(value)
    if abs(v) >= 1_000_000:
        return f"PKR {v / 1_000_000:,.1f}M"
    if abs(v) >= 1_000:
        return f"PKR {v / 1_000:,.0f}k"
    return f"PKR {v:,.0f}"


def pct(value):
    return "—" if value is None else f"{float(value):.1f}%"


def days(value):
    return "—" if value is None else f"{float(value):,.1f}"


def count(value):
    return "—" if value is None else f"{int(value):,}"


def share(part, whole):

    if not whole:
        return None
    return round(float(part) / float(whole) * 100, 1)


def date_dmy(value):


    if value is None or value == "":
        return "—"
    text = value.isoformat() if hasattr(value, "isoformat") else str(value)
    y, m, d = text[:10].split("-")
    return f"{d}-{m}-{y}"


def kpi_value(kind, value):


    if value is None:
        return "—"
    v = float(value)
    if kind == "x":
        return f"{v:.1f}x"
    if kind == "days":
        return f"{v:,.1f} days"
    if kind == "pct":
        return pct(v)
    if kind == "pts":
        return f"{v:.1f} pts"
    if kind == "lines":
        return f"{int(v):,} lines"
    if kind == "money":
        return money(v)
    if kind == "count":
        return count(v)
    return f"{v:,.0f}"
