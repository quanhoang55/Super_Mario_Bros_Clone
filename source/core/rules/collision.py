"""Swept AABB continuous collision detection with sub-stepping."""

from __future__ import annotations

from dataclasses import dataclass, field

from source.core.entities.base import Entity
from source.core.level import MovingPlatform, TileMap
from source.core.math2d import AABB, Vector2D, swept_intersects


@dataclass(slots=True)
class CollisionResult:
    """Summary of tile and platform collisions during a movement step."""

    hit_x: bool = False
    hit_y: bool = False
    hit_ceiling: bool = False
    on_ground: bool = False
    hit_tiles_top: list[tuple[int, int]] = field(default_factory=list)
    hit_tiles_bottom: list[tuple[int, int]] = field(default_factory=list)
    hit_tiles_side: list[tuple[int, int]] = field(default_factory=list)


class CollisionSolver:
    """Information Expert for continuous sub-stepped AABB physics vs TileMap."""

    def swept_overlap(
        self,
        moving: AABB,
        velocity: Vector2D,
        static: AABB,
        dt: float,
    ) -> tuple[bool, float, Vector2D]:
        """Compute continuous swept AABB intersection."""
        return swept_intersects(moving, velocity, static, dt)

    def compute_substeps(self, velocity: Vector2D, dt: float, tile_size: int) -> int:
        """Subdivide timestep whenever travel exceeds half a tile to prevent tunneling."""
        if dt <= 0.0:
            return 1
        max_disp = max(abs(velocity.x * dt), abs(velocity.y * dt))
        limit = max(4.0, float(tile_size) * 0.5)
        if max_disp <= limit:
            return 1
        return min(32, int(max_disp // limit) + 1)

    def move_and_collide(
        self,
        entity: Entity,
        tile_map: TileMap,
        moving_platforms: list[MovingPlatform],
        dt: float,
        solid_tiles: bool = True,
    ) -> CollisionResult:
        """Move entity through tilemap and moving platforms using swept sub-stepping."""
        result = CollisionResult()
        if dt <= 0.0:
            return result

        steps = self.compute_substeps(entity.velocity, dt, tile_map.tile_size)
        sub_dt = dt / float(steps)

        for _ in range(steps):
            self._step_x(entity, tile_map, sub_dt, result, solid_tiles)
            self._step_y(entity, tile_map, moving_platforms, sub_dt, result, solid_tiles)

        return result

    def _step_x(
        self,
        entity: Entity,
        tile_map: TileMap,
        dt: float,
        result: CollisionResult,
        solid_tiles: bool,
    ) -> None:
        dx = entity.velocity.x * dt
        if abs(dx) <= 1e-9:
            return

        new_x = entity.position.x + dx
        if new_x < 0.0:
            entity.position = entity.position.with_x(0.0)
            entity.velocity = entity.velocity.with_x(0.0)
            result.hit_x = True
            return

        if not solid_tiles:
            entity.position = entity.position.with_x(new_x)
            return

        test_box = AABB(new_x, entity.position.y, entity.width, entity.height)
        for tx, ty, tile_box in tile_map.get_solid_rects_in_region(test_box):
            if test_box.intersects(tile_box):
                result.hit_x = True
                result.hit_tiles_side.append((tx, ty))
                new_x = tile_box.left - entity.width if dx > 0.0 else tile_box.right
                entity.velocity = entity.velocity.with_x(0.0)
                test_box = AABB(new_x, entity.position.y, entity.width, entity.height)

        entity.position = entity.position.with_x(new_x)

    def _step_y(
        self,
        entity: Entity,
        tile_map: TileMap,
        moving_platforms: list[MovingPlatform],
        dt: float,
        result: CollisionResult,
        solid_tiles: bool,
    ) -> None:
        dy = entity.velocity.y * dt
        prev_bottom = entity.aabb.bottom
        new_y = entity.position.y + dy

        if not solid_tiles:
            entity.position = entity.position.with_y(new_y)
            return

        test_box = AABB(entity.position.x, new_y, entity.width, entity.height)
        for tx, ty, tile_box in tile_map.get_solid_rects_in_region(test_box):
            if test_box.intersects(tile_box):
                result.hit_y = True
                if dy >= 0.0:
                    new_y = tile_box.top - entity.height
                    result.on_ground = True
                    result.hit_tiles_bottom.append((tx, ty))
                else:
                    new_y = tile_box.bottom
                    result.hit_ceiling = True
                    result.hit_tiles_top.append((tx, ty))
                entity.velocity = entity.velocity.with_y(0.0)
                test_box = AABB(entity.position.x, new_y, entity.width, entity.height)

        # Moving platforms (one-way landing from above)
        if dy >= 0.0:
            for plat in moving_platforms:
                p_box = plat.aabb
                if (
                    test_box.right > p_box.left
                    and test_box.left < p_box.right
                    and prev_bottom <= p_box.top + 8.0
                    and test_box.bottom >= p_box.top
                ):
                    new_y = p_box.top - entity.height
                    entity.velocity = entity.velocity.with_y(0.0)
                    entity.position = entity.position.with_x(entity.position.x + plat.delta_x)
                    result.hit_y = True
                    result.on_ground = True
                    break

        entity.position = entity.position.with_y(new_y)
