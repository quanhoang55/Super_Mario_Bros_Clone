"""Integration test: boot full app headlessly and run 120 ticks on level 1-1."""

from __future__ import annotations

import pygame
from source.app.bootstrap import create_app
from source.core.entities.base import GameState


def test_smoke_boot_runs_120_ticks_headlessly_on_level_1() -> None:
    app = create_app(start_playing=True)
    try:
        assert app.ctx.session.level.level_id == "level_1"
        assert app.ctx.session.state == GameState.PLAYING

        frames = app.run_loop(max_frames=120)

        assert frames == 120
        assert app.ctx.session.remaining_time < 300.0
    finally:
        pygame.quit()
