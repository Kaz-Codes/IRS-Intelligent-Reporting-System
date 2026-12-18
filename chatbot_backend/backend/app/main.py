import os
import threading
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.chatbot import router as chat_router


_WARM = False


def _warm_forecast_libs() -> None:


    import numpy as np
    from statsmodels.tsa.statespace.sarimax import SARIMAX

    dummy = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    SARIMAX(dummy, order=(1, 0, 0), enforce_stationarity=False, enforce_invertibility=False).fit(disp=False)

    from backend.config import ENABLE_PROPHET

    if ENABLE_PROPHET:
        import pandas as pd
        from prophet import Prophet

        df = pd.DataFrame({"ds": pd.date_range("2024-01-01", periods=6, freq="MS"), "y": dummy})
        Prophet(yearly_seasonality=False, weekly_seasonality=False, daily_seasonality=False).fit(df)


def _warm_retrieval() -> None:


    from backend.tools.vector_tools import search

    search("warm up the embedding client and vector collection", kind="doc")


def _warm_schema() -> None:

    from backend.metadata.schema import get_schema_text

    get_schema_text()


def _preimport_heavy_modules() -> None:


    import langchain_openai  # noqa: F401  the embedding + chat clients
    import openai  # noqa: F401
    import openai.resources.embeddings  # noqa: F401  the module that deadlocked
    import chromadb  # noqa: F401

    from backend.metadata import schema  # noqa: F401
    from backend.tools import vector_tools  # noqa: F401


def _warm_everything() -> None:


    global _WARM
    started = time.time()


    try:
        from backend.database import chat_log
        from backend.database import conversation_store

        made = [
            name
            for name, ok in (
                ("chatbot_conversations", conversation_store.ensure_table()),
                ("chatbot_messages", chat_log.ensure_table()),
            )
            if ok
        ]
        if len(made) == 2:
            print("[warmup] chat tables ready", flush=True)
        else:
            print(
                "[warmup] CHAT TABLES NOT READY - conversations will not be "
                "stored. Check the database user can CREATE tables.",
                flush=True,
            )
    except Exception as exc:
        print(f"[warmup] chat table setup skipped: {exc}", flush=True)


    try:
        from backend.tools.vector_tools import ensure_seeded

        summary = ensure_seeded()
        print(f"[warmup] vector store: {summary}", flush=True)
    except Exception as exc:
        print(f"[warmup] vector store sync skipped: {exc}", flush=True)


    try:
        from backend.context import entities

        codes = entities.branch_codes()
        print(f"[warmup] planner branch codes: {len(codes)} from the data profile", flush=True)
    except Exception as exc:
        print(f"[warmup] planner branch codes skipped: {type(exc).__name__}", flush=True)


    try:
        from backend.context import branches

        names = branches.branch_names()
        twice = branches.ambiguous(names)
        suppliers = set(branches.supplier_names())
        also = {n.casefold() for n, _ in names if " ".join(n.split()).casefold() in suppliers}
        print(f"[warmup] branch names: {len({n.casefold() for n, _ in names})} for "
              f"{len({c for _, c in names})} code(s); "
              f"{len(twice)} name(s) shared by two codes; "
              f"{len(also)} are also supplier names", flush=True)
    except Exception as exc:
        print(f"[warmup] branch names skipped: {type(exc).__name__}", flush=True)

    try:
        _warm_forecast_libs()
        print("[warmup] forecast libraries warmed", flush=True)
    except Exception as exc:
        print(f"[warmup] forecast library warm-up skipped: {exc}", flush=True)

    try:
        _warm_retrieval()
        _warm_schema()
        print("[warmup] retrieval + schema warmed", flush=True)
    except Exception as exc:
        print(f"[warmup] retrieval warm-up skipped: {exc}", flush=True)

    _WARM = True
    print(f"[warmup] complete in {time.time() - started:.1f}s - "
          "first question is now fast", flush=True)


@asynccontextmanager
async def lifespan(app: FastAPI):


    try:
        _preimport_heavy_modules()
    except Exception as exc:
        print(f"[startup] pre-import skipped: {exc}", flush=True)


    from backend.context.profile import PROFILE_VERSION
    print(f"[startup] company profile version {PROFILE_VERSION}", flush=True)
    from backend.context.glossary import VERSION as GLOSSARY_VERSION
    print(f"[startup] glossary version {GLOSSARY_VERSION}", flush=True)
    
    
    from backend.api.identity import check_secret_at_startup
    check_secret_at_startup()


    from backend.api import chatbot
    from backend.database import checkpoints, traces
    from backend.graph.memory import REQUIRED_MIGRATION_VERSION

    await chatbot.start_memory()
    print(f"[startup] conversation memory ready (checkpoint migration "
          f"{REQUIRED_MIGRATION_VERSION})", flush=True)
    stop_retention = checkpoints.start_daily()
    
    
    traces.start_writer()
    print("[startup] model call traces on", flush=True)

    threading.Thread(target=_warm_everything, name="warmup", daemon=True).start()
    print("[startup] serving now; warming up in the background", flush=True)

    try:
        yield
    finally:
        stop_retention.set()
        traces.stop_writer()
        await chatbot.stop_memory()


app = FastAPI(
    title="Supply Chain Assistant API",
    description="LangGraph chatbot over the company's supply chain database.",
    version="0.1.0",
    lifespan=lifespan,
)


_LOCAL_ORIGIN_REGEX = r"https?://(localhost|127\.0\.0\.1)(:\d+)?"

_extra = os.getenv("CORS_ORIGINS", "")
_explicit_origins = [o.strip() for o in _extra.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_explicit_origins,
    allow_origin_regex=_LOCAL_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router, prefix="/api")


@app.get("/")
def root():
    return {"service": "supply-chain-assistant", "docs": "/docs"}
