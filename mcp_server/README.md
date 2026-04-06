# MCP Server

This directory contains the MCP (Model Context Protocol) server for your project. The server exposes business logic as API endpoints ("tools") that can be called by clients or other agents.

## Features
- Exposes tools for application status lookup, identifier extraction, and more
- Integrates with FastMCP and FastMCPDocs for easy API documentation
- Reads and writes to mock databases (JSON files)
- Designed for use with LangGraph, LangChain, or other agent frameworks

## Structure
- `main.py`: Entry point for the MCP server. Registers and exposes all tools.
- `status_update.py`: Contains the business logic for looking up application status.
- `identifier_check.py`: Contains logic for extracting application IDs from email text.
- `data/`: Contains mock data files (e.g., `application_status.json`).

## Usage
1. **Install dependencies** (in your virtual environment):
   ```sh
   pip install fastmcp fastmcp-docs
   ```
2. **Start the server:**
   ```sh
   cd mcp_server
   python main.py
   ```
   The server will run on http://localhost:8000 by default.

3. **Call tools from a client:**
   Use the FastMCP client or HTTP requests to call tools like `status_update_tool` or `identifier_check_tool`.
   Example (Python):
   ```python
   from fastmcp import Client
   import asyncio

   client = Client("http://localhost:8000/mcp")

   async def main():
       async with client:
           result = await client.call_tool("status_update_tool", {"application_id": "12345"})
           print(result)
   asyncio.run(main())
   ```

4. **API Documentation:**
   Visit [http://localhost:8000/docs](http://localhost:8000/docs) for interactive API docs.

## Notes
- Make sure your data files (e.g., `application_status.json`) are up to date.
- You can add more tools by defining functions and registering them with `@mcp.tool` in `main.py`.
- For advanced workflows, integrate with LangGraph or other orchestration frameworks.

---

For questions or issues, contact the project maintainer.
