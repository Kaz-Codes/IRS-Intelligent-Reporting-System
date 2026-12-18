from pathlib import Path


def find_sql():

    here = Path(__file__).resolve()
    for base in here.parents:
        for candidate in (
            base / "chatbot_backend" / "database" / "semantic_views.sql",
            base / "database" / "semantic_views.sql",
        ):
            if candidate.exists():
                return candidate
    return None


def rebuild(conn):


    path = find_sql()
    if path is None:
        raise FileNotFoundError(
            "semantic_views.sql not found in this checkout. The semantic views "
            "are built on the stores tables, so a reload that dropped one "
            "cannot put it back — refusing rather than leaving the chatbot "
            "answering 'relation does not exist'."
        )

    with conn.cursor() as cur:
        cur.execute(path.read_text(encoding="utf-8"))


        cur.execute(
            "SELECT count(*) FROM information_schema.views "
            "WHERE table_schema = 'public' AND left(table_name, 2) = 'v_'"
        )
        return cur.fetchone()[0]
