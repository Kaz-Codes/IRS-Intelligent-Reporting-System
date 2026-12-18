import json
import re
import threading
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

Name = Tuple[str, str]


def _fold(name: str) -> str:
    return " ".join(str(name).split()).casefold()


def names_from_profile(profile: Dict[str, Any]) -> List[Name]:
    out = []
    for row in (profile or {}).get("branch_names") or []:
        name, code = str(row.get("name") or "").strip(), str(row.get("code") or "").strip()
        if name and code:
            out.append((name, code))
    return out


def supplier_names_from_profile(profile: Dict[str, Any]) -> List[str]:

    return sorted({_fold(n) for n in (profile or {}).get("supplier_names") or [] if n and _fold(n)})


_IMPORT_HQ1 = re.compile(r"import\s*\(\s*hq1\s*\)")

_SUPPLIER_LEAD = re.compile(r"(?:^|[^0-9a-z])(?:from|suppliers?)\s+$")


def ambiguous(names: Iterable[Name]) -> Dict[str, List[str]]:

    codes: Dict[str, set] = {}
    for name, code in names:
        codes.setdefault(_fold(name), set()).add(code)
    return {name: sorted(c) for name, c in codes.items() if len(c) > 1}


def _pattern(name: str) -> "re.Pattern":
    words = [re.escape(w) for w in _fold(name).split(" ")]
    return re.compile(r"(?<![0-9a-z])" + r"\s+".join(words) + r"(?![0-9a-z])")


def resolve(question: str, names: Sequence[Name],
            codes: Optional[Iterable[str]] = None,
            suppliers: Iterable[str] = ()) -> Optional[Dict[str, Any]]:


    text = (question or "").casefold()
    if _IMPORT_HQ1.search(text):
        return None
    supplier_set = {_fold(n) for n in suppliers if n and _fold(n)}
    by_name: Dict[str, set] = {}
    for name, code in names:
        by_name.setdefault(_fold(name), set()).add(code)
    taken: List[Tuple[int, int]] = []
    found_codes, named = set(), []
    for name in sorted(by_name, key=len, reverse=True):
        for match in _pattern(name).finditer(text):
            start, end = match.span()
            if any(start < e and s < end for s, e in taken):
                continue
            taken.append((start, end))
            if name in supplier_set or _SUPPLIER_LEAD.search(text[:start]):
                return None
            found_codes |= by_name[name]
            if name not in named:
                named.append(name)
    if len(found_codes) != 1:
        return None
    code = next(iter(found_codes))
    if codes is not None and code not in set(codes):
        return None
    return {"code": code, "named": named}


_names: Optional[Tuple[Name, ...]] = None
_suppliers: Optional[Tuple[str, ...]] = None
_lock = threading.Lock()
_warned = {"no_names": False}


def load_names() -> Optional[List[Name]]:


    from backend.metadata import data_profile

    try:
        return names_from_profile(data_profile.get_profile())
    except Exception:
        pass
    try:
        if data_profile.PROFILE_PATH.exists():
            return names_from_profile(
                json.loads(data_profile.PROFILE_PATH.read_text(encoding="utf-8")))
    except Exception:
        pass
    return None


def branch_names() -> Tuple[Name, ...]:


    global _names
    if _names is not None:
        return _names
    loaded = load_names()
    if loaded is None:
        if not _warned["no_names"]:
            _warned["no_names"] = True
            print("[branches] data profile unavailable; branch names are not "
                  "resolved by code until it can be read", flush=True)
        return ()
    with _lock:
        _names = tuple(loaded)
    return _names


def supplier_names() -> Tuple[str, ...]:


    global _suppliers
    if _suppliers is not None:
        return _suppliers
    from backend.metadata import data_profile

    profile = None
    try:
        profile = data_profile.get_profile()
    except Exception:
        try:
            if data_profile.PROFILE_PATH.exists():
                profile = json.loads(data_profile.PROFILE_PATH.read_text(encoding="utf-8"))
        except Exception:
            profile = None
    if profile is None:
        return ()
    with _lock:
        _suppliers = tuple(supplier_names_from_profile(profile))
    return _suppliers
