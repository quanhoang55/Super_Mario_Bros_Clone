"""Integration test: Pause -> Save -> Quit to Menu -> Load -> Resume workflow."""

from __future__ import annotations

from pathlib import Path

import pygame
from source.app.bootstrap import create_app
from source.app.states.screens import PauseState, PlayingState, TitleMenuState
from source.core.entities.base import GameState
from source.infra.json_save_storage import JsonSaveStorage


def test_pause_save_quit_load_resume_workflow(tmp_path: Path) -> None:
    app = create_app(start_playing=True)
    try:
        app.ctx.session.save_storage = JsonSaveStorage(saves_dir=tmp_path)
        for _ in range(15):
            app.step(1.0 / 60.0)

        app.ctx.session.player.add_score(1337)
        saved_x = app.ctx.session.player.position.x

        # Pause
        app.ctx.session.toggle_pause()
        app.ctx.set_state(PauseState())
        assert app.ctx.session.state == GameState.PAUSED

        # Save from pause menu
        assert app.ctx.try_save_slot(1) is True

        # Quit to Title Menu
        app.ctx.set_state(TitleMenuState())
        app.ctx.session.start_level("level_3", "campaign")
        assert app.ctx.session.player.score == 0

        # Load from saved slot and resume
        assert app.ctx.try_load_slot(1) is True
        app.ctx.set_state(PlayingState())
        assert app.ctx.session.state == GameState.PLAYING
        assert app.ctx.session.level.level_id == "level_1"
        assert app.ctx.session.player.score == 1337
        assert app.ctx.session.player.position.x == saved_x
    finally:
        pygame.quit()
