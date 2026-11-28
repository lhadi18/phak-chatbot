# PHAK Study Desk

A local FAA Pilot's Handbook of Aeronautical Knowledge study platform. It uses retrieval-augmented generation (RAG): passages from the documents you provide are indexed locally, retrieved for each question, and passed to Gemini with source identifiers. The LLM is not fine-tuned. Quiz answer keys and results remain in the backend SQLite database.

## Features

- Next.js, React, TypeScript, Tailwind CSS, and Lucide responsive study UI.
- FastAPI backend with Gemini answers grounded in retrieved handbook context.
- Local BAAI/bge-small-en-v1.5 Sentence Transformers embeddings and persistent ChromaDB.
- SQLite FTS5 lexical search combined with vector search using Reciprocal Rank Fusion.
- Chapter, section, and page metadata in expandable chat citations and quiz reviews.
- AI-generated multiple-choice practice quizzes, server-side scoring, chapter breakdowns, and progress history.
- Source-aware Markdown/text ingestion, deterministic chunk IDs, and repeatable indexing.

## Project layout

~~~text
backend/app/       FastAPI routes, schemas, and RAG/quiz services
backend/tests/     Mock-based unit tests
frontend/          Next.js application
data/source/       Put extracted FAA source text here (not committed)
data/chroma/       Persistent vector index (created on first indexing)
data/app.db        SQLite keyword, chat, and result store
scripts/           Root-level indexing CLI
~~~

## Prerequisites

- Python 3.11 or newer
- Node.js 20 or newer and npm
- A Gemini API key from [Google AI Studio](https://aistudio.google.com/app/apikey)
- Extracted, legally obtained PHAK text files in Markdown or plain text

The first embedding run downloads the configured Sentence Transformers model. It is then executed locally; no paid embedding service is used. Gemini is only needed for generated chat answers and quizzes.

## Configure the environment

From the project root:

~~~sh
cp .env.example .env
~~~

Set GEMINI_API_KEY in .env. The default model is gemini-3.8-flash; set GEMINI_MODEL to a model available to your Google AI account if needed. The API key is read only by the backend. Do not add it to a NEXT_PUBLIC_ variable or frontend configuration.

Relative storage paths resolve from the directory where backend commands run. The documented commands run the backend from the project root.

## Add PHAK text and build the index

Put one extracted handbook chapter per source file. For example:

~~~text
data/source/chapter_04.md
data/source/chapter_05.md
data/source/chapter_06.md
data/source/phak_addendum_2025.md
~~~

Markdown (.md) and plain text (.txt) are supported. Keep each chapter in its own file and include a heading such as “Chapter 4: Principles of Flight” so the chapter number and title are detected. Keep the 2025 addendum as its own file; identify affected chapter numbers in its headings so it can be retrieved only with that selected chapter. Printed page markers like “[Printed page 42]” and PDF markers like “[PDF page 51]” are retained when present. The index never infers a page number from a file's line number.

Install backend dependencies, then index from the project root:

~~~sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
python -m scripts.index_documents
~~~

Indexing stores vectors under data/chroma and lexical records in data/app.db. Re-running the command uses stable IDs and upserts chunks. When a source file changes, stale chunks for that document are removed. After indexing, select a chapter in the app header; Ask PHAK and quizzes will only use that chapter's passages. No chapter is selected by default.

To rebuild the whole index:

~~~sh
python -m scripts.index_documents --force
~~~

You can choose a different source directory with --source /path/to/extracted/text.

## Run locally

Start the backend from the project root:

~~~sh
source .venv/bin/activate
PYTHONPATH=backend uvicorn app.main:app --app-dir backend --reload --port 8000
~~~

In another terminal:

~~~sh
cd frontend
npm install
npm run dev
~~~

Open http://localhost:3000. API health is available at http://localhost:8000/api/health. NEXT_PUBLIC_API_URL can point the frontend at another backend origin; it contains no secret.

## Tests and checks

~~~sh
PYTHONPATH=backend pytest backend/tests
cd frontend
npm run typecheck
npm run build
~~~

The backend tests mock Gemini/model outputs where appropriate and do not consume Gemini API credits. Embedding unit tests mock model output; a full ingestion run requires downloading the local embedding model.

## API overview

- GET /api/health — backend and index status.
- GET /api/documents — indexed documents, chapters, and chunk counts.
- POST /api/chat — { "message": "...", "chapter": "4", "conversation_id": "optional" }. A chapter is required.
- POST /api/quiz/start — chapter, difficulty, and question count.
- POST /api/quiz/{quiz_id}/submit — answer indexes; answer keys are returned only after submission.
- GET /api/quiz/{quiz_id}/results — completed result only.
- GET /api/progress — overall, chapter, and quiz history statistics.

The backend applies request validation, a basic in-memory per-IP rate limit, and CORS restricted to FRONTEND_ORIGIN. This MVP has no login or multi-user separation; use it on a trusted local network unless authentication and production rate limiting are added.

## Docker

After creating .env and adding the handbook text, run:

~~~sh
docker compose up --build
~~~

The backend Docker image currently serves the API. To index, run the Python indexing command on the host with the backend dependencies installed. Source documents and database directories are mounted under data/.

For a hosted deployment, use persistent storage for data/chroma and data/app.db, set the backend environment variables through the platform's secret manager, and configure FRONTEND_ORIGIN to the deployed frontend URL. Do not expose the backend .env file or private credentials.

## Troubleshooting

- No sources or quiz topics: verify .md/.txt files exist under data/source, run the indexing CLI, and inspect /api/documents.
- A chapter is missing from the picker: confirm its source file has a heading with the chapter number and title, then rebuild the index.
- Embedding download fails: the initial Sentence Transformers model download needs network access. Retry indexing after connectivity is available.
- Gemini unavailable: confirm GEMINI_API_KEY is set in root .env, restart the backend, and check GEMINI_MODEL against models enabled for the key.
- Frontend cannot reach API: confirm the backend is on port 8000 and FRONTEND_ORIGIN is http://localhost:3000.
- Page references are blank: the supplied extracted text must include printed page markers; the app does not fabricate page numbers.
- Addendum conflicts: keep it a separate, correctly named source file. Edition metadata is sent with retrieved context so Gemini can apply newer addendum material where relevant.

## Limitations

- The addendum is kept separate and its edition is shown to the model, but conflict resolution is retrieval-dependent; review source excerpts before relying on an answer.
- The app is a learning aid, not an official FAA test system or operational authority.
- Authentication, production-grade abuse protection, PDF extraction, and server-side user accounts are outside this local MVP.
