import asyncio
import json
import logging
import re
import secrets
import uuid
from typing import Any, AsyncIterator, Callable, Dict, List, Literal, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessageChunk, HumanMessage
from pydantic import BaseModel, Field, StrictBool, StrictInt, field_validator

from backend.context.user import UserContext
from backend.graph import memory
from backend.api.identity import require_user
from backend.context import permissions

logger = logging.getLogger(__name__)


_TIMEOUT_MESSAGE = (
    "That took longer than expected to answer - this sometimes happens "
    "during busy periods. Please try asking again."
)
_GENERAL_MESSAGE = (
    "Something went wrong while answering that. Please try rephrasing the "
    "question, or ask again in a moment."
)


def _reference() -> str:

    return secrets.token_hex(4)


def _is_timeout(failure: Any) -> bool:

    if isinstance(failure, BaseException):
        if isinstance(failure, TimeoutError):
            return True
        failure = type(failure).__name__
    text = str(failure).lower()
    return "timed out" in text or "timeout" in text


def _user_facing_error(reference: str, failure: Any) -> str:


    message = _TIMEOUT_MESSAGE if _is_timeout(failure) else _GENERAL_MESSAGE
    return f"{message} Reference: {reference}."


def _report_failure(thread_id: str, what: str, exc: BaseException) -> str:


    reference = _reference()
    logger.exception("[ref %s] thread %s: %s", reference, thread_id, what)
    return _user_facing_error(reference, exc)


def _report_turn_error(thread_id: str, raw: str) -> str:


    if not raw:
        return ""
    reference = _reference()
    logger.warning(
        "[ref %s] thread %s: turn completed with error: %s", reference, thread_id, raw
    )
    return _user_facing_error(reference, raw)


from backend.agents.preference_agent import remember as remember_preference
from backend.context import preferences as preference_rules
from backend.database import chat_log, checkpoints, conversation_store, feedback
from backend.database import preferences as preference_store
from backend.graph.workflow import build_graph
from backend.tools.postgres_tools import ping

router = APIRouter()


_NODE_LABELS = {
    "plan": "Understanding your question…",
    "dispatch_subtask": "Planning the next part…",
    "resolve_item": "Checking which item you mean…",
    "context": "Looking up business terms…",
    "knowledge": "Working out what that means…",
    "generate_sql": "Writing the query…",
    "execute_sql": "Querying the database…",
    "analyze": "Analysing the results…",
    "forecast": "Running the forecast…",
    "compute": "Running calculations…",
    "collect_subtask_result": "Recording that part…",
    "retrieve_docs": "Searching documents…",
    "learn": "Remembering that…",
    "preference": "Checking your preferences…",
    "respond": "Writing the answer…",
}


_graph = None


async def start_memory() -> None:

    global _graph
    _graph = build_graph(checkpointer=await memory.get_checkpointer())


async def stop_memory() -> None:
    global _graph
    _graph = None
    await memory.close_checkpointer()


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, description="The user's question.")
    thread_id: Optional[str] = Field(
        default=None,
        description="Conversation id. Omit to start a new conversation.",
    )


def _new_turn() -> str:

    return uuid.uuid4().hex


DURABILITY = "exit"


def _graph_config(thread_id: str, turn_id: str) -> Dict[str, Any]:
    
    
    return {"configurable": {"thread_id": thread_id}, "metadata": {"turn_id": turn_id}}


class ResultSet(BaseModel):


    part: int
    label: str = ""
    columns: List[str] = []
    rows: List[Dict[str, Any]] = []
    row_count: int = 0
    truncated: bool = False
    charts: List[Dict[str, Any]] = []
    scope: Dict[str, Any] = {}
    status: Literal["ok", "empty", "error"] = "ok"
    error: Optional[str] = None


class ChatResponse(BaseModel):
    thread_id: str
    
    turn_id: str = ""
    answer: str
    route: str = ""
    intent: str = ""
    domain: str = ""
    
    
    clarification_options: List[str] = []
    
    
    columns: List[str] = []
    rows: List[Dict[str, Any]] = []
    row_count: int = 0
    
    
    charts: List[Dict[str, Any]] = []
    
    sql: str = ""
    tables_used: List[str] = []
    knowledge_inferred: bool = False
    analysis_type: str = ""
    forecast: Optional[Dict[str, Any]] = None
    forecast_skipped_reason: str = ""


    reorder: Optional[Dict[str, Any]] = None
    
    computation_code: str = ""
    computation_explanation: str = ""
    computation_result: Any = None
    
    
    preference_proposal: Optional[Dict[str, Any]] = None
    error: str = ""


    results: List[ResultSet] = []


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest, http_request: Request) -> ChatResponse:
    thread_id = request.thread_id or str(uuid.uuid4())
    user = require_user(http_request)
    user_id = user.user_id


    owner = chat_log.thread_owner(thread_id)
    if owner is not None and user_id is not None and owner != user_id:
        raise HTTPException(status_code=403, detail="That conversation belongs to another user.")

    turn_id = _new_turn()
    try:
        result = _graph.invoke(
            {
                "user_query": request.message,
                
                "user_id": user_id,
                
                "user": permissions.to_state(user),
                "messages": [HumanMessage(content=request.message)],
                
                
                "sql_attempts": 0,
                "sql_error": "",
                "error": "",
            },
            config=_graph_config(thread_id, turn_id),
            durability=DURABILITY,
        )
    except Exception as exc:
        message = _report_failure(thread_id, "chat graph invocation failed", exc)
        raise HTTPException(status_code=500, detail=message) from exc

    try:
        _maybe_persist_learned(result)
        _maybe_cache_query(result)
        response = _build_response(thread_id, result, turn_id)
        chat_log.log_turn(
            thread_id=thread_id,
            user_id=user_id,
            question=request.message,
            answer=response.answer,
            route=result.get("route", ""),
            sql_text=result.get("sql", ""),
            row_count=result.get("row_count"),
            meta={"intent": result.get("intent", ""), "domain": result.get("domain", ""),
                  "turn_id": turn_id},
        )
        
        
        conversation_store.append_turn(
            thread_id, user_id, request.message, response.model_dump()
        )
    except Exception as exc:
        message = _report_failure(thread_id, "chat result handling failed", exc)
        raise HTTPException(status_code=500, detail=message) from exc
    return response


CLIENT_SCOPE_FIELDS = ("metric", "definition", "grain", "unit", "parameters", "period",
                       "row_count", "rows_omitted", "more_rows", "totals", "breakdown", "notes")


def client_scope(scope: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in (scope or {}).items() if k in CLIENT_SCOPE_FIELDS}


def _result_sets(result: Dict[str, Any], report: Callable[[str], str]) -> List[ResultSet]:

    sets = []
    for index, part in enumerate(result.get("subtask_results") or [], start=1):
        rows = part.get("retrieved_data") or []
        raw_error = part.get("error") or part.get("sql_error") or ""
        denied = part.get("permission_denied") or ""
        if denied:
            
            sets.append(ResultSet(part=index, label=part.get("description") or "",
                                  scope=client_scope(part.get("scope")), status="error",
                                  error=denied))
            continue
        if raw_error:
            status = "error"
        elif not rows and not part.get("row_count"):
            status = "empty"
        else:
            status = "ok"
        sets.append(ResultSet(
            part=index,
            label=part.get("description") or "",
            columns=part.get("columns") or [],
            rows=rows,
            row_count=part.get("row_count") or 0,
            truncated=bool(part.get("truncated")),
            charts=part.get("charts") or [],
            scope=client_scope(part.get("scope")),
            status=status,
            error=report(raw_error) if raw_error else None,
        ))
    return sets


def _build_response(thread_id: str, result: Dict[str, Any], turn_id: str = "") -> ChatResponse:

    
    reported: Dict[str, str] = {}

    def report(raw: str) -> str:
        if raw and raw not in reported:
            reported[raw] = _report_turn_error(thread_id, raw)
        return reported.get(raw, "")

    return ChatResponse(
        thread_id=thread_id,
        turn_id=turn_id,
        answer=result.get("final_response", ""),
        route=result.get("route", ""),
        intent=result.get("intent", ""),
        domain=result.get("domain", ""),
        clarification_options=result.get("clarification_options", []),
        columns=result.get("columns", []),
        rows=result.get("retrieved_data", []),
        row_count=result.get("row_count", 0),
        charts=result.get("charts", []),
        sql=result.get("sql", ""),
        tables_used=result.get("tables_used", []),
        knowledge_inferred=result.get("knowledge_inferred", False),
        analysis_type=result.get("analysis_type", ""),
        forecast=result.get("forecast_result"),
        forecast_skipped_reason=result.get("forecast_skipped_reason", ""),
        reorder=result.get("reorder_result") or None,
        computation_code=result.get("computation_code", ""),
        computation_explanation=result.get("computation_explanation", ""),
        computation_result=result.get("computation_result"),
        preference_proposal=result.get("preference_proposal") or None,
        error=report(result.get("error", "")),
        results=_result_sets(result, report),
    )


def _chunk_text(message) -> str:


    content = getattr(message, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            block.get("text", "")
            for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        )
    return ""


def _chunks(text: str, words: int = 6):

    pieces = re.findall(r"\S+\s*|\s+", text or "")
    for i in range(0, len(pieces), words):
        yield "".join(pieces[i:i + words])


def _sse(payload: Dict[str, Any]) -> str:

    return f"data: {json.dumps(payload, ensure_ascii=False, default=str)}\n\n"


async def _event_stream(
    request: ChatRequest, thread_id: str, user: UserContext
) -> AsyncIterator[str]:


    user_id = user.user_id
    turn_id = _new_turn()
    config = _graph_config(thread_id, turn_id)
    yield _sse({"type": "start", "thread_id": thread_id})


    yield _sse({"type": "status", "node": "plan", "label": _NODE_LABELS["plan"]})


    await asyncio.sleep(0)

    streamed_any_token = False
    
    
    sent_checked = False
    route = ""
    
    
    final: Dict[str, Any] = {}
    try:
        async for mode, chunk in _graph.astream(
            {
                "user_query": request.message,
                
                "user_id": user_id,
                
                "user": permissions.to_state(user),
                "messages": [HumanMessage(content=request.message)],
                "sql_attempts": 0,
                "sql_error": "",
                "error": "",
            },
            config=config,
            stream_mode=["updates", "messages", "values", "custom"],
            durability=DURABILITY,
        ):
            if mode == "values":
                final = chunk or {}
            elif mode == "custom":
                label = (chunk or {}).get("status") if isinstance(chunk, dict) else None
                if label:
                    yield _sse({"type": "status", "node": "respond", "label": label})
                    await asyncio.sleep(0)
            elif mode == "updates":
                for node, update in (chunk or {}).items():
                    if isinstance(update, dict) and update.get("route"):
                        route = update["route"]
                    if node == "respond" and isinstance(update, dict) and update.get("answer_check"):
                        for text in _chunks(update.get("final_response", "")):
                            streamed_any_token = True
                            yield _sse({"type": "token", "text": text})
                            await asyncio.sleep(0)
                        sent_checked = True
                        continue
                    if node == "plan":
                        continue  
                    label = _NODE_LABELS.get(node)
                    if label:
                        yield _sse({"type": "status", "node": node, "label": label})
            elif mode == "messages":
                message, meta = chunk
                
                
                if (meta or {}).get("langgraph_node") != "respond":
                    continue
                
                
                if route == "data":
                    continue


                if not isinstance(message, AIMessageChunk):
                    continue
                text = _chunk_text(message)
                if text:
                    streamed_any_token = True
                    yield _sse({"type": "token", "text": text})
    except Exception as exc:
        message = _report_failure(thread_id, "chat stream failed", exc)
        yield _sse({"type": "error", "message": message})
        return

    try:
        result = dict(final)

        _maybe_persist_learned(result)
        _maybe_cache_query(result)
        payload = _build_response(thread_id, result, turn_id).model_dump()
        
        
        payload["streamed"] = streamed_any_token
        
        
        suffix = (result or {}).get("reply_suffix") or ""
        if streamed_any_token and suffix and not sent_checked:
            yield _sse({"type": "token", "text": suffix})


        chat_log.log_turn(
            thread_id=thread_id,
            user_id=user_id,
            question=request.message,
            answer=payload.get("answer", ""),
            route=payload.get("route", ""),
            sql_text=(result or {}).get("sql", ""),
            row_count=payload.get("row_count"),
            meta={"intent": payload.get("intent", ""), "domain": payload.get("domain", ""),
                  "turn_id": turn_id},
        )

        conversation_store.append_turn(thread_id, user_id, request.message, payload)
    except Exception as exc:
        message = _report_failure(thread_id, "chat stream result handling failed", exc)
        yield _sse({"type": "error", "message": message})
        return


    if payload.get("preference_proposal"):
        yield _sse({"type": "preference_proposal", "proposal": payload["preference_proposal"]})
    yield _sse({"type": "done", **payload})


@router.post("/chat/stream")
async def chat_stream(request: ChatRequest, http_request: Request):


    thread_id = request.thread_id or str(uuid.uuid4())
    user = require_user(http_request)
    user_id = user.user_id


    owner = chat_log.thread_owner(thread_id)
    if owner is not None and user_id is not None and owner != user_id:
        raise HTTPException(status_code=403, detail="That conversation belongs to another user.")

    return StreamingResponse(
        _event_stream(request, thread_id, user),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            
            "X-Accel-Buffering": "no",
        },
    )


FEEDBACK_NOTE_MAX_CHARS = feedback.NOTE_MAX_CHARS
_NO_SUCH_ANSWER = "No such answer."


class FeedbackBody(BaseModel):
    thread_id: str = Field(min_length=1, max_length=200)
    turn_id: str = Field(min_length=1, max_length=64)
    
    rating: StrictInt
    note: Optional[str] = Field(default=None, max_length=FEEDBACK_NOTE_MAX_CHARS)

    @field_validator("rating")
    @classmethod
    def _plus_or_minus_one(cls, value: int) -> int:
        if value not in (1, -1):
            raise ValueError("rating must be 1 or -1")
        return value


@router.post("/chat/feedback")
def rate_answer(body: FeedbackBody, http_request: Request) -> Dict[str, Any]:


    user = require_user(http_request)
    user_id = user.user_id
    note = (body.note or "").strip() or None
    try:
        if not chat_log.answer_owned_by(body.thread_id, body.turn_id, user_id):
            raise HTTPException(status_code=404, detail=_NO_SUCH_ANSWER)
        feedback.rate(turn_id=body.turn_id, thread_id=body.thread_id, user_id=user_id,
                      rating=body.rating, note=note)
    except HTTPException:
        raise
    except Exception as exc:
        message = _report_failure(body.thread_id, "saving feedback failed", exc)
        raise HTTPException(status_code=500, detail=message) from exc
    return {"turn_id": body.turn_id, "rating": body.rating, "note": note}


PREFERENCE_MAX_CHARS = preference_rules.MAX_TEXT_CHARS
_NO_SUCH_PREFERENCE = "No such preference."
_NO_SUCH_PROPOSAL = "No such proposal."


def _preference_out(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "category": row["category"],
        "category_label": preference_rules.category_label(row["category"]),
        "text": row["text"],
        "created_at": str(row.get("created_at") or ""),
        "updated_at": str(row.get("updated_at") or ""),
    }


class PreferenceBody(BaseModel):
    category: str = Field(min_length=1, max_length=40)
    text: str = Field(min_length=1, max_length=PREFERENCE_MAX_CHARS)

    @field_validator("category")
    @classmethod
    def _presentation_only(cls, value: str) -> str:
        if value not in preference_rules.CATEGORIES:
            raise ValueError("not a presentation category")
        return value

    @field_validator("text")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        cleaned = preference_rules.normalise_text(value)
        if not cleaned:
            raise ValueError("a preference cannot be blank")
        return cleaned


class ConfirmPreferenceBody(BaseModel):
    thread_id: str = Field(min_length=1, max_length=200)
    proposal_id: str = Field(min_length=1, max_length=64)
    
    accept: StrictBool = True


def _signed_in(http_request: Request) -> int:
    return require_user(http_request).user_id


@router.get("/chat/preferences")
def list_preferences(http_request: Request) -> Dict[str, Any]:

    user_id = _signed_in(http_request)
    try:
        rows = preference_store.list_for(user_id)
    except Exception as exc:
        message = _report_failure("preferences", "listing preferences failed", exc)
        raise HTTPException(status_code=500, detail=message) from exc
    return {
        "preferences": [_preference_out(r) for r in rows],
        "categories": [{"value": k, "label": v}
                       for k, v in preference_rules.CATEGORIES.items()],
        "max_per_user": preference_rules.MAX_PER_USER,
        "max_chars": preference_rules.MAX_TEXT_CHARS,
    }


@router.put("/chat/preferences/{preference_id}")
def edit_preference(preference_id: int, body: PreferenceBody,
                    http_request: Request) -> Dict[str, Any]:
    user_id = _signed_in(http_request)
    try:
        row = preference_store.update(user_id, preference_id, body.category, body.text)
    except preference_store.DuplicatePreference:
        raise HTTPException(status_code=409, detail="You already have that preference.")
    except preference_store.InvalidPreference as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        message = _report_failure("preferences", "editing a preference failed", exc)
        raise HTTPException(status_code=500, detail=message) from exc
    if row is None:
        raise HTTPException(status_code=404, detail=_NO_SUCH_PREFERENCE)
    return _preference_out(row)


@router.delete("/chat/preferences/{preference_id}")
def delete_preference(preference_id: int, http_request: Request) -> Dict[str, Any]:
    user_id = _signed_in(http_request)
    try:
        deleted = preference_store.delete(user_id, preference_id)
    except Exception as exc:
        message = _report_failure("preferences", "deleting a preference failed", exc)
        raise HTTPException(status_code=500, detail=message) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail=_NO_SUCH_PREFERENCE)
    return {"deleted": True}


@router.post("/chat/preferences/confirm")
def confirm_preference(body: ConfirmPreferenceBody, http_request: Request) -> Dict[str, Any]:


    user_id = _signed_in(http_request)
    if chat_log.thread_owner(body.thread_id) != user_id:
        raise HTTPException(status_code=404, detail=_NO_SUCH_PROPOSAL)
    config = {"configurable": {"thread_id": body.thread_id}}
    try:
        snapshot = _graph.get_state(config)
        pending = (snapshot.values if snapshot else {}).get("pending_preference") or {}
        if pending.get("id") != body.proposal_id:
            raise HTTPException(status_code=404, detail=_NO_SUCH_PROPOSAL)
        if body.accept:
            outcome, message, row = remember_preference(
                user_id, pending.get("category", ""), pending.get("text", ""))
        else:
            outcome, message, row = "dismissed", preference_rules.dismissed(), None
        if outcome != "failed":
            
            _graph.update_state(config, {"pending_preference": {}}, as_node="remember")
    except HTTPException:
        raise
    except Exception as exc:
        message = _report_failure(body.thread_id, "answering a preference proposal failed", exc)
        raise HTTPException(status_code=500, detail=message) from exc
    return {
        "proposal_id": body.proposal_id,
        "outcome": outcome,
        "message": message,
        "preference": _preference_out(row) if row else None,
    }


def _maybe_persist_learned(result: Dict[str, Any]) -> None:


    if not (
        result.get("knowledge_inferred")
        and result.get("knowledge_confident")
        and result.get("knowledge_notes")
        and result.get("sql")
        and not result.get("error")
        and not result.get("sql_error")
        and result.get("row_count", 0) > 0
    ):
        return

    from backend.tools.vector_tools import persist_learned_term

    try:
        persist_learned_term(
            result.get("rewritten_query") or result.get("user_query", ""),
            result["knowledge_notes"],
            confident=True,
            
            
            user_id=result.get("user_id"),
        )
    except Exception:
        
        pass


def _maybe_cache_query(result: Dict[str, Any]) -> None:


    from backend.tools import query_cache

    for part in result.get("subtask_results") or []:
        entry = (part or {}).get("cache_candidate")
        if entry:
            try:
                query_cache.store(entry)
            except Exception:
                pass


@router.get("/chat/{thread_id}/history")
def history(thread_id: str, http_request: Request) -> Dict[str, Any]:


    user = require_user(http_request)
    user_id = user.user_id

    owner = chat_log.thread_owner(thread_id)
    if owner is not None and owner != user_id:


        return {"thread_id": thread_id, "messages": []}

    snapshot = _graph.get_state({"configurable": {"thread_id": thread_id}})
    messages = snapshot.values.get("messages", []) if snapshot else []
    return {
        "thread_id": thread_id,
        "messages": [
            {"role": "user" if m.type == "human" else "assistant", "content": m.content}
            for m in messages
        ],
    }


@router.get("/health")
def health() -> Dict[str, Any]:


    from backend.app import main as app_main

    return {
        "status": "ok",
        "database": "up" if ping() else "down",
        "warm": getattr(app_main, "_WARM", False),
    }


class ConversationBody(BaseModel):
    thread_id: str
    messages: List[Dict[str, Any]] = Field(default_factory=list)


@router.put("/conversation")
def save_conversation(body: ConversationBody, http_request: Request) -> Dict[str, Any]:

    user = require_user(http_request)
    user_id = user.user_id

    existing = conversation_store.owner(body.thread_id)
    if existing is not None and existing != user_id:
        raise HTTPException(status_code=403, detail="That conversation belongs to another user.")

    return {"saved": conversation_store.save(body.thread_id, user_id, body.messages)}


@router.get("/conversations")
def list_conversations(http_request: Request) -> Dict[str, Any]:


    user = require_user(http_request)
    user_id = user.user_id

    found = conversation_store.list_conversations(user_id)

    return {
        "conversations": [
            {
                "thread_id": c["thread_id"],
                "title": c["title"],
                "message_count": c["message_count"],


                "updated_at": str(c.get("updated_at") or ""),
                "created_at": str(c.get("created_at") or ""),
            }
            for c in found
        ]
    }


@router.get("/conversations/{thread_id}")
def get_conversation(thread_id: str, http_request: Request) -> Dict[str, Any]:


    user = require_user(http_request)
    user_id = user.user_id

    found = conversation_store.get_conversation(thread_id, user_id)
    if not found:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    return {
        "thread_id": found["thread_id"],
        "title": found["title"],
        "messages": found["messages"],
        "updated_at": str(found.get("updated_at") or ""),
        "created_at": str(found.get("created_at") or ""),
    }


@router.delete("/conversation/{thread_id}")
def delete_conversation(thread_id: str, http_request: Request) -> Dict[str, Any]:


    user = require_user(http_request)
    user_id = user.user_id
    deleted = conversation_store.soft_delete(thread_id, user_id)
    owner = conversation_store.owner(thread_id)
    if owner is None:
        owner = chat_log.thread_owner(thread_id)
    if owner == user_id:
        try:
            checkpoints.delete_thread(thread_id)
        except Exception as exc:
            
            logger.warning("thread %s: conversation memory not deleted (%s); retention will remove it",
                           thread_id, type(exc).__name__)
    return {"deleted": deleted}
