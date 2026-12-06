import os
import secrets


class Config:
    APP_ENV = os.environ.get("APP_ENV", "development").lower()
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///careai.db")
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace(
            "postgres://", "postgresql+psycopg://", 1
        )
    elif DATABASE_URL.startswith("postgresql://"):
        DATABASE_URL = DATABASE_URL.replace(
            "postgresql://", "postgresql+psycopg://", 1
        )

    SQLALCHEMY_DATABASE_URI = DATABASE_URL    
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get(
        "SESSION_COOKIE_SECURE", "false"
    ).lower() == "true"
    SESSION_PROTECTION = "strong"
    WTF_CSRF_ENABLED = True
    RATELIMIT_HEADERS_ENABLED = True
    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    AI_PROVIDER = os.environ.get("AI_PROVIDER", "ollama").strip().lower()
    OLLAMA_BASE_URL = os.environ.get(
        "OLLAMA_BASE_URL", "http://127.0.0.1:11434"
    ).rstrip("/")
    OLLAMA_CHAT_MODEL = os.environ.get("OLLAMA_CHAT_MODEL", "qwen2.5:3b")
    OLLAMA_EMBEDDING_MODEL = os.environ.get(
        "OLLAMA_EMBEDDING_MODEL", "all-minilm"
    )
    OLLAMA_TIMEOUT_SECONDS = float(os.environ.get("OLLAMA_TIMEOUT_SECONDS", "60"))
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024
    DEMO_LOGIN_ENABLED = os.environ.get(
        "DEMO_LOGIN_ENABLED", "false"
    ).strip().lower() == "true"
    DEMO_LOGIN_EMAIL = os.environ.get("DEMO_LOGIN_EMAIL", "")
    DEMO_LOGIN_PASSWORD = os.environ.get("DEMO_LOGIN_PASSWORD", "")
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
    OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    OPENAI_EMBEDDING_MODEL = os.environ.get(
        "OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"
    )
    OPENAI_API_URL = os.environ.get(
        "OPENAI_API_URL", "https://api.openai.com/v1/chat/completions"
    )
    OPENAI_EMBEDDINGS_API_URL = os.environ.get(
        "OPENAI_EMBEDDINGS_API_URL", "https://api.openai.com/v1/embeddings"
    )
    OPENAI_TIMEOUT_SECONDS = float(os.environ.get("OPENAI_TIMEOUT_SECONDS", "30"))
    RAG_TOP_K = int(os.environ.get("RAG_TOP_K", "4"))
    RAG_MIN_SIMILARITY = float(os.environ.get("RAG_MIN_SIMILARITY", "0.28"))


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False
    SESSION_COOKIE_SECURE = True
