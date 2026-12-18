from sqlalchemy import and_, or_


BLANK = "(Blanks)"


def in_with_blank(column, values):

    real = [v for v in values if v != BLANK]
    parts = []
    if real:
        parts.append(column.in_(real))
    if BLANK in values:
        parts.append(column.is_(None))
    return or_(*parts) if parts else None


def flag(column, values, labels):


    wanted = {labels[v] for v in values if v in labels}
    if not wanted or len(wanted) == len(set(labels.values())):
        return None
    return column.in_(list(wanted))


def between(expr, low, high):

    parts = []
    if low is not None:
        parts.append(expr >= low)
    if high is not None:
        parts.append(expr <= high)
    return and_(*parts) if parts else None
