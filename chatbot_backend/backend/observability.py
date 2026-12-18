import hashlib
import re
import sys
import threading
import time
from datetime import datetime, timezone
from functools import lru_cache
from itertools import count
from pathlib import Path
from typing import Any, Dict, List, Optional

from langchain_core.callbacks import BaseCallbackHandler

from backend.config import LOG_LLM, LOG_LLM_MAX_CHARS

_lock = threading.Lock()
_counter = count(1)
_active = {}  
_totals = {"in": 0, "out": 0}

_LINE = "=" * 72


def _safe_print(text: str) -> None:


    try:
        print(text, flush=True)
    except UnicodeEncodeError:
        encoding = sys.stdout.encoding or "ascii"
        print(text.encode(encoding, errors="replace").decode(encoding), flush=True)


def _truncate(text: str) -> str:
    limit = LOG_LLM_MAX_CHARS
    if limit <= 0 or len(text) <= limit:
        return text
    return f"{text[:limit]}  …(+{len(text) - limit} more chars)"


def _as_text(content) -> str:

    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict):
                if block.get("type") == "text":
                    parts.append(block.get("text", ""))
                elif block.get("type") == "reasoning":
                    parts.append("[reasoning omitted]")
            else:
                parts.append(str(block))
        return "\n".join(p for p in parts if p)
    return str(content)


def _prompt_texts():

    from backend.context import glossary
    from backend.context.profile import PROFILE_TEXT, PROFILE_VERSION

    pairs = [(PROFILE_TEXT, f"[company profile {PROFILE_VERSION}]"),
             (glossary.company_text(), f"[glossary {glossary.VERSION}]")]
    return [(text, marker) for text, marker in pairs if text]


def mask_prompt(text: str) -> str:

    for full, marker in _prompt_texts():
        text = text.replace(full, marker)
    return text


def _without_profile(text: str) -> str:

    return mask_prompt(text)


def _model_name(serialized, kwargs) -> str:
    invocation = (kwargs or {}).get("invocation_params") or {}
    if invocation.get("model"):
        return invocation["model"]
    kw = (serialized or {}).get("kwargs") or {}
    return kw.get("model") or kw.get("model_name") or "?"


class LLMLogger(BaseCallbackHandler):


    def on_chat_model_start(self, serialized, messages, *, run_id=None, **kwargs):
        if not LOG_LLM:
            return
        n = next(_counter)
        with _lock:
            _active[run_id] = n
            total = n

        model = _model_name(serialized, kwargs)
        lines = [
            f"\n{_LINE}",
            f"\U0001F535 LLM CALL #{n}   model={model}   (session: {total} call(s))",
            f"{'─' * 30} SENT {'─' * 36}",
        ]
        
        for prompt in messages:
            for msg in prompt:
                role = getattr(msg, "type", "message")
                lines.append(f"[{role}] {_truncate(_without_profile(_as_text(msg.content)))}")
        _safe_print("\n".join(lines))

    def on_llm_end(self, response, *, run_id=None, **kwargs):
        if not LOG_LLM:
            return
        with _lock:
            n = _active.pop(run_id, "?")

        answer, tool_calls, usage = "", [], {}
        try:
            gen = response.generations[0][0]
            answer = _as_text(getattr(gen, "text", "") or "")
            message = getattr(gen, "message", None)
            if message is not None:
                if not answer:
                    answer = _as_text(message.content)
                tool_calls = getattr(message, "tool_calls", None) or []
                usage = getattr(message, "usage_metadata", None) or {}
        except (IndexError, AttributeError):
            pass

        if not usage:
            usage = (response.llm_output or {}).get("token_usage", {}) or {}

        tokens_in = usage.get("input_tokens") or usage.get("prompt_tokens") or 0
        tokens_out = usage.get("output_tokens") or usage.get("completion_tokens") or 0
        with _lock:
            _totals["in"] += tokens_in
            _totals["out"] += tokens_out
            run_in, run_out = _totals["in"], _totals["out"]

        lines = [f"{'─' * 29} ANSWER #{n} {'─' * 30}"]
        if tool_calls:
            for call in tool_calls:
                lines.append(
                    f"tool_call → {call.get('name', '?')} {_truncate(str(call.get('args', {})))}"
                )
        if answer:
            lines.append(_truncate(answer))
        if not tool_calls and not answer:
            lines.append("(empty response)")
        lines.append(
            f"tokens: in={tokens_in} out={tokens_out}   "
            f"(session total: in={run_in} out={run_out})"
        )
        lines.append(_LINE)
        _safe_print("\n".join(lines))

    def on_llm_error(self, error, *, run_id=None, **kwargs):
        if not LOG_LLM:
            return
        with _lock:
            n = _active.pop(run_id, "?")
        _safe_print(f"{'─' * 29} ERROR #{n} {'─' * 31}\n{error}\n{_LINE}")


llm_logger = LLMLogger()


PROMPT_MODULES = {
    "plan": "planning_prompt",
    "resolve_item": "item_resolution_prompt",
    "knowledge": "knowledge_prompt",
    "learn": "learn_prompt",
    "generate_sql": "sql_prompt",
    "analyze": "analytics_prompt",
    "compute": "compute_prompt",
    "respond": "response_prompt",
    "summarise": "summary_prompt",
}


_DECLARED_VERSION = re.compile(rb'^PROMPT_VERSION = "([^"]+)"', re.M)


@lru_cache(maxsize=None)
def prompt_version(node: Optional[str]) -> Optional[str]:


    module = PROMPT_MODULES.get(node or "")
    if not module:
        return None
    path = Path(__file__).parent / "prompts" / f"{module}.py"
    data = path.read_bytes().replace(b"\r\n", b"\n")
    declared = _DECLARED_VERSION.search(data)
    if declared is None:
        raise RuntimeError(f"prompts/{module}.py declares no PROMPT_VERSION")
    return f"{declared.group(1).decode()}+{hashlib.sha256(data).hexdigest()[:8]}"


def _masked_content(content):

    if isinstance(content, str):
        return mask_prompt(content)
    if isinstance(content, list):
        out = []
        for block in content:
            if isinstance(block, dict) and isinstance(block.get("text"), str):
                block = {**block, "text": mask_prompt(block["text"])}
            out.append(block)
        return out
    return content


def _prompt_record(serialized, messages, metadata, kwargs) -> Dict[str, Any]:

    from backend.context import glossary
    from backend.context.profile import PROFILE_VERSION

    metadata = metadata or {}
    invocation = (kwargs or {}).get("invocation_params") or {}
    effort = invocation.get("reasoning_effort") or (invocation.get("reasoning") or {}).get("effort")
    node = metadata.get("langgraph_node")
    sent: List[Dict[str, Any]] = []
    for prompt in messages[:1]:  
        for msg in prompt:
            sent.append({"type": getattr(msg, "type", "message"),
                         "content": _masked_content(msg.content)})
    return {
        "thread_id": metadata.get("thread_id"),
        "turn_id": metadata.get("turn_id"),
        "node": node,
        "model": _model_name(serialized, kwargs),
        "reasoning_effort": effort,
        "profile_version": PROFILE_VERSION,
        "glossary_version": glossary.VERSION,
        "prompt_version": prompt_version(node),
        "input": sent,
        "created_at": datetime.now(timezone.utc),
        "_started": time.monotonic(),
    }


def _usage_fields(response, message) -> Dict[str, Optional[int]]:

    usage = getattr(message, "usage_metadata", None) if message is not None else None
    if usage:
        details = usage.get("input_token_details") or {}
        return {"prompt_tokens": usage.get("input_tokens"),
                "cached_prompt_tokens": details.get("cache_read"),
                "completion_tokens": usage.get("output_tokens")}
    raw = (getattr(response, "llm_output", None) or {}).get("token_usage") or {}
    if raw:
        details = raw.get("prompt_tokens_details") or raw.get("input_tokens_details") or {}
        return {"prompt_tokens": raw.get("prompt_tokens", raw.get("input_tokens")),
                "cached_prompt_tokens": details.get("cached_tokens"),
                "completion_tokens": raw.get("completion_tokens", raw.get("output_tokens"))}
    return {"prompt_tokens": None, "cached_prompt_tokens": None, "completion_tokens": None}


def _result_fields(response) -> Dict[str, Any]:

    message, text = None, ""
    try:
        generation = response.generations[0][0]
        text = _as_text(getattr(generation, "text", "") or "")
        message = getattr(generation, "message", None)
    except (IndexError, AttributeError, TypeError):
        pass
    tool_calls = []
    if message is not None:
        if not text:
            text = _as_text(message.content)
        tool_calls = [{"name": c.get("name"), "args": c.get("args")}
                      for c in (getattr(message, "tool_calls", None) or [])]
    metadata = (getattr(message, "response_metadata", None) or {}) if message is not None else {}
    llm_output = getattr(response, "llm_output", None) or {}
    
    
    fingerprint = metadata.get("system_fingerprint") or llm_output.get("system_fingerprint") or None
    fields: Dict[str, Any] = {"output": {"text": text or None, "tool_calls": tool_calls,
                                         "system_fingerprint": fingerprint}}
    model = metadata.get("model_name") or llm_output.get("model_name")
    if model:
        fields["model"] = model
    fields.update(_usage_fields(response, message))
    return fields


_model_warning = {"given": False}
_model_warning_lock = threading.Lock()


def reset_model_warning() -> None:
    with _model_warning_lock:
        _model_warning["given"] = False


def check_reported_model(reported: Optional[str]) -> None:


    from backend.config import OPENAI_MODEL

    if not reported or reported == OPENAI_MODEL:
        return
    with _model_warning_lock:
        if _model_warning["given"]:
            return
        _model_warning["given"] = True
    _safe_print(f"[model] the API reported {reported!r}; the configured model is "
                f"{OPENAI_MODEL!r}. Shown once per process.")


def _reported_model(response) -> Optional[str]:
    try:
        message = response.generations[0][0].message
        model = (getattr(message, "response_metadata", None) or {}).get("model_name")
    except (IndexError, AttributeError, TypeError):
        model = None
    return model or (getattr(response, "llm_output", None) or {}).get("model_name")


def _recorder_fault(exc: BaseException) -> None:

    _safe_print(f"[traces] recorder failed: {type(exc).__name__}")


class TraceRecorder(BaseCallbackHandler):


    def __init__(self):
        self._open: Dict[Any, Dict[str, Any]] = {}
        self._open_lock = threading.Lock()

    def on_chat_model_start(self, serialized, messages, *, run_id=None, metadata=None, **kwargs):
        try:
            from backend.database import traces

            if not traces.running():
                return
            record = _prompt_record(serialized, messages, metadata, kwargs)
            with self._open_lock:
                self._open[run_id] = record
        except Exception as exc:
            _recorder_fault(exc)

    def _finish(self, run_id, fields) -> None:
        try:
            from backend.database import traces

            with self._open_lock:
                record = self._open.pop(run_id, None)
            if record is None:
                return
            started = record.pop("_started")
            record.update(fields())
            record["latency_ms"] = int((time.monotonic() - started) * 1000)
            traces.submit(record)
        except Exception as exc:
            _recorder_fault(exc)

    def on_llm_end(self, response, *, run_id=None, **kwargs):
        try:
            check_reported_model(_reported_model(response))
        except Exception as exc:
            _recorder_fault(exc)
        self._finish(run_id, lambda: {**_result_fields(response), "error_type": None})

    def on_llm_error(self, error, *, run_id=None, **kwargs):
        self._finish(run_id, lambda: {
            "output": None, "error_type": type(error).__name__,
            "prompt_tokens": None, "cached_prompt_tokens": None, "completion_tokens": None,
        })


trace_recorder = TraceRecorder()


def log_plan(rewritten_query: str, route: str, subtasks: list) -> None:

    if not LOG_LLM:
        return
    lines = [
        f"\n{_LINE}",
        f"\U0001F7E2 PLAN   route={route}   {len(subtasks)} subtask(s)",
        f"  question: {_truncate(rewritten_query)}",
    ]
    for i, sub in enumerate(subtasks, start=1):
        items = sub.get("items") or []
        items_text = ", ".join(items) if items else "(none)"
        lines.append(
            f"  [{i}/{len(subtasks)}] {sub.get('description', '')}  (items: {items_text})"
        )
    lines.append(_LINE)
    _safe_print("\n".join(lines))


def log_subtask_start(index: int, total: int, subtask: dict) -> None:

    if not LOG_LLM:
        return
    items = subtask.get("items") or []
    items_text = ", ".join(items) if items else "(none)"
    _safe_print(
        f"\n▶▶▶ SUBTASK {index}/{total}: {subtask.get('description', '')}  "
        f"(items: {items_text})"
    )


def log_subtask_done(index: int, total: int, snapshot: dict) -> None:

    if not LOG_LLM:
        return
    bits = [f"{snapshot.get('row_count', 0)} row(s)"]
    error = snapshot.get("sql_error") or snapshot.get("error") or ""
    if error:
        bits.append(f"ERROR: {_truncate(error)}")
    forecast = snapshot.get("forecast_result") or {}
    if forecast:
        bits.append(f"forecast ok={forecast.get('ok')}")
        if not forecast.get("ok") and forecast.get("reason"):
            bits.append(_truncate(forecast["reason"]))
    elif snapshot.get("forecast_skipped_reason"):
        bits.append(f"forecast skipped: {_truncate(snapshot['forecast_skipped_reason'])}")
    _safe_print(f"✓✓✓ SUBTASK {index}/{total} done - {' | '.join(bits)}")


def log_compute_skipped(reason: str) -> None:


    _safe_print(f"⚠ COMPUTE SKIPPED - {_truncate(reason)}")


def log_plan_complete(total: int) -> None:

    if not LOG_LLM:
        return
    _safe_print(f"\n\U0001F7E2 PLAN COMPLETE - all {total} subtask(s) done, writing final answer")
