import asyncio
from fastmcp import Client

client = Client("http://localhost:8000/mcp")

async def main():
    async with client:
        result = await client.call_tool(
            "status_update_tool",
            {
                "application_id": "123456"
            },
        )

        # ✅ This is the important fix
        print(result.data)

asyncio.run(main())