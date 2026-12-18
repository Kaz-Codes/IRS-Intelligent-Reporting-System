import json
import logging
import time

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.constants import TAG_NOSTREAM

from backend.answer import figures
from backend.answer import reply as reply_mod
from backend.answer import verify
from backend.answer.figures import Reply
from backend.config import (
    EFFORT_ANSWER,
    LLM_MAX_RETRIES_ANSWER,
    LLM_TIMEOUT_ANSWER_S,
    get_llm,
    structured_llm,
)
from backend.context import profile
from backend.database import preferences as preference_store
from backend.database import traces
from backend.prompts.response_prompt import (
    CITED_REPLY_RULES,
    DOCS_ANSWER_RULES,
    RESPONSE_SYSTEM_PROMPT,
    build_response_prompt,
)

log = logging.getLogger(__name__)


AD_HOC_NOTE = ("_Answered with an ad hoc query: no catalogue metric covers this "
               "question yet._")

FALLBACK_REPLY = (
    "Sorry, I could not put together an answer for that just now. "
    "Please try rephrasing the question."
)


def _extract_text(message) -> str:


    text = getattr(message, "text", None)
    if isinstance(text, str):
        if text.strip():
            return text.strip()
    elif callable(text):  
        value = text()
        if isinstance(value, str) and value.strip():
            return value.strip()

    content = message.content
    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        parts = [
            block.get("text", "")
            for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        ]
        return "\n".join(part for part in parts if part).strip()

    return ""


def _preferences_for(state: dict) -> list:


    user_id = state.get("user_id")
    if user_id is None:
        return []
    try:
        return preference_store.list_for(user_id)
    except Exception as exc:
        
        log.warning("preferences not read for user %s (%s)", user_id, type(exc).__name__)
        return []


def _answered_ad_hoc(state: dict) -> bool:

    if state.get("route") != "data":
        return False
    parts = state.get("subtask_results") or [state]
    return any(p.get("sql") and (p.get("scope") or {}).get("metric") == "ad_hoc"
               and not p.get("sql_error") for p in parts)


def response_agent(state: dict) -> dict:
    route = state.get("route")


    if route == "clarify" and state.get("clarification_question"):
        reply = state["clarification_question"]
        return {"final_response": reply, "messages": [AIMessage(content=reply)]}

    
    if route == "teach" and state.get("taught_confirmation"):
        reply = state["taught_confirmation"]
        return {"final_response": reply, "messages": [AIMessage(content=reply)]}

    
    if route == "preference" and state.get("preference_reply"):
        reply = state["preference_reply"]
        return {"final_response": reply, "messages": [AIMessage(content=reply)]}

    if route == "data":
        return _answer_with_declines(state)

    try:
        response = get_llm().invoke(
            [
                SystemMessage(content=profile.system_prompt(
                    RESPONSE_SYSTEM_PROMPT + "\n\n" + DOCS_ANSWER_RULES, state, glossary=True,
                    preferences=_preferences_for(state),
                )),
                HumanMessage(content=build_response_prompt(state)),
            ]
        )
        reply = _extract_text(response) or FALLBACK_REPLY
    except Exception as exc:
        reply = FALLBACK_REPLY
        return {
            "final_response": reply,
            "error": f"Response generation failed: {exc}",
            "messages": [AIMessage(content=reply)],
        }

    suffix = "\n\n" + AD_HOC_NOTE if reply != FALLBACK_REPLY and _answered_ad_hoc(state) else ""
    reply += suffix
    return {"final_response": reply, "reply_suffix": suffix,
            "messages": [AIMessage(content=reply)]}


WRITING_LABEL = "Writing the answer…"
CHECKING_LABEL = "Checking figures…"


def _status(label: str) -> None:

    try:
        from langgraph.config import get_stream_writer

        get_stream_writer()({"status": label})
    except Exception:
        pass


def answer_sources(state: dict):

    return verify.parts_from_state(state)


def _question(state: dict) -> str:
    return state.get("turn_query") or state.get("rewritten_query") or state.get("user_query", "")


def _write(messages: list):


    writer = structured_llm(Reply, EFFORT_ANSWER, timeout=LLM_TIMEOUT_ANSWER_S,
                            max_retries=LLM_MAX_RETRIES_ANSWER)
    return writer.invoke(messages, config={"tags": [TAG_NOSTREAM]})


def _answer_with_declines(state: dict) -> dict:


    results = state.get("subtask_results") or []
    lines = list(dict.fromkeys(p["permission_denied"] for p in results
                               if p.get("permission_denied")))
    if not lines:
        return _data_answer(state)
    declined = "\n\n".join(lines)
    allowed = [p for p in results if not p.get("permission_denied")]
    if not allowed:
        return {"final_response": declined, "reply_suffix": "",
                "messages": [AIMessage(content=declined)]}
    
    
    narrowed = {**state, **(allowed[0] if len(allowed) == 1 else {}), "subtask_results": allowed}
    out = _data_answer(narrowed)
    reply = f"{out['final_response']}\n\n{declined}"
    return {**out, "final_response": reply, "messages": [AIMessage(content=reply)]}


def _data_answer(state: dict) -> dict:
    preferences = _preferences_for(state)
    parts = answer_sources(state)
    question = _question(state)
    check_args = {"window": state.get("period"), "today": state.get("turn_date")}
    messages = [
        SystemMessage(content=profile.system_prompt(
            RESPONSE_SYSTEM_PROMPT + "\n\n" + CITED_REPLY_RULES, state, glossary=True,
            preferences=preferences)),
        HumanMessage(content=build_response_prompt(state) + "\n\n" + figures.names_text(parts)),
    ]
    shown, outcome, failures, attempts = None, "templated", [], 0
    checking = 0.0
    _status(WRITING_LABEL)
    for attempt in (1, 2):
        try:
            candidate = _write(messages)
        except Exception as exc:
            
            log.warning("answer writer call failed (%s)", type(exc).__name__)
            failures.append("writer_failed")
            break
        attempts += 1
        _status(CHECKING_LABEL)
        started = time.perf_counter()
        rendered, result = figures.check(candidate, parts, question, preferences, **check_args)
        checking += time.perf_counter() - started
        if result.ok:
            shown, outcome = rendered, ("pass" if attempt == 1 else "regenerated")
            break
        failures.extend(k for k in result.kinds if k not in failures)
        messages = [*messages,
                    AIMessage(content=json.dumps(candidate.model_dump(), ensure_ascii=False)),
                    HumanMessage(content=verify.feedback(result))]
    if shown is None:
        shown = reply_mod.template(parts)
        log.warning("answer templated after %s writer attempt(s); failures: %s",
                    attempts, ", ".join(failures) or "none")
    check = {"outcome": outcome, "failures": failures, "attempts": attempts,
             "verify_ms": int(round(checking * 1000))}
    traces.record_step("verify", check)

    reply = reply_mod.render(shown, charts=any(p.charts for p in parts))
    suffix = "\n\n" + AD_HOC_NOTE if _answered_ad_hoc(state) else ""
    reply += suffix
    return {"final_response": reply, "reply_suffix": suffix, "answer_check": check,
            "answer_reply": shown, "messages": [AIMessage(content=reply)]}
