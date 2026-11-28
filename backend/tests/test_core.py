from pathlib import Path
import pytest
from app.services.ingestion import extract_chunks, normalize_text, _split_tokens
from app.services.citations import citation_from_chunk, validate_source_ids


def test_extract_chapter_and_metadata():
    source = Path("phak_25c.md")
    chunks = extract_chunks(source, "# Chapter 3: Aircraft Construction\n## Airframes\n\nWings create lift.\n\n[Printed page 3-4]")
    assert chunks
    assert chunks[0]["chapter_number"] == "3"
    assert chunks[0]["chapter_title"] == "Aircraft Construction"
    assert chunks[0]["section_title"] == "Airframes"
    assert chunks[0]["edition"] == "2025"


def test_page_is_never_invented():
    chunks = extract_chunks(Path("handbook.txt"), "Chapter 1: Introduction\nSome actual handbook passage.")
    assert chunks[0]["printed_page_start"] == ""
    assert citation_from_chunk(chunks[0])["printed_page"] == ""


def test_explicit_pdf_page_is_preserved():
    chunks = extract_chunks(Path("handbook.md"), "Text on this page.\n[PDF page 17]")
    assert chunks[0]["pdf_page"] == "17"


def test_addendum_kept_separate():
    chunks = extract_chunks(Path("phak_addendum_2025.md"), "Updated text.")
    assert chunks[0]["document_id"] == "phak_addendum_2025"
    assert chunks[0]["edition"] == "2025 Addendum"


def test_normalize_joins_wrapped_text_and_preserves_table():
    text = normalize_text("A sentence that\ncontinues here.\n\n| A | B |\n|---|---|")
    assert "sentence that continues" in text
    assert "| A | B |" in text


def test_chunk_target_and_overlap():
    text = "\n\n".join([" ".join(["aviation"] * 100) for _ in range(7)])
    chunks = _split_tokens(text, target=420, overlap=70)
    assert len(chunks) > 1
    assert all(len(c.split()) <= 420 for c in chunks)
    assert set(chunks[0].split()[-70:]) & set(chunks[1].split()[:70])


def test_citation_source_ids_are_validated():
    chunks = [{"document_id": "doc", "chapter_number": "1", "chapter_title": "Basics", "section_title": "Lift",
               "printed_page_start": "", "printed_page_end": "", "pdf_page": "", "content": "supporting passage"}]
    assert validate_source_ids(["S1", "S2"], chunks) == chunks


def test_embedding_vectors_are_local_model_outputs(monkeypatch):
    import app.services.embeddings as embeddings
    class MockModel:
        def encode(self, texts, **kwargs):
            assert kwargs["normalize_embeddings"] is True
            return [[0.1] * 384 for _ in texts]
    monkeypatch.setattr(embeddings, "_model", lambda: MockModel())
    assert len(embeddings.embed_query("lift")) == 384


def test_indexing_is_idempotent_and_replaces_changed_source(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from app.config import settings
    from app.services import ingestion
    from app.services.retrieval import collection
    from app.services.db import init_db
    source = tmp_path / "source"
    source.mkdir()
    file = source / "phak_25c.md"
    file.write_text("# Chapter 1: Fundamentals\n## Lift\n\nLift supports flight.", encoding="utf-8")
    monkeypatch.setattr(settings, "database_path", str(tmp_path / "app.db"))
    monkeypatch.setattr(settings, "chroma_path", str(tmp_path / "chroma"))
    monkeypatch.setattr("app.services.embeddings._model", lambda: SimpleNamespace(tokenizer=None))
    monkeypatch.setattr(ingestion, "embed_texts", lambda texts: [[0.01] * 384 for _ in texts])
    collection.cache_clear()
    init_db()
    ingestion.index_documents(source)
    coll = collection()
    first_ids = set(coll.get(include=["metadatas"])["ids"])
    ingestion.index_documents(source)
    assert set(coll.get(include=["metadatas"])["ids"]) == first_ids
    file.write_text("# Chapter 1: Fundamentals\n## Lift\n\nLift supports controlled flight.", encoding="utf-8")
    ingestion.index_documents(source)
    final_ids = set(coll.get(include=["metadatas"])["ids"])
    assert len(final_ids) == 1
    assert final_ids != first_ids
    collection.cache_clear()
