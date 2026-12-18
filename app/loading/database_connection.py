import os

import psycopg2
from dotenv import load_dotenv

load_dotenv()


def _required(name):


    value = os.getenv(name)
    if not value:
        raise RuntimeError(
            f"{name} is not set. The loading scripts read their database "
            f"settings from a .env file in the project root (see .env.example); "
            f"a fresh checkout has none, because .env is not tracked."
        )
    return value


connection = psycopg2.connect(
    host=_required("DB_HOST"),
    port=os.getenv("DB_PORT") or "5432",
    dbname=_required("DB_NAME"),
    user=_required("DB_USER"),
    password=os.getenv("DB_PASSWORD", ""),
)

print("Connected successfully!")

cursor = connection.cursor()
