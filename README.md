# Django RAG (OpenAI + Pinecone)

A Django REST API and simple web UI for **Retrieval-Augmented Generation (RAG)**:

- **Django + SQLite/PostgreSQL** — document metadata and query logs
- **OpenAI** — embeddings (`text-embedding-3-small`) and chat completions
- **Pinecone** — vector storage and similarity search

## Project structure

```
django-rag/
├── config/
├── rag/
│   ├── services/
│   └── migrations/
├── templates/rag/
├── .env
├── requirements.txt
└── manage.py
```

## File descriptions

- **`manage.py`** — Django CLI entry point; runs migrations, dev server, and admin commands.
- **`.env`** — Single config file; set your OpenAI and Pinecone API keys here (plus Django/DB settings).
- **`.gitignore`** — Excludes virtualenv, `.env`, SQLite DB, and cache files from version control.
- **`requirements.txt`** — Python dependencies (Django, DRF, OpenAI, Pinecone, etc.).
- **`README.md`** — Project overview, setup steps, API usage, and configuration reference.

### `config/` (Django project)

- **`config/settings.py`** — Loads `.env`, configures database (SQLite/PostgreSQL), DRF, and RAG-related settings.
- **`config/urls.py`** — Root URL routing; mounts admin and the `rag` app URLs.
- **`config/wsgi.py`** — WSGI application for production servers (Gunicorn, uWSGI).
- **`config/asgi.py`** — ASGI application for async deployments.

### `rag/` (main app)

- **`rag/models.py`** — `Document`, `DocumentChunk`, and `QueryLog` models for metadata and audit logs.
- **`rag/serializers.py`** — DRF serializers for documents, RAG queries, and query logs.
- **`rag/views.py`** — `DocumentViewSet`, `QueryViewSet`, `QueryLogViewSet`, and `HomeView` (DRF ViewSets + simple UI).
- **`rag/urls.py`** — Registers ViewSets on a DRF router (`/api/documents/`, `/api/query/`, etc.).
- **`rag/admin.py`** — Django admin registration for documents, chunks, and query logs.
- **`rag/apps.py`** — App configuration for Django’s `INSTALLED_APPS`.
- **`rag/migrations/`** — Database migration history for the `rag` models.

### `rag/services/` (RAG logic)

- **`rag/services/document_parser.py`** — Extracts text from uploaded files (multi-format parsers + plain-text fallback).
- **`rag/services/chunking.py`** — Splits document text into overlapping character-based chunks.
- **`rag/services/embeddings.py`** — OpenAI client wrapper; embeds text chunks and queries.
- **`rag/services/pinecone_store.py`** — Pinecone index setup, upsert, similarity search, and delete.
- **`rag/services/rag_pipeline.py`** — Orchestrates indexing and RAG query (retrieve context → generate answer).
- **`rag/services/__init__.py`** — Exports `index_document` and `query_rag` for use in views.

### Templates

- **`templates/rag/home.html`** — Minimal browser UI to add documents and run RAG queries via the API.

## Prerequisites

- Python 3.10+
- [OpenAI API key](https://platform.openai.com/api-keys)
- [Pinecone API key](https://app.pinecone.io/)
- (Optional) PostgreSQL if you set `DB_ENGINE=postgresql`

## Quick start

### 1. Create virtual environment and install dependencies

```bash
cd ~/django-rag
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure environment variables

Edit the project `.env` file and set at minimum:

| Variable | Description |
|----------|-------------|
| `SECRET_KEY` | Django secret (use a long random string in production) |
| `OPENAI_API_KEY` | Your OpenAI API key |
| `PINECONE_API_KEY` | Your Pinecone API key |
| `PINECONE_INDEX_NAME` | Index name (created automatically on first index if missing) |

### 3. Run migrations

```bash
python manage.py migrate
```

Optional: create an admin user:

```bash
python manage.py createsuperuser
```

### 4. Start the server

```bash
python manage.py runserver
```

- Web UI: http://127.0.0.1:8000/
- Admin: http://127.0.0.1:8000/admin/
- API base: http://127.0.0.1:8000/api/

## API guide (step by step)

You only need **two APIs** for the main RAG workflow:

| Step | What you do | API | Method | Content type |
|------|-------------|-----|--------|----------------|
| **1** | **Upload any file** and index it | `/api/documents/` | `POST` | `multipart/form-data` |
| **2** | **Ask a question** about your uploaded documents | `/api/query/` | `POST` | `application/json` |

**Upload formats:** Any file type is accepted. The app extracts text automatically for common formats (PDF, Word, Excel, PowerPoint, CSV, JSON, HTML, plain text, etc.) and tries a plain-text fallback for others. Executable files (`.exe`, `.sh`, …) are blocked for security.

---

### Step 1 — Upload a document file (any format)

**Endpoint:** `POST http://127.0.0.1:8000/api/documents/`

**Content-Type:** `multipart/form-data` (not JSON)

The server will:

1. Save your file on disk
2. Extract text from it (PDF pages, plain text, or CSV rows)
3. Store the text in the database
4. Index it in Pinecone (chunk → embed → upsert) when `auto_index` is true

**Form fields:**

| Field | Required | Description |
|-------|----------|-------------|
| `file` | **Yes** | Any document file (e.g. `.pdf`, `.docx`, `.xlsx`, `.pptx`, `.txt`, `.csv`, `.json`, `.html`, …) |
| `title` | No | Display name (defaults to the filename) |
| `auto_index` | No | `true` (default) — index immediately; `false` — save file only |

**Example — upload a PDF (curl):**

```bash
curl -X POST http://127.0.0.1:8000/api/documents/ \
  -F "file=@/path/to/your/document.pdf" \
  -F "title=Company Policy" \
  -F "auto_index=true"
```

**Example — upload a text file:**

```bash
curl -X POST http://127.0.0.1:8000/api/documents/ \
  -F "file=@/path/to/notes.txt"
```

**Example — upload a Word document (.docx):**

```bash
curl -X POST http://127.0.0.1:8000/api/documents/ \
  -F "file=@/path/to/report.docx" \
  -F "title=Annual Report"
```

**Example — upload a CSV file:**

```bash
curl -X POST http://127.0.0.1:8000/api/documents/ \
  -F "file=@/path/to/data.csv" \
  -F "title=Sales Data"
```

**Example success response:**

```json
{
  "document": {
    "id": 1,
    "title": "Company Policy",
    "filename": "document.pdf",
    "file": "/media/documents/document.pdf",
    "file_type": "pdf",
    "source": "document.pdf",
    "content": "Extracted text from your PDF...",
    "indexed": true,
    "created_at": "2026-05-19T12:00:00Z",
    "updated_at": "2026-05-19T12:00:00Z"
  },
  "indexing": {
    "document_id": 1,
    "chunks_indexed": 3
  }
}
```

Save the `"id"` from the response (e.g. `1`) if you want to ask questions about **only that file** later.

Check `"indexed": true` before asking questions.

**Using the browser UI:** open http://127.0.0.1:8000/ → choose a file → click **Upload & index**.

**Postman / Insomnia:** set body type to **form-data**, add key `file` (type: File), pick any document.

**Formats with dedicated parsers:** PDF, DOCX, XLSX, PPTX, CSV, JSON, XML, HTML, and plain text (TXT, MD, YAML, etc.). Other files are read as UTF-8 text when possible.

---

### Step 2 — Ask a question (RAG query)

**Endpoint:** `POST http://127.0.0.1:8000/api/query/`

This searches Pinecone for relevant chunks from your indexed documents, then uses OpenAI to generate an answer based on that context.

**Required JSON fields:**

| Field | Type | Description |
|-------|------|-------------|
| `question` | string | Your question in plain English |

**Optional fields:**

| Field | Type | Description |
|-------|------|-------------|
| `document_id` | integer | Search only one document (use the `id` from Step 1). Omit to search **all** indexed documents. |
| `top_k` | integer | How many text chunks to retrieve (default from `.env`, usually `5`) |

**Example (curl):**

```bash
curl -X POST http://127.0.0.1:8000/api/query/ \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What is the refund policy?"
  }'
```

**Example success response:**

```json
{
  "answer": "The refund policy allows returns within 30 days of purchase.",
  "sources": [
    {
      "document_id": 1,
      "document_title": "Company FAQ",
      "chunk_index": 0,
      "score": 0.89,
      "excerpt": "Our refund policy allows returns within 30 days..."
    }
  ],
  "matches": []
}
```

- **`answer`** — the AI-generated reply based on your documents.
- **`sources`** — which document chunks were used (for transparency).

**Ask about one specific document only:**

```bash
curl -X POST http://127.0.0.1:8000/api/query/ \
  -H "Content-Type: application/json" \
  -d '{
    "question": "How long does shipping take?",
    "document_id": 1
  }'
```

**Using the browser UI:** on http://127.0.0.1:8000/ , type your question and click **Ask RAG**.

---

### Typical workflow (copy this order)

1. Install dependencies: `pip install -r requirements.txt`
2. Run migration: `python manage.py migrate`
3. Start server: `python manage.py runserver`
4. **Upload a file** → `POST /api/documents/` with `-F "file=@yourfile.pdf"`
5. Wait for `"indexed": true` in the response; note the document `"id"`
6. **Ask a question** → `POST /api/query/` with JSON `{"question": "..."}`
7. Read the `answer` field in the response

If Step 6 returns *"No relevant documents found"*, upload a file first or confirm indexing succeeded (`"indexed": true`).

---

## Other APIs (optional)

These are helpful but not required for the basic upload → ask flow.

### List all documents

`GET http://127.0.0.1:8000/api/documents/`

```bash
curl http://127.0.0.1:8000/api/documents/
```

### Get one document by ID

`GET http://127.0.0.1:8000/api/documents/1/`

```bash
curl http://127.0.0.1:8000/api/documents/1/
```

### Re-index a document (if you saved without indexing)

Use this if you uploaded with `"auto_index": false` or you changed the content and need to refresh Pinecone.

`POST http://127.0.0.1:8000/api/documents/1/index/`

```bash
curl -X POST http://127.0.0.1:8000/api/documents/1/index/
```

### View recent questions and answers

`GET http://127.0.0.1:8000/api/query-logs/`

```bash
curl http://127.0.0.1:8000/api/query-logs/
```

### Delete a document

Removes the document from the database and deletes its vectors from Pinecone.

`DELETE http://127.0.0.1:8000/api/documents/1/`

```bash
curl -X DELETE http://127.0.0.1:8000/api/documents/1/
```

## How RAG works in this project

1. **Upload** — You send any file; the app extracts plain text using the best available parser.
2. **Ingest** — Extracted text is split into overlapping chunks (`CHUNK_SIZE`, `CHUNK_OVERLAP`).
3. **Embed** — Each chunk is embedded with OpenAI's embedding model.
4. **Store** — Vectors are upserted to Pinecone with metadata (document id, title, text excerpt). Chunk rows are saved in Django's database.
5. **Query** — User question is embedded, Pinecone returns top‑k similar chunks.
6. **Generate** — Retrieved context is sent to OpenAI chat; the model answers using only that context.

## Database options

**SQLite (default)** — no extra setup; `db.sqlite3` is created in the project root.

**PostgreSQL** — in `.env`:

```env
DB_ENGINE=postgresql
DB_NAME=rag_db
DB_USER=postgres
DB_PASSWORD=your-password
DB_HOST=localhost
DB_PORT=5432
```

Then run `python manage.py migrate` again.

## Configuration reference

All settings are loaded from `.env`:

| Setting | Default | Purpose |
|---------|---------|---------|
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | Embedding model (1536 dimensions) |
| `OPENAI_CHAT_MODEL` | `gpt-4o-mini` | Answer generation |
| `PINECONE_INDEX_NAME` | `rag-documents` | Pinecone index name |
| `PINECONE_CLOUD` | `aws` | Serverless cloud provider |
| `PINECONE_REGION` | `us-east-1` | Serverless region |
| `CHUNK_SIZE` | `1000` | Characters per chunk |
| `CHUNK_OVERLAP` | `200` | Overlap between chunks |
| `TOP_K` | `5` | Chunks retrieved per query |

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `OPENAI_API_KEY is not set` | Add key to `.env` and restart the server |
| `PINECONE_API_KEY is not set` | Add Pinecone key to `.env` |
| Index creation fails | Check Pinecone region/cloud match your account; free tier has region limits |
| Empty RAG answers | Ensure documents are indexed (`indexed: true`); PDF may be scanned/image-only (no extractable text) |
| Upload fails / empty text | File may be binary-only (images, zip) or scanned PDF without text; try a text-based export |
| Executable blocked | `.exe`, `.sh`, etc. are rejected for security |
| 502 on index/query | Check API keys, quotas, and network access |

## Security notes

- Never commit `.env` to version control (it is listed in `.gitignore`).
- Use `DEBUG=False` and strong `SECRET_KEY` in production.
- Add authentication (e.g. DRF token/JWT) before exposing the API publicly.

## License

MIT — use freely for learning and projects.
