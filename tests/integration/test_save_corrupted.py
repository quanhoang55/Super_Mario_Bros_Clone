"""Integration test: corrupted JSON raises SaveCorruptedError and UI shows toast."""

from __future__ import annotations

from pathlib import Path

import pygame
import pytest
from source.app.bootstrap import create_app
from source.core.exceptions import SaveCorruptedError
from source.infra.json_save_storage import JsonSaveStorage


def test_corrupted_save_file_raises_and_ui_shows_toast_without_crashing(tmp_path: Path) -> None:
    storage = JsonSaveStorage(saves_dir=tmp_path)
    corrupt_file = tmp_path / "save_slot_1.json"
    corrupt_file.write_text('{"schema_version": 1, "level_id": ', encoding="utf-8")

    with pytest.raises(SaveCorruptedError):
        storage.load(1)

    app = create_app(start_playing=False)
    try:
        app.ctx.session.save_storage = storage
        loaded = app.ctx.try_load_slot(1)

        assert loaded is False
        assert "Load failed" in app.ctx.toast_message
    finally:
        pygame.quit()
