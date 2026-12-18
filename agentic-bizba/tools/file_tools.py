"""File management tools. All paths are validated; deletes go to a recoverable trash folder."""
from __future__ import annotations

import fnmatch
import hashlib
import os
import shutil
from collections import Counter
from datetime import datetime
from pathlib import Path

from agent.tool_registry import P
from security.path_validator import PathValidator
from tools import fail, human_size, ok

CATEGORIES = {
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg", ".heic", ".tiff"},
    "Documents": {".pdf", ".doc", ".docx", ".txt", ".md", ".rtf", ".odt", ".ppt", ".pptx", ".xls", ".xlsx", ".csv"},
    "Videos": {".mp4", ".mkv", ".mov", ".avi", ".wmv", ".webm"},
    "Audio": {".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2"},
    "Code": {".py", ".js", ".ts", ".html", ".css", ".java", ".c", ".cpp", ".cs", ".go", ".rs", ".json", ".sh", ".ipynb"},
    "Installers": {".exe", ".msi", ".dmg", ".pkg", ".deb", ".apk"},
}
SKIP_SUFFIXES = {".crdownload", ".part", ".tmp", ".download", ".partial"}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv"}
MAX_SCAN = 100_000
MAX_HASH_SIZE = 500 * 1024 * 1024


def categorize(path: Path) -> str:
    n = path.name.lower()
    if n.startswith("screenshot") or n.startswith("screen shot"):
        return "Screenshots"
    ext = path.suffix.lower()
    for cat, exts in CATEGORIES.items():
        if ext in exts:
            return cat
    return "Other"


def _unique(dest: Path) -> Path:
    if not dest.exists():
        return dest
    i = 1
    while True:
        cand = dest.with_name(f"{dest.stem} ({i}){dest.suffix}")
        if not cand.exists():
            return cand
        i += 1


def _walk(root: Path):
    count = 0
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in SKIP_DIRS]
        for fn in files:
            if fn.startswith("."):
                continue
            count += 1
            if count > MAX_SCAN:
                return
            yield Path(dirpath) / fn


def _hash(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def register_file_tools(reg, v: PathValidator, settings, trash_dir: Path):
    def _dir(p: str) -> Path:
        d = v.resolve(p, must_exist=True)
        if not d.is_dir():
            raise NotADirectoryError(f"Not a folder: {d}")
        return d

    def _roots(path: str) -> list[Path]:
        return [_dir(path)] if path else v.allowed_roots_existing()

    @reg.tool("list_files", "List files and folders in a folder.",
              {"path": P(desc="Folder, e.g. Desktop or Documents/Work"), "limit": P("integer", "Max items", False, 100)}, "files")
    def list_files(path, limit=100):
        d = _dir(path)
        entries = [e for e in sorted(d.iterdir(), key=lambda e: (not e.is_dir(), e.name.lower())) if not e.name.startswith(".")]
        lines = []
        for e in entries[:limit]:
            try:
                lines.append(f"• {e.name}/" if e.is_dir() else f"• {e.name} ({human_size(e.stat().st_size)})")
            except OSError:
                lines.append(f"• {e.name}")
        head = f"{len(entries)} item(s) in {d}" + (f" (showing first {limit})" if len(entries) > limit else "")
        return ok(head + ("\n" + "\n".join(lines) if lines else " - the folder is empty."), count=len(entries))

    @reg.tool("search_files", "Search files by name text/wildcard and/or extension.",
              {"name": P("string", "Part of file name or wildcard", False, ""), "extension": P("string", "e.g. pdf", False, ""),
               "path": P("string", "Folder to search; empty = all allowed folders", False, ""), "limit": P("integer", "Max results", False, 50)}, "files")
    def search_files(name="", extension="", path="", limit=50):
        ext, needle = extension.lower().lstrip("."), name.lower()
        if not ext and not needle:
            return fail("Give a file name or extension to search for.")
        wild = any(c in needle for c in "*?")
        hits = []
        for root in _roots(path):
            for f in _walk(root):
                fn = f.name.lower()
                if ext and f.suffix.lower().lstrip(".") != ext:
                    continue
                if needle and not (fnmatch.fnmatch(fn, needle) if wild else needle in fn):
                    continue
                try:
                    hits.append((f.stat().st_mtime, f))
                except OSError:
                    continue
                if len(hits) >= 2000:
                    break
        hits.sort(key=lambda x: x[0], reverse=True)
        if not hits:
            return ok("No matching files found.", count=0)
        lines = [f"• {f} ({human_size(f.stat().st_size)})" for _, f in hits[:limit]]
        extra = f"\n…and {len(hits) - limit} more." if len(hits) > limit else ""
        return ok(f"Found {len(hits)} file(s):\n" + "\n".join(lines) + extra, count=len(hits))

    def _confirm_create(a):
        p = v.resolve(a["path"])
        if p.exists() and a.get("overwrite"):
            return ("overwrite", f"Overwrite this existing file?\n\n{p}")

    @reg.tool("create_file", "Create a text file with content.",
              {"path": P(desc="File path"), "content": P("string", "Text content", False, ""),
               "overwrite": P("boolean", "Replace if it exists", False, False)}, "files", confirm=_confirm_create, final=True)
    def create_file(path, content="", overwrite=False):
        p = v.resolve(path)
        if p.is_dir():
            return fail(f"{p} is a folder.")
        if p.exists() and not overwrite:
            return fail(f"{p.name} already exists. Tell me to overwrite it if you want to replace it.")
        p.parent.mkdir(parents=True, exist_ok=True)
        data = content.encode("utf-8")
        p.write_bytes(data)
        if not (p.exists() and p.stat().st_size == len(data)):
            return fail(f"Could not verify {p} after writing.")
        return ok(f"Created file {p} ({human_size(len(data))}).", path=str(p), verified=True)

    @reg.tool("create_folder", "Create a folder (and parents).", {"path": P(desc="Folder path, e.g. Desktop/Projects")}, "files", final=True)
    def create_folder(path):
        p = v.resolve(path)
        if p.exists():
            return ok(f"{p} already exists.", path=str(p)) if p.is_dir() else fail(f"A file named {p.name} already exists there.")
        p.mkdir(parents=True)
        if not p.is_dir():
            return fail(f"Could not verify that {p} was created.")
        return ok(f"Done! Created folder {p}.", path=str(p), verified=True)

    @reg.tool("rename_file", "Rename a file or folder (same location).",
              {"path": P(desc="Existing path"), "new_name": P(desc="New name only, no folders")}, "files", final=True)
    def rename_file(path, new_name):
        p = v.resolve(path, must_exist=True)
        if any(c in new_name for c in "/\\") or new_name in (".", ".."):
            return fail("new_name must be a plain name without folders.")
        target = v.resolve(p.with_name(new_name))
        if target.exists():
            return fail(f"{target.name} already exists.")
        p.rename(target)
        return ok(f"Renamed {p.name} to {target.name}.", path=str(target), verified=target.exists() and not p.exists())

    def _dest(src: Path, destination: str) -> Path:
        d = v.resolve(destination)
        return d / src.name if d.is_dir() else d

    @reg.tool("copy_file", "Copy a file or folder.",
              {"source": P(desc="Existing path"), "destination": P(desc="Target file or folder path")}, "files", final=True)
    def copy_file(source, destination):
        src = v.resolve(source, must_exist=True)
        dest = _dest(src, destination)
        if dest.exists():
            return fail(f"{dest} already exists; nothing was copied.")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dest) if src.is_dir() else shutil.copy2(src, dest)
        return ok(f"Copied {src.name} to {dest}.", verified=dest.exists())

    def _confirm_move(a):
        src = v.resolve(a["source"], must_exist=True)
        if src.is_dir():
            return ("bulk", f"Move the whole folder?\n\n{src}\n→ {a['destination']}")

    @reg.tool("move_file", "Move a file or folder.",
              {"source": P(desc="Existing path"), "destination": P(desc="Target file or folder path")}, "files", confirm=_confirm_move, final=True)
    def move_file(source, destination):
        src = v.resolve(source, must_exist=True)
        if v.is_root(src):
            return fail("I won't move a top-level allowed folder.")
        dest = _dest(src, destination)
        if dest.exists():
            return fail(f"{dest} already exists; nothing was moved.")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dest))
        good = dest.exists() and not src.exists()
        return ok(f"Moved {src.name} to {dest}.", verified=good) if good else fail("Move could not be verified.")

    @reg.tool("delete_file", "Delete a file or folder (moved to trash, recoverable).",
              {"path": P(desc="Path to delete")}, "files",
              confirm=lambda a: ("delete", f"Move this to the trash?\n\n{v.resolve(a['path'], must_exist=True)}"), final=True)
    def delete_file(path):
        p = v.resolve(path, must_exist=True)
        if v.is_root(p):
            return fail("I won't delete a top-level allowed folder.")
        trash_dir.mkdir(parents=True, exist_ok=True)
        target = _unique(trash_dir / f"{datetime.now():%Y%m%d-%H%M%S}_{p.name}")
        shutil.move(str(p), str(target))
        if p.exists():
            return fail("Delete could not be verified.")
        return ok(f"Moved {p.name} to the trash ({target}). You can restore it from there.", verified=True)

    @reg.tool("read_file", "Read a text file.",
              {"path": P(desc="File path"), "max_chars": P("integer", "Max characters", False, 4000)}, "files")
    def read_file(path, max_chars=4000):
        p = v.resolve(path, must_exist=True)
        if p.is_dir():
            return fail(f"{p} is a folder.")
        max_chars = max(100, min(max_chars, 20000))
        with open(p, "rb") as f:
            data = f.read(max_chars * 4)
        if b"\x00" in data[:2048]:
            return fail("That looks like a binary file, not text.")
        text = data.decode("utf-8", errors="replace")
        cut = len(text) > max_chars or p.stat().st_size > len(data)
        return ok(text[:max_chars] + ("\n…[truncated]" if cut else ""))

    def _confirm_write(a):
        p = v.resolve(a["path"])
        if p.exists() and not a.get("append"):
            return ("overwrite", f"Overwrite the contents of this file?\n\n{p}")

    @reg.tool("write_file", "Write (or append) text to a file.",
              {"path": P(desc="File path"), "content": P("string", "Text"), "append": P("boolean", "Append instead of replace", False, False)},
              "files", confirm=_confirm_write, final=True)
    def write_file(path, content, append=False):
        p = v.resolve(path)
        if p.is_dir():
            return fail(f"{p} is a folder.")
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "ab" if append else "wb") as f:
            f.write(content.encode("utf-8"))
        return ok(f"{'Appended to' if append else 'Wrote'} {p}.", verified=p.exists())

    @reg.tool("get_file_info", "Size, type and dates of a file or folder.", {"path": P(desc="Path")}, "files")
    def get_file_info(path):
        p = v.resolve(path, must_exist=True)
        st = p.stat()
        kind = "folder" if p.is_dir() else (p.suffix.lower() or "file")
        return ok(f"{p}\nType: {kind}\nSize: {human_size(st.st_size)}\n"
                  f"Modified: {datetime.fromtimestamp(st.st_mtime):%Y-%m-%d %H:%M}\nCreated: {datetime.fromtimestamp(st.st_ctime):%Y-%m-%d %H:%M}")

    @reg.tool("find_duplicate_files", "Find duplicate files (same content). Never deletes.",
              {"path": P("string", "Folder; empty = all allowed folders", False, ""), "limit": P("integer", "Max groups", False, 10)}, "files")
    def find_duplicate_files(path="", limit=10):
        by_size: dict[int, list[Path]] = {}
        seen, n = set(), 0
        for root in _roots(path):
            for f in _walk(root):
                try:
                    rf = f.resolve()
                    size = f.stat().st_size
                except OSError:
                    continue
                if rf in seen or size == 0 or size > MAX_HASH_SIZE:
                    continue
                seen.add(rf)
                by_size.setdefault(size, []).append(f)
                n += 1
                if n > 20000:
                    break
        groups = []
        for size, files in by_size.items():
            if len(files) < 2:
                continue
            by_hash: dict[str, list[Path]] = {}
            for f in files:
                try:
                    by_hash.setdefault(_hash(f), []).append(f)
                except OSError:
                    continue
            groups += [(size, fs) for fs in by_hash.values() if len(fs) > 1]
        if not groups:
            return ok(f"No duplicate files found ({n} files checked).", count=0)
        groups.sort(key=lambda g: g[0] * (len(g[1]) - 1), reverse=True)
        wasted = sum(s * (len(fs) - 1) for s, fs in groups)
        lines = [f"{len(fs)} copies of a {human_size(s)} file:\n" + "\n".join(f"   {f}" for f in fs) for s, fs in groups[:limit]]
        return ok(f"Found {len(groups)} duplicate group(s) wasting about {human_size(wasted)}. Nothing was deleted.\n\n" + "\n\n".join(lines), count=len(groups))

    def _plan(d: Path):
        return [(e, categorize(e)) for e in sorted(d.iterdir())
                if e.is_file() and not e.name.startswith(".") and e.suffix.lower() not in SKIP_SUFFIXES]

    def _summary(plan):
        return ", ".join(f"{c}: {n}" for c, n in Counter(c for _, c in plan).most_common())

    def _confirm_organize(a):
        if not a.get("execute"):
            return None
        d = _dir(a["path"])
        plan = _plan(d)
        if plan:
            return ("bulk", f"Move {len(plan)} files in {d} into category folders?\n\n{_summary(plan)}\n\nFiles are moved, never deleted.")

    @reg.tool("organize_files", "Sort loose files in a folder into category subfolders. execute=false previews only.",
              {"path": P(desc="Folder to organize"), "execute": P("boolean", "Actually move files", False, False)},
              "files", confirm=_confirm_organize, final=True)
    def organize_files(path, execute=False):
        d = _dir(path)
        plan = _plan(d)
        if not plan:
            return ok(f"Nothing to organize in {d}.")
        if not execute:
            return ok(f"Preview: {len(plan)} files in {d} would be sorted into folders ({_summary(plan)}). Nothing has been moved yet.")
        moved, errors, verified = 0, [], True
        for src, cat in plan:
            try:
                dest_dir = d / cat
                dest_dir.mkdir(exist_ok=True)
                dest = _unique(dest_dir / src.name)
                shutil.move(str(src), str(dest))
                verified &= dest.exists() and not src.exists()
                moved += 1
            except OSError as e:
                errors.append(f"{src.name}: {e}")
        msg = f"Organized {moved} of {len(plan)} files in {d} ({_summary(plan)})."
        if errors:
            msg += "\nCouldn't move:\n" + "\n".join(errors[:5])
        return {"ok": moved > 0 or not errors, "message": msg, "verified": verified}
