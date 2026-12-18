import json
import re
import threading
from functools import lru_cache
from typing import Any, Dict, Iterable, List, Literal, Optional, Tuple

from pydantic import BaseModel, Field, create_model

from backend.context.clock import Period

BASIS_VALUES = ("value", "quantity", "orders", "delays")
Basis = Literal[BASIS_VALUES]


ORDER_TYPE_VALUES = ("Export", "Local")
OrderType = Literal[ORDER_TYPE_VALUES]


MOVEMENT_TYPE_VALUES = ("Intrafactory", "Outbound", "Inbound")
MovementType = Literal[MOVEMENT_TYPE_VALUES]


REQUISITION_TYPE_VALUES = ("Store", "Engineering")
RequisitionType = Literal[REQUISITION_TYPE_VALUES]


CONSIGNMENT_TYPE_VALUES = ("EFS", "Regular import")
ConsignmentType = Literal[CONSIGNMENT_TYPE_VALUES]


ERP_MODES_OF_SHIPMENT = ("Sea freight FCL", "Sea freight LCL", "Air freight", "Land/courier")
MODE_OF_SHIPMENT_GROUPS = {
    "Sea freight (FCL or LCL)": tuple(m for m in ERP_MODES_OF_SHIPMENT if m.startswith("Sea")),
}
MODE_OF_SHIPMENT_VALUES = ERP_MODES_OF_SHIPMENT + tuple(MODE_OF_SHIPMENT_GROUPS)
ModeOfShipment = Literal[MODE_OF_SHIPMENT_VALUES]


PERIOD_FIELDS = ("period", "period_start", "period_end")

_DESCRIPTIONS = {
    "items": (
        "Item or material names the question names, one entry per item, as the "
        "user wrote them. Empty when no item is named."
    ),
    "branch": (
        "The branch code the question is about, when it names one of the "
        "group's branches; null otherwise."
    ),
    "supplier": "The supplier named in the question, as written; null if none.",
    "customer": "The customer named in the question, as written; null if none.",
    "department": "The department named in the question, as written; null if none.",
    "status": "A status the question filters on, as written; null if none.",
    "period": (
        "The period the question covers, as one token - see PERIOD. Null when "
        "the question states no period; all_time only when the user asks for "
        "every date."
    ),
    "period_start": "YYYY-MM-DD. Only with period 'custom'; null otherwise.",
    "period_end": "YYYY-MM-DD, inclusive. Only with period 'custom'; null otherwise.",
    "top_n": "How many the user asked for in a 'top N' question; null otherwise.",
    "basis": (
        "What a ranking or comparison is measured by, when the user stated it: "
        "value, quantity, orders or delays; null otherwise."
    ),
    "order_type": (
        "Export or Local, when the question is about one kind of logistics order; "
        "null otherwise."
    ),
    "category": (
        "An item category the question names, as written; null if none. EFS or a "
        "regular import is consignment_type, and sea or air is mode_of_shipment, "
        "never a category."
    ),
    "movement_type": (
        "For road movement (trucking): Inbound, Outbound or Intrafactory, when the "
        "question is about one; null otherwise."
    ),
    "requisition_type": (
        "Store or Engineering. Set it only when the user distinguishes store items "
        "from engineering items, or names the S or E reference prefix. Naming "
        "\"store requisitions\" as the kind of document does not set it. Null "
        "otherwise."
    ),
    "consignment_type": (
        "For import consignments: the scheme the goods came in under, EFS (Export "
        "Facilitation Scheme) or Regular import, when the question names one; null "
        "otherwise."
    ),
    "mode_of_shipment": (
        "For import consignments: how the goods were shipped, when the question "
        "names it. 'Sea freight (FCL or LCL)' when it says sea without full or "
        "less-than container load; null otherwise."
    ),
    "comparison": (
        "What is set against what, when the question compares several things; "
        "null otherwise. Never on a subtask that names only one item."
    ),
}


@lru_cache(maxsize=8)
def entities_model(branch_codes: Tuple[str, ...]) -> type:


    branch_type: Any = Optional[Literal[tuple(branch_codes)]] if branch_codes else None
    fields = {
        "items": (List[str], Field(description=_DESCRIPTIONS["items"])),
        "branch": (branch_type, Field(description=_DESCRIPTIONS["branch"])),
        "supplier": (Optional[str], Field(description=_DESCRIPTIONS["supplier"])),
        "customer": (Optional[str], Field(description=_DESCRIPTIONS["customer"])),
        "department": (Optional[str], Field(description=_DESCRIPTIONS["department"])),
        "status": (Optional[str], Field(description=_DESCRIPTIONS["status"])),
        "period": (Optional[Period], Field(description=_DESCRIPTIONS["period"])),
        "period_start": (Optional[str], Field(description=_DESCRIPTIONS["period_start"])),
        "period_end": (Optional[str], Field(description=_DESCRIPTIONS["period_end"])),
        "top_n": (Optional[int], Field(description=_DESCRIPTIONS["top_n"])),
        "basis": (Optional[Basis], Field(description=_DESCRIPTIONS["basis"])),
        "order_type": (Optional[OrderType], Field(description=_DESCRIPTIONS["order_type"])),
        "category": (Optional[str], Field(description=_DESCRIPTIONS["category"])),
        "movement_type": (Optional[MovementType],
                          Field(description=_DESCRIPTIONS["movement_type"])),
        "requisition_type": (Optional[RequisitionType],
                             Field(description=_DESCRIPTIONS["requisition_type"])),
        "consignment_type": (Optional[ConsignmentType],
                             Field(description=_DESCRIPTIONS["consignment_type"])),
        "mode_of_shipment": (Optional[ModeOfShipment],
                             Field(description=_DESCRIPTIONS["mode_of_shipment"])),
        "comparison": (Optional[str], Field(description=_DESCRIPTIONS["comparison"])),
    }
    return create_model(
        "Entities",
        __base__=BaseModel,
        __doc__="Business entities named in the question. Only what was said.",
        **fields,
    )


FIELDS = tuple(entities_model(()).model_fields)


def blank() -> Dict[str, Any]:

    return {name: ([] if name == "items" else None) for name in FIELDS}


def items_of(entities: Optional[Dict[str, Any]]) -> List[str]:


    entities = entities or {}
    value = entities.get("items")
    if value is None:
        value = entities.get("item")
    if not value:
        return []
    if isinstance(value, str):
        value = [value]
    return [v.strip() for v in value if isinstance(v, str) and v.strip()]


def named(entities: Optional[Dict[str, Any]]) -> Dict[str, Any]:

    return {k: v for k, v in (entities or {}).items() if v not in (None, "", [])}


def branch_codes_from_profile(profile: Dict[str, Any]) -> Tuple[str, ...]:
    codes = {str(c).strip() for c in (profile or {}).get("branch_codes") or [] if str(c).strip()}
    return tuple(sorted(codes))


_codes: Optional[Tuple[str, ...]] = None
_codes_lock = threading.Lock()
_warned = {"no_codes": False}


def set_branch_codes(codes: Iterable[str]) -> None:
    global _codes
    with _codes_lock:
        _codes = tuple(sorted({c for c in codes}))


def load_branch_codes() -> Optional[Tuple[str, ...]]:


    from backend.metadata import data_profile

    try:
        return branch_codes_from_profile(data_profile.get_profile())
    except Exception:
        pass
    try:
        if data_profile.PROFILE_PATH.exists():
            return branch_codes_from_profile(
                json.loads(data_profile.PROFILE_PATH.read_text(encoding="utf-8")))
    except Exception:
        pass
    return None


def branch_codes() -> Tuple[str, ...]:


    if _codes is not None:
        return _codes
    loaded = load_branch_codes()
    if loaded is None:
        if not _warned["no_codes"]:
            _warned["no_codes"] = True
            print("[entities] data profile unavailable; branch can only be null "
                  "until it can be read", flush=True)
        return ()
    set_branch_codes(loaded)
    return _codes


def _text(value: Any) -> Optional[str]:
    text = re.sub(r"\s+", " ", str(value)).strip().casefold()
    return text or None


def canonical(entities: Optional[Dict[str, Any]]) -> Dict[str, Any]:

    out: Dict[str, Any] = {}
    for key, value in (entities or {}).items():
        if key in PERIOD_FIELDS:
            continue
        if key == "item":
            key = "items"
            if (entities or {}).get("items"):
                continue
        if value is None or value == "" or value == []:
            continue
        if isinstance(value, bool) or isinstance(value, int):
            out[key] = value
        elif isinstance(value, (list, tuple, set)):
            values = sorted({t for t in (_text(v) for v in value) if t})
            if values:
                out[key] = values
        else:
            text = _text(value)
            if text:
                out[key] = text
    return out


def cache_key(entities: Optional[Dict[str, Any]]) -> str:

    form = canonical(entities)
    return json.dumps(form, sort_keys=True, separators=(",", ":")) if form else ""
