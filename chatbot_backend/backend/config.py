import logging
import os
from functools import lru_cache
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(PROJECT_ROOT / ".env")


class ConfigError(RuntimeError):
    pass


def _required(key: str) -> str:
    value = os.getenv(key, "").strip()
    if not value:
        raise ConfigError(
            f"{key} is not set. Add it to {PROJECT_ROOT / '.env'} and restart."
        )
    return value


def _optional(key: str, default: str) -> str:
    value = os.getenv(key, "").strip()
    return value or default


OPENAI_API_KEY = _required("OPENAI_API_KEY")


PINNED_MODEL = "gpt-5.6-luna"
OPENAI_MODEL = _optional("OPENAI_MODEL", PINNED_MODEL)


_temperature = os.getenv("LLM_TEMPERATURE", "").strip()
LLM_TEMPERATURE = float(_temperature) if _temperature else None


USE_RESPONSES_API = os.getenv("OPENAI_USE_RESPONSES_API", "true").strip().lower() in (
    "1", "true", "yes",
)


LLM_MAX_RETRIES = int(_optional("LLM_MAX_RETRIES", "2"))


LLM_TIMEOUT_S = float(_optional("LLM_TIMEOUT_S", "20"))


LLM_TIMEOUT_ANSWER_S = float(_optional("LLM_TIMEOUT_ANSWER_S", "40"))
LLM_MAX_RETRIES_ANSWER = int(_optional("LLM_MAX_RETRIES_ANSWER", "1"))


LLM_REASONING_EFFORT = _optional("LLM_REASONING_EFFORT", "low")


DB_HOST = _required("DB_HOST")
DB_PORT = _required("DB_PORT")
DB_NAME = _required("DB_NAME")


CHATBOT_RO_USER = _required("CHATBOT_RO_USER")
CHATBOT_RO_PASSWORD = _required("CHATBOT_RO_PASSWORD")
CHATBOT_APP_USER = _required("CHATBOT_APP_USER")
CHATBOT_APP_PASSWORD = _required("CHATBOT_APP_PASSWORD")


CHECKPOINT_RETENTION_DAYS = int(_optional("CHECKPOINT_RETENTION_DAYS", "90"))
if CHECKPOINT_RETENTION_DAYS < 1:
    raise ConfigError("CHECKPOINT_RETENTION_DAYS must be 1 or more.")


TRACE_RETENTION_DAYS = int(_optional("TRACE_RETENTION_DAYS", "90"))
if TRACE_RETENTION_DAYS < 1:
    raise ConfigError("TRACE_RETENTION_DAYS must be 1 or more.")


CACHE_RETENTION_DAYS = int(_optional("CACHE_RETENTION_DAYS", "90"))
if CACHE_RETENTION_DAYS < 1:
    raise ConfigError("CACHE_RETENTION_DAYS must be 1 or more.")


SQL_ROW_LIMIT_DEFAULT = 200
SQL_ROW_LIMIT = int(_optional("SQL_ROW_LIMIT", str(SQL_ROW_LIMIT_DEFAULT)))
if SQL_ROW_LIMIT < 1:
    logging.getLogger(__name__).warning(
        "SQL_ROW_LIMIT is %s; rows are always capped now, so the default %s is used. "
        "Remove the setting or give a positive number.", SQL_ROW_LIMIT, SQL_ROW_LIMIT_DEFAULT)
    SQL_ROW_LIMIT = SQL_ROW_LIMIT_DEFAULT


SQL_TIMEOUT_MS = int(_optional("SQL_TIMEOUT_MS", "30000"))
SQL_MAX_RETRIES = int(_optional("SQL_MAX_RETRIES", "2"))


FISCAL_YEAR_START_MONTH = int(_optional("FISCAL_YEAR_START_MONTH", "7"))
if not 1 <= FISCAL_YEAR_START_MONTH <= 12:
    raise ConfigError("FISCAL_YEAR_START_MONTH must be a month number, 1 to 12.")

COMPANY_TIMEZONE = _optional("COMPANY_TIMEZONE", "Asia/Karachi")
try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    ZoneInfo(COMPANY_TIMEZONE)
except ZoneInfoNotFoundError as exc:
    raise ConfigError(
        f"COMPANY_TIMEZONE {COMPANY_TIMEZONE!r} is not a known time zone. Use an "
        "IANA name such as Asia/Karachi; on Windows the tzdata package must be "
        "installed (chatbot_backend/requirements.txt)."
    ) from exc


ENABLE_COMPUTE = _optional("ENABLE_COMPUTE", "true").lower() in ("1", "true", "yes")


FORECAST_SEASONAL_PERIODS = int(_optional("FORECAST_SEASONAL_PERIODS", "12"))
ENABLE_PROPHET = _optional("ENABLE_PROPHET", "true").lower() in ("1", "true", "yes")


LOG_LLM = _optional("LOG_LLM", "false").lower() in ("1", "true", "yes")


LOG_LLM_MAX_CHARS = int(_optional("LOG_LLM_MAX_CHARS", "1000"))


VECTOR_DIR = _optional("VECTOR_DIR", str(PROJECT_ROOT / ".chroma"))
VECTOR_COLLECTION = _optional("VECTOR_COLLECTION", "supply_chain_knowledge")
EMBEDDING_MODEL = _optional("EMBEDDING_MODEL", "text-embedding-3-small")


EMBEDDING_TIMEOUT_S = float(_optional("EMBEDDING_TIMEOUT_S", "10"))
EMBEDDING_MAX_RETRIES = int(_optional("EMBEDDING_MAX_RETRIES", "3"))
RAG_TOP_K = int(_optional("RAG_TOP_K", "4"))


PERSIST_LEARNED = _optional("PERSIST_LEARNED", "true").lower() in ("1", "true", "yes")
LEARNED_TERMS_PATH = _optional(
    "LEARNED_TERMS_PATH", str(PROJECT_ROOT / "backend" / "metadata" / "learned_terms.json")
)


RAG_MAX_DISTANCE = float(_optional("RAG_MAX_DISTANCE", "0.65"))


ENABLE_QUERY_CACHE = _optional("ENABLE_QUERY_CACHE", "true").lower() in ("1", "true", "yes")


ZERO_ROW_RETRY = _optional("ZERO_ROW_RETRY", "true").lower() in ("1", "true", "yes")


@lru_cache(maxsize=8)
def get_llm(effort: Optional[str] = None, timeout: Optional[float] = None,
            max_retries: Optional[int] = None, structured: bool = False):


    from langchain_openai import ChatOpenAI


    from backend.observability import llm_logger, trace_recorder

    kwargs = {
        "model": OPENAI_MODEL,
        "api_key": OPENAI_API_KEY,
        "use_responses_api": USE_RESPONSES_API,
        "callbacks": [llm_logger, trace_recorder],


        "max_retries": LLM_MAX_RETRIES if max_retries is None else max_retries,
        "timeout": LLM_TIMEOUT_S if timeout is None else timeout,
        "reasoning_effort": effort or LLM_REASONING_EFFORT,
    }
    if LLM_TEMPERATURE is not None:
        kwargs["temperature"] = LLM_TEMPERATURE
    if structured:


        kwargs["disable_streaming"] = True
    return ChatOpenAI(**kwargs)


EFFORT_FAST = _optional("LLM_EFFORT_FAST", "low")       
EFFORT_ACCURATE = _optional("LLM_EFFORT_ACCURATE", "medium")  

EFFORT_PLANNER = _optional("LLM_EFFORT_PLANNER", "medium")

EFFORT_ANSWER = _optional("LLM_EFFORT_ANSWER", EFFORT_ACCURATE)


def structured_llm(schema, effort: Optional[str] = None, *, timeout: Optional[float] = None,
                   max_retries: Optional[int] = None):


    return get_llm(effort, timeout, max_retries, structured=True).with_structured_output(
        schema, method="json_schema", strict=True)


DB_CONNECT_TIMEOUT_S = int(_optional("DB_CONNECT_TIMEOUT_S", "10"))


def _database_url(user: str, password: str):
    from sqlalchemy.engine import URL

    return URL.create(
        "postgresql+psycopg2", username=user, password=password,
        host=DB_HOST, port=int(DB_PORT), database=DB_NAME,
    )


@lru_cache(maxsize=1)
def get_engine():


    from sqlalchemy import create_engine


    return create_engine(
        _database_url(CHATBOT_RO_USER, CHATBOT_RO_PASSWORD),
        pool_pre_ping=True,
        connect_args={
            "connect_timeout": DB_CONNECT_TIMEOUT_S,
            "options": "-c default_transaction_read_only=on",
        },
    )


@lru_cache(maxsize=1)
def get_app_engine():

    from sqlalchemy import create_engine

    return create_engine(
        _database_url(CHATBOT_APP_USER, CHATBOT_APP_PASSWORD),
        pool_pre_ping=True,
        connect_args={"connect_timeout": DB_CONNECT_TIMEOUT_S},
    )
