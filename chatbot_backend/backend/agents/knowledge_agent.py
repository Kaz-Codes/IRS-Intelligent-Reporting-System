from typing import List

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from backend.agents.item_resolution_agent import _as_item_list
from backend.config import EFFORT_ACCURATE, structured_llm
from backend.context import entities as entities_mod
from backend.context import profile
from backend.metadata.schema import get_schema_text
from backend.tools.postgres_tools import find_items_by_name
from backend.prompts.knowledge_prompt import (
    KNOWLEDGE_SYSTEM_PROMPT,
    build_knowledge_prompt,
)


class InferredKnowledge(BaseModel):
    mapping_notes: List[str] = Field(
        description="One note per business term: what it means and which column holds it.",
    )
    confident: bool = Field(
        description="False when the schema does not support the question or the mapping is a guess.",
    )


def knowledge_agent(state: dict) -> dict:
    question = state.get("rewritten_query") or state.get("user_query", "")
    entities = state.get("entities") or {}

    body = KNOWLEDGE_SYSTEM_PROMPT.format(schema=get_schema_text())

    try:
        llm = structured_llm(InferredKnowledge, effort=EFFORT_ACCURATE)
        result = llm.invoke(
            [
                SystemMessage(content=profile.system_prompt(body, state)),
                HumanMessage(
                    content=build_knowledge_prompt(
                        question, state.get("intent", ""), entities_mod.named(entities)
                    )
                ),
            ]
        )
    except Exception:
        
        
        return {"context": [], "knowledge_inferred": True}

    notes = [note for note in result.mapping_notes if note.strip()]

    if not notes:
        return {
            "route": "clarify",
            "clarification_question": (
                "I couldn't find anything in our data that matches what you're "
                "asking. Could you rephrase it, or tell me which term or area "
                "you mean?"
            ),
            "context": [],
            "knowledge_inferred": True,
            "knowledge_confident": False,
        }

    if not result.confident:


        item_terms = entities_mod.items_of(entities)
        terms = item_terms or [t for t in (state.get("unknown_terms") or []) if t.strip()]


        matched_term, matches = None, []
        for candidate_term in terms:
            try:
                found = (find_items_by_name(candidate_term, limit=5) or {}).get("rows") or []
            except Exception:
                found = []
            if found:
                matched_term, matches = candidate_term, found
                break

        if matched_term:
            codes = [m.get("item_code") for m in matches if m.get("item_code")]
            return {
                "context": [
                    f"'{matched_term}' IS a real material in the item master "
                    f"({len(codes)} matching item code(s): "
                    f"{', '.join(str(c) for c in codes[:5])}). Do not ask "
                    f"the user what it means. Answer it as an item "
                    f"question: v_item_demand_picture carries its stock, "
                    f"3-month issuance, days of cover, open demand and "
                    f"their statuses, inbound ETA and the shortfall. "
                    f"Match with item_name ~* '[[:<:]]<word>s?[[:>:]]'.",
                    *(result.mapping_notes or []),
                ],
                "knowledge_notes": result.mapping_notes,
                "knowledge_inferred": True,
                "knowledge_confident": True,
            }

        term = terms[0] if terms else ""
        subject = f'"{term}"' if term else "one of the terms in your question"
        return {
            "route": "clarify",
            "clarification_question": (
                f"I don't have a documented definition for {subject} in our data, "
                "so I'd be guessing at where to look. Could you tell me what it "
                "refers to - for example which records it lives in, or which "
                "figure you'd expect the answer to come from?"
            ),
            "clarification_options": [],
            "context": [],
            "knowledge_inferred": True,
            "knowledge_confident": False,
            "knowledge_notes": notes,
        }

    
    header = (
        "The following mappings were inferred from the database schema because no "
        "documented company terminology matched this question. Treat them as "
        "working assumptions:"
    )

    return {
        "context": [header, *notes],
        "knowledge_inferred": True,
        "knowledge_confident": True,
        
        "knowledge_notes": notes,
    }
