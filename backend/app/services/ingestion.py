import hashlib
import re
from pathlib import Path
from app.config import settings
from app.services.db import upsert_chunks
from app.services.retrieval import collection
from app.services.embeddings import embed_texts

CHAPTER_RE = re.compile(r"^\s*(?:chapter\s+)?(\d{1,2})\s*[:.\-–—\s]+\s*(.{3,100})$", re.I)
PAGE_RE = re.compile(r"\[(?:printed\s+)?page\s+(\d+)(?:\s*[-–]\s*(\d+))?\]", re.I)
PDF_PAGE_RE = re.compile(r"\[pdf\s+page\s+(\d+)\]", re.I)


def read_documents(directory: Path) -> list[tuple[Path, str]]:
    return [(p, p.read_text(encoding="utf-8", errors="replace")) for p in sorted(directory.iterdir())
            if p.is_file() and p.suffix.lower() in {".md", ".txt"}]


def normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Remove repeated standalone running headers/footers while preserving captions and table rows.
    lines = [line.rstrip() for line in text.splitlines()]
    counts: dict[str, int] = {}
    for line in lines:
        stripped = line.strip()
        if stripped and len(stripped) < 90:
            counts[stripped] = counts.get(stripped, 0) + 1
    repeated = {line for line, count in counts.items() if count >= 4 and not line.startswith("#") and not line.startswith("|")}
    out = []
    for line in lines:
        stripped = line.strip()
        if stripped in repeated:
            continue
        if out and out[-1] and stripped and not stripped.startswith(("#", "|", "- ", "* ")) and not CHAPTER_RE.match(stripped) and not CHAPTER_RE.match(out[-1].lstrip("# ").strip()) and not out[-1].endswith((":", ".", "!", "?", "|")):
            out[-1] += " " + stripped
        else:
            out.append(line)
    return "\n".join(out).strip()


def _token_count(text: str, tokenizer=None) -> int:
    if tokenizer is not None:
        return len(tokenizer.encode(text, add_special_tokens=False))
    return len(re.findall(r"\w+|[^\w\s]", text))


def _split_tokens(text: str, target: int = 400, overlap: int = 70, tokenizer=None) -> list[str]:
    # Split by paragraph/sentence first, then pack. Tokenizer-aware lengths bound chunks.
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    packed, current = [], []
    for para in paragraphs:
        if _token_count(para, tokenizer) > target:
            sentences = re.split(r"(?<=[.!?])\s+", para)
        else:
            sentences = [para]
        for sentence in sentences:
            if tokenizer is not None and _token_count(sentence, tokenizer) > target:
                ids = tokenizer.encode(sentence, add_special_tokens=False)
                sentences_to_add = [tokenizer.decode(ids[i:i + target], skip_special_tokens=True) for i in range(0, len(ids), target)]
            else:
                sentences_to_add = [sentence]
            for sentence_part in sentences_to_add:
                if current and _token_count("\n\n".join(current + [sentence_part]), tokenizer) > target:
                    packed.append("\n\n".join(current))
                    tail, n = [], 0
                    for old in reversed(current):
                        tail.insert(0, old)
                        n += _token_count(old, tokenizer)
                        if n >= overlap:
                            break
                    current = tail
                current.append(sentence_part)
    if current:
        packed.append("\n\n".join(current))
    bounded = []
    for chunk in packed:
        if _token_count(chunk, tokenizer) <= target:
            bounded.append(chunk)
        elif tokenizer is not None:
            ids = tokenizer.encode(chunk, add_special_tokens=False)
            stride = max(1, target - overlap)
            bounded.extend(tokenizer.decode(ids[i:i + target], skip_special_tokens=True) for i in range(0, len(ids), stride))
        else:
            # The real indexing path always supplies the model tokenizer; this fallback is safe for isolated parsing.
            words = chunk.split()
            stride = max(1, target - overlap)
            bounded.extend(" ".join(words[i:i + target]) for i in range(0, len(words), stride))
    return [p for p in bounded if p.strip()]


def extract_chunks(path: Path, raw: str, tokenizer=None, source_url: str = "") -> list[dict]:
    text = normalize_text(raw)
    edition = "2025 Addendum" if "addendum" in path.stem.lower() else ("2025" if "25c" in path.stem.lower() or "2025" in path.stem.lower() else "Unspecified")
    document_id = path.stem
    chapter_number, chapter_title, section_title = "", "", ""
    page_start = ""
    page_end = ""
    pdf_page = ""
    chunks: list[dict] = []
    buffer: list[str] = []

    def flush():
        nonlocal buffer
        body = "\n".join(buffer).strip()
        if not body:
            buffer = []
            return
        for part_no, content in enumerate(_split_tokens(body, tokenizer=tokenizer)):
            stable = hashlib.sha256(f"{document_id}|{chapter_number}|{section_title}|{page_start}|{part_no}|{content}".encode()).hexdigest()[:24]
            chunks.append({
                "document_id": document_id, "edition": edition, "chapter_number": chapter_number,
                "chapter_title": chapter_title, "section_title": section_title,
                "printed_page_start": page_start, "printed_page_end": page_end, "pdf_page": pdf_page,
                "source_url": source_url, "chunk_id": stable, "content": content,
            })
        buffer = []

    for line in text.splitlines():
        match = CHAPTER_RE.match(line.lstrip("# ").strip())
        page_match = PAGE_RE.search(line)
        pdf_page_match = PDF_PAGE_RE.search(line)
        if pdf_page_match:
            had_content = bool("\n".join(buffer).strip())
            start_index = len(chunks)
            flush()
            if had_content:
                marked_page = pdf_page_match.group(1)
                for chunk in chunks[start_index:]:
                    chunk["pdf_page"] = marked_page
                pdf_page = ""
            else:
                pdf_page = pdf_page_match.group(1)
            continue
        if page_match:
            had_content = bool("\n".join(buffer).strip())
            start_index = len(chunks)
            flush()
            if had_content:
                marked_start = page_match.group(1)
                marked_end = page_match.group(2) or marked_start
                for chunk in chunks[start_index:]:
                    chunk["printed_page_start"] = marked_start
                    chunk["printed_page_end"] = marked_end
                page_start = page_end = ""
            else:
                page_start = page_match.group(1)
                page_end = page_match.group(2) or page_start
            continue
        if match:
            flush()
            chapter_number, chapter_title = match.group(1), match.group(2).strip()
            section_title = ""
            continue
        elif line.startswith("#"):
            heading = line.lstrip("# ").strip()
            if heading:
                # A heading begins a section; keep it with the content that follows.
                if buffer:
                    flush()
                section_title = heading
                buffer.append(heading)
                continue
        buffer.append(line)
    flush()
    return chunks


def index_documents(directory: Path | None = None, force: bool = False) -> int:
    source = directory or settings.resolve(settings.source_path)
    source.mkdir(parents=True, exist_ok=True)
    docs = read_documents(source)
    if not docs:
        return 0
    all_chunks = []
    from app.services.embeddings import _model
    tokenizer = _model().tokenizer
    for path, text in docs:
        all_chunks.extend(extract_chunks(path, text, tokenizer=tokenizer))
    if not all_chunks:
        return 0
    vectors = embed_texts([c["content"] for c in all_chunks])
    coll = collection()
    if force:
        existing = coll.get(include=["metadatas"])
        if existing.get("ids"):
            coll.delete(ids=existing["ids"])
        from app.services.db import connect
        with connect() as db:
            db.execute("DELETE FROM chunks")
            db.execute("DELETE FROM chunks_fts")
    # Remove stale chunk IDs for changed/deleted source files before upserting deterministic IDs.
    expected = {c["chunk_id"] for c in all_chunks}
    known = coll.get(include=["metadatas"]) if not force else {"ids": [], "metadatas": []}
    active_documents = {p.stem for p, _ in docs}
    stale = [cid for cid, meta in zip(known.get("ids", []), known.get("metadatas", []))
             if meta and (meta.get("document_id") not in active_documents or cid not in expected)]
    if stale:
        coll.delete(ids=stale)
        from app.services.db import connect
        with connect() as db:
            db.executemany("DELETE FROM chunks WHERE chunk_id=?", [(cid,) for cid in stale])
            db.executemany("DELETE FROM chunks_fts WHERE chunk_id=?", [(cid,) for cid in stale])
    # IDs are deterministic, so re-indexing refreshes rather than duplicates chunks.
    coll.upsert(ids=[c["chunk_id"] for c in all_chunks], embeddings=vectors,
                documents=[c["content"] for c in all_chunks],
                metadatas=[{k: str(v) for k, v in c.items() if k != "content"} for c in all_chunks])
    upsert_chunks(all_chunks)
    return len(all_chunks)
