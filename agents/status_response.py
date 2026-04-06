import os
from typing import TypedDict
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage
from agents.llm import llm
from agents.state import EmailState

def status_response(state: EmailState):
    prompt = f"""
You are a customer service agent responding to a mortgage application inquiry.

- The email category is: {state.get('category')}
- The application number is: {state.get('application_id')}
    - If the application number is missing, politely request that the sender provide it.
- The current status of the application (from our system) is: {state.get('application_status')}
    - If the status is None, please mention that we do not have a record of the application's status and this matter will be esclated to an agent.

Below is the customer's email:
{state.get('email')}

Please draft a concise, professional response that addresses the inquiry, references the application number and status if available, and guides the customer on any next steps. 
"""
    response = llm.invoke([HumanMessage(content=prompt)])
    return {"draft_response": response.content}