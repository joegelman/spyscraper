import os
import stat
from pathlib import Path

import pytest

from ci import local_config


def test_save_openai_key_rejects_empty_values(tmp_path):
    with pytest.raises(ValueError, match="non-empty"):
        local_config.save_openai_key(tmp_path / ".env", "   ")


def test_save_openai_key_rejects_oversized_values(tmp_path):
    with pytest.raises(ValueError, match="long"):
        local_config.save_openai_key(tmp_path / ".env", "k" * 5000)


def test_saved_key_round_trips_special_characters_through_dotenv(tmp_path, monkeypatch):
    env_path = tmp_path / ".env"
    value = "sk-test$#= 'quoted' \\ slash"

    local_config.save_openai_key(env_path, value)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    assert local_config.load_saved_environment(env_path) is True
    assert os.environ["OPENAI_API_KEY"] == value


def test_saved_environment_file_is_owner_only(tmp_path):
    env_path = tmp_path / ".env"

    local_config.save_openai_key(env_path, "sk-test")

    assert stat.S_IMODE(env_path.stat().st_mode) == 0o600


def test_replacement_uses_atomic_same_directory_replace(tmp_path, monkeypatch):
    env_path = tmp_path / ".env"
    local_config.save_openai_key(env_path, "old-key")
    calls = []
    real_replace = local_config.os.replace

    def record_replace(source, destination):
        calls.append((Path(source), Path(destination)))
        real_replace(source, destination)

    monkeypatch.setattr(local_config.os, "replace", record_replace)
    local_config.save_openai_key(env_path, "new-key")

    assert len(calls) == 1
    assert calls[0][1] == env_path
    assert calls[0][0].parent == env_path.parent
    assert not calls[0][0].exists()
    assert env_path.read_text(encoding="utf-8") == "OPENAI_API_KEY='new-key'\n"


def test_existing_process_environment_value_wins(tmp_path, monkeypatch):
    env_path = tmp_path / ".env"
    local_config.save_openai_key(env_path, "saved-key")
    monkeypatch.setenv("OPENAI_API_KEY", "process-key")

    assert local_config.load_saved_environment(env_path) is True
    assert os.environ["OPENAI_API_KEY"] == "process-key"
    assert local_config.openai_is_configured() is True


def test_openai_is_configured_is_false_without_a_nonempty_key(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    assert local_config.openai_is_configured() is False
