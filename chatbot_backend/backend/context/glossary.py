import hashlib
import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

GLOSSARY_PATH = Path(__file__).with_name("glossary_terms.json")
TARGET_ENTRY_CHARS = 600
MAX_ENTRY_CHARS = 900
STATUSES = ("approved", "draft", "retired")
SOURCES = ("existing", "business 2026-11-20")
FIELDS = ("term", "aliases", "definition", "mapping", "rule", "status", "source")

COMPANY_HEADER = (
    "COMPANY GLOSSARY. Approved company terms: what each word means here and "
    "where it lives in the data."
)
USER_HEADER = (
    "TERMS TAUGHT BY THIS USER. They apply to this user's questions only; where "
    "one conflicts with the company glossary, the company glossary wins."
)

log = logging.getLogger(__name__)


class GlossaryError(RuntimeError):
    pass


@dataclass(frozen=True)
class Term:
    term: str
    aliases: Tuple[str, ...]
    definition: str
    mapping: str
    rule: str
    status: str
    source: str

    def render(self) -> str:

        head = f"TERM: {self.term}"
        if self.aliases:
            head += f" (also: {'; '.join(self.aliases)})"
        lines = [head, f"Definition: {self.definition}", f"Mapping: {self.mapping}"]
        if self.rule:
            lines.append(f"Rule: {self.rule}")
        return "\n".join(lines)


def _term(entry: Any, index: int) -> Term:

    where = f"entry {index + 1}"
    if not isinstance(entry, dict):
        raise GlossaryError(f"{where} is not an object")
    extra = set(entry) - set(FIELDS)
    if extra:
        raise GlossaryError(f"{where} has extra fields: {sorted(extra)}")
    for name in ("term", "definition", "mapping"):
        if not isinstance(entry.get(name), str) or not entry[name].strip():
            raise GlossaryError(f"{where} needs a non-empty {name}")
    where = f"entry {index + 1} ({entry['term']})"
    aliases = entry.get("aliases", [])
    if not isinstance(aliases, list) or not all(isinstance(a, str) and a.strip() for a in aliases):
        raise GlossaryError(f"{where}: aliases must be a list of words")
    rule = entry.get("rule", "")
    if not isinstance(rule, str) or "\n" in rule:
        raise GlossaryError(f"{where}: rule must be one rule on one line")
    if entry.get("status") not in STATUSES:
        raise GlossaryError(f"{where}: status must be one of {STATUSES}")
    if entry.get("source") not in SOURCES:
        raise GlossaryError(f"{where}: source must be one of {SOURCES}")
    term = Term(
        term=entry["term"].strip(),
        aliases=tuple(a.strip() for a in aliases),
        definition=entry["definition"].strip(),
        mapping=entry["mapping"].strip(),
        rule=rule.strip(),
        status=entry["status"],
        source=entry["source"],
    )
    size = len(term.render())
    if size > MAX_ENTRY_CHARS:
        raise GlossaryError(f"{where} is {size} characters, over the limit of {MAX_ENTRY_CHARS}")
    return term


def load_glossary(path: Path = GLOSSARY_PATH) -> Tuple[Term, ...]:

    if not path.is_file():
        raise GlossaryError(
            f"The glossary is missing: {path}. It ships with the code; restore it "
            "from the repository."
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise GlossaryError(f"The glossary is not valid JSON: {path} ({exc})") from exc
    if not isinstance(data, list):
        raise GlossaryError(f"The glossary must be a list of terms: {path}")
    if not data:
        raise GlossaryError(f"The glossary has no terms: {path}")
    terms = tuple(_term(entry, i) for i, entry in enumerate(data))
    seen = set()
    for term in terms:
        key = term.term.lower()
        if key in seen:
            raise GlossaryError(f"The term '{term.term}' appears twice in {path}")
        seen.add(key)
    return terms


def glossary_version(path: Path = GLOSSARY_PATH) -> str:

    text = path.read_text(encoding="utf-8")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


TERMS = load_glossary()
VERSION = glossary_version()
_COMPANY_TEXT = "\n\n".join(
    [COMPANY_HEADER, *(t.render() for t in TERMS if t.status == "approved")]
)
log.info("glossary loaded, version %s", VERSION)


def company_text() -> str:

    return _COMPANY_TEXT


def _learned_entries() -> List[Dict[str, Any]]:
    from backend.tools.vector_tools import load_learned

    return load_learned()


def user_terms(user_id: Optional[int]) -> List[Dict[str, Any]]:

    if user_id is None:
        return []
    owner = int(user_id)
    return [
        entry for entry in _learned_entries()
        if entry.get("source") == "taught"
        and entry.get("term")
        and int(entry.get("user_id") or 0) == owner
        and owner != 0
    ]


def user_text(user_id: Optional[int]) -> str:

    entries = user_terms(user_id)
    if not entries:
        return ""
    blocks = [USER_HEADER]
    for entry in entries:
        lines = [f"TERM: {entry['term']}", f"Definition: {entry.get('meaning', '')}"]
        if entry.get("maps_to"):
            lines.append(f"Mapping: {entry['maps_to']}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def full_text(user_id: Optional[int]) -> str:

    return "\n\n".join(part for part in (company_text(), user_text(user_id)) if part)
