import os
from typing import TypedDict
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage
from agents.llm import llm
from agents.state import EmailState

def validate_documents(state: EmailState):
    """
    Checks if there are any attachments to the email.
    Returns {'documents_validated': True} if 'financial_documents.pdf' is present, else {'documents_validated': False}.
    """
    # Check for mention of 'financial_documents.pdf' in the attachments
    attachments = state.get('attachments', [])
    if "financial_documents.pdf" in attachments:
        return {"documents_validated": True}
    else:
        return {"documents_validated": False}