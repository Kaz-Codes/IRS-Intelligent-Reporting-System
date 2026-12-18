from typing import Optional, Annotated, Any, Dict, List, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.channels.untracked_value import UntrackedValue
from langgraph.graph.message import add_messages


def _untracked() -> UntrackedValue:


    return UntrackedValue(object, guard=False)


class ChatState(TypedDict, total=False):
    
    messages: Annotated[List[AnyMessage], add_messages]
    user_query: str


    turn_query: str


    rewritten_query: str
    route: str                  
    intent: str
    domain: str
    entities: Dict[str, Any]
    clarification_question: str
    clarification_options: List[str]


    period: Dict[str, Any]
    
    
    as_of: str


    turn_date: str
    
    
    unknown_terms: List[str]


    subtasks: List[Dict[str, Any]]
    
    subtask_results: Annotated[List[Dict[str, Any]], _untracked()]


    current_subtask: Dict[str, Any]


    user_id: Optional[int]


    user: Optional[Dict[str, Any]]
    
    
    permission_denied: str

    context: List[str]
    knowledge_inferred: bool    
    knowledge_confident: bool
    knowledge_notes: List[str]  


    item_context: List[str]

    
    taught_ok: bool
    taught_term: Dict[str, Any]
    taught_confirmation: str


    preference_request: Dict[str, Any]
    
    
    preference_proposal: Dict[str, Any]
    preference_reply: str       
    preference_outcome: str     


    pending_preference: Dict[str, Any]


    pending_item_choice: Dict[str, Any]
    
    
    branch_override: Dict[str, Any]


    predicted_analysis: Dict[str, Any]

    
    sql: str
    sql_explanation: str
    tables_used: List[str]
    limit_is_user_requested: bool  
    sql_error: str
    sql_attempts: int
    
    retrieved_data: Annotated[List[Dict[str, Any]], _untracked()]
    columns: List[str]
    row_count: int
    truncated: bool


    facts: Annotated[Dict[str, Any], _untracked()]
    
    
    sql_from_cache: bool


    sql_cache_key: str
    sql_cache_owner: Optional[int]


    zero_row_hint: str
    zero_row_retried: bool


    period_guard_retried: bool


    sql_follow_up: bool


    item_codes: List[str]
    
    
    sql_params: Dict[str, Any]


    metric_rendered: bool
    
    
    scope: Dict[str, Any]
    
    
    reply_suffix: str


    turn_scope: Dict[str, Any]
    
    
    last_sql: str


    summary: str
    summary_log: List[Dict[str, Any]]
    turn_count: int
    
    
    period_stated: bool


    follow_up: str

    
    documents: List[str]

    
    analysis_type: str          
    focus_points: List[str]     
    charts: List[Dict[str, Any]]  
    forecast_needed: bool
    forecast_skipped_reason: str
    forecast_spec: Dict[str, Any]   
    forecast_result: Dict[str, Any]
    reorder_result: Dict[str, Any]  

    
    needs_computation: bool
    computation_task: str
    computation_code: str           
    computation_explanation: str
    
    computation_result: Annotated[Any, _untracked()]
    computation_error: str
    computation_attempts: int

    
    final_response: str
    error: str


    answer_check: Dict[str, Any]
    answer_reply: Annotated[Dict[str, Any], _untracked()]


def fresh_turn() -> Dict[str, Any]:


    return {
        "turn_query": "",
        "rewritten_query": "",
        "route": "",
        "intent": "",
        "domain": "",
        "entities": {},
        "clarification_question": "",
        "clarification_options": [],
        "period": {},
        "period_stated": False,
        "follow_up": "new",
        "as_of": "",
        "turn_date": "",
        "unknown_terms": [],
        "subtasks": [],
        "subtask_results": [],
        "current_subtask": {},
        "predicted_analysis": {},
        "context": [],
        "knowledge_inferred": False,
        "knowledge_confident": False,
        "knowledge_notes": [],
        "item_context": [],
        "taught_ok": False,
        "taught_term": {},
        "taught_confirmation": "",
        "preference_request": {},
        "preference_proposal": {},
        "preference_reply": "",
        "preference_outcome": "",
        "pending_item_choice": {},
        "branch_override": {},
        "sql": "",
        "sql_explanation": "",
        "tables_used": [],
        "limit_is_user_requested": False,
        "sql_error": "",
        "sql_attempts": 0,
        "retrieved_data": [],
        "columns": [],
        "row_count": 0,
        "truncated": False,
        "sql_from_cache": False,
        "sql_cache_key": "",
        "sql_cache_owner": None,
        "zero_row_hint": "",
        "zero_row_retried": False,
        "period_guard_retried": False,
        "sql_follow_up": False,
        "item_codes": [],
        "sql_params": {},
        "metric_rendered": False,
        "scope": {},
        "facts": {},
        "answer_check": {},
        "answer_reply": {},
        "reply_suffix": "",
        "documents": [],
        "analysis_type": "",
        "focus_points": [],
        "charts": [],
        "forecast_needed": False,
        "forecast_skipped_reason": "",
        "forecast_spec": {},
        "forecast_result": {},
        "reorder_result": {},
        "needs_computation": False,
        "computation_task": "",
        "computation_code": "",
        "computation_explanation": "",
        "computation_result": None,
        "computation_error": "",
        "computation_attempts": 0,
        "final_response": "",
        "error": "",
    }


def fresh_subtask() -> Dict[str, Any]:


    return {
        "predicted_analysis": {},
        "permission_denied": "",
        "sql": "",
        "sql_explanation": "",
        "tables_used": [],
        "limit_is_user_requested": False,
        "sql_error": "",
        "sql_attempts": 0,
        "retrieved_data": [],
        "columns": [],
        "row_count": 0,
        "truncated": False,
        "sql_from_cache": False,
        "sql_cache_key": "",
        "sql_cache_owner": None,
        "zero_row_hint": "",
        "zero_row_retried": False,
        "period_guard_retried": False,
        "sql_follow_up": False,
        "item_codes": [],
        "sql_params": {},
        "metric_rendered": False,
        "scope": {},
        "facts": {},
        "context": [],
        "knowledge_inferred": False,
        "knowledge_confident": False,
        "knowledge_notes": [],
        "item_context": [],
        "analysis_type": "",
        "focus_points": [],
        "charts": [],
        "forecast_needed": False,
        "forecast_skipped_reason": "",
        "forecast_spec": {},
        "forecast_result": {},
        "reorder_result": {},
        "needs_computation": False,
        "computation_task": "",
        "computation_code": "",
        "computation_explanation": "",
        "computation_result": None,
        "computation_error": "",
        "computation_attempts": 0,


        "error": "",
    }
