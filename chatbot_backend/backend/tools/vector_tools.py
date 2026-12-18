import json
import sys
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from backend.config import (
    EMBEDDING_MODEL,
    EMBEDDING_TIMEOUT_S,
    EMBEDDING_MAX_RETRIES,
    LEARNED_TERMS_PATH,
    OPENAI_API_KEY,
    PERSIST_LEARNED,
    RAG_MAX_DISTANCE,
    RAG_TOP_K,
    VECTOR_COLLECTION,
    VECTOR_DIR,
)


@lru_cache(maxsize=1)
def _embeddings():


    from langchain_openai import OpenAIEmbeddings

    return OpenAIEmbeddings(
        model=EMBEDDING_MODEL,
        api_key=OPENAI_API_KEY,
        timeout=EMBEDDING_TIMEOUT_S,
        max_retries=EMBEDDING_MAX_RETRIES,
    )


@lru_cache(maxsize=1)
def get_collection():

    try:
        import chromadb
    except ImportError:
        return None

    try:
        client = chromadb.PersistentClient(path=VECTOR_DIR)
        return client.get_or_create_collection(
            name=VECTOR_COLLECTION,
            metadata={"hnsw:space": "cosine"},
        )
    except Exception:
        
        return None


def is_available() -> bool:

    collection = get_collection()
    try:
        return collection is not None and collection.count() > 0
    except Exception:
        return False


def add_documents(
    texts: List[str],
    kind: str = "doc",
    metadatas: Optional[List[Dict[str, Any]]] = None,
    ids: Optional[List[str]] = None,
    id_prefix: str = "",
) -> int:

    collection = get_collection()
    if collection is None:
        raise RuntimeError("Chroma is not installed. Run: pip install chromadb")
    if not texts:
        return 0

    vectors = _embeddings().embed_documents(texts)
    ids = ids or [f"{id_prefix or kind}-{i}" for i in range(len(texts))]

    metas = metadatas or [{} for _ in texts]
    for meta in metas:
        meta.setdefault("kind", kind)

    
    collection.upsert(ids=ids, documents=texts, embeddings=vectors, metadatas=metas)
    return len(texts)


def search(
    query: str,
    top_k: int = RAG_TOP_K,
    kind: Optional[Union[str, List[str]]] = None,
    max_distance: float = RAG_MAX_DISTANCE,
) -> List[str]:


    collection = get_collection()
    if collection is None or not is_available():
        return []

    if kind is None:
        where = None
    elif isinstance(kind, (list, tuple)):
        where = {"kind": {"$in": list(kind)}}
    else:
        where = {"kind": kind}

    try:
        vector = _embeddings().embed_query(query)
        result = collection.query(query_embeddings=[vector], n_results=top_k, where=where)
        documents = (result.get("documents") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]

        if not distances:  
            return list(documents)

        return [
            document
            for document, distance in zip(documents, distances)
            if distance <= max_distance
        ]
    except Exception:
        return []


def _learned_path() -> Path:
    return Path(LEARNED_TERMS_PATH)


def load_learned() -> List[Dict[str, Any]]:


    path = _learned_path()
    if not path.exists():
        seed = path.with_name("learned_terms.seed.json")
        if seed.exists():
            try:
                return json.loads(seed.read_text(encoding="utf-8")) or []
            except (json.JSONDecodeError, OSError):
                return []
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8")) or []
    except (json.JSONDecodeError, OSError):
        return []


def _write_learned(entries: List[Dict[str, Any]]) -> None:
    path = _learned_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(entries, indent=2, ensure_ascii=False), encoding="utf-8")


def _norm(text: str) -> str:
    return " ".join((text or "").lower().split())


COMPANY_WIDE = 0


def _owner_or_none(user_id: Optional[int]) -> Optional[int]:


    if user_id is None:
        return None
    return int(user_id)


def persist_learned_term(
    question: str, notes: List[str], confident: bool = True,
    user_id: Optional[int] = None,
) -> bool:


    notes = [n for n in (notes or []) if n and n.strip()]
    if not PERSIST_LEARNED or not question or not notes:
        return False


    owner = _owner_or_none(user_id)
    if owner is None:
        return False

    entries = load_learned()
    key = _norm(question)
    entries = [
        e
        for e in entries
        if not (
            _norm(e.get("question", "")) == key
            and int(e.get("user_id") or COMPANY_WIDE) == owner
        )
    ]
    entry = {
        "question": question,
        "notes": notes,
        "source": "inferred",
        "confident": bool(confident),
        "user_id": owner,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    entries.append(entry)
    return _save(entries)


def persist_taught_term(
    term: str, meaning: str, maps_to: str = "", notes: str = "",
    user_id: Optional[int] = None,
) -> bool:


    if not PERSIST_LEARNED or not term or not meaning:
        return False


    owner = _owner_or_none(user_id)
    if owner is None:
        return False

    entries = load_learned()
    key = _norm(term)
    
    
    entries = [
        e
        for e in entries
        if not (
            _norm(e.get("term", "")) == key
            and int(e.get("user_id") or COMPANY_WIDE) == owner
        )
    ]
    entry = {
        "term": term,
        "meaning": meaning,
        "maps_to": maps_to,
        "notes": notes,
        "source": "taught",
        "confident": True,
        "user_id": owner,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    entries.append(entry)
    return _save(entries)


def _save(entries: List[Dict[str, Any]]) -> bool:

    try:
        _write_learned(entries)
    except Exception:
        return False
    return True


def clear_learned() -> int:


    collection = get_collection()
    removed = 0

    if collection is not None:
        try:
            existing = collection.get(where={"kind": "learned"}, include=[])
            ids = existing.get("ids") or []
            if ids:
                collection.delete(ids=ids)
            removed = len(ids)
        except Exception:
            pass

    _write_learned([])
    return removed


RETIRED_KINDS = ("term", "learned")
RETIRED_SEED_RECORD = ".seed_state.json"


def ensure_seeded() -> Dict[str, Any]:


    collection = get_collection()
    if collection is None:
        return {"ok": False, "reason": "vector store unavailable"}

    removed = 0
    try:
        existing = collection.get(where={"kind": {"$in": list(RETIRED_KINDS)}}, include=[])
        ids = existing.get("ids") or []
        if ids:
            collection.delete(ids=ids)
        removed = len(ids)
    except Exception:
        return {"ok": False, "reason": "could not read the vector store"}


    try:
        (Path(VECTOR_DIR) / RETIRED_SEED_RECORD).unlink(missing_ok=True)
    except OSError:
        pass
    return {"ok": True, "removed_retired": removed}


if __name__ == "__main__":
    args = set(sys.argv[1:])
    if "--list-learned" in args:
        learned = load_learned()
        print(f"{len(learned)} learned entr(ies) in {LEARNED_TERMS_PATH}:")
        for e in learned:
            src = e.get("source", "inferred")
            if e.get("term"):
                print(f"  - [{src}] TERM '{e['term']}' = {e.get('meaning', '')}")
                if e.get("maps_to"):
                    print(f"        maps_to: {e['maps_to']}")
            else:
                print(f"  - [{src}] Q: {e.get('question')}")
                for n in e.get("notes", []):
                    print(f"        {n}")
    elif "--clear-learned" in args:
        removed = clear_learned()
        print(f"Cleared {removed} learned mapping(s).")
    else:
        print(ensure_seeded())
