from agents.state import EmailState
from dotenv import load_dotenv
import os
import asyncio
from fastmcp import Client

load_dotenv()

client = Client(os.getenv("MCP_SERVER_URL"))

async def identifier_check(state: EmailState) -> dict:
    async with client:
        result = await client.call_tool(
            "identifier_check_tool",
            {
                "email_text": state["email"]
            },
        )
        print(result)
