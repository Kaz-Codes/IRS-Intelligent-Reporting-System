def fold(raw):


    if raw is None:
        return None
    key = str(raw).strip().upper()
    return key or None


def display_names(names):


    votes = {}
    for raw in names:
        key = fold(raw)
        if key is None:
            continue
        text = str(raw).strip()
        counts = votes.setdefault(key, {})
        counts[text] = counts.get(text, 0) + 1
    
    
    return {
        key: sorted(counts, key=lambda t: (-counts[t], t))[0]
        for key, counts in votes.items()
    }


def customer_label(raw, display):


    if raw is None:
        return None
    key = fold(raw)
    if key is None:
        return None
    return display.get(key, str(raw).strip())


def expand_customer_filter(names):


    if not names:
        return names
    return sorted({f for f in (fold(n) for n in names) if f})
