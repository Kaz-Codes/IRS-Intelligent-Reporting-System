DEFAULT_PAGE_SIZE = 50


MAX_PAGE_SIZE = 500


def matches_search(item, term):


    haystack = " ".join(
        str(item.get(field) or "") for field in ("reference", "detail", "meta", "badge")
    )
    return term in haystack.lower()


def search_filter(items, term):


    term = (term or "").strip().lower()
    if not term:
        return items
    return [item for item in items if matches_search(item, term)]


def sql_search_clause(term, *columns):


    term = (term or "").strip()
    if not term:
        return None

    from sqlalchemy import or_

    pattern = f"%{term}%"
    return or_(*[col.ilike(pattern) for col in columns if col is not None])


def clamp(page=None, page_size=None):

    page = max(1, int(page or 1))
    size = int(page_size or DEFAULT_PAGE_SIZE)
    size = max(1, min(size, MAX_PAGE_SIZE))
    return page, size


def page_count(total, page_size):
    return (total + page_size - 1) // page_size if page_size else 0


def paginate(rows, page=None, page_size=None, total=None,
             unit="record", groups=None, group_unit=None):


    page, size = clamp(page, page_size)
    count = len(rows) if total is None else total
    start = (page - 1) * size

    return {
        "total": count,
        "unit": unit,
        "groups": groups,
        "group_unit": group_unit,
        "page": page,
        "page_size": size,
        "pages": page_count(count, size),
        "items": rows[start:start + size] if total is None else list(rows),
    }


def empty(page=None, page_size=None, unit="record"):
    return paginate([], page, page_size, unit=unit)
