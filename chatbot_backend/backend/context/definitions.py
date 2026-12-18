import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

PATH = Path(__file__).resolve().parents[3] / "calculations.md"
HEADING = "## Measure definitions"

_MARKER = re.compile(r"^<!--\s*ref:\s*([a-z0-9-]+)\s*(?:;\s*also:\s*(.*?))?\s*-->\s*$")


class DefinitionsError(RuntimeError):
    pass


@dataclass(frozen=True)
class Section:
    ref: str
    title: str
    names: Tuple[str, ...]   
    text: str                


def parse(markdown: str) -> Dict[str, Section]:

    lines = markdown.replace("\r\n", "\n").split("\n")
    try:
        start = next(i for i, line in enumerate(lines) if line.strip() == HEADING)
    except StopIteration:
        raise DefinitionsError(f"calculations.md has no '{HEADING}' section")
    sections: Dict[str, Section] = {}
    i = start + 1
    while i < len(lines):
        line = lines[i]
        if line.startswith("## ") or line.strip() == "---":
            break
        if not line.startswith("### "):
            i += 1
            continue
        title = line[4:].strip()
        marker = _MARKER.match(lines[i + 1].strip()) if i + 1 < len(lines) else None
        if not marker:
            raise DefinitionsError(f"calculations.md section '{title}' has no ref marker")
        ref = marker.group(1)
        if ref in sections:
            raise DefinitionsError(f"calculations.md has two sections named '{ref}'")
        also = [w.strip().lower() for w in (marker.group(2) or "").split(",") if w.strip()]
        body: List[str] = []
        j = i + 2
        while j < len(lines) and not lines[j].startswith(("### ", "## ")) \
                and lines[j].strip() != "---":
            body.append(lines[j])
            j += 1
        text = (f"{line}\n" + "\n".join(body)).strip()
        sections[ref] = Section(ref, title, tuple(dict.fromkeys([title.lower(), *also])), text)
        i = j
    if not sections:
        raise DefinitionsError("calculations.md defines no measure")
    return sections


def _load() -> Dict[str, Section]:
    if not PATH.is_file():
        raise DefinitionsError(f"{PATH} is missing: it holds the measure definitions")
    return parse(PATH.read_text(encoding="utf-8"))


SECTIONS: Dict[str, Section] = _load()


def get(ref: str) -> Section:

    return SECTIONS[ref]


def _named(name: str, question: str) -> bool:
    pattern = r"(?<![a-z0-9])" + re.escape(name) + r"(?![a-z0-9])"
    return re.search(pattern, question) is not None


def match(question: str) -> Optional[Section]:


    q = " ".join((question or "").lower().split())
    best: Optional[Tuple[int, Section]] = None
    for section in SECTIONS.values():
        for name in section.names:
            if _named(name, q) and (best is None or len(name) > best[0]):
                best = (len(name), section)
    return best[1] if best else None
