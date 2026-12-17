import os
from datetime import datetime
import json
from dotenv import load_dotenv

load_dotenv() 
CHAT_FOLDER=os.getenv("CHAT_FOLDER")
 
#Listing Chats
def list_chats():
    if not os.path.exists(CHAT_FOLDER):
        return []
    chats=[]
    for chat_name in os.listdir(CHAT_FOLDER):
        if not chat_name.endswith(".json"):
            continue
        path=os.path.join(CHAT_FOLDER,chat_name)
        data=load_chat(path)
        if data is None:
            logger.info(f"skipped unreadable file: {chat_name}")
            continue
        chats.append(
            {
                "path":path,
                "title":data.get("title",""),
                "updated":data.get("updated",""),
                "count":len(data["messages"])
            }
        ) 
    chats.sort(key=lambda c:c["updated"],reverse=True)
    return chats

#Load Chats
def load_chat(path):
    with open(path,"r",encoding="utf-8") as f:
        data=json.load(f)
    return data

#Save Chats
def save_chat(path,messages):
    os.makedirs(CHAT_FOLDER,exist_ok=True)

    if path is None:
        filename=datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        path=os.path.join(CHAT_FOLDER,f"{filename}.json")
    
    data={
        "title":messages[0]["content"][:40],
        "updated":datetime.now().strftime("%Y-%m-%d_%H-%M-%S"),
        "messages":messages
    }

    tmp_path=path+".tmp"
    with open(tmp_path,"w",encoding="utf-8") as f:
        json.dump(data,f,indent=2)
    os.replace(tmp_path,path)

    return path

