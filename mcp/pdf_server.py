from pathlib import Path
from fastmcp import FastMCP
from fpdf import FPDF
from pypdf import PdfReader

mcp=FastMCP("PDF Server")

HOME_DIR=Path.home().resolve()
WORKSPACE_DIR=Path.cwd().resolve()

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

def _clean_text(text):
    replacements={
        "\u2018":"'",
        "\u2019":"'",
        "\u201c":'"',
        "\u201d":'"',
        "\u2013":"-",
        "\u2014":"-",
        "\u2026":"...",
    }
    for bad,good in replacements.items():
        text=text.replace(bad,good)
    return text.encode("latin-1",errors="replace").decode("latin-1")

@mcp.tool()
def read_pdf(path,max_pages=10,max_chars=4000):
    """Reads and extracts text from a PDF file."""
    target=_safe_path(path)
    if not target.exists():
        return f"PDF not found: {path}"
    if not target.is_file():
        return f"Not a file: {path}"
    reader=PdfReader(str(target))
    total=len(reader.pages)
    limit=min(total,max_pages)
    parts=[]
    for i in range(limit):
        page_text=(reader.pages[i].extract_text() or "").strip()
        if page_text:
            parts.append(f"--- Page {i+1}/{total} ---\n{page_text}")
    text="\n\n".join(parts) if parts else "No selectable text found in this PDF (it may be scanned images)."
    if len(text)>max_chars:
        return text[:max_chars]+f"\n\n... [Truncated at {max_chars} chars, total pages: {total}]"
    return text

@mcp.tool()
def get_pdf_info(path):
    """Returns page count and metadata (title, author, subject) for a PDF file."""
    target=_safe_path(path)
    if not target.exists():
        return f"PDF not found: {path}"
    reader=PdfReader(str(target))
    meta=reader.metadata
    title=meta.title if meta and meta.title else "N/A"
    author=meta.author if meta and meta.author else "N/A"
    subject=meta.subject if meta and meta.subject else "N/A"
    return f"Path: {target}\nPages: {len(reader.pages)}\nTitle: {title}\nAuthor: {author}\nSubject: {subject}"

@mcp.tool()
def create_pdf(path,content,title=""):
    """Generates a PDF file from text content and an optional title."""
    target=_safe_path(path)
    if target.suffix.lower()!=".pdf":
        target=target.with_suffix(".pdf")
    target.parent.mkdir(parents=True,exist_ok=True)
    pdf=FPDF()
    pdf.set_auto_page_break(auto=True,margin=15)
    pdf.add_page()
    if title:
        pdf.set_font("Helvetica",style="B",size=16)
        pdf.multi_cell(0,10,_clean_text(title))
        pdf.ln(4)
    pdf.set_font("Helvetica",size=12)
    for line in content.splitlines():
        if line.strip():
            pdf.multi_cell(0,7,_clean_text(line))
        else:
            pdf.ln(4)
    pdf.output(str(target))
    return f"Created PDF: {target}"

mcp.run(show_banner=False)
