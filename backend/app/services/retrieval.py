from functools import lru_cache
from app.config import settings
from app.services.db import keyword_search, get_chunks


@lru_cache(maxsize=1)
def collection():
    import chromadb
    client = chromadb.PersistentClient(path=str(settings.resolve(settings.chroma_path)))
    return client.get_or_create_collection("phak_chunks", metadata={"hnsw:space": "cosine"})


def retrieve(query: str, limit: int = 8, chapter: str | None = None) -> list[dict]:
    vector_ids: list[str] = []
    try:
        from app.services.embeddings import embed_query
        result = collection().query(query_embeddings=[embed_query(query)], n_results=max(limit * 4, 20), include=["metadatas", "documents", "distances"])
        found_ids = (result.get("ids") or [[]])[0]
        metadatas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]
        # Cosine distance beyond this threshold is too weak to support an answer.
        vector_ids = [cid for cid, meta, distance in zip(found_ids, metadatas, distances)
                      if distance <= 0.75 and (not chapter or str((meta or {}).get("chapter_number", "")) == str(chapter))]
    except Exception:
        # Keyword search remains useful if the local embedding model has not been downloaded yet.
        pass
    lexical = keyword_search(query, limit=limit * 2, chapter=chapter)
    scores: dict[str, float] = {}
    for rank, cid in enumerate(vector_ids, 1):
        scores[cid] = scores.get(cid, 0) + 1 / (60 + rank)
    for rank, cid in enumerate(lexical, 1):
        scores[cid] = scores.get(cid, 0) + 1 / (60 + rank)
    ranked = sorted(scores, key=scores.get, reverse=True)[:limit]
    chunks = get_chunks(ranked)
    if chapter and chapter.lower() != "all":
        chunks = [c for c in chunks if c["chapter_number"] == chapter or chapter.lower() in c["chapter_title"].lower()]
    return chunks
