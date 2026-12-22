import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Application configuration loaded from environment variables."""

    SECRET_KEY = os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(32)

    UPLOAD_FOLDER = BASE_DIR / "uploads"
    DATA_FOLDER = BASE_DIR / "data"
    STATE_FILE = DATA_FOLDER / "workspace_state.json"

    ALLOWED_EXTENSIONS = {"pdf"}
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50 MB total request size
    MAX_FILE_SIZE = 20 * 1024 * 1024       # 20 MB per PDF
    MAX_TEXT_CHARS_FOR_AI = 22000          # Keep prompt size fast & reliable

    GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip()
    GEMINI_MODEL = (os.getenv("GEMINI_MODEL") or "gemini-2.5-flash").strip()
    GEMINI_FALLBACK_MODELS = [
        m.strip()
        for m in os.getenv(
            "GEMINI_FALLBACK_MODELS",
            "gemini-2.5-flash-lite,gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-3.5-flash",
        ).split(",")
        if m.strip()
    ]
    GEMINI_TIMEOUT_MS = int(os.getenv("GEMINI_TIMEOUT_MS", "25000"))
    GEMINI_MODEL_COOLDOWN_SECONDS = int(os.getenv("GEMINI_MODEL_COOLDOWN_SECONDS", "180"))
    FORCE_DEMO_MODE = os.getenv("FORCE_DEMO_MODE", "false").lower() in ("true", "1", "yes")

    PORT = int(os.getenv("PORT", "5000"))

    @classmethod
    def ensure_directories(cls) -> None:
        cls.UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
        cls.DATA_FOLDER.mkdir(parents=True, exist_ok=True)

    @classmethod
    def is_demo_mode(cls) -> bool:
        """Return True if Gemini API key is missing, placeholder, or forced to demo."""
        if cls.FORCE_DEMO_MODE:
            return True
        if not cls.GEMINI_API_KEY:
            return True
        placeholder_values = {
            "your_gemini_api_key_here",
            "your_api_key_here",
            "changeme",
            "none",
        }
        return cls.GEMINI_API_KEY.lower() in placeholder_values

    @classmethod
    def get_mode_info(cls) -> dict:
        demo = cls.is_demo_mode()
        if demo:
            reason = (
                "FORCE_DEMO_MODE is enabled."
                if cls.FORCE_DEMO_MODE
                else "No AI API key is configured in your environment or .env file."
            )
            return {
                "is_demo": True,
                "label": "Demo Mode",
                "provider": "Built-in Local Analyzer",
                "model": "Smart Local Engine",
                "reason": reason,
            }
        return {
            "is_demo": False,
            "label": "AI Active",
            "provider": "Smart AI Engine",
            "model": "Cloud Analysis Ready",
            "reason": "AI analysis engine is configured and ready.",
        }
