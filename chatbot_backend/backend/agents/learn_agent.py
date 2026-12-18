from typing import List, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from backend.config import EFFORT_ACCURATE, structured_llm
from backend.context import profile
from backend.metadata.schema import get_schema_text
from backend.prompts.learn_prompt import LEARN_SYSTEM_PROMPT, build_learn_prompt
from backend.tools import vector_tools


class TaughtTerm(BaseModel):
    is_definition: bool = Field(
        description="False if the message is not actually teaching a term."
    )
    term: str = Field(description="The word/phrase being defined.")
    meaning: str = Field(description="What it means, in plain language.")
    maps_to: Optional[str] = Field(
        description="Database columns/expression it maps to, from the schema; null if none."
    )
    aliases: List[str] = Field(description="Other words for the same thing.")


def learn_agent(state: dict) -> dict:
    statement = state.get("rewritten_query") or state.get("user_query", "")

    try:
        llm = structured_llm(TaughtTerm, effort=EFFORT_ACCURATE)
        result = llm.invoke(
            [
                SystemMessage(content=profile.system_prompt(
                    LEARN_SYSTEM_PROMPT.format(schema=get_schema_text()), state
                )),
                HumanMessage(content=build_learn_prompt(statement)),
            ]
        )
    except Exception as exc:
        return {
            "taught_ok": False,
            "taught_confirmation": (
                "Sorry, I couldn't save that term just now. Please try again."
            ),
            "error": f"Learn agent failed: {exc}",
        }

    if not result.is_definition or not result.term.strip() or not result.meaning.strip():
        return {
            "taught_ok": False,
            "taught_confirmation": (
                "I didn't catch a clear term to remember. Try phrasing it as "
                "\"X means Y\" or \"we call A as B\"."
            ),
        }

    
    meaning = result.meaning.strip()
    if result.aliases:
        meaning += f" (also: {', '.join(result.aliases)})"


    if state.get("user_id") is None:
        return {
            "taught_ok": False,
            "taught_confirmation": (
                "I can only remember a term for the person who taught it, and I "
                "can't tell who you are in this session. Please sign in and tell "
                "me again — it will be saved to your account only."
            ),
        }

    saved = vector_tools.persist_taught_term(
        term=result.term.strip(),
        meaning=meaning,
        maps_to=(result.maps_to or "").strip(),
        notes="Defined by the user.",
        user_id=state.get("user_id"),
    )

    if not saved:
        return {
            "taught_ok": False,
            "taught_confirmation": "I understood the term but couldn't save it. Please try again.",
        }

    confirmation = f"Got it — I'll remember that **{result.term.strip()}** means {meaning}."
    if (result.maps_to or "").strip():
        confirmation += " I'll use it when answering related questions."

    return {
        "taught_ok": True,
        "taught_term": {
            "term": result.term.strip(),
            "meaning": meaning,
            "maps_to": (result.maps_to or "").strip(),
        },
        "taught_confirmation": confirmation,
    }
