import os
from typing import TypedDict
from dotenv import load_dotenv
from langgraph.graph import StateGraph, END
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage
from agents.llm import llm
from agents.state import EmailState

def classify_email(state: EmailState):
    prompt = f"""
    You are a complaint classification assistant.

    Task:
    Classify the complaint narrative into exactly ONE of the allowed Issue categories.

    Allowed Issue categories (must choose one):
    - Status Update
    - New Application

    Rules:
    - Output must be exactly one category from the list (verbatim, same spelling/case).
    - Do not create new categories.
    - If multiple apply, choose the most primary/root cause.
    - If none clearly match, choose the closest category (or "Other" ONLY if "Other" exists in the list).
    - Do not explain reasoning.

    Email:
    {state['email']}
    """

    response = llm.invoke([HumanMessage(content=prompt)])
    return {"category": response.content.strip()}