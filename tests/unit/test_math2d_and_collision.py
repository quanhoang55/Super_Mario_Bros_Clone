"""Unit tests for Vector2D, AABB, swept_intersects, and CollisionSolver sub-stepping."""

from __future__ import annotations

import pytest

from source.core.entities.player import PlayerEntity
from source.core.level import TileMap, TileType
from source.core.math2d import AABB, Vector2D, swept_intersects
from source.core.rules.collision import CollisionSolver


def test_vector2d_is_immutable_and_supports_arithmetic() -> None:
    # Arrange
    v1 = Vector2D(3.0, 4.0)
    v2 = Vector2D(1.0, -2.0)

    # Act
    added = v1 + v2
    scaled = v1 * 2.0

    # Assert
    assert added == Vector2D(4.0, 2.0)
    assert scaled == Vector2D(6.0, 8.0)
    assert v1.length() == pytest.approx(5.0)
    with pytest.raises(AttributeError):
        v1.x = 10.0  # type: ignore[misc]


def test_aabb_edge_touch_is_not_intersection() -> None:
    # Arrange
    a = AABB(0.0, 0.0, 32.0, 32.0)
    b_touching_right = AABB(32.0, 0.0, 32.0, 32.0)
    c_overlapping = AABB(31.5, 0.0, 32.0, 32.0)

    # Act & Assert
    assert a.intersects(b_touching_right) is False
    assert a.touches_or_intersects(b_touching_right) is True
    assert a.intersects(c_overlapping) is True


def test_swept_intersects_zero_dt_and_hit_normal() -> None:
    # Arrange
    moving = AABB(0.0, 0.0, 16.0, 16.0)
    wall = AABB(24.0, 0.0, 32.0, 32.0)

    # Act
    hit_zero, toi_zero, _ = swept_intersects(moving, Vector2D(500.0, 0.0), wall, 0.0)
    hit, toi, normal = swept_intersects(moving, Vector2D(160.0, 0.0), wall, 0.1)

    # Assert
    assert hit_zero is False
    assert toi_zero == 1.0
    assert hit is True
    assert toi == pytest.approx(0.5)
    assert normal == Vector2D(-1.0, 0.0)


def test_collision_solver_substeps_prevent_high_velocity_tunneling() -> None:
    # Arrange: 1-tile thick floor at ty=2 (y=64..96), player falling at 3200 px/s
    grid = [
        [TileType.EMPTY, TileType.EMPTY, TileType.EMPTY],
        [TileType.EMPTY, TileType.EMPTY, TileType.EMPTY],
        [TileType.GROUND, TileType.GROUND, TileType.GROUND],
        [TileType.EMPTY, TileType.EMPTY, TileType.EMPTY],
    ]
    tile_map = TileMap(grid=grid, tile_size=32)
    solver = CollisionSolver()
    player = PlayerEntity(position=Vector2D(32.0, 10.0))
    player.velocity = Vector2D(0.0, 3200.0)

    # Act: 0.05s step would travel 160px without sub-stepping (past 32px floor)
    result = solver.move_and_collide(player, tile_map, [], dt=0.05)

    # Assert
    assert result.on_ground is True
    assert player.aabb.bottom == pytest.approx(64.0)
    assert player.velocity.y == 0.0
