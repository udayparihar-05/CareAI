# 🩺 CareAI — AI-Powered Healthcare Assistant

**An intelligent healthcare assistance prototype powered by Flask, Ollama, and Retrieval-Augmented Generation (RAG).**

CareAI provides a platform for general health information, educational symptom guidance, persistent conversations, reviewed-source medical information retrieval, and patient dashboard functionality.

> ⚠️ **Medical Disclaimer:** CareAI is an educational prototype, not a medical service. It does not diagnose diseases, interpret medical reports, or replace doctors or emergency services. Do not enter real patient information or personally identifying information.

---

## ✨ Key Features

- **AI Health Assistant:** Conversational health information using locally hosted Ollama models.
- **RAG-Based Responses:** Retrieves relevant passages from an attributed, reviewed-source knowledge base.
- **Multilingual Interface:** Supports English, Hindi, and Hinglish.
- **Emergency Safety Guidance:** Backend rule-based emergency phrase detection.
- **Medication Safety:** Dedicated safeguards for questions about stopping prescribed medication.
- **Patient Dashboard:** Account-based dashboard and educational health modules.
- **Persistent Chat:** Save, access, rename, and delete conversations.
- **Private Report Storage:** Uploaded reports are stored outside the public static directory.
- **Demo Healthcare Portal:** Fictional provider listings and demonstration booking requests.
- **Admin Dashboard:** Separate administrator authentication and management functionality.
- **Security Features:** Password hashing, CSRF protection, session security, and rate limiting.

## 🛠️ Technology Stack

| Category            | Technology                           |
| ------------------- | ------------------------------------ |
| Backend             | Python, Flask                        |
| Frontend            | HTML5, CSS3, JavaScript              |
| Database            | SQLite, SQLAlchemy                   |
| Database Migrations | Flask-Migrate, Alembic               |
| AI Framework        | Ollama                               |
| Chat Model          | Qwen 2.5 3B                          |
| Embedding Model     | all-MiniLM                           |
| AI Architecture     | Retrieval-Augmented Generation (RAG) |
| Testing             | Pytest                               |
| Version Control     | Git, GitHub                          |

## 🧠 RAG Architecture

CareAI uses Retrieval-Augmented Generation to ground its health-information responses in relevant passages from its local knowledge base.

### How it works

1. Curated source documents are ingested.
2. Documents are divided into smaller passages.
3. An embedding model converts passages into numerical vectors.
4. Vectors are stored in the application database.
5. A user's question is converted into an embedding.
6. Relevant passages are retrieved using cosine similarity.
7. Retrieved context is passed to the configured AI model.
8. The generated response includes source citations when applicable.

### System Workflow

```mermaid
flowchart TD
    A[User Question] --> B[Safety Checks]
    B --> C{Emergency or Medication Concern?}
    C -->|Yes| D[Rule-Based Safety Response]
    C -->|No| E[Generate Query Embedding]
    E --> F[Retrieve Relevant Passages]
    F --> G{Relevant Sources Found?}
    G -->|No| H[Knowledge Gap Response]
    G -->|Yes| I[Ollama AI Model]
    I --> J[Validate Response]
    J --> K[Answer with Citations]
```

**Important:** Emergency and medication safety pathways run before AI retrieval. If no sufficiently relevant knowledge passage is available, CareAI acknowledges the knowledge gap rather than generating an unsupported medical answer.

## 🏗️ Project Structure

```text
CareAI/
│
├── app/
│   ├── models/
│   ├── routes/
│   ├── services/
│   │   ├── ai_service.py
│   │   ├── conversation_service.py
│   │   ├── medical_document_service.py
│   │   ├── retrieval_service.py
│   │   └── safety_service.py
│   │
│   ├── __init__.py
│   ├── cli.py
│   ├── config.py
│   ├── extensions.py
│   └── forms.py
│
├── knowledge_base/
│   └── curated_sources.json
│
├── migrations/
│
├── static/
│   ├── css/
│   └── js/
│
├── templates/
│
├── tests/
│
├── .env.example
├── .gitignore
├── requirements.txt
├── README.md
└── run.py
```

## ⚙️ Installation and Setup

### Requirements

- Python 3.10 or later
- Git
- Ollama
- Windows PowerShell or VS Code terminal

### 1. Clone the repository

```powershell
git clone https://github.com/udayparihar-05/CareAI.git
cd CareAI
```

### 2. Create a virtual environment

```powershell
py -3 -m venv .venv
```

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 4. Configure environment variables

```powershell
Copy-Item .env.example .env
notepad .env
```

Generate a secure secret key:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Add the generated value to `.env`:

```env
SECRET_KEY=your_generated_secret_key
AI_PROVIDER=ollama
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_CHAT_MODEL=qwen2.5:3b
OLLAMA_EMBEDDING_MODEL=all-minilm
```

Keep `.env` private. Never commit API keys, passwords, or secret values to GitHub.

### 5. Install and configure Ollama

Download Ollama from:

[https://ollama.com/](https://ollama.com/)

Pull the required models:

```powershell
ollama pull qwen2.5:3b
ollama pull all-minilm
```

Start the Ollama desktop application or run:

```powershell
ollama serve
```

### 6. Initialize the database

```powershell
flask --app run.py db upgrade
```

### 7. Seed demonstration data

```powershell
flask --app run.py demo seed
```

### 8. Create an administrator

```powershell
flask --app run.py admin create-user
```

Follow the terminal prompts to create the administrator account.

### 9. Initialize the medical knowledge base

```powershell
flask --app run.py knowledge status
flask --app run.py knowledge seed-curated
flask --app run.py knowledge status
```

Verify the RAG system:

```powershell
flask --app run.py knowledge verify --question "What are some general principles of a healthy diet?"
```

### 10. Start the application

```powershell
py run.py
```

Open your browser:

[**http://127.0.0.1:5000**](http://127.0.0.1:5000)

Register an account or sign in to explore CareAI.

## 🗂️ Trusted Medical Knowledge Base

The starter knowledge base contains attributed editorial summaries covering general health topics.

Sources include:

- World Health Organization (WHO)
- NHS
- MedlinePlus
- CDC
- National Health Mission, India

The system uses source-review status and embedding-model compatibility checks before retrieval.

Administrators can ingest documents, review sources, approve eligible content, and remove sources using Flask CLI commands.

**Note:** Editorially reviewed content is not necessarily clinically reviewed. The starter corpus is limited and has not been clinically validated.

## 🔌 Chat API

Chat endpoints require an authenticated session. State-changing requests use CSRF protection.

| Method | Endpoint                  | Purpose                       |
| ------ | ------------------------- | ----------------------------- |
| POST   | `/api/chat/message`       | Submit a chat message         |
| GET    | `/api/chat/sessions`      | List conversations            |
| POST   | `/api/chat/sessions`      | Create a conversation         |
| GET    | `/api/chat/sessions/<id>` | Retrieve conversation history |
| PATCH  | `/api/chat/sessions/<id>` | Rename a conversation         |
| DELETE | `/api/chat/sessions/<id>` | Delete a conversation         |

The chat message endpoint accepts:

- `message`
- Optional `session_id`
- `language` — `en`, `hi`, or `hinglish`

## 🧪 Testing

CareAI includes automated tests for authentication, chat functionality, AI providers, knowledge ingestion, RAG retrieval, and safety logic.

Run the test suite:

```powershell
python -m pytest
```

The project has previously passed **25 chat API tests**. Run the complete suite in your current environment to verify the latest code.

## 🔐 Security and Privacy

CareAI includes several application-level safeguards:

- Werkzeug password hashing.
- CSRF-protected forms.
- Login and registration rate limits.
- HTTP-only session cookies.
- SameSite=Lax cookie policy.
- User-specific chat history access.
- Private report storage with ownership checks.
- Server-side AI provider credentials.
- Separate administrator account creation.
- Emergency and medication safety rules.

Uploaded reports are stored under `instance/private_uploads`, outside the public static directory.

## ⚠️ Current Limitations

CareAI is a development and demonstration prototype.

- It is not a diagnostic or clinical decision-support system.
- Symptom safety rules are preliminary and require clinical review.
- Medical reports are not interpreted or analyzed.
- The knowledge base is small and not clinically validated.
- AI responses may contain errors.
- Provider listings and appointment requests use fictional demo data.
- Booking requests are not transmitted to real providers.
- There is no automated email or reminder service.
- No production security, privacy-law, or regulatory assessment has been completed.

**Do not use this prototype for real patient care or deploy it for real patient information.**

## 🚀 Future Scope

Potential future development includes:

- Clinician-reviewed symptom pathways.
- Real healthcare provider integrations.
- Appointment and teleconsultation integrations.
- Secure report interpretation after appropriate clinical validation.
- Automated reminders.
- Improved medical knowledge coverage.
- Production-grade privacy and security assessment.
- Accessibility and multilingual improvements.

Any future health-data sharing must use explicit, scoped consent and server-side authorization.

## 👨‍💻 Developer

**Uday Parihar**

B.Tech Computer Science and Engineering Student

GitHub: [https://github.com/udayparihar-05](https://github.com/udayparihar-05)

Project Repository: [https://github.com/udayparihar-05/CareAI](https://github.com/udayparihar-05/CareAI)

## 📄 License

No license has currently been specified. All rights are reserved unless a license is added to this repository.

---

**CareAI — Making General Health Information More Accessible Through AI.** 💙
