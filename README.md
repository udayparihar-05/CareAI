# CareAI

CareAI is a Flask healthcare-assistance prototype with patient accounts, a responsive dashboard, persistent private chat, reviewed-source RAG, deterministic symptom safety guidance, private report storage, fictional provider listings, demo booking requests, consent history, and a separate administrator dashboard.

CareAI is not a medical service. Its symptom checker is educational and does not diagnose; report text is not interpreted; provider and appointment workflows use clearly fictional demo records and are not connected to real providers. Do not enter identifying information or real patient information.

## Requirements

- Python 3.10 or later
- Windows PowerShell or a compatible terminal in VS Code

## Run locally on Windows

Open the project folder in VS Code, then run these PowerShell commands in the integrated terminal:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

Configure Ollama locally, then download the models in a VS Code PowerShell terminal:

```powershell
ollama pull qwen2.5:3b
ollama pull all-minilm
```

Set a local secret in `.env` before running:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Copy the printed value into `.env` as `SECRET_KEY=...`. `AI_PROVIDER=ollama` uses the local model server; no paid API key is required. Start the Ollama desktop app or `ollama serve` before using live chat or indexing. Keep `.env` local; it is ignored by `.gitignore`.

```powershell
flask --app run.py db upgrade
flask --app run.py demo seed
flask --app run.py admin create-user
python run.py
```

The demo directory uses invented `Demo Provider` records with no real credentials or availability. To enable the **Continue with configured demo patient** button, set `DEMO_LOGIN_ENABLED=true`, `DEMO_LOGIN_EMAIL`, and `DEMO_LOGIN_PASSWORD` in the ignored local `.env`, then register a patient account with those exact credentials. The shortcut only logs into that existing patient account; it never creates or resets a password and is disabled in production. Create an administrator separately with `flask --app run.py admin create-user`; its password is entered through a hidden terminal prompt.

To index the attributed starter summaries and verify a real local embedding/retrieval/chat round trip:

```powershell
flask --app run.py db upgrade
flask --app run.py knowledge status
flask --app run.py knowledge seed-curated
flask --app run.py knowledge status
flask --app run.py knowledge verify --question "What are some general principles of a healthy diet?"
python run.py
```

`knowledge status` reports reviewed sources compatible with the selected embedding model. `knowledge verify` performs actual local-provider calls and prints the retrieved source metadata and generated answer; it fails clearly when the provider, index, or relevant source is unavailable. Seeding calls the configured provider for actual embeddings.

Open <http://127.0.0.1:5000>, register or sign in, and use the sidebar modules. For an offline UI demo without Ollama, set `AI_PROVIDER=mock`; every chat response is explicitly labeled as a fixed placeholder. `AI_PROVIDER=disabled` disables model responses while emergency safety guidance remains available. Provider errors are explicit, and unanswered messages are not saved. To run tests:

```powershell
python -m pytest
```

For future model changes, create and apply a migration with:

```powershell
flask --app run.py db migrate -m "Describe schema change"
flask --app run.py db upgrade
```

If PowerShell prevents virtual environment activation, either allow the script for the current terminal using `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` or invoke `.\\.venv\\Scripts\\python.exe` directly for each command.

## Configuration

| Variable | Purpose | Local default |
|---|---|---|
| `APP_ENV` | Selects development or production settings | `development` |
| `SECRET_KEY` | Signs sessions and CSRF tokens | Random process-local key if unset in development; required in production |
| `DATABASE_URL` | SQLAlchemy connection string | `sqlite:///careai.db` |
| `RATELIMIT_STORAGE_URI` | Flask-Limiter storage backend | `memory://` |
| `SESSION_COOKIE_SECURE` | Sends session cookies only over HTTPS | `false` |
| `DEMO_LOGIN_ENABLED` | Show the development-only demo patient shortcut | `false` |
| `DEMO_LOGIN_EMAIL`, `DEMO_LOGIN_PASSWORD` | Credentials for an already-registered demo patient; local `.env` only | unset |
| `AI_PROVIDER` | `ollama`, `mock`, `disabled`, or optional `openai` | `ollama` in `.env.example` |
| `OLLAMA_BASE_URL` | Local Ollama URL | `http://127.0.0.1:11434` |
| `OLLAMA_CHAT_MODEL` | Local chat model | `qwen2.5:3b` |
| `OLLAMA_EMBEDDING_MODEL` | Local embedding model | `all-minilm` |
| `OLLAMA_TIMEOUT_SECONDS` | Ollama request timeout | `60` |
| `OPENAI_API_KEY` | Optional server-side OpenAI credential; never used in `mock` or `ollama` mode | unset |
| `OPENAI_MODEL` | OpenAI chat-completions model name | `gpt-4o-mini` |
| `OPENAI_EMBEDDING_MODEL` | OpenAI multilingual embedding model | `text-embedding-3-small` |
| `OPENAI_TIMEOUT_SECONDS` | Provider request timeout | `30` |
| `RAG_TOP_K` | Maximum retrieved passages | `4` |
| `RAG_MIN_SIMILARITY` | Minimum cosine similarity for retrieval | `0.28` |

For production, set `APP_ENV=production`, provide a strong secret through the deployment secret manager, enable HTTPS, and configure `RATELIMIT_STORAGE_URI` to a shared service such as Redis. The in-memory rate-limit backend is intended only for local development and single-process testing.

The default setup uses the local Ollama chat and embedding APIs. An optional OpenAI mode is retained for deployments that configure it. Credentials remain server-side and are never sent to the browser. The chat page discloses the selected provider and advises users not to include identifying details.

## Trusted medical retrieval

The chat retrieves only active sources with `editorially_reviewed` or `clinically_reviewed` status and embeddings created by the currently configured embedding model. Embeddings are stored in the application database and compared locally with cosine similarity; there is no separate vector database. If the embedding model changes, review/re-index existing sources before they can be retrieved again. Retrieval results include source provenance, and only those retrieved sources are sent to the answer model and rendered as citations. If no passage meets the configured relevance threshold, CareAI acknowledges the gap instead of answering from model knowledge. Emergency and medication safety pathways run before retrieval.

After applying migrations and starting the selected embedding provider, the starter corpus can be indexed with:

```powershell
flask --app run.py knowledge seed-curated
```

It contains short, attributed editorial summaries for general health topics and links to WHO, NHS, MedlinePlus, CDC, and an accessible National Health Mission page from India. The direct `mohfw.gov.in` site returned HTTP 403 during source verification, so no direct Ministry page was included. Entries marked `editorially_reviewed` are not clinically reviewed. The UI shows review state beside citations. `mock` mode intentionally does not generate embeddings or retrieve citations.

Administrators can ingest a reviewed official-source document using `flask --app run.py knowledge ingest-file --file <local-path> --title <title> --publisher WHO --url <https-url> --version <version>`. Ingestion defaults to `pending_review`; pending sources are not embedded or returned to chat. After reviewing the source, approve it with `flask --app run.py knowledge review --source-id <id> --status editorially_reviewed --reviewed-by <reviewer>`. Only HTTPS URLs on the allowlisted publisher domains are accepted. User uploads are not connected to this trusted corpus; source fetching is not automated. Use `flask --app run.py knowledge list` to inspect provenance/review state and `flask --app run.py knowledge remove --source-id <id>` to remove a source and its vectors.

## Chat API

All chat routes require an authenticated session and CSRF protection for state-changing requests. Chat endpoints have per-IP rate limits.

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/chat/message` | Retrieve reviewed source passages and generate a grounded provider response, or return backend safety/knowledge-gap guidance; accepts `message`, optional `session_id`, and `language` (`en`, `hi`, `hinglish`) |
| `GET` | `/api/chat/sessions` | List the signed-in user's conversations |
| `POST` | `/api/chat/sessions` | Create an empty conversation |
| `GET` | `/api/chat/sessions/<id>` | Read an owned conversation and its messages |
| `PATCH` | `/api/chat/sessions/<id>` | Rename an owned conversation |
| `DELETE` | `/api/chat/sessions/<id>` | Delete an owned conversation and its messages |

If the provider call fails, the API returns a non-success status and does not persist the unanswered user message. Emergency and medication safety responses are generated by backend rules and bypass the model. The emergency phrase checks are preliminary and require clinical review.

## Architecture

- `app/__init__.py`: application factory and extension initialization.
- `app/config.py`, `app/extensions.py`: environment configuration and shared Flask extensions.
- `app/models/`: SQLAlchemy models for accounts, chat, source knowledge, symptom entries, private reports, demo providers/bookings, consent, and feedback.
- `app/routes/`: landing, authentication, dashboard, chat API, patient demo modules, and separate administrator routes.
- `app/services/ai_service.py`: provider-independent local Ollama, deterministic mock, disabled, and optional OpenAI modes.
- `app/services/medical_document_service.py`, `app/services/retrieval_service.py`: allowlisted source ingestion, review-gated embeddings, and provenance-aware retrieval.
- `app/services/safety_service.py`: backend emergency detection, medication-change refusal, and response validation.
- `app/forms.py`: validated CSRF-protected forms.
- `templates/`: landing, authentication, dashboard, chat, portal modules, and administrator views.
- `static/css/dashboard.css`, `static/js/dashboard.js`: dashboard-specific styling, mobile navigation, and English/Hindi/Hinglish interface labels.
- `static/css/chat.css`, `static/js/chat.js`: responsive chat interface, conversation history controls, message interactions, and API client.
- `static/css/style.css`: shared landing and authentication styling.
- `knowledge_base/curated_sources.json`: attributed editorial starter summaries; not a clinically validated corpus.
- `tests/`: automated authentication, chat API, RAG ingestion/retrieval, AI provider-client, and safety tests.
- `run.py`: local entry point and Flask CLI application target.

Schema changes should be made through Flask-Migrate migrations. Do not use `db.create_all()` outside tests.

## Current safeguards and limitations

- Passwords are stored as Werkzeug password hashes; the original password is never persisted.
- Registration requires a 12-character password, and login uses a generic invalid-credentials message.
- Forms use CSRF protection. Login and registration have basic rate limits.
- Session cookies are HTTP-only and SameSite=Lax; production cookies require HTTPS.
- Login redirects are restricted to local paths.
- Account email addresses are normalized to lowercase.
- Existing accounts migrate to the patient role; only the administrator CLI can create admin accounts.
- Users may optionally save a display name, age range, location, and preferred language.
- Chat history is private to the authenticated user. Messages are stored in the application database until the user deletes their conversation; there is no automated retention or export workflow yet.
- Chat safety rules are preliminary keyword/phrase checks and have not received clinical review. They may miss warning signs or trigger on a general discussion. They are not a substitute for emergency services or professional triage.
- AI output is constrained by a system prompt, retrieved untrusted reference excerpts, and a small post-response rule check, but no model guardrail can guarantee safe or correct medical information. Retrieval is based on a small manually curated corpus and has not been clinically validated; relevance thresholds can miss useful sources or return imperfect matches.
- `mock` responses are fixed placeholders, not generated advice. Ollama mode sends prompts to the configured local server; optional OpenAI mode sends messages and limited context to OpenAI.
- Uploaded reports are stored under `instance/private_uploads`, outside the public static directory, with owner checks on download and deletion. Extracted PDF text is displayed as-is; there is no clinical interpretation or OCR.
- Symptom checks are deterministic educational records with independent emergency keyword pathways; they are not medical triage.
- Provider listings and appointment requests are fictional demo data. Booking requests are local records, not transmitted; a confirmed status is explicitly demo-only.
- Consent controls record grant/revoke history only. No health data is shared and no reminder service is connected.
- Admin metrics are aggregate; patient medical records are not visible in the administrator dashboard. Admin accounts must be created with `flask --app run.py admin create-user`.
- There is no email verification, password reset, MFA, account deletion, audit log, or healthcare-data workflow yet.
- No production security, clinical safety, privacy-law, or regulatory assessment has been completed. Do not deploy this prototype for real patient use.

## Planned phases

Real provider discovery, appointment integrations, teleconsultation, automatic reminder delivery, report interpretation, clinician-reviewed symptom pathways, and production deployment remain future work. Any future health-data sharing must have server-side authorization and explicit, scoped consent. Clinical review and assessment of applicable Indian privacy, healthcare, and telemedicine obligations are required before launch.
