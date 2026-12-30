# RAG

A personal FastAPI project for retrieval-augmented generation (RAG). The current API streams a reply to a single message using Groq, with Gemini as an optional backup. Each request is independent. The app does not yet search documents or store chat history.

## Run locally on Windows

Use PowerShell and Python 3.12. The commands below use the existing virtual environment in `D:\code\.venv`. Skip the install step if its dependencies are already installed.

```powershell
Set-Location D:\code\RAG
& ..\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Set at least one API key in the project’s `.env` file. Keep real keys out of `.env.example` and version control.

| Variable | Purpose | Default |
| --- | --- | --- |
| `GROQ_API_KEY` | Enables the primary provider | Unset |
| `GROQ_MODEL` | Groq model ID | `openai/gpt-oss-20b` |
| `GEMINI_API_KEY` | Enables Gemini fallback or Gemini-only use | Unset |
| `GEMINI_MODEL` | Gemini model ID | `gemini-3.5-flash-lite` |

Start the API from the project root. Restart it after changing `.env` because settings are cached.

```powershell
& ..\.venv\Scripts\python.exe -m uvicorn main:app --reload
```

Open [Swagger UI](http://127.0.0.1:8000/docs) to inspect the request schema.

## Stream a reply

Run this in a second PowerShell window. The `-N` option disables curl output buffering so you can read the reply as it arrives.

```powershell
@{ message = "Explain how a reranker improves search results." } |
    ConvertTo-Json -Compress |
    curl.exe -N -H "Content-Type: application/json" --data-binary "@-" http://127.0.0.1:8000/v1/chat/stream
```

`POST /v1/chat/stream` accepts a JSON object with a nonblank `message` string. A successful response is a UTF-8 `text/plain` stream. Append each chunk to the displayed answer as it arrives.

### Provider behavior

Groq receives the message first when configured. If Groq is missing, times out, returns a provider error, or finishes without text, the app sends the same message to Gemini when configured. Leave `GEMINI_API_KEY` unset to keep requests on Groq only.

Once the first text arrives, the app stays with that provider. An interrupted connection can leave a partial reply. Retry the request for a new answer.

| HTTP status | Meaning |
| --- | --- |
| 200 | The answer started streaming. |
| 422 | Check the JSON body and ensure `message` contains non-whitespace text. |
| 502 | No configured provider could start a reply. Check credentials, model IDs and provider availability. |
| 503 | Neither API key is configured. |

## Logging

The API writes timestamped logs to the terminal on standard error. Each request has a generated `request_id` that links provider failures, fallback and the final request summary. The summary reports the route, HTTP status and elapsed milliseconds including streaming time. A stream can start with HTTP 200 and still end with `finished=False` if interrupted.

The application logger omits prompts, replies, query strings, credentials and raw provider errors. Uvicorn has its own access log. Keep secrets out of URLs.

## Code guide

Follow a request through these classes when reviewing the implementation.

| File | Responsibility |
| --- | --- |
| `main.py`, `src/application.py` | Expose the ASGI app and register `V1Router`. |
| `src/v1/router.py`, `src/v1/routers/chat.py` | Register the endpoint and return a streaming response. |
| `src/v1/schemas/chat.py` | Validate input with `ChatRequest`. |
| `src/settings.py`, `src/dependencies.py` | Load and cache shared settings. |
| `src/v1/dependencies.py` | Build the configured services, provider and controller. |
| `src/v1/controllers/chat.py` | Map provider failures to HTTP errors. |
| `src/v1/core/llm_provider.py` | Select the first service that produces text and preserve its first chunk. |
| `src/v1/core/groq_service.py`, `src/v1/core/gemini_service.py` | Call each provider and yield text chunks. |

## Offline tests

From the project root, run both test suites using the virtual environment's Python interpreter.

```powershell
& ..\.venv\Scripts\python.exe -m unittest discover -s tests/unit
& ..\.venv\Scripts\python.exe -m unittest discover -s tests/integration
```

The tests simulate provider responses. They cover request validation, streaming, fallback and interrupted replies without using real API keys.

## Planned features

The document routes, ingestion, embeddings, vector storage, retrieval, reranking, prompts and RAG pipeline are empty placeholders under `src/v1/`. The Docker files are also placeholders. Use the Uvicorn command above for local development.
