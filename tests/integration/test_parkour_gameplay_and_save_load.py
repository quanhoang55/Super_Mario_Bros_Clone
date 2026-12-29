"""Integration tests for vietnam_level pit fall death, flagpole victory, and Save/Load."""

from __future__ import annotations

from source.core.entities.base import GameState
from source.core.math2d import Vector2D
from source.core.ports import InputState
from source.core.rules.session import GameSession
from tests.conftest import FakeSaveStorage, StubInputProvider


def test_vietnam_level_pit_fall_death_triggers_game_over_or_respawn(
    session: GameSession,
    stub_input: StubInputProvider,
) -> None:
    session.start_level("vietnam_level", "campaign")
    if session.player.lives > 1:
        session.player.lose_life(session.player.lives - 1)
    # Run off the right edge of the starting floating island into open abyss
    stub_input.state = InputState(right=True)
    for _ in range(180):
        session.tick(1.0 / 60.0)
        if session.state == GameState.GAME_OVER or session.player.is_dead:
            break
    assert session.player.is_dead or session.state == GameState.GAME_OVER


def test_vietnam_level_flagpole_triggers_victory(session: GameSession) -> None:
    session.start_level("vietnam_level", "campaign")
    assert session.level.flagpole_x is not None
    ts = float(session.level.tile_map.tile_size)
    session.player.position = Vector2D(session.level.flagpole_x - 8.0, 9.0 * ts)
    session.tick(1.0 / 60.0)
    assert session.state == GameState.WON
    assert session.victory_reason == "flagpole"


def test_vietnam_level_mid_air_save_load_preserves_coords_and_mixed_tileset(
    session: GameSession,
    fake_storage: FakeSaveStorage,
) -> None:
    session.start_level("vietnam_level", "campaign")
    target_pos = Vector2D(36.0 * 32.0, 7.5 * 32.0)
    session.player.position = Vector2D(target_pos.x, target_pos.y)
    session.player.score = 1234
    session.save_to_slot(1)
    assert fake_storage.exists(1)

    # Start a different level, then reload slot 1
    session.start_level("level_1", "campaign")
    session.load_from_slot(1)

    assert session.level.level_id == "vietnam_level"
    assert abs(session.player.position.x - target_pos.x) < 1e-3
    assert abs(session.player.position.y - target_pos.y) < 1e-3
    assert session.player.score == 1234
    assert session.level.tile_map.get_tile_theme(2, 12, session.level.theme) == "overworld"
    assert session.level.tile_map.get_tile_theme(30, 11, session.level.theme) == "underground"
    assert session.level.tile_map.get_tile_theme(61, 9, session.level.theme) == "athletic"
    assert session.level.tile_map.get_tile_theme(91, 12, session.level.theme) == "castle"
