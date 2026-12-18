"""Document tools: TXT/MD fully supported; PDF and DOCX when pypdf / python-docx are installed."""
from __future__ import annotations

import re
import shutil
from collections import Counter
from datetime import datetime
from pathlib import Path

from agent.tool_registry import P
from ai.response_handler import AIError
from tools import fail, ok

TEXT_EXTS = {".txt", ".md", ".markdown", ".log", ".csv", ".json", ".py", ".rst"}
_STOP = set("the a an and or but of to in on for with is are was were be been it this that as at by from not have has had you your we they he she i".split())


def extract_text(path: Path, max_chars: int = 200_000) -> str:
    ext = path.suffix.lower()
    if ext == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            raise RuntimeError("PDF support needs the 'pypdf' package (pip install pypdf).")
        parts, total = [], 0
        for page in PdfReader(str(path)).pages:
            t = page.extract_text() or ""
            parts.append(t)
            total += len(t)
            if total > max_chars:
                break
        text = "\n".join(parts)
        if not text.strip():
            raise RuntimeError("That PDF has no extractable text (it may be a scan).")
        return text[:max_chars]
    if ext == ".docx":
        try:
            from docx import Document
        except ImportError:
            raise RuntimeError("DOCX support needs the 'python-docx' package (pip install python-docx).")
        d = Document(str(path))
        lines = [p.text for p in d.paragraphs]
        for t in d.tables:
            lines += [" | ".join(c.text for c in r.cells) for r in t.rows]
        return "\n".join(lines)[:max_chars]
    if ext in TEXT_EXTS:
        return path.read_text(encoding="utf-8", errors="replace")[:max_chars]
    raise ValueError(f"Unsupported format '{ext}'. Supported: TXT, MD, PDF, DOCX.")


def condense(text: str, limit: int = 9000) -> str:
    """Never send whole large documents to the model: keep start, middle and end."""
    if len(text) <= limit:
        return text
    a, b, c = int(limit * 0.5), int(limit * 0.25), int(limit * 0.25)
    mid = len(text) // 2
    return f"{text[:a]}\n[...]\n{text[mid - b // 2: mid + b // 2]}\n[...]\n{text[-c:]}"


def local_summary(text: str, n: int = 5) -> str:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n{2,}", text) if len(s.strip()) > 30]
    if not sentences:
        return text[:500]
    freq = Counter(w for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in _STOP)
    scored = [(sum(freq[w] for w in re.findall(r"[a-z]{3,}", s.lower())) / (len(s) ** 0.5), i, s) for i, s in enumerate(sentences)]
    top = sorted(sorted(scored, reverse=True)[:n], key=lambda x: x[1])
    return "\n".join(f"• {s[:300]}" for _, _, s in top)


def register_document_tools(reg, v, settings, llm_complete=None):
    @reg.tool("read_text_document", "Read a TXT, MD, PDF or DOCX document's text.",
              {"path": P(desc="Document path"), "max_chars": P("integer", "Max characters", False, 4000)}, "documents")
    def read_text_document(path, max_chars=4000):
        text = extract_text(v.resolve(path, must_exist=True))
        max_chars = max(100, min(max_chars, 20000))
        return ok(text[:max_chars] + ("\n…[truncated]" if len(text) > max_chars else ""))

    def _confirm_create(a):
        p = v.resolve(a["path"])
        if p.exists():
            return ("overwrite", f"This document already exists. Replace it?\n\n{p}")

    @reg.tool("create_text_document", "Create a nicely formatted .txt, .md or .docx document.",
              {"path": P(desc="Path; extension txt/md/docx (default txt)"), "content": P(desc="Body text"),
               "title": P("string", "Document title", False, "")}, "documents", confirm=_confirm_create, final=True)
    def create_text_document(path, content, title=""):
        p = v.resolve(path)
        if not p.suffix:
            p = p.with_suffix(".txt")
        ext = p.suffix.lower()
        if ext not in (".txt", ".md", ".docx"):
            return fail("I can create .txt, .md or .docx documents.")
        p.parent.mkdir(parents=True, exist_ok=True)
        title = title.strip() or p.stem.replace("_", " ").replace("-", " ").title()
        stamp = datetime.now().strftime("%d %B %Y")
        if ext == ".md":
            p.write_text(f"# {title}\n\n*{stamp}*\n\n{content.strip()}\n", encoding="utf-8")
        elif ext == ".txt":
            p.write_text(f"{title}\n{'=' * len(title)}\n{stamp}\n\n{content.strip()}\n", encoding="utf-8")
        else:
            try:
                from docx import Document
            except ImportError:
                return fail("DOCX creation needs 'python-docx' (pip install python-docx).")
            d = Document()
            d.add_heading(title, 0)
            d.add_paragraph(stamp)
            for para in re.split(r"\n\s*\n", content.strip()):
                d.add_paragraph(para.strip())
            d.save(str(p))
        return ok(f"Created document {p}.", path=str(p), verified=p.exists())

    @reg.tool("edit_text_document", "Find and replace text in a .txt/.md document (a .bak backup is kept).",
              {"path": P(desc="Document path"), "find": P(desc="Text to find"), "replace": P("string", "Replacement", False, ""),
               "replace_all": P("boolean", "Replace every match", False, True)}, "documents",
              confirm=lambda a: ("overwrite", f"Edit this document (a backup is kept)?\n\n{v.resolve(a['path'], must_exist=True)}\n\nReplace '{a['find'][:60]}'"),
              final=True)
    def edit_text_document(path, find, replace="", replace_all=True):
        p = v.resolve(path, must_exist=True)
        if p.suffix.lower() not in (".txt", ".md"):
            return fail("I can only edit .txt and .md documents.")
        text = p.read_text(encoding="utf-8")
        count = text.count(find)
        if not count:
            return fail("That text wasn't found in the document.")
        shutil.copy2(p, p.with_suffix(p.suffix + ".bak"))
        p.write_text(text.replace(find, replace) if replace_all else text.replace(find, replace, 1), encoding="utf-8")
        return ok(f"Replaced {count if replace_all else 1} occurrence(s) in {p.name}. Backup saved as {p.name}.bak.", verified=True)

    @reg.tool("summarize_document", "Summarize a TXT, MD, PDF or DOCX document.",
              {"path": P(desc="Document path"), "style": P("string", "brief, detailed or bullets", False, "brief", ["brief", "detailed", "bullets"])},
              "documents", final=True)
    def summarize_document(path, style="brief"):
        p = v.resolve(path, must_exist=True)
        text = extract_text(p)
        if llm_complete is not None:
            try:
                out = llm_complete("Summarize the document faithfully and concisely. Do not invent details.",
                                   f"Style: {style}\n\n{condense(text)}", settings.max_output_tokens)
                if out:
                    return ok(f"Summary of {p.name}:\n\n{out}")
            except AIError as e:
                return ok(f"Summary of {p.name} (basic offline summary - AI unavailable: {e}):\n\n{local_summary(text)}")
        return ok(f"Summary of {p.name} (basic offline summary):\n\n{local_summary(text)}")

    @reg.tool("extract_document_information", "Locally extract stats, headings, emails, links, dates and keywords from a document.",
              {"path": P(desc="Document path")}, "documents", final=True)
    def extract_document_information(path):
        p = v.resolve(path, must_exist=True)
        text = extract_text(p)
        words = re.findall(r"[A-Za-z']+", text)
        kw = [w for w, _ in Counter(w.lower() for w in words if len(w) > 4 and w.lower() not in _STOP).most_common(8)]
        uniq = lambda xs: list(dict.fromkeys(xs))[:8]
        lines = [f"{p.name}: {len(words)} words, {len(text.splitlines())} lines"]
        heads = [l.lstrip("# ").strip() for l in text.splitlines() if l.startswith("#")][:8]
        for label, vals in (("Headings", heads),
                            ("Emails", uniq(re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]+", text))),
                            ("Links", uniq(re.findall(r"https?://[^\s)>\]]+", text))),
                            ("Dates", uniq(re.findall(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b", text))),
                            ("Top keywords", kw)):
            if vals:
                lines.append(f"{label}: " + ", ".join(vals))
        return ok("\n".join(lines))
