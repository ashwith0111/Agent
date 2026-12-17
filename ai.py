# standard library imports
import os

# Third-party imports
from openai import OpenAI
from dotenv import load_dotenv
from types import SimpleNamespace

# Local modules
from tools import TOOLS, run_tool
from Utilities.utilities import log
from memory import list_chats,load_chat,save_chat


load_dotenv() #by default looks for .env file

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
            "For ANY question about Zorvex policies, benefits, leave, medical cover, HR, hiring, tech processes, incident reports or travel expenses, "
            "you MUST first call search_knowledge_base. "
            "Answer company questions ONLY from the text that search_knowledge_base returns. Do not use outside knowledge for company facts. "
            "After the answer, cite the source like (leave_policy.txt #3). "
            "If the returned text does not contain the answer, say exactly: I could not find this in the knowledge base. "
            "Keep answers under 100 words."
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
                    logger.info("🤖 Assistant: ", end="", flush=True)
                    label_printed = True
                logger.info(delta.content, end="", flush=True)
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
        logger.info("\n {Stopped By You}")
        calls = {}
    
    if label_printed:
        logger.info()  # Move to the next line after the assistant's response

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
        logger.info(f"{no}. {title} - {count} messages (Last updated): {updated}")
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
            logger.info(f"Resumed: {last_chat['title']} {len(data["messages"])} messages")

# Chat loop starts from here
while True:
    try:
        user_input = input("\n👦🏻 ASH: ")
    except KeyboardInterrupt:
        logger.info("\n Stopped By You")
        break
    
    if user_input.lower() in ["exit", "quit", "bye", "goodbye", "stop"]:
        break

    command=user_input.strip().lower()
    if command=="/new":
        chat_file_path=save_chat(chat_file_path,messages=messages[1:])
        messages=[SYSTEM_MESSAGE]
        chat_file_path=None
        logger.info("New chat loaded. The old one is saved ")
        continue
    if command=="/chats":
        chats=list_chats()
        if chats:
            show_chats(chats)
            continue
        else:
            logger.info("No older chats.")
            continue
    if command=="/resume":
        chats=list_chats()
        if not chats:
            logger.info("No chats to resume.")
            continue
        show_chats(chats)
        choice=input("Enter the chat number you want to resume(Enter to cancel)")
        choice=choice.strip()
        if not choice:
            continue
        if not choice.isdigit() or not (1<=int(choice)<=len(chats)):
            logger.info("Invalid chat number\n")
            continue
        picked_chat=chats[int(choice)-1]
        chat_file_path=save_chat(chat_file_path,messages=messages[1:])
        data=load_chat(picked_chat["path"])
        if data is None:
             logger.info("The chat could not be loaded.")
             continue
        messages=[SYSTEM_MESSAGE]+data["messages"]
        chat_file_path=picked_chat["path"]
        logger.info(f"Resumed: {picked_chat['title']}\n")  
        logger.info("Old chat is saved")
        continue
    if command=="/delete":
        chats=list_chats()
        if not chats:
            logger.info("No chats to delete.")
            continue
        show_chats(chats)
        choice=input("Enter the chat number you want to delete(Enter to cancel)")
        choice=choice.strip()
        if not choice:
            continue
        if not choice.isdigit() or not (1<=int(choice)<=len(chats)):
            logger.info("Invalid chat number\n")
            continue
        picked_chat=chats[int(choice)-1]
        tmp=picked_chat["path"]
        logger.info(f"🤖 Assistant: Removed {picked_chat["title"]} chat.")
        os.remove(tmp)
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
                    logger.info(f"Resumed: {last_chat['title']} {len(data["messages"])} messages")
            else:
                chat_file_path=None
        messages=[SYSTEM_MESSAGE]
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

    else:
        # Ran out of steps: The model never gave the final answer
        fallback = "Sorry, I could not finish this within the step limit."
        messages.append({
            "role": "assistant",
            "content": fallback
        })
        logger.info("🤖 Assistant: " + fallback)
        chat_file_path=save_chat(chat_file_path,messages=messages[1:])
        continue

    messages.append({
            "role": "assistant",
            "content": full_response
    })
    chat_file_path=save_chat(chat_file_path,messages=messages[1:])
