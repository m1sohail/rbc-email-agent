
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
import uvicorn
import json
from agents.state import EmailState
from agents.classify_agent import classify_email
from agents.status_update import status_update
from agents.identifier_check import identifier_check
from agents.route import route
from agents.status_response import status_response
from agents.validate_documents import validate_documents
from agents.new_application_response import new_application_response
from langgraph.graph import StateGraph, END

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Build the graph
builder = StateGraph(EmailState)
builder.add_node("classify", classify_email)
builder.add_node("route", route)
builder.add_node("identifier_check", identifier_check)
builder.add_node("status_response", status_response)
builder.add_node("status_update", status_update)
builder.add_node("validate_documents", validate_documents)
builder.add_node("new_application_response", new_application_response)
builder.add_edge("classify", "route")
builder.add_edge("route", "identifier_check")
builder.add_edge("identifier_check", "status_response")
builder.add_edge("identifier_check", "status_update")
builder.add_edge("status_update", "status_response")
builder.add_edge("route", "validate_documents")
builder.add_edge("validate_documents", "new_application_response")
builder.set_entry_point("classify")
graph = builder.compile()

@app.post('/api/process_email')
async def process_email(request: Request):
    email_obj = await request.json()
    result = graph.invoke(email_obj)
    return JSONResponse(result)

@app.get('/api/emails')
async def get_emails():
    with open('data/emails.json', 'r') as f:
        emails = json.load(f)
    return JSONResponse(emails)

@app.get("/")
async def root():
    return FileResponse("UI/sign_on.html")

@app.get("/homepage")
async def homepage():
    return FileResponse("UI/homepage.html")

if __name__ == "__main__":
    uvicorn.run("app:app", host="0.0.0.0", port=5050, reload=True)
