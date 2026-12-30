from datetime import datetime
from pathlib import Path
import sqlite3
from fastmcp import FastMCP

mcp=FastMCP("Long Term Memory Server")

DB_PATH=Path(__file__).resolve().parent.parent/"long_term_memory.db"

def _connect():
    conn=sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fact TEXT NOT NULL UNIQUE,
            category TEXT DEFAULT 'general',
            created_at TEXT NOT NULL
        )
        """
    )
    return conn

@mcp.tool()
def remember_fact(fact,category="general"):
    """Saves a piece of user information, preference, or anything the user asks to remember into SQLite long-term memory."""
    fact=fact.strip()
    if not fact:
        return "Cannot save an empty fact."
    category=(category or "general").strip().lower()
    created_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _connect() as conn:
        existing=conn.execute(
            "SELECT id, fact FROM memories WHERE LOWER(fact)=LOWER(?)",
            (fact,),
        ).fetchone()
        if existing:
            return f"Already remembered (ID {existing[0]}): {existing[1]}"
        cur=conn.execute(
            "INSERT INTO memories (fact, category, created_at) VALUES (?, ?, ?)",
            (fact,category,created_at),
        )
        conn.commit()
        return f"Saved to long-term memory (ID {cur.lastrowid}): {fact}"

@mcp.tool()
def recall_facts(query=""):
    """Retrieves saved personal information and memories from SQLite long-term memory. Pass a keyword in query to filter, or leave empty to list all."""
    query=(query or "").strip()
    with _connect() as conn:
        if query:
            rows=conn.execute(
                "SELECT id, fact, category, created_at FROM memories WHERE LOWER(fact) LIKE LOWER(?) OR LOWER(category) LIKE LOWER(?) ORDER BY id ASC",
                (f"%{query}%",f"%{query}%"),
            ).fetchall()
        else:
            rows=conn.execute(
                "SELECT id, fact, category, created_at FROM memories ORDER BY id ASC"
            ).fetchall()
    if not rows:
        return f"No saved facts found matching '{query}'." if query else "No saved facts in long-term memory yet."
    lines=[]
    for row_id,fact,category,created_at in rows:
        lines.append(f"{row_id}. {fact} [{category}] ({created_at})")
    return "\n".join(lines)

@mcp.tool()
def delete_fact(fact_or_id):
    """Deletes a saved fact from SQLite long-term memory by its numeric ID or matching text."""
    target=str(fact_or_id).strip()
    if not target:
        return "Please provide a fact ID or text to delete."
    with _connect() as conn:
        if target.isdigit():
            row=conn.execute("SELECT id, fact FROM memories WHERE id=?",(int(target),)).fetchone()
            if not row:
                return f"No saved fact found with ID {target}."
            conn.execute("DELETE FROM memories WHERE id=?",(row[0],))
            conn.commit()
            return f"Deleted fact (ID {row[0]}): {row[1]}"
        exact=conn.execute("SELECT id, fact FROM memories WHERE LOWER(fact)=LOWER(?)",(target,)).fetchone()
        if exact:
            conn.execute("DELETE FROM memories WHERE id=?",(exact[0],))
            conn.commit()
            return f"Deleted fact (ID {exact[0]}): {exact[1]}"
        matches=conn.execute(
            "SELECT id, fact FROM memories WHERE LOWER(fact) LIKE LOWER(?)",
            (f"%{target}%",),
        ).fetchall()
        if not matches:
            return f"No saved fact found matching '{target}'."
        if len(matches)>1:
            choices="\n".join(f"{r[0]}. {r[1]}" for r in matches)
            return f"Multiple facts match '{target}'. Please specify an ID:\n{choices}"
        conn.execute("DELETE FROM memories WHERE id=?",(matches[0][0],))
        conn.commit()
        return f"Deleted fact (ID {matches[0][0]}): {matches[0][1]}"

mcp.run(show_banner=False)
