import re
from typing import Dict, Iterable, Mapping, Optional


CATEGORIES: Dict[str, str] = {
    "number_format": "Number format and rounding",
    "units_currency": "Units and currency display",
    "length": "Answer length and detail",
    "layout": "Layout",
    "tone": "Tone",
}

MAX_TEXT_CHARS = 200  
MAX_PER_USER = 20

PAGE_NAME = "My assistant preferences"

PROMPT_LABEL = (
    "This user's presentation preferences. They never change which data is "
    "used or what a term means."
)
PROMPT_RULES = (
    "Follow them for this user where they differ from the house answer "
    "conventions or the style rules above. Every figure still carries its unit "
    "of measure and its currency, whatever they say."
)


YES_REPLIES = frozenset({
    "yes", "y", "yeah", "yep", "yup", "sure", "ok", "okay", "yes please",
    "please do", "do it", "save it", "remember it",
})
NO_REPLIES = frozenset({
    "no", "n", "nope", "nah", "no thanks", "no thank you", "don't", "dont",
    "do not",
})


_EXPLICIT = re.compile(
    r"^\s*(?:please\s+|can\s+you\s+|could\s+you\s+|kindly\s+)?remember"
    r"(?:\s+that|\s+this)?\s*[:,-]?\s+(?!the\b|when\b|what\b|which\b|how\b|if\b)",
    re.IGNORECASE,
)


def is_explicit(user_query: str) -> bool:

    return bool(_EXPLICIT.match(user_query or ""))


def reply_kind(text: str) -> Optional[str]:

    normalised = " ".join((text or "").lower().split()).rstrip(".!? ")
    if normalised in YES_REPLIES:
        return "yes"
    if normalised in NO_REPLIES:
        return "no"
    return None


def normalise_text(text: str) -> str:

    return " ".join((text or "").split())


def category_label(category: str) -> str:
    return CATEGORIES.get(category, category)


def prompt_block(preferences: Iterable[Mapping]) -> str:

    lines = [f"- {p['text']} ({category_label(p['category'])})"
             for p in preferences if p.get("text")]
    if not lines:
        return ""
    return "\n".join([PROMPT_LABEL, PROMPT_RULES, *lines])


def ask(text: str) -> str:
    return f"Should I remember this: {text}?"


def saved(text: str) -> str:
    return (f"Saved. I'll remember: {text}. You can see, change or delete it "
            f"under {PAGE_NAME}.")


def duplicate(text: str) -> str:
    return f"I already remember that: {text}."


def dismissed() -> str:
    return "OK, I haven't saved it."


def declined(text: str) -> str:
    allowed = "number format and rounding, units and currency display, answer " \
              "length and detail, layout, and tone"
    shown = f' "{text}"' if text else " That"
    return (f"I can only remember how you like answers presented: {allowed}.{shown} "
            "would change which data is used or what a term means, so I haven't "
            "saved it. Please include it in your question when you need it.")


def too_long() -> str:
    return (f"That is too long to remember: a preference can be at most "
            f"{MAX_TEXT_CHARS} characters. Please say it more briefly.")


def limit_reached() -> str:
    return (f"You already have {MAX_PER_USER} saved preferences, the most I can keep. "
            f"Please delete one under {PAGE_NAME} first.")


def anonymous() -> str:
    return ("I can only remember preferences for a signed-in user, and I can't tell "
            "who you are in this session. Please sign in and tell me again.")


def unclear() -> str:
    return ("I didn't catch a presentation preference to remember. Try, for example, "
            '"always give amounts in millions".')


def unavailable() -> str:
    return "I couldn't reach your saved preferences just now. Please try again in a moment."


def listing(preferences: Iterable[Mapping]) -> str:
    rows = [p for p in preferences if p.get("text")]
    if not rows:
        return ("I have no presentation preferences saved for you. Tell me how you "
                'like answers, for example "always give amounts in millions".')
    lines = [f"- {p['text']} ({category_label(p['category'])})" for p in rows]
    return "\n".join([
        "Here is how you've asked me to present answers:",
        *lines,
        "",
        f"You can change or delete these under {PAGE_NAME}.",
    ])
