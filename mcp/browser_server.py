import html
import re
from urllib.parse import quote_plus, urljoin, urlparse
import webbrowser
import requests
from fastmcp import FastMCP

mcp=FastMCP("Browser Server")

SEARCH_ENGINES={
    "google":"https://www.google.com/search?q=",
    "youtube":"https://www.youtube.com/results?search_query=",
    "duckduckgo":"https://duckduckgo.com/?q=",
    "bing":"https://www.bing.com/search?q=",
    "github":"https://github.com/search?q=",
}

def _normalize_url(url):
    url=url.strip()
    if not url.startswith(("http://","https://")):
        url="https://"+url
    parsed=urlparse(url)
    if parsed.scheme not in ("http","https") or not parsed.netloc:
        raise ValueError(f"Invalid URL: {url}")
    return url

@mcp.tool()
def open_url(url):
    """Opens a website URL in the user's default web browser."""
    target=_normalize_url(url)
    opened=webbrowser.open(target)
    return f"Opened in browser: {target}" if opened else f"Could not open browser for: {target}"

@mcp.tool()
def search_web(query,engine="google"):
    """Opens a web search in the user's default browser. Supported engines: google, youtube, duckduckgo, bing, github."""
    key=engine.strip().lower()
    if key not in SEARCH_ENGINES:
        return f"Unsupported engine '{engine}'. Choose from: {', '.join(SEARCH_ENGINES)}"
    target=SEARCH_ENGINES[key]+quote_plus(query)
    opened=webbrowser.open(target)
    return f"Opened {key} search for '{query}': {target}" if opened else f"Could not open browser for: {target}"

@mcp.tool()
def fetch_page_text(url,max_chars=2000):
    """Fetches a web page and returns its readable plain text (truncated to max_chars)."""
    target=_normalize_url(url)
    response=requests.get(target,timeout=10,headers={"User-Agent":"Mozilla/5.0"})
    response.raise_for_status()
    text=re.sub(r"<(script|style)[^>]*>.*?</\1>"," ",response.text,flags=re.IGNORECASE|re.DOTALL)
    text=re.sub(r"<[^>]+>"," ",text)
    text=html.unescape(text)
    text=re.sub(r"\s+"," ",text).strip()
    return text[:max_chars] if len(text)>max_chars else text

@mcp.tool()
def get_page_links(url,limit=15):
    """Fetches a web page and returns up to `limit` http/https links found on the page."""
    target=_normalize_url(url)
    response=requests.get(target,timeout=10,headers={"User-Agent":"Mozilla/5.0"})
    response.raise_for_status()
    hrefs=re.findall(r'href=["\']([^"\']+)["\']',response.text,flags=re.IGNORECASE)
    links=[]
    seen=set()
    for href in hrefs:
        full=urljoin(target,href)
        if full.startswith(("http://","https://")) and full not in seen:
            seen.add(full)
            links.append(full)
        if len(links)>=limit:
            break
    return "\n".join(links) if links else "No links found."

mcp.run(show_banner=False)
