from django.conf import settings
from django.db import transaction

from rag.models import Document, DocumentChunk, QueryLog

from .chunking import chunk_text, estimate_tokens
from .embeddings import embed_query, embed_texts, get_openai_client
from .pinecone_store import delete_document_vectors, query_similar, upsert_vectors

SYSTEM_PROMPT = """You are a helpful assistant that answers questions using only the provided context.
If the context does not contain enough information, say you do not know based on the available documents.
Cite relevant facts from the context in your answer. Be concise and accurate."""


def _build_pinecone_id(document_id: int, chunk_index: int) -> str:
    return f"doc-{document_id}-chunk-{chunk_index}"


@transaction.atomic
def index_document(document: Document) -> dict:
    """Chunk document text, embed with OpenAI, store vectors in Pinecone."""
    if document.indexed:
        clear_document_index(document)

    chunks = chunk_text(
        document.content,
        settings.CHUNK_SIZE,
        settings.CHUNK_OVERLAP,
    )
    if not chunks:
        raise ValueError("Document has no indexable content")

    embeddings = embed_texts(chunks)
    vectors = []
    chunk_rows = []

    for idx, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
        pinecone_id = _build_pinecone_id(document.id, idx)
        vectors.append(
            {
                "id": pinecone_id,
                "values": embedding,
                "metadata": {
                    "document_id": document.id,
                    "document_title": document.title,
                    "chunk_index": idx,
                    "text": chunk[:1000],
                },
            }
        )
        chunk_rows.append(
            DocumentChunk(
                document=document,
                chunk_index=idx,
                text=chunk,
                pinecone_id=pinecone_id,
                token_count=estimate_tokens(chunk),
            )
        )

    upsert_vectors(vectors)
    DocumentChunk.objects.bulk_create(chunk_rows)
    document.indexed = True
    document.save(update_fields=["indexed", "updated_at"])

    return {"document_id": document.id, "chunks_indexed": len(chunks)}


def clear_document_index(document: Document) -> None:
    pinecone_ids = list(document.chunks.values_list("pinecone_id", flat=True))
    if pinecone_ids:
        delete_document_vectors(pinecone_ids)
    document.chunks.all().delete()
    document.indexed = False
    document.save(update_fields=["indexed", "updated_at"])


def query_rag(
    question: str,
    document_id: int | None = None,
    top_k: int | None = None,
    log_query: bool = True,
) -> dict:
    """Retrieve relevant chunks from Pinecone and generate an answer with OpenAI."""
    if not question.strip():
        raise ValueError("Question cannot be empty")

    k = top_k or settings.TOP_K
    query_vector = embed_query(question)
    matches = query_similar(query_vector, top_k=k, document_id=document_id)

    if not matches:
        return {
            "answer": "No relevant documents found in the knowledge base.",
            "sources": [],
            "matches": [],
        }

    context_parts = []
    sources = []
    for i, match in enumerate(matches, start=1):
        meta = match["metadata"]
        text = meta.get("text", "")
        title = meta.get("document_title", "Unknown")
        context_parts.append(f"[{i}] ({title})\n{text}")
        sources.append(
            {
                "pinecone_id": match["id"],
                "score": match["score"],
                "document_id": meta.get("document_id"),
                "document_title": title,
                "chunk_index": meta.get("chunk_index"),
                "excerpt": text,
            }
        )

    context = "\n\n".join(context_parts)
    client = get_openai_client()
    completion = client.chat.completions.create(
        model=settings.OPENAI_CHAT_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"Context:\n{context}\n\nQuestion: {question}",
            },
        ],
        temperature=0.2,
    )
    answer = completion.choices[0].message.content or ""

    if log_query:
        QueryLog.objects.create(
            question=question,
            answer=answer,
            sources_used=sources,
        )

    return {
        "answer": answer,
        # "sources": sources,
        # "matches": matches,
    }
