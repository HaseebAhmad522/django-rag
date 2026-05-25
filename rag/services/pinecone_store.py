from django.conf import settings
from pinecone import Pinecone, ServerlessSpec


def get_pinecone_index():
    if not settings.PINECONE_API_KEY:
        raise ValueError("PINECONE_API_KEY is not set in .env")

    pc = Pinecone(api_key=settings.PINECONE_API_KEY)
    index_name = settings.PINECONE_INDEX_NAME

    existing = {idx.name for idx in pc.list_indexes()}
    if index_name not in existing:
        # text-embedding-3-small dimension
        dimension = 1536
        pc.create_index(
            name=index_name,
            dimension=dimension,
            metric="cosine",
            spec=ServerlessSpec(
                cloud=settings.PINECONE_CLOUD,
                region=settings.PINECONE_REGION,
            ),
        )

    return pc.Index(index_name)


def upsert_vectors(vectors: list[dict]) -> None:
    """vectors: list of {id, values, metadata}"""
    if not vectors:
        return
    index = get_pinecone_index()
    index.upsert(vectors=vectors)


def query_similar(
    query_vector: list[float],
    top_k: int,
    document_id: int | None = None,
) -> list[dict]:
    index = get_pinecone_index()
    filter_dict = {"document_id": document_id} if document_id is not None else None

    result = index.query(
        vector=query_vector,
        top_k=top_k,
        include_metadata=True,
        filter=filter_dict,
    )

    raw_matches = getattr(result, "matches", None) or result.get("matches", [])
    matches = []
    for match in raw_matches:
        match_id = getattr(match, "id", None) or match.get("id")
        score = getattr(match, "score", None)
        if score is None:
            score = match.get("score", 0.0)
        metadata = getattr(match, "metadata", None) or match.get("metadata") or {}
        matches.append(
            {
                "id": match_id,
                "score": score,
                "metadata": metadata,
            }
        )
    return matches


def delete_document_vectors(pinecone_ids: list[str]) -> None:
    if not pinecone_ids:
        return
    index = get_pinecone_index()
    index.delete(ids=pinecone_ids)
