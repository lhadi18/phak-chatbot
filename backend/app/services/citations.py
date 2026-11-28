def citation_from_chunk(chunk: dict, excerpt_limit: int = 700) -> dict:
    pages = chunk.get("printed_page_start", "")
    end = chunk.get("printed_page_end", "")
    if pages and end and end != pages:
        pages = f"{pages}–{end}"
    return {
        "document": chunk.get("document_id", ""),
        "chapter": " ".join(x for x in [chunk.get("chapter_number", ""), chunk.get("chapter_title", "")] if x).strip(),
        "section": chunk.get("section_title", ""),
        "printed_page": pages,
        "pdf_page": chunk.get("pdf_page", ""),
        "excerpt": chunk.get("content", "")[:excerpt_limit],
    }


def validate_source_ids(source_ids: list[str], chunks: list[dict]) -> list[dict]:
    valid = {f"S{i + 1}": c for i, c in enumerate(chunks)}
    return [valid[sid] for sid in dict.fromkeys(source_ids) if sid in valid]
