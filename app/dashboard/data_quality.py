INFO = "info"
WARNING = "warning"
SEVERE = "severe"


def _severity(pct):
    if pct >= 100:
        return None
    if pct >= 90:
        return INFO
    if pct >= 50:
        return WARNING
    return SEVERE


def coverage_note(covered, total, subject, column, effect=None):


    if not total or covered >= total:
        return None

    pct = covered / total * 100
    missing = total - covered

    message = (
        f"{covered:,} of {total:,} {subject} ({pct:.1f}%) have {column}"
        f" — {missing:,} cannot be counted here."
    )
    if effect:
        message = f"{message} {effect}"

    return {
        "severity": _severity(pct),
        "message": message,
        "covered": covered,
        "total": total,
        "pct": round(pct, 1),
        "subject": subject,
        "column": column,
    }


def note(severity, message):

    return {
        "severity": severity,
        "message": message,
        "covered": None,
        "total": None,
        "pct": None,
        "subject": None,
        "column": None,
    }


def collect(*notes):


    order = {SEVERE: 0, WARNING: 1, INFO: 2}
    real = [n for n in notes if n]
    real.sort(key=lambda n: order.get(n["severity"], 3))
    return real
