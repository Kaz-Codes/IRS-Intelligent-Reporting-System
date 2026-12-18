from app.auth.passwords import hash_password
import os
import asyncio
import logging
import time
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect as sa_inspect, select, text

from app.database import Base, SessionLocal, engine


import app.accounts.models
import app.masters.models
import app.imports.models
import app.logistics.models
import app.trucking.models
import app.logs.models
import app.loading.schemas.stores_schemas
import app.loading.schemas.transporter_ledger_schema
import app.reports.models
import app.notifications.models

from app.accounts.models import User, Permission
from app.accounts.permissions import ALL_PERMISSIONS


from app.accounts.routes import router as accounts_router
from app.masters.routes import router as masters_router
from app.imports.routes import router as imports_router
from app.logistics.routes import router as logistics_router
from app.trucking.routes import router as trucking_router
from app.logs.routes import router as logs_router
from app.dashboard.imports.routes import router as imports_dashboard_router
from app.dashboard.logistics.routes import router as logistics_dashboard_router

from app.dashboard.whole.routes import router as overview_dashboard_router
from app.dashboard.purchases.routes import router as purchases_dashboard_router
from app.dashboard.inventory.routes import router as inventory_dashboard_router
from app.dashboard.kpis.routes import router as kpis_router
from app.reports.routes import router as reports_router
from app.notifications.routes import router as notifications_router
from app.chatbot_proxy import router as chatbot_proxy_router


from app.auth.router import router as auth_router
import app.auth.login
import app.auth.logout
import app.auth.heartbeat

from app.logs.middleware import log_requests
from app.notifications.worker import background_loop, liveness as worker_liveness

logger = logging.getLogger(__name__)

load_dotenv()


CREATE_TABLES_ATTEMPTS = 5
CREATE_TABLES_BACKOFF_SECONDS = 2


def schema_is_alembic_managed():


    if not sa_inspect(engine).has_table("alembic_version"):
        return False

    with engine.connect() as connection:
        revision = connection.execute(
            text("SELECT version_num FROM alembic_version LIMIT 1")
        ).scalar()

    return revision is not None


def create_tables():


    for attempt in range(1, CREATE_TABLES_ATTEMPTS + 1):
        try:


            if schema_is_alembic_managed():
                logger.info(
                    "Database is under Alembic control; skipping create_all. "
                    "Run `alembic upgrade head` to change this schema."
                )
                return True

            Base.metadata.create_all(bind=engine)

            if attempt > 1:
                
                
                logger.info(
                    "Database reachable on attempt %s; schema is ready", attempt
                )

            return True

        except Exception:
            last = attempt == CREATE_TABLES_ATTEMPTS

            if not last:


                logger.warning(
                    "Database not reachable on attempt %s of %s; retrying in "
                    "%ss", attempt, CREATE_TABLES_ATTEMPTS,
                    CREATE_TABLES_BACKOFF_SECONDS,
                )
                time.sleep(CREATE_TABLES_BACKOFF_SECONDS)
                continue

            
            logger.exception(
                "Could not reach the database after %s attempts over %ss. "
                "The server is STARTING ANYWAY and will fail per request until "
                "the database is available; pool_pre_ping means it recovers "
                "without a restart once it is. If this persists, check that "
                "PostgreSQL is running and that DB_HOST/DB_PORT/DB_NAME/"
                "DB_USER/DB_PASSWORD in .env are correct.",
                CREATE_TABLES_ATTEMPTS,
                CREATE_TABLES_ATTEMPTS * CREATE_TABLES_BACKOFF_SECONDS,
            )

    return False


def seed_permissions():
    
    
    db = SessionLocal()

    try:
        existing = {name for (name,) in db.execute(select(Permission.name)).all()}

        for name in ALL_PERMISSIONS:
            if name not in existing:
                db.add(Permission(name=name))

        db.commit()

    except Exception as e:
        logger.exception("Unhandled error in app.main.seed_permissions")
        db.rollback()

    finally:
        db.close()


def seed_admin():
    admin_username = os.getenv("ADMIN_USERNAME")
    admin_password = os.getenv("ADMIN_PASSWORD")

    if not admin_username or not admin_password:
        return

    db = SessionLocal()

    try:
        admin_exists = db.execute(
            select(User).where(User.username == admin_username)
        ).scalar_one_or_none()

        if admin_exists:
            return


        db.add(
            User(
                username=admin_username,
                password=hash_password(admin_password),
                is_admin=True,
                is_active=True
            )
        )

        db.commit()

    except Exception as e:
        logger.exception("Unhandled error in app.main.seed_admin")
        db.rollback()

    finally:
        db.close()


_worker_task: asyncio.Task | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _worker_task
    worker = asyncio.create_task(background_loop())
    _worker_task = worker

    try:
        yield

    finally:
        worker.cancel()

        try:
            await worker
        except asyncio.CancelledError:
            pass


app = FastAPI(title="IRS | Intelligent Reporting System", lifespan=lifespan)


ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.middleware("http")(log_requests)


app.include_router(auth_router)
app.include_router(accounts_router)
app.include_router(masters_router)
app.include_router(imports_router)
app.include_router(logistics_router)
app.include_router(trucking_router)
app.include_router(logs_router)
app.include_router(imports_dashboard_router)
app.include_router(logistics_dashboard_router)
app.include_router(overview_dashboard_router)
app.include_router(purchases_dashboard_router)
app.include_router(inventory_dashboard_router)
app.include_router(kpis_router)
app.include_router(reports_router)
app.include_router(notifications_router)
app.include_router(chatbot_proxy_router)


def _worker_health() -> dict:
    state = worker_liveness()

    task = _worker_task
    running = task is not None and not task.done()

    failure = None
    if task is not None and task.done():
        
        try:
            exc = task.exception()
            failure = repr(exc) if exc else "stopped"
        except asyncio.CancelledError:
            failure = "cancelled"

    def iso(value):
        return value.isoformat() if value else None

    return {
        "running": running,
        "started_at": iso(state["started_at"]),
        "last_poll_at": iso(state["last_poll_at"]),
        "last_scan_at": iso(state["last_scan_at"]),
        "polls": state["polls"],
        
        
        "stopped_because": failure,
    }


@app.get("/")
def root():
    return {
        "status_code": 200,
        "detail": "Supply Chain ERP API is running",
        "notification_worker": _worker_health(),
    }


@app.get("/health")
def health():

    return {
        "status_code": 200,
        "detail": "Supply Chain ERP API is running",
        "notification_worker": _worker_health(),
    }


create_tables()
seed_permissions()
seed_admin()
