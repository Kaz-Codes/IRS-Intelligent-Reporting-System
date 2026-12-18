import hashlib
import logging
from datetime import date
from pathlib import Path
from typing import Iterable, Mapping, Optional

from backend.context import clock, glossary
from backend.context import preferences as user_preferences
from backend.context.user import UserContext  # noqa: F401  (re-exported)

PROFILE_PATH = Path(__file__).with_name("company_profile.md")
MAX_PROFILE_WORDS = 700

log = logging.getLogger(__name__)


class ProfileError(RuntimeError):
    pass


def load_profile(path: Path = PROFILE_PATH) -> str:

    if not path.is_file():
        raise ProfileError(
            f"The company profile is missing: {path}. It ships with the code; "
            "restore it from the repository."
        )
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise ProfileError(f"The company profile is empty: {path}.")
    words = len(text.split())
    if words > MAX_PROFILE_WORDS:
        raise ProfileError(
            f"The company profile is {words} words, over the limit of "
            f"{MAX_PROFILE_WORDS}: {path}. Shorten it; it is sent with every call."
        )
    return text


def profile_version(text: str) -> str:

    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


PROFILE_TEXT = load_profile()
PROFILE_VERSION = profile_version(PROFILE_TEXT)
log.info("company profile loaded, version %s", PROFILE_VERSION)


def user_line(user: Optional[UserContext]) -> str:

    if user is None:
        return ""
    parts = []
    if user.display_name:
        parts.append(user.display_name)
    if user.user_id is not None:
        parts.append(f"user id {user.user_id}")
    if user.role:
        parts.append(f"role {user.role}")
    if user.modules:
        parts.append("may see " + ", ".join(user.modules))
    return f"Signed-in user: {'; '.join(parts)}." if parts else ""


def stable_prefix(with_glossary: bool = False) -> str:

    if with_glossary:
        return f"{PROFILE_TEXT}\n\n{glossary.company_text()}"
    return PROFILE_TEXT


def turn_context(user: Optional[UserContext], on: date, with_glossary: bool = False,
                 preferences: Optional[Iterable[Mapping]] = None) -> str:


    taught = glossary.user_text(user.user_id) if (with_glossary and user) else ""
    prefs = user_preferences.prompt_block(preferences or ())
    blocks = (clock.date_block(on), user_line(user), prefs, taught)
    return "\n\n".join(block for block in blocks if block)


def user_from_state(state: dict) -> Optional[UserContext]:


    user_id = state.get("user_id")
    return UserContext(user_id=user_id) if user_id is not None else None


def turn_date(state: dict) -> date:

    value = state.get("turn_date")
    return date.fromisoformat(value) if value else clock.today()


def system_prompt(body: str, state: dict, glossary: bool = False,
                  preferences: Optional[Iterable[Mapping]] = None) -> str:


    return "\n\n".join([
        stable_prefix(with_glossary=glossary),
        body,
        turn_context(user_from_state(state), turn_date(state), with_glossary=glossary,
                     preferences=preferences),
    ])
