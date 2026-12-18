from backend.config import RAG_TOP_K
from backend.context import definitions
from backend.tools import vector_tools


def definition_document(question: str):

    section = definitions.match(question)
    if section is None:
        return None
    return ("THE SYSTEM'S DEFINITION of this measure (calculations.md, section "
            f"'{section.title}'). Answer how it is calculated from this text:\n\n"
            f"{section.text}")


def rag_agent(state: dict) -> dict:
    question = state.get("rewritten_query") or state.get("user_query", "")
    definition = definition_document(state.get("user_query") or question) \
        or definition_document(question)

    
    documents = vector_tools.search(question, top_k=RAG_TOP_K, kind="doc")

    if definition:
        return {"documents": [definition, *(documents or [])]}

    if not documents:
        
        
        return {"documents": [NO_DOCUMENT_NOTE]}

    return {"documents": documents}


NO_DOCUMENT_NOTE = (
    "No company document matched this question. Answer from the company "
    "glossary or profile in your instructions if they cover it; otherwise say "
    "plainly that it is not documented."
)
