"""Unit tests for PlayerEntity domain invariants and GoF PlayerState transitions."""

from __future__ import annotations

import pytest
from source.core.entities.base import GameState, PlayerForm
from source.core.entities.player import PlayerEntity
from source.core.entities.player_state import DeadState
from source.core.exceptions import DomainInvariantError
from source.core.math2d import Vector2D
from source.core.ports import InputState
from source.core.rules.session import GameSession


def test_player_lives_clamped_between_0_and_99() -> None:
    # Arrange
    player = PlayerEntity(position=Vector2D(0.0, 0.0), lives=98)

    # Act
    player.add_life(5)
    at_cap = player.lives
    player.lose_life(150)
    at_floor = player.lives

    # Assert
    assert at_cap == 99
    assert at_floor == 0


def test_player_coins_rollover_at_100_grants_one_up() -> None:
    # Arrange
    player = PlayerEntity(position=Vector2D(0.0, 0.0), lives=3, coins=99)

    # Act
    one_up = player.collect_coin(1)

    # Assert
    assert one_up is True
    assert player.coins == 0
    assert player.lives == 4


def test_session_remaining_time_clamped_and_triggers_timeout(session: GameSession) -> None:
    # Arrange
    session.remaining_time = 0.05
    initial_lives = session.player.lives

    # Act
    session.tick(0.20)

    # Assert
    assert session.remaining_time == 0.0
    assert session.state == GameState.TIME_OUT
    assert session.player.lives == initial_lives - 1


def test_player_state_upgrade_guard_blocks_direct_small_to_fire_or_ice() -> None:
    # Arrange
    player = PlayerEntity(position=Vector2D(0.0, 0.0))

    # Act & Assert
    assert player.form == PlayerForm.SMALL
    with pytest.raises(DomainInvariantError):
        player.upgrade_to(PlayerForm.FIRE)
    with pytest.raises(DomainInvariantError):
        player.upgrade_to(PlayerForm.ICE)

    # Valid path: SMALL -> BIG -> FIRE
    player.upgrade_to(PlayerForm.BIG)
    player.upgrade_to(PlayerForm.FIRE)
    assert player.form == PlayerForm.FIRE
    assert player.height == 48.0


def test_player_state_damage_downgrade_chain() -> None:
    # Arrange
    player = PlayerEntity(position=Vector2D(0.0, 100.0), lives=3)
    player.upgrade_to(PlayerForm.BIG)
    player.upgrade_to(PlayerForm.ICE)

    # Act & Assert: ICE -> BIG
    assert player.take_hit() is True
    assert player.form == PlayerForm.BIG

    # Reset i-frames, BIG -> SMALL
    player.invincible_timer = 0.0
    assert player.take_hit() is True
    assert player.form == PlayerForm.SMALL

    # Reset i-frames, SMALL -> DeadState
    player.invincible_timer = 0.0
    assert player.take_hit() is True
    assert player.is_dead is True
    assert isinstance(player.state, DeadState)
    assert player.lives == 2


def test_dead_state_blocks_movement_shooting_and_items() -> None:
    # Arrange
    player = PlayerEntity(position=Vector2D(50.0, 50.0))
    player.kill_instantly()

    # Act
    player.handle_input(InputState(right=True, jump_pressed=True, action_pressed=True), dt=0.016)

    # Assert
    assert player.velocity.x == 0.0
    assert player.can_shoot_projectile() is False
    assert player.can_collect_items() is False
    assert player.can_break_bricks() is False


def test_star_invincibility_prevents_damage_and_reverts_on_expiry() -> None:
    # Arrange
    player = PlayerEntity(position=Vector2D(0.0, 0.0))
    player.upgrade_to(PlayerForm.BIG)
    player.apply_star_invincibility(duration=1.0)

    # Act
    hit_during_star = player.take_hit()
    player.update(1.1)

    # Assert
    assert hit_during_star is False
    assert player.is_star_invincible is False
    assert player.form == PlayerForm.BIG


def test_player_full_jump_clears_four_tiles_and_bumps_question_box(
    session: GameSession,
) -> None:
    # Arrange: stand under level_1 question block at (10, 9) (y=288..320)
    session.start_level("level_1", "campaign")
    session.player.position = Vector2D(10 * 32.0 + 3.0, 13 * 32.0 - 32.0)
    session.player.on_ground = True
    start_y = session.player.position.y
    min_y = start_y

    # Act: hold jump directly under question block
    session.input_provider.state = InputState(jump_pressed=True, jump_held=True)  # type: ignore[attr-defined]
    session.tick(1.0 / 60.0)
    session.input_provider.state = InputState(jump_held=True)  # type: ignore[attr-defined]
    for _ in range(45):
        session.tick(1.0 / 60.0)
        min_y = min(min_y, session.player.position.y)

    # Assert: question block at (10, 9) triggered coin
    assert (10, 9) in session.level.tile_map.triggered_blocks
    assert session.player.coins == 1

    # Arrange: clear open space to measure unobstructed max jump height (> 128px = 4 tiles)
    session.start_level("level_1", "campaign")
    session.player.position = Vector2D(3 * 32.0, 13 * 32.0 - 32.0)
    session.player.on_ground = True
    open_start_y = session.player.position.y
    open_min_y = open_start_y
    session.input_provider.state = InputState(jump_pressed=True, jump_held=True)  # type: ignore[attr-defined]
    session.tick(1.0 / 60.0)
    session.input_provider.state = InputState(jump_held=True)  # type: ignore[attr-defined]
    for _ in range(45):
        session.tick(1.0 / 60.0)
        open_min_y = min(open_min_y, session.player.position.y)

    assert open_start_y - open_min_y >= 165.0


def test_coyote_time_allows_jump_shortly_after_leaving_ground() -> None:
    # Arrange
    player = PlayerEntity(position=Vector2D(0.0, 100.0))
    player.on_ground = True
    player.update(0.016)  # sets coyote_timer = 0.10
    player.on_ground = False
    player.update(0.05)  # 0.05s remaining

    # Act
    player.handle_input(InputState(jump_pressed=True, jump_held=True), dt=0.016)

    # Assert
    assert player.velocity.y == -player.jump_velocity


def test_player_effective_gravity_phases_and_clamping() -> None:
    # Arrange
    player = PlayerEntity(position=Vector2D(0.0, 100.0), gravity=1550.0, max_fall_speed=740.0)
    player.on_ground = False

    # Normal upward ascent while holding jump
    player.velocity = Vector2D(0.0, -300.0)
    assert player.effective_gravity(jump_held=True) == pytest.approx(1550.0)

    # Tight short-hop upward decay when jump is released early
    assert player.effective_gravity(jump_held=False) == pytest.approx(1550.0 * 1.45)

    # Apex hang when holding jump near peak (|vy| < 110)
    player.velocity = Vector2D(0.0, -50.0)
    assert player.effective_gravity(jump_held=True) == pytest.approx(1550.0 * 0.80)
    player.velocity = Vector2D(0.0, 50.0)
    assert player.effective_gravity(jump_held=True) == pytest.approx(1550.0 * 0.80)

    # Crisp fast-fall when descending beyond apex or when jump is released
    player.velocity = Vector2D(0.0, 80.0)
    assert player.effective_gravity(jump_held=False) == pytest.approx(1550.0 * 1.28)
    player.velocity = Vector2D(0.0, 150.0)
    assert player.effective_gravity(jump_held=True) == pytest.approx(1550.0 * 1.28)

    # Fall speed clamps cleanly at max_fall_speed
    player.velocity = Vector2D(0.0, 720.0)
    player.apply_gravity(dt=0.1, jump_held=False)
    assert player.velocity.y == player.max_fall_speed


def test_player_short_hop_stays_low_compared_to_full_jump(session: GameSession) -> None:
    # Arrange: clear flat ground on level_1
    session.start_level("level_1", "campaign")
    session.player.position = Vector2D(3 * 32.0, 13 * 32.0 - 32.0)
    session.player.on_ground = True
    start_y = session.player.position.y
    short_min_y = start_y

    # Act: single-frame jump tap then release
    session.input_provider.state = InputState(jump_pressed=True, jump_held=True)  # type: ignore[attr-defined]
    session.tick(1.0 / 60.0)
    session.input_provider.state = InputState(jump_pressed=False, jump_held=False)  # type: ignore[attr-defined]
    for _ in range(30):
        session.tick(1.0 / 60.0)
        short_min_y = min(short_min_y, session.player.position.y)

    short_height = start_y - short_min_y
    assert 25.0 <= short_height <= 95.0


def test_player_turnaround_applies_extra_braking_traction() -> None:
    # Arrange: moving right, then press left
    player = PlayerEntity(position=Vector2D(0.0, 100.0), accel=1400.0)
    player.on_ground = True
    player.velocity = Vector2D(200.0, 0.0)
    dt = 0.05

    # Act
    player.handle_input(InputState(left=True), dt=dt)

    # Assert: decelerated by 1.75 * accel * dt
    expected_vx = 200.0 - (1400.0 * 1.75 * dt)
    assert player.velocity.x == pytest.approx(expected_vx)
