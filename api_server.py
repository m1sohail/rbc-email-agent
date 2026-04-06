from fastapi import FastAPI, Request
import asyncio
from agents.state import EmailState
from agent_flow import graph

app = FastAPI()

@app.post("/invoke-graph")
async def invoke_graph(request: Request):
    data = await request.json()
    # You can validate/transform data here as needed
    # For this example, we assume the input matches EmailState fields
    result = await graph.ainvoke(data)
    return result

# To run:
# uvicorn api_server:app --reload
# Then POST to http://localhost:8000/invoke-graph with your input JSON
