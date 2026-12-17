import asyncio
from pathlib import Path
from fastmcp import Client

SERVER_FILE="mcp/knowledge_base/rag_server.py"

def result_to_text(result):
    parts=[] 
    for item in result.content:
        if item.type=="text":
            parts.append(item.text)
    return "\n".join(parts)
async def main():
    async with Client(Path(SERVER_FILE)) as client:
        tools = await client.list_tools()
        for tool in tools:
            result=await client.call_tool(tool.name,{"query":"how many leaves i have ??"})
            print(result_to_text(result))
asyncio.run(main())