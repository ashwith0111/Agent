import asyncio
import json
import sys
import threading
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport

from Utilities.utilities import log

SERVER_FILES = [
    "mcp/utility_server.py",
    "mcp/weather_server.py",
    "mcp/knowledge_base/rag_server.py",
    "mcp/file_server.py",
    "mcp/browser_server.py",
    "mcp/pdf_server.py",
    "mcp/media_server.py",
    "mcp/tool_builder_server.py",
    "mcp/long_term_memory_server.py",
]

CUSTOM_ACTIVE_DIR = Path("mcp/custom_tools/active")

TOOLS = []        # the MCP tools, in the format our model reads
NAMES = set()     # the names of those tools, for the router

# Global variables
_loop    = None
_clients = {}
_tool_to_client = {}


# Collect built-in servers and any approved custom tool servers
def get_server_files():
    files = [str(Path(f).resolve()) for f in SERVER_FILES]
    if CUSTOM_ACTIVE_DIR.exists():
        for py_file in sorted(CUSTOM_ACTIVE_DIR.glob("*.py")):
            files.append(str(py_file.resolve()))
    return files


# Hand a job to the helper thread, and wait here for the answer
def _run(coroutine):
    return asyncio.run_coroutine_threadsafe(coroutine, _loop).result()


# Pull the plain text out of a tool result
def _result_to_text(result):
    parts = []
    for item in result.content:
        if item.type == "text":
            parts.append(item.text)
    return "\n".join(parts).strip()


# Turn an MCP tool into the format our model expects
def _to_openai_tool(tool):
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.input_schema,
        },
    }


async def _connect(server_file):
    transport = StdioTransport(command=sys.executable, args=[server_file], keep_alive=False)
    client    = Client(transport)
    await client.__aenter__()      # open the connection, and leave it open
    return client


# Start the helper thread, connect to all servers, and discover their tools
def start():
    global _loop

    if _clients:
        stop()

    TOOLS.clear()
    NAMES.clear()
    _tool_to_client.clear()

    if _loop is None:
        _loop = asyncio.new_event_loop()
        threading.Thread(target=_loop.run_forever, daemon=True).start()

    for server_file in get_server_files():
        try:
            client = _run(_connect(server_file))
            _clients[server_file] = client

            for tool in _run(client.list_tools()):
                TOOLS.append(_to_openai_tool(tool))
                NAMES.add(tool.name)
                _tool_to_client[tool.name] = client
        except Exception as e:
            log(f"Could not connect to MCP server {server_file}: {e}")


# Run one tool on its server, the same job tools.run_tool does for local tools
def run_tool(tool_call):
    func_name = tool_call.function.name

    try:
        arguments = json.loads(tool_call.function.arguments or "{}")
        log(f"🔌 {func_name}({arguments})  [via MCP]")
        client = _tool_to_client[func_name]
        result = _run(client.call_tool(func_name, arguments))
        text = _result_to_text(result)
        if result.is_error:
            text = f"Error while running {func_name} : {text}"
    except Exception as e:
        text = f"Error while running {func_name} : {e}"

    log(f"   ↳ {text}")
    return text


# Close all connections, so the servers stop
def stop():
    for server_file, client in list(_clients.items()):
        try:
            _run(client.__aexit__(None, None, None))
        except Exception as e:
            log(f"Could not close the MCP connection cleanly ({server_file}): {e}")
    _clients.clear()
    _tool_to_client.clear()
