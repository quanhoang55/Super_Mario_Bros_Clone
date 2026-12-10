"""Integration tests: Bowser HP=0 and Axe Switch victory and highscore persistence."""

from __future__ import annotations

from pathlib import Path

from source.core.entities.base import Direction, GameState
from source.core.entities.boss import BowserEntity
from source.core.math2d import Vector2D
from source.core.rules.session import GameSession
from source.infra.highscore_repository import HighScoreRepository


def test_bowser_hp_zero_triggers_victory_and_persists_highscore(
    session: GameSession,
    tmp_path: Path,
) -> None:
    session.start_level("level_5_boss", "campaign")
    bowser = next(e for e in session.enemies if isinstance(e, BowserEntity))

    for _ in range(bowser.hp):
        bowser.on_hit_by_fireball(Direction.RIGHT, session)

    session.tick(1.0 / 60.0)
    assert session.state == GameState.WON

    repo = HighScoreRepository(file_path=tmp_path / "highscores.json")
    entries = repo.record_score(
        mode_id="campaign",
        level_id=session.level.level_id,
        score=session.player.score,
        clear_time=session.elapsed_time,
        enemies_defeated=session.enemies_defeated,
    )
    assert len(entries) == 1
    assert entries[0].score == session.player.score


def test_axe_switch_collapses_bridge_drops_bowser_and_triggers_victory(
    session: GameSession,
) -> None:
    session.start_level("level_5_boss", "boss_rush", boss_rush_stage=1)
    assert session.level.axe_aabb is not None
    bowser = next(e for e in session.enemies if isinstance(e, BowserEntity))
    assert bowser.hp == session.balance.bowser_hp + 1

    # Move player directly onto Axe Switch
    session.player.position = Vector2D(session.level.axe_aabb.x, session.level.axe_aabb.y)
    session.tick(1.0 / 60.0)

    assert session.level.tile_map.bridge_collapsed is True
    assert bowser.hp == 0
    assert session.state == GameState.WON
