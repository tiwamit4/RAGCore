# RAG roadmap

**Start with Step 1.** Load one local document and inspect the extracted text before adding any model or database. The first end-to-end milestone is a streamed answer with a verifiable page citation in Step 12.

## Goal and workflow

Upload PDF, TXT and Markdown files, ask questions about their contents and receive answers with document names and page or section references. Users can list and delete their documents. When the evidence is missing, the assistant should say “I could not find this in your documents” in the user's language.

- **Indexing** — Validate the file → extract pages → clean text → split into chunks → embed → store vectors and metadata.
- **Answering** — Embed the question → retrieve candidates → rerank → select evidence → build a prompt → stream the answer with citations.

See the [README](README.md) for setup, the current folder structure and the existing chat endpoint.

## Progress

- [x] Step 0. FastAPI, class-based chat, Groq streaming, Gemini fallback, logging and offline tests
- [ ] Steps 1–3. Extract, clean and split documents
- [ ] Steps 4–6. Embed and store passages with source metadata
- [ ] Steps 7–9. Retrieve, combine rankings and rerank
- [ ] Steps 10–12. Generate grounded answers with citations
- [ ] Steps 13–16. Connect the API and UI, evaluate and deploy

Keep the existing `POST /v1/chat/stream` behavior intact. Add document chat separately at `POST /v1/rag/stream`. Paths such as `core/chunker.py` below are relative to `src/v1/`. Some files are placeholders and others will be created as their steps begin.

## How to use this guide

For each step, implement one class or feature, add tests, inspect the output manually and check off the step once its acceptance check passes. Review the diff before committing. Add dependencies to `requirements.txt` only as needed.

Run these commands from the project root in PowerShell using the existing Python 3.12 environment.

```powershell
Set-Location D:\code\RAG
& ..\.venv\Scripts\python.exe -m unittest discover -s tests/unit
& ..\.venv\Scripts\python.exe -m unittest discover -s tests/integration
git status --short
git diff
```

Review new files separately because `git diff` omits untracked files. Keep offline tests independent of provider keys and model downloads. Use synthetic data for committed fixtures. Keep personal documents and generated indexes in the ignored `data/` directory.

### A small example to reuse

Create a fictional two-page policy. Put “Library membership costs ₹250 per year” on page 1 and “The library closes at 6 PM on Saturdays” on page 2. Add unrelated passages as the test collection grows.

| Question | Expected evidence |
| --- | --- |
| How much is annual membership? | ₹250, page 1 |
| शनिवार को लाइब्रेरी कितने बजे बंद होती है? | 6 PM, page 2 |
| Membership ki yearly fees kitni hai? | ₹250, page 1 |
| Is parking free? | Insufficient evidence |

Record the expected document and page for each question before tuning retrieval. Add cases in the regional languages your users actually use.

## Phase 1 — Document processing

### 1. Load documents

- [ ] Define a Pydantic `DocumentPage` in `schemas/documents.py` with document ID, original filename, optional page number, optional section and extracted text.
- [ ] Implement `DocumentLoader` in `core/document_loader.py`. Read UTF-8 TXT first, then Markdown and text-based PDFs. Use Python's standard library for text and evaluate PyMuPDF for PDFs.
- [ ] Add `tests/unit/test_document_loader.py`. Cover Hindi, English, empty files, unsupported types, invalid encodings, damaged PDFs and image-only pages. Report when OCR is needed.

**Check** — Verify the exact text and one-based page numbers of the sample PDF. TXT and Markdown should have no invented page numbers. No network calls are needed.

```powershell
& ..\.venv\Scripts\python.exe -m unittest discover -s tests/unit -p test_document_loader.py
```

### 2. Clean text

- [ ] Add `TextCleaner` in `core/text_cleaner.py`. Normalize Unicode and line endings. Preserve paragraph breaks, currency symbols, Indic script marks and meaningful spacing in tables.

**Check** — Cleaning twice produces the same result. Compare the original and cleaned Hindi text, numbers and headings.

### 3. Create chunks

- [ ] Implement `DocumentChunker` in `core/chunker.py`. Split by section, paragraph and sentence before splitting by token count. Start with 512 tokens and 64 tokens of overlap using the intended embedding tokenizer.
- [ ] Give each chunk a stable ID, document ID, version, source filename, page or section, position and text. Keep page boundaries for the first version.

**Check** — Reassemble the text accounting for overlap. Confirm no missing passages, duplicate IDs or chunks beyond the token limit.

## Phase 2 — Indexing and persistence

### 4. Generate embeddings

- [ ] Implement `EmbeddingService` in `core/embeddings.py`. Trial multilingual `BAAI/bge-m3` locally. Load it once, batch passages and use the same model and compatible settings for questions.
- [ ] Record the model revision, vector dimension and normalization settings. Measure memory and latency on the development machine before adopting the model.

**Check** — Vectors have consistent dimensions and finite values. Compare the Hindi question with the relevant English passage and an unrelated passage. Rebuild the index if the embedding model changes.

### 5. Store vectors

- [ ] Implement `VectorStore` in `db/vector_store.py`. Start with Qdrant local storage under `data/`. Support collection creation, upsert, filtered search and deletion by document ID.
- [ ] Store the chunk text and source metadata alongside each vector. Derive the collection dimension from Step 4.

**Check** — Restart the store and retrieve the same chunk IDs. Reindexing the same document should leave the chunk count unchanged.

### 6. Track documents

- [ ] Add `DocumentRepository` in `db/documents.py` using SQLite. Store the document ID, content hash, original filename, size, version, timestamp, chunk count and indexing status.
- [ ] Coordinate Steps 1–5 in a class-based indexing workflow. Mark a document ready only after all chunks are stored. Clean up partial writes on failure.

**Check** — Upload identical content twice, simulate a failed index write and retry. Verify only ready documents appear in search.

## Phase 3 — Retrieval and reranking

### 7. Establish a semantic search baseline

- [ ] Implement `Retriever` in `core/retriever.py`. Embed the question, apply document filters and return up to 20 candidate chunks with IDs, scores and source metadata.

**Check** — Inspect the ranked passages without calling an LLM. Record how many answerable questions have supporting evidence in the top 20.

### 8. Add keyword search

- [ ] Implement `HybridSearch` in `core/hybrid_search.py`. Combine BM25 and vector results using reciprocal rank fusion. Deduplicate by chunk ID and apply identical filters to both searches.

**Check** — Compare with Step 7 on exact policy codes, amounts, Hindi queries and Hinglish paraphrases. Ensure deleted documents disappear from both indexes.

### 9. Rerank candidates

- [ ] Implement `Reranker` in `core/reranker.py`. Trial `BAAI/bge-reranker-v2-m3` locally. Score question–passage pairs in batches of four. Start with 20 candidates and keep up to five passages.
- [ ] Preserve source IDs. On timeout or model failure, use the original ranking and log only the failure type. Calibrate any relevance cutoff on example questions. Scores are model-specific and do not represent confidence probabilities.
- [ ] When changing only the reranker, reuse existing embeddings and rerun the evaluation. Before using a hosted reranker, confirm that it may receive the selected document text.

**Check** — Compare top-five evidence quality with and without reranking on the same questions. Measure added latency and test timeout fallback. If evidence is missing from all 20 candidates, revisit retrieval first.

## Phase 4 — Grounded generation

### 10. Build the prompt

- [ ] Implement `PromptBuilder` in `prompts/prompt.py`. Limit the selected passages to the model context window. Assign source labels such as `[1]` to passages and budget context space for the answer. Treat document text as untrusted evidence.
- [ ] Ask for an answer in the user's language, supported by citations. Return an explicit insufficient-evidence response when the documents cannot answer the question.

**Check** — Include a passage that tries to override the instructions. Verify the answer stays grounded and the parking question receives no invented answer.

### 11. Connect the RAG pipeline

- [ ] Implement `RAGPipeline` in `core/rag_pipeline.py`. Run retrieval, reranking, context selection and prompt construction before calling the existing `LLMProvider`.
- [ ] Skip generation when no usable evidence remains. Keep the current rule that fallback is allowed only before the first answer text is emitted.

**Check** — Mock both providers. Confirm only the selected passages enter the prompt. Groq and Gemini fallback can receive those passages, so use documents approved for the configured providers.

### 12. Return verifiable citations

- [ ] Map source labels to the selected chunk IDs, filenames and pages or sections in application code. Validate labels against that mapping and handle unknown labels.
- [ ] Define how the client receives answer text and source metadata. One option is server-sent events with separate `token`, `sources` and `done` events for the new RAG endpoint.

**Check** — Trace every citation to its supporting passage. The fee answer should cite page 1 and the closing time should cite page 2. An unsupported answer should have no fabricated citations.

## Phase 5 — API, interface and release

### 13. Expose document and search endpoints

- [ ] Implement document schemas, controllers and routers. Register routes through `router.py` and wire dependencies in `dependencies.py`. Validate file size and type, generate storage filenames and keep uploads outside public paths. Configure an upload size limit and an allowlist for PDF, TXT and Markdown.
- [ ] Return clear validation and indexing errors. Keep keys, document contents and retrieved passages out of logs. Store ownership metadata before enabling shared access.

| Method | Proposed path | Purpose |
| --- | --- | --- |
| POST | `/v1/documents/upload` | Validate and index a document |
| GET | `/v1/documents` | List documents and status |
| GET | `/v1/documents/{id}` | Inspect a document |
| DELETE | `/v1/documents/{id}` | Remove files, metadata and index entries |
| POST | `/v1/search` | Inspect retrieved evidence |
| POST | `/v1/rag/stream` | Stream a grounded answer and citations |

**Check** — Exercise upload, search, answer and deletion in one integration test. Verify ordinary chat still works. Before supporting multiple users, enforce authentication and ownership checks on every operation, including retrieval before reranking.

### 14. Build the frontend

- [ ] Create a Bun and vanilla JavaScript client in `frontend/`. Show upload progress, indexing status, document selection, streamed answers, clickable sources and deletion controls.

**Check** — Complete the sample workflow from the browser. Verify Hindi text, interrupted streams and empty results display clearly.

### 15. Evaluate the system

- [ ] Compare semantic search, hybrid search and hybrid search with reranking on the same held-out questions. Track evidence recall at 20, relevant passages in the top five, citation correctness, unsupported-answer handling, answer correctness, time to first token, total latency, memory and provider cost.

**Check** — Record results by language and choose defaults from the measured quality and latency tradeoffs. Keep a few failures as regression tests.

### 16. Package with Docker

- [ ] Implement `Dockerfile`, `compose.yaml` and `.dockerignore`. Exclude secrets, uploads and local indexes from builds. Persist data across restarts. If moving to a Qdrant server, update the connection settings and migrate or rebuild the index.

**Check** — Build from a clean checkout, start the services, index a sample, restart and repeat the query. Verify deletion persists after a second restart.
