import ast
from pathlib import Path
import re
from fastmcp import FastMCP

mcp=FastMCP("Tool Builder Server")

BASE_DIR=Path.cwd().resolve()
PENDING_DIR=BASE_DIR/"mcp"/"custom_tools"/"pending"
ACTIVE_DIR=BASE_DIR/"mcp"/"custom_tools"/"active"

def _valid_name(tool_name):
    return bool(re.fullmatch(r"[a-z][a-z0-9_]*",tool_name))

def _build_server_code(tool_name,description,python_function_code):
    code=python_function_code.strip()
    if "FastMCP(" in code and "mcp.run(" in code:
        return code+"\n"
    if f"def {tool_name}(" not in code:
        raise ValueError(f"python_function_code must define `def {tool_name}(...):`.")
    lines=code.splitlines()
    out=[]
    decorated=False
    for i,line in enumerate(lines):
        if not decorated and line.startswith(f"def {tool_name}("):
            prev=lines[i-1].strip() if i>0 else ""
            if prev!="@mcp.tool()" and not prev.startswith("@mcp.tool("):
                out.append("@mcp.tool()")
            decorated=True
        out.append(line)
    body="\n".join(out)
    safe_desc=description.replace('"""',"'''").strip()
    header=f'from fastmcp import FastMCP\n\nmcp=FastMCP("{tool_name}")\n'
    comment=f'# {safe_desc}\n' if safe_desc else ""
    footer='\nmcp.run(show_banner=False)\n'
    return f"{header}{comment}\n{body}\n{footer}"

@mcp.tool()
def propose_tool(tool_name,description,python_function_code,reason=""):
    """Proposes and drafts a new custom MCP tool when existing tools are insufficient.
    Saves the code as a pending draft for user review; it is NOT active until the user runs /approve <tool_name>."""
    if not _valid_name(tool_name):
        return f"Invalid tool_name '{tool_name}'. Use lowercase letters, numbers, and underscores, starting with a letter."
    try:
        full_code=_build_server_code(tool_name,description,python_function_code)
        ast.parse(full_code)
    except Exception as e:
        return f"Tool draft failed validation: {e}"
    PENDING_DIR.mkdir(parents=True,exist_ok=True)
    draft_path=PENDING_DIR/f"{tool_name}.py"
    draft_path.write_text(full_code,encoding="utf-8")
    return (
        f"Proposed new tool '{tool_name}'\n"
        f"Reason: {reason or 'Current tools are insufficient for this task.'}\n"
        f"Description: {description}\n"
        f"Draft saved to: {draft_path}\n\n"
        f"Next step: Tell the user to review it and run `/approve {tool_name}` to activate it, "
        f"or `/reject {tool_name}` to discard it."
    )

@mcp.tool()
def list_custom_tools():
    """Lists all pending and active custom MCP tools created by the tool builder."""
    pending=sorted(p.stem for p in PENDING_DIR.glob("*.py")) if PENDING_DIR.exists() else []
    active=sorted(p.stem for p in ACTIVE_DIR.glob("*.py")) if ACTIVE_DIR.exists() else []
    lines=[
        "Active custom tools: "+(", ".join(active) if active else "none"),
        "Pending custom tools: "+(", ".join(pending) if pending else "none"),
    ]
    return "\n".join(lines)

@mcp.tool()
def remove_custom_tool(tool_name):
    """Deletes a pending or active custom tool by name."""
    if not _valid_name(tool_name):
        return f"Invalid tool_name: {tool_name}"
    removed=[]
    for folder in (PENDING_DIR,ACTIVE_DIR):
        target=folder/f"{tool_name}.py"
        if target.exists():
            target.unlink()
            removed.append(str(target))
    if not removed:
        return f"Custom tool not found: {tool_name}"
    return "Removed: "+", ".join(removed)

mcp.run(show_banner=False)
