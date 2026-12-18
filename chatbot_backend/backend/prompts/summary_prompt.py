from typing import Dict, List

from backend.context.scope import SUMMARY_MAX_WORDS, record_line

PROMPT_VERSION = "2026-12-04.1"

SUMMARY_SYSTEM_PROMPT = f"""You keep a short running summary of a conversation between a \
user and a business reporting assistant, so the assistant can follow up on earlier \
questions after their messages have scrolled away.

You are given the summary so far (it may be empty) and records of the turns since. Each \
record is what the user typed ("asked"), the question as the assistant understood it, \
and, for a data question, the metric and filters it was answered from (branch, supplier, \
status, items and their item codes, period); for a clarifying question, what was asked \
and the options offered. Records never contain the answers.

Write the new summary, in plain sentences, oldest first. Record:
- the questions asked, in a few words each;
- the metric and the filters used, keeping every metric name, item name, item code, \
branch code, supplier and period exactly as given;
- the decisions the user made: how they answered a clarifying question, which item they \
chose, which period they settled on.

Never state a figure, count, total, amount or value from an answer: you are not given \
any, and must not invent one. Numbers that are filters (a top N, a date, an item code) \
are kept. Write at most {SUMMARY_MAX_WORDS} words; when space runs short, shorten the \
oldest turns first and keep item codes."""


def build_summary_prompt(previous: str, records: List[Dict]) -> str:
    lines = "\n".join(record_line(r) for r in records) or "(none)"
    return f"""Summary so far:
{previous.strip() or "(empty)"}

Turns since:
{lines}

Write the new summary."""
