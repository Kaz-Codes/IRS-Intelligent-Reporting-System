import json
import logging
import os
import re
import secrets

import httpx
from fastapi import APIRouter, Request, Response
from fastapi.responses import StreamingResponse

from app import chatbot_context
from app.accounts.permissions import CAN_USE_ASSISTANT
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.database import SessionLocal

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chatbot", tags=["chatbot"])

CHATBOT_BACKEND_URL = os.getenv("CHATBOT_BACKEND_URL", "http://127.0.0.1:8010").rstrip("/")


_client = httpx.AsyncClient(base_url=CHATBOT_BACKEND_URL, timeout=120.0)


_HOP_BY_HOP = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailers", "transfer-encoding", "upgrade", "content-length",
    "content-encoding", "host",
}


def _forward_headers(headers) -> dict:
    return {k: v for k, v in headers.items() if k.lower() not in _HOP_BY_HOP}


def _require_assistant_access(request: Request):

    db = SessionLocal()
    try:
        return authorize(authenticate(request), CAN_USE_ASSISTANT, db)
    finally:
        db.close()


class _NoContextKey(Exception):
    pass


_FORWARDED_REQUEST_HEADERS = ("content-type", "accept", "accept-language")


def _upstream_headers(request: Request, user) -> dict:


    headers = {}
    for name in _FORWARDED_REQUEST_HEADERS:
        value = (request.headers.get(name) or "").strip()
        if value:
            headers[name] = value
    try:
        headers[chatbot_context.CONTEXT_HEADER] = chatbot_context.sign(user)
    except chatbot_context.ContextKeyMissing:
        logger.error(
            "%s is not set: the assistant cannot be told who is asking, so %s is "
            "refused. Set it in the ERP .env and in chatbot_backend/.env (same value).",
            chatbot_context.SECRET_SETTING, request.url.path)
        raise _NoContextKey() from None
    return headers


def _sse(payload: str) -> bytes:


    return f"data: {payload}\n\n".encode()


_REFERENCE = re.compile(r"Reference: ([0-9a-f]{8})\.")
_UNAVAILABLE = "The assistant is currently unavailable."
_FAILED = "The assistant could not answer that."


def _reference() -> str:

    return secrets.token_hex(4)


def _unavailable_message(request: Request) -> str:


    reference = _reference()
    logger.exception("[ref %s] assistant unreachable for %s", reference, request.url.path)
    return f"{_UNAVAILABLE} Reference: {reference}."


def _failed_message(request: Request, status_code: int, body: bytes) -> str:


    found = _REFERENCE.search(body.decode("utf-8", errors="replace"))
    reference = found.group(1) if found else _reference()
    logger.error(
        "[ref %s] assistant returned %s for %s", reference, status_code, request.url.path
    )
    return f"{_FAILED} Reference: {reference}."


def _unavailable(request: Request) -> Response:


    return Response(
        content=json.dumps({"detail": _unavailable_message(request)}),
        status_code=503,
        media_type="application/json",
    )


def _no_context_key(request: Request) -> Response:


    message = f"{_UNAVAILABLE} Reference: {_reference()}."
    if request.url.path.endswith("/stream"):
        async def one_event():
            yield _sse(json.dumps({"type": "error", "message": message}))
        return StreamingResponse(one_event(), media_type="text/event-stream")
    return Response(content=json.dumps({"detail": message}), status_code=503,
                    media_type="application/json")


def _relay(request: Request, upstream: httpx.Response) -> Response:

    if upstream.status_code >= 500:
        message = _failed_message(request, upstream.status_code, upstream.content)
        return Response(
            content=json.dumps({"detail": message}),
            status_code=502,
            media_type="application/json",
        )
    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        headers=_forward_headers(upstream.headers),
        media_type=upstream.headers.get("content-type"),
    )


@router.post("/chat")
async def chat(request: Request):
    user = _require_assistant_access(request)
    try:
        headers = _upstream_headers(request, user)
    except _NoContextKey:
        return _no_context_key(request)
    body = await request.body()
    try:
        upstream = await _client.post(
            "/api/chat", content=body, headers=headers
        )
    except httpx.RequestError:
        return _unavailable(request)
    return _relay(request, upstream)


@router.post("/chat/stream")
async def chat_stream(request: Request):
    user = _require_assistant_access(request)
    try:
        headers = _upstream_headers(request, user)
    except _NoContextKey:
        return _no_context_key(request)
    body = await request.body()

    async def relay():


        try:
            async with _client.stream(
                "POST", "/api/chat/stream", content=body, headers=headers
            ) as upstream:
                if upstream.status_code >= 500:
                    message = _failed_message(
                        request, upstream.status_code, await upstream.aread()
                    )
                    yield _sse(json.dumps({"type": "error", "message": message}))
                    return
                async for chunk in upstream.aiter_bytes():
                    yield chunk
        except httpx.RequestError:
            message = _unavailable_message(request)
            yield _sse(json.dumps({"type": "error", "message": message}))

    return StreamingResponse(
        relay(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/chat/feedback")
async def chat_feedback(request: Request):
    user = _require_assistant_access(request)
    try:
        headers = _upstream_headers(request, user)
    except _NoContextKey:
        return _no_context_key(request)
    body = await request.body()
    try:
        upstream = await _client.post(
            "/api/chat/feedback", content=body, headers=headers
        )
    except httpx.RequestError:
        return _unavailable(request)
    return _relay(request, upstream)


@router.get("/chat/preferences")
async def list_preferences(request: Request):
    user = _require_assistant_access(request)
    try:
        headers = _upstream_headers(request, user)
    except _NoContextKey:
        return _no_context_key(request)
    try:
        upstream = await _client.get(
            "/api/chat/preferences", headers=headers
        )
    except httpx.RequestError:
        return _unavailable(request)
    return _relay(request, upstream)


@router.put("/chat/preferences/{preference_id}")
async def edit_preference(preference_id: int, request: Request):
    user = _require_assistant_access(request)
    try:
        headers = _upstream_headers(request, user)
    except _NoContextKey:
        return _no_context_key(request)
    body = await request.body()
    try:
        upstream = await _client.put(
            f"/api/chat/preferences/{preference_id}", content=body,
            headers=headers,
        )
    except httpx.RequestError:
        return _unavailable(request)
    return _relay(request, upstream)


@router.delete("/chat/preferences/{preference_id}")
async def delete_preference(preference_id: int, request: Request):
    user = _require_assistant_access(request)
    try:
        headers = _upstream_headers(request, user)
    except _NoContextKey:
        return _no_context_key(request)
    try:
        upstream = await _client.delete(
            f"/api/chat/preferences/{preference_id}", headers=headers
        )
    except httpx.RequestError:
        return _unavailable(request)
    return _relay(request, upstream)


@router.post("/chat/preferences/confirm")
async def confirm_preference(request: Request):
    user = _require_assistant_access(request)
    try:
        headers = _upstream_headers(request, user)
    except _NoContextKey:
        return _no_context_key(request)
    body = await request.body()
    try:
        upstream = await _client.post(
            "/api/chat/preferences/confirm", content=body,
            headers=headers,
        )
    except httpx.RequestError:
        return _unavailable(request)
    return _relay(request, upstream)


@router.get("/chat/{thread_id}/history")
async def chat_history(thread_id: str, request: Request):
    user = _require_assistant_access(request)
    try:
        headers = _upstream_headers(request, user)
    except _NoContextKey:
        return _no_context_key(request)


    try:
        upstream = await _client.get(
            f"/api/chat/{thread_id}/history", headers=headers
        )
    except httpx.RequestError:
        return _unavailable(request)
    return _relay(request, upstream)


@router.put("/conversation")
async def save_conversation(request: Request):
    user = _require_assistant_access(request)
    try:
        headers = _upstream_headers(request, user)
    except _NoContextKey:
        return _no_context_key(request)
    body = await request.body()
    try:
        upstream = await _client.put(
            "/api/conversation", content=body, headers=headers
        )
    except httpx.RequestError:
        return _unavailable(request)
    return _relay(request, upstream)


@router.get("/conversations")
async def list_conversations(request: Request):
    user = _require_assistant_access(request)
    try:
        headers = _upstream_headers(request, user)
    except _NoContextKey:
        return _no_context_key(request)
    try:
        upstream = await _client.get(
            "/api/conversations", headers=headers
        )
    except httpx.RequestError:
        return _unavailable(request)
    return _relay(request, upstream)


@router.get("/conversations/{thread_id}")
async def get_conversation(thread_id: str, request: Request):
    user = _require_assistant_access(request)
    try:
        headers = _upstream_headers(request, user)
    except _NoContextKey:
        return _no_context_key(request)
    try:
        upstream = await _client.get(
            f"/api/conversations/{thread_id}", headers=headers
        )
    except httpx.RequestError:
        return _unavailable(request)
    return _relay(request, upstream)


@router.delete("/conversation/{thread_id}")
async def delete_conversation(thread_id: str, request: Request):
    user = _require_assistant_access(request)
    try:
        headers = _upstream_headers(request, user)
    except _NoContextKey:
        return _no_context_key(request)
    try:
        upstream = await _client.delete(
            f"/api/conversation/{thread_id}", headers=headers
        )
    except httpx.RequestError:
        return _unavailable(request)
    return _relay(request, upstream)


@router.get("/health")
async def chatbot_health():
    
    
    down = Response(
        content=b'{"status":"down","database":"unknown","warm":false}',
        status_code=200,
        media_type="application/json",
    )
    try:
        upstream = await _client.get("/api/health", timeout=5.0)
    except httpx.RequestError:
        return down
    if upstream.status_code >= 500:
        return down
    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        headers=_forward_headers(upstream.headers),
        media_type=upstream.headers.get("content-type"),
    )
