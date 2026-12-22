from datetime import datetime
from pathlib import Path
import shutil
from fastmcp import FastMCP

mcp=FastMCP("File Server")

HOME_DIR=Path.home().resolve()
WORKSPACE_DIR=Path.cwd().resolve()
TRASH_DIR=(HOME_DIR/".Trash").resolve()

def _safe_path(path):
    p=Path(path).expanduser()
    if p.is_absolute():
        target=p.resolve()
    elif (HOME_DIR/p).exists():
        target=(HOME_DIR/p).resolve()
    elif (WORKSPACE_DIR/p).exists():
        target=(WORKSPACE_DIR/p).resolve()
    else:
        target=(HOME_DIR/p).resolve()
    if target!=HOME_DIR and HOME_DIR not in target.parents:
        raise ValueError("Access outside the home folder is not allowed.")
    return target

@mcp.tool()
def list_files(folder="."):
    """Lists all files and folders inside the given folder path."""
    target=_safe_path(folder)
    if not target.exists():
        return f"Folder not found: {folder}"
    if not target.is_dir():
        return f"Not a folder: {folder}"
    items=[]
    for item in sorted(target.iterdir(),key=lambda p:(not p.is_dir(),p.name.lower())):
        kind="DIR" if item.is_dir() else "FILE"
        items.append(f"[{kind}] {item}")
    return "\n".join(items) if items else "Folder is empty."

@mcp.tool()
def read_file(path):
    """Reads and returns the text contents of a file."""
    target=_safe_path(path)
    if not target.exists():
        return f"File not found: {path}"
    if not target.is_file():
        return f"Not a file: {path}"
    return target.read_text(encoding="utf-8")

@mcp.tool()
def write_file(path,content):
    """Creates or overwrites a text file with the given content."""
    target=_safe_path(path)
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(content,encoding="utf-8")
    return f"Saved file: {target}"

@mcp.tool()
def create_folder(path):
    """Creates a new folder at the given path."""
    target=_safe_path(path)
    target.mkdir(parents=True,exist_ok=True)
    return f"Created folder: {target}"

@mcp.tool()
def rename_or_move(old_path,new_path):
    """Renames or moves a file or folder from old_path to new_path."""
    src=_safe_path(old_path)
    dst=_safe_path(new_path)
    if not src.exists():
        return f"Not found: {old_path}"
    dst.parent.mkdir(parents=True,exist_ok=True)
    shutil.move(str(src),str(dst))
    return f"Moved {src} -> {dst}"

@mcp.tool()
def move_to_trash(path):
    """Moves a file or folder to the macOS Trash (~/.Trash / Recycle Bin)."""
    src=_safe_path(path)
    if not src.exists():
        return f"Not found: {path}"
    TRASH_DIR.mkdir(parents=True,exist_ok=True)
    dst=TRASH_DIR/src.name
    if dst.exists():
        stamp=datetime.now().strftime("%Y%m%d_%H%M%S")
        dst=TRASH_DIR/f"{src.stem}_{stamp}{src.suffix}"
    shutil.move(str(src),str(dst))
    return f"Moved to Trash: {src} -> {dst}"

@mcp.tool()
def delete_file(path):
    """Deletes a file or an empty folder."""
    target=_safe_path(path)
    if not target.exists():
        return f"Not found: {path}"
    if target.is_file():
        target.unlink()
        return f"Deleted file: {target}"
    if target.is_dir():
        target.rmdir()
        return f"Deleted folder: {target}"
    return f"Cannot delete: {path}"

@mcp.tool()
def get_file_info(path):
    """Returns basic info (type, size in bytes, last modified time) for a file or folder."""
    target=_safe_path(path)
    if not target.exists():
        return f"Not found: {path}"
    stat=target.stat()
    kind="folder" if target.is_dir() else "file"
    modified=datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
    return f"Path: {target}\nType: {kind}\nSize: {stat.st_size} bytes\nModified: {modified}"

mcp.run(show_banner=False)
