from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Literal, Optional, Tuple
from zoneinfo import ZoneInfo

from backend import config

PERIODS = (
    "today",
    "this_month",
    "last_month",
    "this_quarter",
    "last_quarter",
    "this_fiscal_quarter",
    "last_fiscal_quarter",
    "this_fy",
    "last_fy",
    "this_calendar_year",
    "last_calendar_year",
    "last_3_months",
    "last_12_months",
    "all_time",
    "custom",
)
Period = Literal[PERIODS]


def today(now: Optional[datetime] = None) -> date:

    if now is None:
        now = datetime.now(timezone.utc)
    elif now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    return now.astimezone(ZoneInfo(config.COMPANY_TIMEZONE)).date()


def _add_months(d: date, months: int) -> date:

    index = d.year * 12 + (d.month - 1) + months
    return date(index // 12, index % 12 + 1, 1)


def _month_start(d: date) -> date:
    return d.replace(day=1)


def calendar_quarter(d: date) -> int:
    return (d.month - 1) // 3 + 1


def calendar_quarter_start(d: date) -> date:
    return date(d.year, 3 * (calendar_quarter(d) - 1) + 1, 1)


def fiscal_year_start(d: date) -> date:
    start_month = config.FISCAL_YEAR_START_MONTH
    year = d.year if d.month >= start_month else d.year - 1
    return date(year, start_month, 1)


def fiscal_year_label(d: date) -> str:

    start = fiscal_year_start(d)
    if start.month == 1:
        return f"FY {start.year}"
    return f"FY {start.year}-{(start.year + 1) % 100:02d}"


def fiscal_quarter(d: date) -> int:
    return (d.month - config.FISCAL_YEAR_START_MONTH) % 12 // 3 + 1


def fiscal_quarter_start(d: date) -> date:
    return _add_months(fiscal_year_start(d), 3 * (fiscal_quarter(d) - 1))


def _long(d: date) -> str:
    return f"{d.day} {d:%B %Y}"


def _short(d: date) -> str:
    return f"{d.day} {d:%b %Y}"


def date_block(on: Optional[date] = None) -> str:

    d = on or today()
    q_start = calendar_quarter_start(d)
    q_end = _add_months(q_start, 3) - timedelta(days=1)
    fy_start = fiscal_year_start(d)
    fy_end = _add_months(fy_start, 12) - timedelta(days=1)
    fq_start = fiscal_quarter_start(d)
    fq_end = _add_months(fq_start, 3) - timedelta(days=1)
    return "\n".join([
        f"Today is {d:%A} {_long(d)} (company time zone {config.COMPANY_TIMEZONE}).",
        f"Current month: {d:%B %Y}.",
        f"Calendar year: {d.year}. Calendar quarter: Q{calendar_quarter(d)} {d.year}, "
        f"{_long(q_start)} to {_long(q_end)}.",
        f"Fiscal (use only if asked): {fiscal_year_label(d)}, {_long(fy_start)} to "
        f"{_long(fy_end)}; fiscal Q{fiscal_quarter(d)}, {_long(fq_start)} to {_long(fq_end)}.",
    ])


@dataclass(frozen=True)
class Window:


    token: str
    start: Optional[date]
    end: Optional[date]

    @property
    def is_bounded(self) -> bool:
        return self.start is not None and self.end is not None

    def sql_bounds(self) -> Tuple[str, str]:

        return self.start.isoformat(), (self.end + timedelta(days=1)).isoformat()

    def label(self) -> str:
        return f"{_short(self.start)} to {_short(self.end)}" if self.is_bounded else "all dates"

    def as_dict(self) -> dict:

        return {
            "token": self.token,
            "start": self.start.isoformat() if self.start else None,
            "end": self.end.isoformat() if self.end else None,
        }

    @classmethod
    def from_dict(cls, data: Optional[dict]) -> Optional["Window"]:
        if not data or not data.get("token"):
            return None
        start, end = data.get("start"), data.get("end")
        return cls(
            data["token"],
            date.fromisoformat(start) if start else None,
            date.fromisoformat(end) if end else None,
        )


def resolve(period: str, start: Optional[date], end: Optional[date], today: date) -> Window:


    t = today
    month = _month_start(t)
    quarter = calendar_quarter_start(t)
    fiscal_q = fiscal_quarter_start(t)
    fy = fiscal_year_start(t)
    day = timedelta(days=1)

    if period == "today":
        return Window(period, t, t)
    if period == "this_month":
        return Window(period, month, t)
    if period == "last_month":
        return Window(period, _add_months(month, -1), month - day)
    if period == "this_quarter":
        return Window(period, quarter, t)
    if period == "last_quarter":
        return Window(period, _add_months(quarter, -3), quarter - day)
    if period == "this_fiscal_quarter":
        return Window(period, fiscal_q, t)
    if period == "last_fiscal_quarter":
        return Window(period, _add_months(fiscal_q, -3), fiscal_q - day)
    if period == "this_fy":
        return Window(period, fy, t)
    if period == "last_fy":
        return Window(period, _add_months(fy, -12), fy - day)
    if period == "this_calendar_year":
        return Window(period, date(t.year, 1, 1), t)
    if period == "last_calendar_year":
        return Window(period, date(t.year - 1, 1, 1), date(t.year - 1, 12, 31))
    if period == "last_3_months":
        return Window(period, _add_months(month, -3), month - day)
    if period == "last_12_months":
        return Window(period, _add_months(month, -12), month - day)
    if period == "all_time":
        return Window(period, None, None)
    if period == "custom":
        if start is None or end is None:
            raise ValueError("a custom period needs both a start and an end date")
        if start > end:
            raise ValueError(f"custom period starts {start} after it ends {end}")
        return Window(period, start, end)
    raise ValueError(f"unknown period {period!r}")
