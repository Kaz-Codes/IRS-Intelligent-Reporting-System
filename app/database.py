from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
import json

from dotenv import load_dotenv
import os

load_dotenv()


def _required(name):


    value = os.getenv(name)
    if not value:
        raise RuntimeError(
            f"{name} is not set. The application reads its database settings "
            f"from a .env file in the project root (see .env.example); a fresh "
            f"checkout has none, because .env is not tracked."
        )
    return value


DATABASE_URL = (
    f"postgresql+psycopg2://"
    f"{_required('DB_USER')}:"
    f"{os.getenv('DB_PASSWORD', '')}@"
    f"{_required('DB_HOST')}:"
    
    
    f"{os.getenv('DB_PORT') or '5432'}/"
    f"{_required('DB_NAME')}"
)


engine = create_engine(
    DATABASE_URL,
    json_serializer=lambda v: json.dumps(v, default=str),
    pool_pre_ping=True,
    pool_recycle=1800,
    pool_size=10,
    max_overflow=20,
)

SessionLocal = sessionmaker(bind=engine)

class Base(DeclarativeBase):
    pass
