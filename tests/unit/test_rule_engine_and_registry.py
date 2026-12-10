"""Unit tests for MarioRuleEngine, Registry, Exceptions, and GenericPool leak safety."""

from __future__ import annotations

import json
import tracemalloc
from pathlib import Path

import pytest
from source.app.pool import GenericPool, ScorePopUp
from source.core.entities.base import Direction, EnemyState, PlayerForm
from source.core.entities.boss import BowserEntity
from source.core.entities.enemy import FlyKoopa, Goomba, Koopa, Piranha
from source.core.entities.projectiles import IceBall, KoopaShell
from source.core.entities.registry import create_enemy, create_item
from source.core.exceptions import (
    EntityRegistryError,
    InvalidLevelDataError,
    SaveCorruptedError,
    SaveVersionMismatchError,
)
from source.core.math2d import Vector2D
from source.core.rules.session import GameSession
from source.core.save import SaveGame
from source.infra.level_loader import JsonLevelLoader


def test_goomba_stomp_defeats_enemy_whereas_side_hit_damages_player(session: GameSession) -> None:
    # Arrange
    goomba_top = Goomba(position=Vector2D(100.0, 200.0))
    session.player.position = Vector2D(100.0, 174.0)
    session.player.velocity = Vector2D(0.0, 200.0)

    # Act: Stomp from above
    session.rule_engine.resolve_player_enemy_collision(session.player, goomba_top, session, 0.016)

    # Assert
    assert goomba_top.state == EnemyState.DYING
    assert session.player.velocity.y < 0.0

    # Arrange: Side hit
    goomba_side = Goomba(position=Vector2D(200.0, 200.0))
    session.player.position = Vector2D(180.0, 200.0)
    session.player.velocity = Vector2D(100.0, 0.0)

    # Act
    session.rule_engine.resolve_player_enemy_collision(session.player, goomba_side, session, 0.016)

    # Assert
    assert session.player.is_dead is True


def test_koopa_stomp_to_shell_kick_defeats_goomba(session: GameSession) -> None:
    # Arrange
    koopa = Koopa(position=Vector2D(100.0, 200.0))
    goomba = Goomba(position=Vector2D(104.0, 206.0))
    session.player.position = Vector2D(100.0, 170.0)
    session.player.velocity = Vector2D(0.0, 220.0)

    # Act: Stomp -> SHELL_IDLE -> Kick -> SHELL_SLIDING -> Hit Goomba
    session.rule_engine.resolve_player_enemy_collision(session.player, koopa, session, 0.016)
    assert koopa.state == EnemyState.SHELL_IDLE

    koopa.on_kick(session.player, Direction.RIGHT, session)
    assert koopa.state == EnemyState.SHELL_SLIDING

    session.rule_engine.resolve_enemy_enemy_collision(koopa, goomba, session)

    # Assert
    assert goomba.state == EnemyState.DEAD
    assert goomba.active is False


def test_piranha_is_immune_to_stomping_and_hurts_on_top(session: GameSession) -> None:
    # Arrange
    piranha = Piranha(position=Vector2D(120.0, 200.0))
    session.player.position = Vector2D(120.0, 170.0)
    session.player.velocity = Vector2D(0.0, 150.0)

    # Act
    session.rule_engine.resolve_player_enemy_collision(session.player, piranha, session, 0.016)

    # Assert
    assert piranha.can_be_stomped() is False
    assert piranha.active is True
    assert session.player.is_dead is True


def test_fly_koopa_loses_wings_on_stomp_and_becomes_walking_koopa(session: GameSession) -> None:
    # Arrange
    fly = FlyKoopa(position=Vector2D(140.0, 200.0))
    session.player.position = Vector2D(140.0, 170.0)
    session.player.velocity = Vector2D(0.0, 200.0)

    # Act
    session.rule_engine.resolve_player_enemy_collision(session.player, fly, session, 0.016)

    # Assert
    assert fly.winged is False
    assert fly.has_gravity is True
    assert fly.state == EnemyState.PATROL


def test_ice_ball_freeze_and_shell_ice_chain_combo(session: GameSession) -> None:
    # Arrange
    goomba = Goomba(position=Vector2D(200.0, 300.0))
    iceball = IceBall(position=Vector2D(202.0, 302.0), direction=Direction.RIGHT)
    shell = KoopaShell(position=Vector2D(202.0, 302.0), direction=Direction.RIGHT)
    session.spawn_enemy(goomba)

    # Act: Freeze goomba, then smash it with sliding KoopaShell
    pts_freeze = iceball.apply_to_enemy(goomba, session)
    assert goomba.state == EnemyState.FROZEN
    assert pts_freeze == 50

    pts_chain = shell.apply_to_enemy(goomba, session)

    # Assert
    assert pts_chain >= 800
    assert goomba.active is False
    assert shell.active is False


def test_bowser_three_phases_enrage_and_freeze_immunity(session: GameSession) -> None:
    # Arrange
    bowser = BowserEntity(position=Vector2D(400.0, 300.0), hp=5, enrage_ratio=0.30)

    # Act & Assert: Phase transitions
    assert bowser.phase == 1
    assert bowser.is_enraged is False

    bowser.on_hit_by_ice(session)  # HP -> 4, freeze_count -> 1
    assert bowser.hp == 4
    assert bowser.freeze_count == 1

    bowser.state = EnemyState.PATROL
    bowser.on_hit_by_ice(session)  # HP -> 3, freeze_count -> 2
    assert bowser.phase == 2
    assert bowser.freeze_count == 2

    # Third ice hit should still damage HP but NOT freeze again (prevents softlock)
    bowser.state = EnemyState.PATROL
    bowser.on_hit_by_ice(session)  # HP -> 2
    assert bowser.state == EnemyState.PATROL
    assert bowser.freeze_count == 2

    bowser.on_hit_by_fireball(Direction.RIGHT, session)  # HP -> 1 (20% <= 30% -> Enrage Phase 3)
    assert bowser.hp == 1
    assert bowser.phase == 3
    assert bowser.is_enraged is True


def test_registry_lookup_and_unknown_type_raises_entity_registry_error() -> None:
    # Arrange & Act
    goomba = create_enemy("goomba", Vector2D(0.0, 0.0))
    ice_flower = create_item("ice_flower", Vector2D(0.0, 0.0))

    # Assert
    assert goomba.enemy_type == "goomba"
    assert ice_flower.item_type == "ice_flower"
    with pytest.raises(EntityRegistryError):
        create_enemy("unknown_boss", Vector2D(0.0, 0.0))
    with pytest.raises(EntityRegistryError):
        create_item("unknown_potion", Vector2D(0.0, 0.0))


def test_invalid_level_data_and_save_version_mismatch_errors(tmp_path: Path) -> None:
    # Arrange: non-rectangular level JSON
    loader = JsonLevelLoader()
    bad_level = {
        "level_id": "bad",
        "name": "Bad",
        "theme": "overworld",
        "bgm": "overworld",
        "tile_size": 32,
        "time_limit": 100,
        "spawn": {"x": 0, "y": 0},
        "tiles": ["###", "##"],
    }
    with pytest.raises(InvalidLevelDataError):
        loader.parse_level_dict(bad_level)

    # Save version mismatch
    bad_save_dict = {
        "schema_version": 999,
        "level_id": "level_1",
        "mode_id": "campaign",
        "score": 0,
        "coins": 0,
        "lives": 3,
        "time_left": 200.0,
        "camera_x": 0.0,
        "player": {
            "x": 0.0,
            "y": 0.0,
            "vx": 0.0,
            "vy": 0.0,
            "form": PlayerForm.SMALL.value,
            "facing": 1,
            "invincible_timer": 0.0,
        },
        "enemies": [],
        "triggered_blocks": [],
    }
    with pytest.raises(SaveVersionMismatchError):
        SaveGame.from_dict(bad_save_dict)

    # Corrupted missing field
    with pytest.raises(SaveCorruptedError):
        SaveGame.from_dict(json.loads('{"schema_version": 1}'))


def test_generic_pool_warmup_acquire_release_and_no_memory_leak() -> None:
    # Arrange
    pool: GenericPool[ScorePopUp] = GenericPool(
        ScorePopUp, reset_fn=lambda p: p.reset(), warm_up_count=32
    )
    assert pool.available_count == 32
    assert pool.active_count == 0

    # Act: Simulate 10 level resets under tracemalloc
    tracemalloc.start()
    snap_before = tracemalloc.take_snapshot()
    for _ in range(10):
        acquired = [pool.acquire() for _ in range(25)]
        for idx, obj in enumerate(acquired):
            obj.text = str(idx * 100)
        pool.release_all()
    snap_after = tracemalloc.take_snapshot()
    tracemalloc.stop()

    # Assert
    assert pool.active_count == 0
    assert pool.available_count == 32
    assert pool.total_capacity == 32
    diffs = snap_after.compare_to(snap_before, "lineno")
    total_growth = sum(d.size_diff for d in diffs)
    assert total_growth < 64_000
