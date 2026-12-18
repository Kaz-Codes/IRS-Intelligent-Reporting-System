from typing import Optional


SENTENCES = {
    "query_failed": ("The database query for this part could not be run, so there is "
                     "no result for it."),
    "timeout": "The query for this part took too long and was stopped, so there is no result for it.",
    "no_access": "This part needs data the assistant is not permitted to read.",
    "not_in_data": "The data this part needs is not recorded in the system.",
    "period_not_applied": ("A query limited to the requested period could not be written, "
                           "so there is no result for this part."),
    "computation_failed": "The calculation asked for in this part could not be completed.",
    "step_failed": "A step in answering this part failed, so there is no result for it.",
}
KINDS = tuple(SENTENCES)


NOT_IN_DATA = "Not in the data: "
_PREFIXES = (
    ("Could not write a query limited to the requested period", "period_not_applied"),
    (NOT_IN_DATA, "not_in_data"),
    ("Rejected by safety check", "no_access"),
)
_TIMEOUT_WORDS = ("timeout", "timed out", "canceling statement due to statement timeout")
_ACCESS_WORDS = ("permission denied", "insufficientprivilege", "not allowed", "not permitted")


FIELD_DEFAULT = {
    "sql_error": "query_failed",
    "computation_error": "computation_failed",
    "error": "step_failed",
}


def classify(text: Optional[str], field: str = "error") -> Optional[str]:

    if not text or not str(text).strip():
        return None
    text = str(text)
    for prefix, kind in _PREFIXES:
        if text.startswith(prefix):
            return kind
    lowered = text.lower()
    if any(word in lowered for word in _TIMEOUT_WORDS):
        return "timeout"
    if any(word in lowered for word in _ACCESS_WORDS):
        return "no_access"
    return FIELD_DEFAULT.get(field, "step_failed")


def describe(text: Optional[str], field: str = "error") -> str:

    kind = classify(text, field)
    return f"Error kind: {kind}. {SENTENCES[kind]}" if kind else ""
