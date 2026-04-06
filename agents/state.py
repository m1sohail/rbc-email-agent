from langgraph.graph import StateGraph, END
from typing import TypedDict

class EmailState(TypedDict):
    email: str
    attachments: list[str]
    category: str
    application_id: str
    application_status: str
    draft_response: str
    new_application_response: str
    content: str
    next_node: str
    documents_validated: bool

