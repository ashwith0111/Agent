# standard library imports
import os
import sqlite3

# Third-party imports
from openai import OpenAI
from dotenv import load_dotenv
from types import SimpleNamespace
import logging

logger=logging.getLogger(__name__)
# Local modules
from mcp_client import TOOLS, start, run_tool, stop
from Utilities.utilities import log
from memory import list_chats,load_chat,save_chat


load_dotenv() #by default looks for .env file
start()

client = OpenAI(
    base_url=os.getenv("BASE_URL"),
    api_key=os.getenv("API_KEY")
)

messages = []
chat_file_path=None
# Safety limit: the max number of model rounds for ONE user question
MAX_STEPS = 5
SYSTEM_MESSAGE={
        "role": "system",
        "content": (
            "You are a helpful, humble assistant for Zorvex Technologies employees. "
            "Answer general questions (programming, science, advice) from your own knowledge. "
            "Use get_current_time, get_city_weather and get_user_city only for the current time, the weather, or the user's city. "
            "Use the file tools when the user asks to list, read, create, write, rename, move, inspect, or delete files and folders. "
            "When the user asks you to build, code, or create a program, script, or game, write the complete working code into a file using write_file and tell the user how to run it (do not say you cannot build it). "
            "When the user says recycle bin or trash, use move_to_trash. "
            "Use the browser tools when the user asks to open a website, search the web/YouTube/GitHub, read a webpage, or get links from a page. "
            "Use the PDF tools to read, inspect, or generate PDF files. "
            "Use the media tools to inspect, read/describe images, or generate images from prompts. "
            "Use the long-term memory tools (remember_fact, recall_facts, delete_fact): when the user says 'remember this' or shares personal info/preferences, save it with remember_fact; when asked about personal info or previously remembered facts, check recall_facts first; when asked to forget/delete a saved fact, call delete_fact. "
            "If current tools are insufficient for the user's task, explain what is missing, suggest a new tool, and call propose_tool to draft it for user approval (do not say it is active until the user runs /approve <tool_name>). "
            "For ANY question about Zorvex policies, benefits, leave, medical cover, HR, hiring, tech processes, incident reports or travel expenses, "
            "you MUST first call search_knowledge_base. "
            "Answer company questions ONLY from the text that search_knowledge_base returns. Do not use outside knowledge for company facts. "
            "After the answer, cite the source like (leave_policy.txt #3). "
            "If the returned text does not contain the answer, say exactly: I could not find this in the knowledge base. "
            "Never invent or guess URLs. "
            "For normal Q&A keep answers concise (under 100 words), but give full answers and complete code when the user asks for code, tutorials, summaries, or detailed explanations."
        ),
    }
messages.append(SYSTEM_MESSAGE)

def stream_chat(history):
    stream = client.chat.completions.create(
            model=os.getenv("MODEL"),
            messages=history,
            tools=TOOLS,
            stream=True,
        )

    full_response = ""
    calls = {}
    label_printed = False

    #Streaming started
    try:
        for chunk in stream:
            if not chunk.choices:
                continue

            delta = chunk.choices[0].delta

            #1. Content Streaming : Do we have message (content) from the LLM
            if delta.content:
                if not label_printed:
                    print("🤖 Assistant: ", end="", flush=True)
                    label_printed = True
                print(delta.content, end="", flush=True)
                full_response += delta.content

            #2. Tool Calls
            for tc in (delta.tool_calls or []):
                obj = calls.setdefault(
                    tc.index,
                    SimpleNamespace(id=None, function=SimpleNamespace(name="", arguments="")),
                )
                if tc.id:
                    obj.id = tc.id
                if tc.function and tc.function.name:
                    obj.function.name += tc.function.name
                if tc.function and tc.function.arguments:
                    obj.function.arguments += tc.function.arguments

    except KeyboardInterrupt:
        print("\n {Stopped By You}")
        calls = {}
    
    if label_printed:
        print()  # Move to the next line after the assistant's response

    calls_list = []
    for key in sorted(calls):
        calls_list.append(calls[key])
    
    return full_response, calls_list


def build_tool_calls_payload(tool_calls):
    """
    Converts our collected tool calls into the dict format
    that the API expects inside an assistant message.
    """

    payload = []
    for tool_call in tool_calls:
        tool_call_dict = {
            "id": tool_call.id,
            "type": "function",
            "function": {
                "name": tool_call.function.name,
                "arguments": tool_call.function.arguments,
            },
        }
        payload.append(tool_call_dict)

    return payload



def show_chats(chats):
      no=1
      for chat in chats:
        title=chat['title']
        count=chat["count"]
        updated=chat["updated"]
        print(f"{no}. {title} - {count} messages (Last updated): {updated}")
        no+=1
chats=list_chats()

if chats:
    last_chat=chats[0]
    answer=input(f"want to resume your last page????(y/n)")
    answer=answer.lower()
    if answer=="y":
        data=load_chat(last_chat["path"])
        if data is not None:
            messages.extend(data["messages"])
            chat_file_path=last_chat["path"]
            print(f"Resumed: {last_chat['title']} {len(data["messages"])} messages")

# Chat loop starts from here
while True:
    try:
        user_input = input("\n👦🏻 ASH: ")
    except KeyboardInterrupt:
        print("\n Stopped By You")
        break
    
    if user_input.lower() in ["exit", "quit", "bye", "goodbye", "stop"]:
        break

    command=user_input.strip().lower()
    if command=="/new":
        chat_file_path=save_chat(chat_file_path,messages=messages[1:])
        messages=[SYSTEM_MESSAGE]
        chat_file_path=None
        print("New chat loaded. The old one is saved ")
        continue
    if command=="/chats":
        chats=list_chats()
        if chats:
            show_chats(chats)
            continue
        else:
            print("No older chats.")
            continue
    if command=="/resume":
        chats=list_chats()
        if not chats:
            print("No chats to resume.")
            continue
        show_chats(chats)
        choice=input("Enter the chat number you want to resume(Enter to cancel)")
        choice=choice.strip()
        if not choice:
            continue
        if not choice.isdigit() or not (1<=int(choice)<=len(chats)):
            print("Invalid chat number\n")
            continue
        picked_chat=chats[int(choice)-1]
        chat_file_path=save_chat(chat_file_path,messages=messages[1:])
        data=load_chat(picked_chat["path"])
        if data is None:
             print("The chat could not be loaded.")
             continue
        messages=[SYSTEM_MESSAGE]+data["messages"]
        chat_file_path=picked_chat["path"]
        print(f"Resumed: {picked_chat['title']}\n")  
        print("Old chat is saved")
        continue
    if command=="/delete":
        chats=list_chats()
        if not chats:
            print("No chats to delete.")
            continue
        show_chats(chats)
        choice=input("Enter the chat number you want to delete(Enter to cancel)")
        choice=choice.strip()
        if not choice:
            continue
        if not choice.isdigit() or not (1<=int(choice)<=len(chats)):
            print("Invalid chat number\n")
            continue
        picked_chat=chats[int(choice)-1]
        tmp=picked_chat["path"]
        print(f"🤖 Assistant: Removed {picked_chat["title"]} chat.")
        os.remove(tmp)
        if tmp==chat_file_path:
            print("Chat deleted and new chat loaded.")
            messages=[SYSTEM_MESSAGE]
            chat_file_path=None
            continue
        continue
    if command.startswith("/approve "):
        tool_name=command.split(" ",1)[1].strip()
        pending_file=os.path.join("mcp","custom_tools","pending",f"{tool_name}.py")
        active_dir=os.path.join("mcp","custom_tools","active")
        active_file=os.path.join(active_dir,f"{tool_name}.py")
        if not os.path.exists(pending_file):
            print(f"No pending tool found: {tool_name}")
            continue
        with open(pending_file,"r",encoding="utf-8") as f:
            print("\n--- Proposed Tool Code ---")
            print(f.read())
            print("--------------------------")
        confirm=input(f"Approve and enable '{tool_name}'? (y/n): ").strip().lower()
        if confirm=="y":
            os.makedirs(active_dir,exist_ok=True)
            os.replace(pending_file,active_file)
            start()
            print(f"Approved and loaded tool: {tool_name}")
        else:
            print("Approval cancelled.")
        continue
    if command.startswith("/reject "):
        tool_name=command.split(" ",1)[1].strip()
        pending_file=os.path.join("mcp","custom_tools","pending",f"{tool_name}.py")
        if os.path.exists(pending_file):
            os.remove(pending_file)
            print(f"Rejected and removed pending tool: {tool_name}")
        else:
            print(f"No pending tool found: {tool_name}")
        continue
    if command=="/delete_fact" or command.startswith("/delete_fact "):
        db_path="long_term_memory.db"
        if not os.path.exists(db_path):
            print("No saved facts found.")
            continue
        arg=user_input.strip()[len("/delete_fact"):].strip()
        with sqlite3.connect(db_path) as conn:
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
            rows=conn.execute("SELECT id, fact, category FROM memories ORDER BY id ASC").fetchall()
            if not rows:
                print("No saved facts to delete.")
                continue
            if not arg:
                no=1
                for row_id,fact,category in rows:
                    print(f"{no}. [ID {row_id}] {fact} [{category}]")
                    no+=1
                choice=input("Enter the fact number you want to delete(Enter to cancel)").strip()
                if not choice:
                    continue
                if not choice.isdigit() or not (1<=int(choice)<=len(rows)):
                    print("Invalid fact number\n")
                    continue
                picked=rows[int(choice)-1]
                conn.execute("DELETE FROM memories WHERE id=?",(picked[0],))
                conn.commit()
                print(f"🤖 Assistant: Deleted fact: {picked[1]}")
                continue
            if arg.isdigit():
                row=conn.execute("SELECT id, fact FROM memories WHERE id=?",(int(arg),)).fetchone()
                if not row:
                    print(f"No saved fact found with ID {arg}.")
                    continue
                conn.execute("DELETE FROM memories WHERE id=?",(row[0],))
                conn.commit()
                print(f"🤖 Assistant: Deleted fact: {row[1]}")
                continue
            exact=conn.execute("SELECT id, fact FROM memories WHERE LOWER(fact)=LOWER(?)",(arg,)).fetchone()
            if exact:
                conn.execute("DELETE FROM memories WHERE id=?",(exact[0],))
                conn.commit()
                print(f"🤖 Assistant: Deleted fact: {exact[1]}")
                continue
            matches=conn.execute(
                "SELECT id, fact FROM memories WHERE LOWER(fact) LIKE LOWER(?)",
                (f"%{arg}%",),
            ).fetchall()
            if not matches:
                print(f"No saved fact found matching '{arg}'.")
                continue
            if len(matches)>1:
                print(f"Multiple facts match '{arg}'. Please use /delete_fact <ID>:")
                for row_id,fact in matches:
                    print(f"  ID {row_id}: {fact}")
                continue
            conn.execute("DELETE FROM memories WHERE id=?",(matches[0][0],))
            conn.commit()
            print(f"🤖 Assistant: Deleted fact: {matches[0][1]}")
        continue
    messages.append(
        {
            "role": "user",
            "content": user_input
        }
    )
    chat_file_path=save_chat(chat_file_path,messages=messages[1:])

    # Chained Tool Calling
    for step in range(MAX_STEPS):
        full_response, tool_calls = stream_chat(messages)

        #msg = response.choices[0].message

        if not tool_calls:
            break

        log(f"Step {step + 1}: model requested {len(tool_calls)} tool calls")

        messages.append({
            "role": "assistant",
            "content": full_response,
            "tool_calls": build_tool_calls_payload(tool_calls)
        })

        for tool_call in tool_calls:
            result = run_tool(tool_call)
            messages.append({
                "role": "tool",
                "tool_call_id" : tool_call.id,
                "content" : str(result),
            })
        chat_file_path=save_chat(chat_file_path,messages=messages[1:])

    else:
        # Ran out of steps: The model never gave the final answer
        fallback = "Sorry, I could not finish this within the step limit."
        messages.append({
            "role": "assistant",
            "content": fallback
        })
        print("🤖 Assistant: " + fallback)
        chat_file_path=save_chat(chat_file_path,messages=messages[1:])
        continue

    messages.append({
            "role": "assistant",
            "content": full_response
    })
    chat_file_path=save_chat(chat_file_path,messages=messages[1:])

stop()
