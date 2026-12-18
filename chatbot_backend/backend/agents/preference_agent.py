import logging
import uuid
from typing import Any, Dict, Optional, Tuple

from backend.context import preferences as rules
from backend.database import preferences as store

log = logging.getLogger(__name__)


def remember(user_id: Optional[int], category: str, text: str
             ) -> Tuple[str, str, Optional[Dict[str, Any]]]:

    if user_id is None:
        return "anonymous", rules.anonymous(), None
    try:
        result = store.add(user_id, category, text)
    except store.PreferenceLimitReached:
        return "limit", rules.limit_reached(), None
    except store.InvalidPreference:
        return "declined", rules.declined(text), None
    except Exception as exc:
        
        log.warning("preference not saved for user %s (%s)", user_id, type(exc).__name__)
        return "failed", rules.unavailable(), None
    if result.outcome == "duplicate":
        return "duplicate", rules.duplicate(result.row["text"]), result.row
    return "saved", rules.saved(result.row["text"]), result.row


def _done(outcome: str, reply: str, proposal: Optional[Dict[str, Any]] = None,
          pending: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {
        "preference_outcome": outcome,
        "preference_reply": reply,
        "preference_proposal": proposal or {},
        "pending_preference": pending or {},
    }


def preference_agent(state: dict) -> dict:
    request = state.get("preference_request") or {}
    action = request.get("action", "save")
    user_id = state.get("user_id")

    if action == "dismiss":
        return _done("dismissed", rules.dismissed())

    if action == "confirm":
        pending = state.get("pending_preference") or {}
        if not pending:
            return _done("unclear", rules.unclear())
        outcome, reply, _ = remember(user_id, pending.get("category", ""), pending.get("text", ""))
        return _done(outcome, reply)

    if action == "list":
        if user_id is None:
            return _done("anonymous", rules.anonymous())
        try:
            saved = store.list_for(user_id)
        except Exception as exc:
            log.warning("preferences not read for user %s (%s)", user_id, type(exc).__name__)
            return _done("failed", rules.unavailable())
        return _done("listed", rules.listing(saved))


    category = (request.get("category") or "").strip()
    text = rules.normalise_text(request.get("text") or "")
    if category not in rules.CATEGORIES:
        return _done("declined", rules.declined(text))
    if not text:
        return _done("unclear", rules.unclear())
    if len(text) > rules.MAX_TEXT_CHARS:
        return _done("too_long", rules.too_long())
    if user_id is None:
        return _done("anonymous", rules.anonymous())

    if rules.is_explicit(state.get("user_query", "")):
        outcome, reply, _ = remember(user_id, category, text)
        return _done(outcome, reply)

    proposal = {"id": uuid.uuid4().hex, "category": category, "text": text}
    return _done("proposed", rules.ask(text), proposal=proposal, pending=dict(proposal))
