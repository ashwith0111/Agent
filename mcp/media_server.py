import base64
from datetime import datetime
import mimetypes
import os
from pathlib import Path
from urllib.parse import quote
from dotenv import load_dotenv
from fastmcp import FastMCP
from PIL import Image
import requests

load_dotenv()

mcp=FastMCP("Media Server")

HOME_DIR=Path.home().resolve()
WORKSPACE_DIR=Path.cwd().resolve()

BASE_URL=os.getenv("BASE_URL","http://127.0.0.1:11434/v1").rstrip("/")
API_KEY=os.getenv("API_KEY","dummy")
VISION_MODEL=os.getenv("VISION_MODEL","qwen2.5vl:3b")
IMAGE_BASE_URL=os.getenv("IMAGE_BASE_URL","https://api.openai.com/v1").rstrip("/")
IMAGE_API_KEY=os.getenv("IMAGE_API_KEY","")
IMAGE_MODEL=os.getenv("IMAGE_MODEL","gpt-image-1")

def _safe_path(path):
    p=Path(path).expanduser()
    if p.is_absolute():
        target=p.resolve()
    elif (HOME_DIR/p).exists():
        target=(HOME_DIR/p).resolve()
    elif (WORKSPACE_DIR/p).exists():
        target=(WORKSPACE_DIR/p).resolve()
    else:
        target=(WORKSPACE_DIR/p).resolve()
    if target!=HOME_DIR and HOME_DIR not in target.parents:
        raise ValueError("Access outside the home folder is not allowed.")
    return target

@mcp.tool()
def get_image_info(path):
    """Returns basic image metadata: format, dimensions (width x height), color mode, and file size."""
    target=_safe_path(path)
    if not target.exists():
        return f"Image not found: {path}"
    with Image.open(target) as img:
        size_bytes=target.stat().st_size
        return f"Path: {target}\nFormat: {img.format}\nSize: {img.width}x{img.height}\nMode: {img.mode}\nFile size: {size_bytes} bytes"

@mcp.tool()
def read_image(path,question="Describe this image in detail."):
    """Reads and analyzes an image using the configured VISION_MODEL (e.g. Ollama qwen2.5vl:3b or llava)."""
    target=_safe_path(path)
    if not target.exists():
        return f"Image not found: {path}"
    mime,_=mimetypes.guess_type(str(target))
    if not mime or not mime.startswith("image/"):
        mime="image/png"
    b64=base64.b64encode(target.read_bytes()).decode("utf-8")
    payload={
        "model":VISION_MODEL,
        "messages":[
            {
                "role":"user",
                "content":[
                    {"type":"text","text":question},
                    {"type":"image_url","image_url":{"url":f"data:{mime};base64,{b64}"}},
                ],
            }
        ],
    }
    try:
        response=requests.post(
            f"{BASE_URL}/chat/completions",
            headers={"Authorization":f"Bearer {API_KEY}","Content-Type":"application/json"},
            json=payload,
            timeout=60,
        )
        if response.status_code==404:
            return f"Vision model '{VISION_MODEL}' not found on {BASE_URL}. Pull one with: ollama pull {VISION_MODEL} (or set VISION_MODEL in .env)."
        response.raise_for_status()
        data=response.json()
        return data["choices"][0]["message"]["content"]
    except Exception as e:
        return f"Error reading image with VISION_MODEL '{VISION_MODEL}': {e}"

@mcp.tool()
def generate_image(prompt,output_path=""):
    """Generates an image from a text prompt and saves it as a PNG file."""
    if not output_path:
        stamp=datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path=f"generated_images/img_{stamp}.png"
    target=_safe_path(output_path)
    target.parent.mkdir(parents=True,exist_ok=True)
    try:
        if IMAGE_API_KEY:
            response=requests.post(
                f"{IMAGE_BASE_URL}/images/generations",
                headers={"Authorization":f"Bearer {IMAGE_API_KEY}","Content-Type":"application/json"},
                json={"model":IMAGE_MODEL,"prompt":prompt,"size":"1024x1024"},
                timeout=90,
            )
            response.raise_for_status()
            item=response.json()["data"][0]
            if "b64_json" in item:
                img_bytes=base64.b64decode(item["b64_json"])
            else:
                img_bytes=requests.get(item["url"],timeout=60).content
        else:
            url=f"https://image.pollinations.ai/prompt/{quote(prompt)}?width=1024&height=1024&nologo=true"
            response=requests.get(url,timeout=90)
            response.raise_for_status()
            img_bytes=response.content
        target.write_bytes(img_bytes)
        return f"Generated image saved to: {target}"
    except Exception as e:
        return f"Error generating image: {e}"

mcp.run(show_banner=False)
