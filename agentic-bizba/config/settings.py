"""User settings (JSON on disk). The Groq API key is never stored in this file."""
from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from dotenv import load_dotenv

log = logging.getLogger(__name__)

APP_DIR = Path(os.environ.get("BIZBAAOS_HOME") or Path.home() / ".bizbaaos")
SETTINGS_FILE = APP_DIR / "settings.json"
DB_FILE = APP_DIR / "bizbaaos.db"
TRASH_DIR = APP_DIR / "trash"
LOG_FILE = APP_DIR / "bizbaaos.log"
ENV_FILE = APP_DIR / ".env"
KEYRING_SERVICE = "BizBaaOS"

load_dotenv()          # project-level .env
load_dotenv(ENV_FILE)  # per-user .env (fallback key storage)

# Tools that reach the internet stay off until the user switches them on.
DEFAULT_DISABLED_TOOLS = {"web_search", "open_url", "extract_webpage_text", "summarize_webpage"}

GROQ_MODELS = ["openai/gpt-oss-20b", "openai/gpt-oss-120b", "qwen/qwen3.8-27b"]
DEFAULT_GROQ_MODEL = "openai/gpt-oss-20b"
RETIRED_GROQ_MODELS = {"llama-3.3-70b-versatile", "llama-3.1-8b-instant"}


# Model IDs retired for free and developer-tier API usage.
def _migrate_groq_model(model: str) -> str:
    return DEFAULT_GROQ_MODEL if model in RETIRED_GROQ_MODELS else model


def _default_dirs() -> list[str]:
    home = Path.home()
    return [str(home / n) for n in ("Desktop", "Documents", "Downloads", "Pictures", "Music", "Videos")]


@dataclass
class Settings:
    groq_model: str = DEFAULT_GROQ_MODEL
    max_output_tokens: int = 800
    max_input_tokens: int = 3500      # budget for system + tools + history + request
    max_history: int = 8              # messages of history sent to the model
    max_iterations: int = 5           # bound on agent loop rounds
    skip_followup_call: bool = True   # answer locally after "final" action tools
    allowed_dirs: list[str] = field(default_factory=_default_dirs)
    tool_permissions: dict[str, bool] = field(default_factory=dict)
    confirm_overwrite: bool = True
    confirm_bulk_moves: bool = True
    theme: str = "dark"               # dark | light | system
    startup: str = "new_chat"         # new_chat | resume_last
    custom_apps: dict[str, str] = field(default_factory=dict)  # name -> executable path

    # ---- persistence -------------------------------------------------
    @classmethod
    def load(cls) -> "Settings":
        s = cls()
        try:
            data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            known = {f.name for f in fields(cls)}
            for k, v in data.items():
                if k in known:
                    setattr(s, k, v)
            s.groq_model = _migrate_groq_model(s.groq_model)
        except FileNotFoundError:
            pass
        except Exception as exc:  # corrupt file: fall back to defaults
            log.warning("Could not read settings: %s", exc)
        return s

    def __post_init__(self):
        self.groq_model = _migrate_groq_model(self.groq_model)

    def save(self) -> None:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        SETTINGS_FILE.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")

    # ---- tools -------------------------------------------------------
    def is_tool_enabled(self, name: str) -> bool:
        return self.tool_permissions.get(name, name not in DEFAULT_DISABLED_TOOLS)

    # ---- API key -----------------------------------------------------
    @property
    def api_key(self) -> str:
        key = os.environ.get("GROQ_API_KEY", "").strip()
        if key:
            return key
        try:
            import keyring
            return (keyring.get_password(KEYRING_SERVICE, "groq_api_key") or "").strip()
        except Exception:
            return ""

    def set_api_key(self, key: str) -> str:
        """Store the key in the OS keyring when possible, otherwise a private .env file."""
        key = key.strip()
        os.environ["GROQ_API_KEY"] = key
        try:
            import keyring
            keyring.set_password(KEYRING_SERVICE, "groq_api_key", key)
            return "keyring"
        except Exception:
            pass
        APP_DIR.mkdir(parents=True, exist_ok=True)
        ENV_FILE.write_text(f"GROQ_API_KEY={key}\n", encoding="utf-8")
        try:
            os.chmod(ENV_FILE, 0o600)
        except OSError:
            pass
        return "file"
