import asyncio
import json
from pathlib import Path
from fastmcp import Client
from Utilities.utilities import log

SERVER_FILES=[
    "mcp/utility_server.py",
    "mcp/weather_server.py",
    "mcp/knowledge_base/rag_server.py",
    "mcp/file_server.py",
    "mcp/browser_server.py",
    "mcp/pdf_server.py",
    "mcp/media_server.py",
]

TOOL_SERVER_MAP={}

def result_to_text(result):
    parts=[] 
    for item in result.content:
        if item.type=="text":
            parts.append(item.text)
    return "\n".join(parts)

async def _list_all_tools():
    tools=[]
    TOOL_SERVER_MAP.clear()
    for server_file in SERVER_FILES:
        async with Client(Path(server_file)) as client:
            server_tools=await client.list_tools()
            for tool in server_tools:
                TOOL_SERVER_MAP[tool.name]=server_file
                tools.append(
                    {
                        "type":"function",
                        "function":{
                            "name":tool.name,
                            "description":tool.description or "",
                            "parameters":tool.input_schema,
                        },
                    }
                )
    return tools

def get_mcp_tools():
    return asyncio.run(_list_all_tools())

async def _call_tool(server_file,func_name,func_args):
    async with Client(Path(server_file)) as client:
        result=await client.call_tool(func_name,func_args)
        return result_to_text(result)

def run_mcp_tool(tool_call):
    func_name=tool_call.function.name
    func_args={}
    try:
        func_args=json.loads(tool_call.function.arguments or "{}")
        log(f"🔧 {func_name}({func_args})")
        server_file=TOOL_SERVER_MAP[func_name]
        result=asyncio.run(_call_tool(server_file,func_name,func_args))
    except Exception as e:
        result=f"Error while running {func_name} : {e}"
    log(f"   ↳ {result}")
    return str(result)

async def main():
    tools=await _list_all_tools()
    for tool in tools:
        print(tool["function"]["name"])

if __name__=="__main__":
    asyncio.run(main())