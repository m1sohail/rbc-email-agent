import os
import json
from agents.state import EmailState
from dotenv import load_dotenv
import os
from fastmcp import Client

load_dotenv()

client = Client(os.getenv("MCP_SERVER_URL"))


from agents.state import EmailState
from dotenv import load_dotenv
import os
from fastmcp import Client

load_dotenv()

client = Client(os.getenv("MCP_SERVER_URL"))


async def status_update(state: EmailState) -> dict:
    application_id = state.get("application_id")

    if not application_id:
        return {}

    async with client:
        result = await client.call_tool(
            "status_update_tool",
            {
                "application_id": application_id
            },
        )

        return result.data or {}