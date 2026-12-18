import argparse
import json
import queue
import sys
import threading
import time
from datetime import date
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from sqlalchemy import text

from backend.database import roles

TABLE = roles.TRACE_TABLE

COLUMNS = (
    "thread_id", "turn_id", "node", "model", "reasoning_effort", "profile_version",
    "glossary_version", "prompt_version", "input", "output", "prompt_tokens",
    "cached_prompt_tokens", "completion_tokens", "latency_ms", "error_type", "created_at",
)
JSON_COLUMNS = ("input", "output")

_INSERT = (
    f"INSERT INTO {TABLE} ({', '.join(COLUMNS)}) VALUES ("
    + ", ".join(f"CAST(:{c} AS JSONB)" if c in JSON_COLUMNS else f":{c}" for c in COLUMNS)
    + ")"
)


def _say(line: str) -> None:
    print(line, flush=True)


def insert_rows(rows: Sequence[Dict[str, Any]]) -> None:

    from backend.config import get_app_engine

    params = []
    for row in rows:
        item = {c: row.get(c) for c in COLUMNS}
        for c in JSON_COLUMNS:
            item[c] = None if item[c] is None else json.dumps(item[c], default=str)
        params.append(item)
    with get_app_engine().begin() as conn:
        conn.execute(text(_INSERT), params)


class TraceWriter:


    def __init__(self, write: Optional[Callable[[List[Dict[str, Any]]], Any]] = None,
                 max_queue: int = 1000, batch: int = 50):
        self._write = write or insert_rows
        self._queue: "queue.Queue[Dict[str, Any]]" = queue.Queue(maxsize=max_queue)
        self._batch = batch
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.dropped = 0
        self.failed = 0

    def start(self) -> "TraceWriter":
        self._thread = threading.Thread(target=self._run, name="trace-writer", daemon=True)
        self._thread.start()
        return self

    def submit(self, row: Dict[str, Any]) -> None:

        try:
            self._queue.put_nowait(row)
        except queue.Full:
            self.dropped += 1
            if self.dropped == 1 or self.dropped % 100 == 0:
                _say(f"[traces] queue full; {self.dropped} trace row(s) dropped so far")

    def _run(self) -> None:
        while not (self._stop.is_set() and self._queue.empty()):
            try:
                first = self._queue.get(timeout=0.2)
            except queue.Empty:
                continue
            rows = [first]
            while len(rows) < self._batch:
                try:
                    rows.append(self._queue.get_nowait())
                except queue.Empty:
                    break
            try:
                self._write(rows)
            except Exception as exc:
                
                self.failed += len(rows)
                _say(f"[traces] could not write {len(rows)} trace row(s): {type(exc).__name__}")
            finally:
                for _ in rows:
                    self._queue.task_done()

    def flush(self, timeout: float = 5.0) -> bool:

        deadline = time.monotonic() + timeout
        while self._queue.unfinished_tasks:
            if time.monotonic() > deadline:
                return False
            time.sleep(0.02)
        return True

    def stop(self, timeout: float = 5.0) -> None:


        deadline = time.monotonic() + timeout
        self.flush(timeout)
        self._stop.set()
        if self._thread is not None:
            self._thread.join(max(0.0, deadline - time.monotonic()))


_writer: Optional[TraceWriter] = None


def start_writer(write: Optional[Callable] = None) -> TraceWriter:

    global _writer
    stop_writer()
    _writer = TraceWriter(write).start()
    return _writer


def stop_writer(timeout: float = 5.0) -> None:
    global _writer
    writer, _writer = _writer, None
    if writer is not None:
        writer.stop(timeout)


def running() -> bool:
    return _writer is not None


def submit(row: Dict[str, Any]) -> None:
    writer = _writer
    if writer is not None:
        writer.submit(row)


def flush(timeout: float = 5.0) -> bool:
    writer = _writer
    return True if writer is None else writer.flush(timeout)


def record_step(node: str, detail: Dict[str, Any],
                config: Optional[Dict[str, Any]] = None) -> None:


    if not running():
        return
    try:
        if config is None:
            from langgraph.config import get_config

            config = get_config()
        from datetime import datetime, timezone

        from backend.context import glossary
        from backend.context.profile import PROFILE_VERSION

        metadata = config.get("metadata") or {}
        submit({
            "thread_id": (config.get("configurable") or {}).get("thread_id")
            or metadata.get("thread_id"),
            "turn_id": metadata.get("turn_id"),
            "node": node,
            "model": None,
            "reasoning_effort": None,
            "profile_version": PROFILE_VERSION,
            "glossary_version": glossary.VERSION,
            "prompt_version": None,
            "input": [],
            "output": {"text": json.dumps(detail, ensure_ascii=False, default=str)},
            "prompt_tokens": None,
            "cached_prompt_tokens": None,
            "completion_tokens": None,
            "latency_ms": None,
            "error_type": None,
            "created_at": datetime.now(timezone.utc),
        })
    except Exception:
        return


class VersionMismatch(Exception):
    pass


def _versions_text(row: Dict[str, Any]) -> List[Tuple[str, str]]:
    from backend.context import glossary
    from backend.context.profile import PROFILE_TEXT, PROFILE_VERSION

    if row.get("profile_version") != PROFILE_VERSION:
        raise VersionMismatch(
            f"profile version {row.get('profile_version')} (this checkout has "
            f"{PROFILE_VERSION}); check out the commit that carries it")
    if row.get("glossary_version") != glossary.VERSION:
        raise VersionMismatch(
            f"glossary version {row.get('glossary_version')} (this checkout has "
            f"{glossary.VERSION}); check out the commit that carries it")
    pairs = [(f"[company profile {PROFILE_VERSION}]", PROFILE_TEXT),
             (f"[glossary {glossary.VERSION}]", glossary.company_text())]
    return [(marker, full) for marker, full in pairs if full]


def _unmask(content, pairs):
    if isinstance(content, str):
        for marker, full in pairs:
            content = content.replace(marker, full)
        return content
    if isinstance(content, list):
        return [{**b, "text": _unmask(b["text"], pairs)}
                if isinstance(b, dict) and isinstance(b.get("text"), str) else b
                for b in content]
    return content


def reconstruct(row: Dict[str, Any]) -> List[Tuple[str, Any]]:

    pairs = _versions_text(row)
    stored = row["input"]
    if isinstance(stored, str):
        stored = json.loads(stored)
    return [(m["type"], _unmask(m["content"], pairs)) for m in stored]


def delete_expired(conn, days: int) -> Optional[int]:

    if conn.execute(text("SELECT to_regclass(:t)"), {"t": TABLE}).scalar() is None:
        return None
    return conn.execute(
        text(f"DELETE FROM {TABLE} WHERE created_at < now() - make_interval(days => :d)"),
        {"d": days},
    ).rowcount or 0


def _turn_rows(turn_id: str) -> List[Dict[str, Any]]:
    from backend.config import get_app_engine

    with get_app_engine().connect() as conn:
        return [dict(r) for r in conn.execute(
            text(f"SELECT * FROM {TABLE} WHERE turn_id = :u ORDER BY created_at, id"),
            {"u": turn_id}).mappings()]


def _content_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in content)
    return str(content)


def _show(value) -> str:
    return "-" if value is None else str(value)


def print_turn(turn_id: str, expand: bool = False, out: Callable[[str], None] = _say) -> int:
    rows = _turn_rows(turn_id)
    if not rows:
        out(f"No trace rows for turn {turn_id}.")
        return 1
    calls = sum(1 for row in rows if row["model"] is not None)
    steps = len(rows) - calls
    out(f"turn {turn_id}   thread {rows[0]['thread_id']}   {calls} model call(s)"
        + (f", {steps} code step(s)" if steps else ""))
    for i, row in enumerate(rows, start=1):
        out("=" * 72)
        out(f"[{i}] {row['created_at']:%Y-%m-%d %H:%M:%S}  node={_show(row['node'])}  "
            f"model={_show(row['model'])}  effort={_show(row['reasoning_effort'])}")
        out(f"    versions: profile={_show(row['profile_version'])} "
            f"glossary={_show(row['glossary_version'])} prompt={_show(row['prompt_version'])}")
        out(f"    tokens: prompt={_show(row['prompt_tokens'])} "
            f"cached={_show(row['cached_prompt_tokens'])} "
            f"completion={_show(row['completion_tokens'])}   "
            f"latency={_show(row['latency_ms'])} ms   error={_show(row['error_type'])}")
        messages = [(m["type"], m["content"]) for m in row["input"]]
        if expand:
            try:
                messages = reconstruct(row)
            except VersionMismatch as exc:
                out(f"    (not expanded: {exc})")
        out("--- sent " + "-" * 63)
        for kind, content in messages:
            out(f"[{kind}]\n{_content_text(content)}")
        out("--- returned " + "-" * 59)
        output = row["output"] or {}
        if output.get("text"):
            out(output["text"])
        for call in output.get("tool_calls") or []:
            out(f"tool_call {call.get('name')}: "
                f"{json.dumps(call.get('args'), ensure_ascii=False, default=str)}")
        if not output:
            out("(nothing: the call failed)")
    return 0


_THUMBS_DOWN = f"""
SELECT f.turn_id, f.thread_id, f.user_id, f.note, f.updated_at,
       (SELECT q.content FROM chatbot_messages q
         WHERE q.thread_id = a.thread_id AND q.role = 'user' AND q.id < a.id
         ORDER BY q.id DESC LIMIT 1) AS question
  FROM {roles.FEEDBACK_TABLE} f
  LEFT JOIN chatbot_messages a
    ON a.thread_id = f.thread_id AND a.role = 'assistant' AND a.meta ->> 'turn_id' = f.turn_id
 WHERE f.rating = -1 AND f.updated_at >= :since
 ORDER BY f.updated_at DESC
"""


def print_thumbs_down(since: date, out: Callable[[str], None] = _say) -> int:
    from backend.config import get_app_engine

    with get_app_engine().connect() as conn:
        rows = conn.execute(text(_THUMBS_DOWN), {"since": since}).mappings().all()
    out(f"{len(rows)} answer(s) rated down since {since.isoformat()}")
    for row in rows:
        out("-" * 72)
        out(f"turn {row['turn_id']}   {row['updated_at']:%Y-%m-%d %H:%M}   user {row['user_id']}")
        out(f"  question: {_show(row['question'])}")
        if row["note"]:
            out(f"  note: {row['note']}")
    return 0


def _rows_since(since: date, nodes: Sequence[str]) -> List[Dict[str, Any]]:
    from backend.config import get_app_engine

    with get_app_engine().connect() as conn:
        return [dict(r) for r in conn.execute(
            text(f"SELECT turn_id, thread_id, node, output, created_at FROM {TABLE} "
                 "WHERE created_at >= :since AND node = ANY(:nodes) "
                 "ORDER BY created_at, id"),
            {"since": since, "nodes": list(nodes)}).mappings()]


def _plan_output(output: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:

    output = output or {}
    try:
        if output.get("text"):
            return json.loads(output["text"])
        for call in output.get("tool_calls") or []:
            if isinstance(call.get("args"), dict):
                return call["args"]
    except (TypeError, ValueError):
        return None
    return None


def ad_hoc_turns(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:


    turns: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        turn = turns.setdefault(row["turn_id"], {
            "turn_id": row["turn_id"], "created_at": row["created_at"],
            "question": None, "parts": [], "planned_ad_hoc": False, "sql_written": False})
        if row["node"] == "generate_sql":
            turn["sql_written"] = True
            continue
        plan = _plan_output(row.get("output"))
        if not isinstance(plan, dict):
            continue
        turn["question"] = plan.get("rewritten_query") or turn["question"]
        for part in plan.get("subtasks") or []:
            if isinstance(part, dict) and part.get("metric") == "ad_hoc":
                turn["planned_ad_hoc"] = True
                turn["parts"].append(part.get("description") or "")
    out = []
    for turn in turns.values():
        if not (turn["planned_ad_hoc"] or turn["sql_written"]):
            continue
        turn["fallback"] = turn["sql_written"] and not turn["planned_ad_hoc"]
        out.append(turn)
    return out


def print_ad_hoc(since: date, out: Callable[[str], None] = _say) -> int:
    turns = ad_hoc_turns(_rows_since(since, ("plan", "generate_sql")))
    out(f"{len(turns)} question(s) answered ad hoc since {since.isoformat()}")
    for turn in turns:
        out("-" * 72)
        kind = "a metric declined" if turn["fallback"] else "no metric chosen"
        out(f"turn {turn['turn_id']}   {turn['created_at']:%Y-%m-%d %H:%M}   ({kind})")
        out(f"  question: {_show(turn['question'])}")
        for part in turn["parts"]:
            if part and part != turn["question"]:
                out(f"  part: {part}")
    return 0


def _safe_out(line: str) -> None:
    try:
        print(line, flush=True)
    except UnicodeEncodeError:
        encoding = sys.stdout.encoding or "ascii"
        print(line.encode(encoding, errors="replace").decode(encoding), flush=True)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m backend.database.traces")
    parser.add_argument("--turn", help="print every model call of this turn")
    parser.add_argument("--expand", action="store_true",
                        help="with --turn, put the profile and glossary text back in")
    parser.add_argument("--thumbs-down", action="store_true",
                        help="list answers rated down, with their question and turn id")
    parser.add_argument("--ad-hoc", action="store_true",
                        help="list questions answered by an ad hoc query, not a metric")
    parser.add_argument("--since", type=date.fromisoformat,
                        help="with --thumbs-down or --ad-hoc: YYYY-MM-DD")
    args = parser.parse_args(argv)
    try:
        if args.turn:
            return print_turn(args.turn, args.expand, _safe_out)
        if args.thumbs_down:
            if args.since is None:
                parser.error("--thumbs-down needs --since YYYY-MM-DD")
            return print_thumbs_down(args.since, _safe_out)
        if args.ad_hoc:
            if args.since is None:
                parser.error("--ad-hoc needs --since YYYY-MM-DD")
            return print_ad_hoc(args.since, _safe_out)
    except Exception as exc:
        
        _say(f"[traces] failed: {type(exc).__name__}")
        return 1
    parser.print_usage()
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
