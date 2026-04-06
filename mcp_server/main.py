import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from fastmcp import FastMCP
from fastmcp_docs import FastMCPDocs
import asyncio
from identifier_check import extract_application_id_from_email
import re
from status_update import status_update   
from agents.state import EmailState
import json

mcp = FastMCP("Demo 🚀")
docs = FastMCPDocs(mcp, title="My MCP Server")

@mcp.tool
def add(a: int, b: int) -> int:
    """Add two numbers"""
    return a + b

# Expose this as an MCP tool
@mcp.tool
def identifier_check_tool(email_text: str) -> dict:
    """
    Extract application IDs from an email body.
    Returns one ID, MULTIPLE, or None.
    """
    return extract_application_id_from_email(email_text)

# @mcp.tool
# def status_update_tool(email_text):
#     """
#     Return the status string for an application referenced in the email.

#     Leverage the application_id is found in data/application_status.json the matching
#     status is returned as {"application_status": status}; otherwise an
#     empty dict is returned.
#     """
#     return status_update(email_text)

# Expose status_update as an MCP tool, wrapping the imported function
@mcp.tool
def status_update_tool(application_id: str) -> dict:
    """
    Return the application status for a given application ID.
    """
    return status_update({"application_id": application_id})


async def setup():
    await docs.setup()

if __name__ == "__main__":
    asyncio.run(setup())
    mcp.run(transport="http", host="0.0.0.0", port=8000)
