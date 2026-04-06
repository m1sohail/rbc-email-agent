import os
import uuid
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage
from agents.state import EmailState
from agents.classify_agent import classify_email
from agents.status_update import status_update
from agents.identifier_check import identifier_check
from agents.route import route
from agents.status_response import status_response
from agents.validate_documents import validate_documents
from agents.new_application_response import new_application_response
from langgraph.graph import StateGraph, END
from langfuse_config import get_callback_handler, get_langfuse_client
import time

#State
builder = StateGraph(EmailState)

#All nodes
builder.add_node("classify", classify_email)
builder.add_node("route", route)
builder.add_node("identifier_check", identifier_check)
builder.add_node("status_response", status_response)
builder.add_node("status_update", status_update)
builder.add_node("validate_documents", validate_documents)
builder.add_node("new_application_response", new_application_response)

#Edges
builder.add_edge("classify", "route") 
builder.add_edge("route", "identifier_check") 
builder.add_edge("identifier_check", "status_update") 
builder.add_edge("status_update", "status_response")
builder.add_edge("route", "validate_documents")
builder.add_edge("validate_documents", "new_application_response")

#Starting point of graph
builder.set_entry_point("classify")

graph = builder.compile()

#Mock data for testing
application_with_id = {
    "email": "Hello,\n\nI submitted my mortgage application two weeks ago and I'm just wondering if there are any updates on the approval status. My application number is 123456.\n\nThanks,\nJane",
    "category": "Status Update"
  }

application_without_id = {
    "email": "Hi,\n\nI recently applied for a mortgage and I wanted to check on the status of my application. Please let me know if there are any updates.\n\nBest,\nJohn",
    "category": "Status Update"
  }

new_application_with_docs =  {
"email": "Hello,\n\nI would like to submit a new mortgage application. My financial documents are attached for your review.\n\nThank you,\nAlex",
"category": "New Application",
"attachments": ["financial_documents.pdf"]
}

application_without_docs = {
    "email": "Hello,\n\nI would like to submit a new mortgage application. Please let me know if you need any financial documents from me.\n\nThank you,\nAlex","category": "New Application"
    }


import asyncio

async def main():
  # --- 3b: Tracing instrumentation ---
  # One CallbackHandler per invocation mirrors reference's per-case OTEL trace.
  # In Langfuse v4, session/user metadata is set via start_as_current_observation().
  session_id = str(uuid.uuid4())
  langfuse = get_langfuse_client()
  handler = get_callback_handler()

  start_time = time.time()
  with langfuse.start_as_current_observation(
      name="email-agent",
      as_type="agent",
      metadata={"session_id": session_id, "entrypoint": "agent_flow.main"},
  ):
      result = await graph.ainvoke(
          application_with_id,
          config={"callbacks": [handler]},
      )
      trace_id = langfuse.get_current_trace_id()
  end_time = time.time()

  # --- 3f: Online score — mirrors reference's post-run score logging ---
  # Log whether the agent produced a recognised category (production quality signal).
  if trace_id:
      category = result.get("category", "")
      score_value = 1.0 if category in ("Status Update", "New Application") else 0.0
      langfuse.create_score(
          trace_id=trace_id,
          name="category_recognized",
          value=score_value,
          comment=f"category='{category}'",
          data_type="NUMERIC",
      )

  # Printing results
  print("Full State:", result)
  print("Category:", result["category"])
  print("Application ID:", result.get("application_id"))
  print("Status Update:", result.get("application_status"))
  print("Documents Validated:", result.get("documents_validated"))
  print("Status Response:\n", result.get("draft_response"))
  print("New Application Response:\n", result.get("new_application_response"))
  print(f"\nTrace ID: {trace_id}")
  print(f"Elapsed:  {end_time - start_time:.2f}s")

  # Flush all buffered Langfuse events before the process exits
  langfuse.flush()

if __name__ == "__main__":
  asyncio.run(main())

