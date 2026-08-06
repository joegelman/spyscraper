"""Secure local configuration for the browser wizard."""

import os
import tempfile
from pathlib import Path

from dotenv import load_dotenv


MAX_OPENAI_KEY_LENGTH = 4096


def _validate_openai_key(value: str) -> None:
    if not isinstance(value, str):
        raise TypeError("OpenAI key must be a string")
    if not value.strip():
        raise ValueError("OpenAI key must be non-empty")
    if len(value) > MAX_OPENAI_KEY_LENGTH:
        raise ValueError("OpenAI key is too long")


def _dotenv_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("'", "\\'")
    return f"'{escaped}'"


def save_openai_key(env_path: Path, value: str) -> None:
    """Validate and atomically persist the OpenAI key in a dotenv file."""
    _validate_openai_key(value)
    env_path = Path(env_path)
    env_path.parent.mkdir(parents=False, exist_ok=True)

    temporary_path: str | None = None
    try:
        descriptor, temporary_path = tempfile.mkstemp(
            prefix=f".{env_path.name}.",
            dir=env_path.parent,
            text=True,
        )
        os.chmod(temporary_path, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as temporary_file:
            temporary_file.write(f"OPENAI_API_KEY={_dotenv_quote(value)}\n")
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, env_path)
        temporary_path = None
        os.chmod(env_path, 0o600)
    finally:
        if temporary_path is not None:
            try:
                os.unlink(temporary_path)
            except FileNotFoundError:
                pass


def load_saved_environment(env_path: Path) -> bool:
    """Load a saved dotenv file without overriding process environment values."""
    return load_dotenv(dotenv_path=Path(env_path), override=False)


def openai_is_configured() -> bool:
    """Return whether the current process has a non-empty OpenAI key."""
    value = os.environ.get("OPENAI_API_KEY")
    return bool(value and value.strip())
