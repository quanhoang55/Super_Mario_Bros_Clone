"""GoF Strategy Pattern for enemy and boss artificial intelligence."""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from source.core.entities.base import Direction, EnemyState
from source.core.math2d import Vector2D

if TYPE_CHECKING:
    from source.core.entities.enemy import EnemyEntity
    from source.core.entities.player import PlayerEntity
    from source.core.level import LevelData


class IAIStrategy(ABC):
    """Strategy interface governing enemy decision-making per simulation tick."""

    @abstractmethod
    def think(
        self,
        enemy: EnemyEntity,
        player: PlayerEntity,
        level: LevelData,
        dt: float,
    ) -> None:
        """Mutate enemy velocity/timers according to current tactical context."""


class PatrolStrategy(IAIStrategy):
    """Walks horizontally at constant speed, turning at walls or optional ledges."""

    def __init__(self, speed: float = 75.0, avoid_ledges: bool = False) -> None:
        self.speed = speed
        self.avoid_ledges = avoid_ledges

    def think(
        self,
        enemy: EnemyEntity,
        player: PlayerEntity,
        level: LevelData,
        dt: float,
    ) -> None:
        if enemy.state != EnemyState.PATROL:
            return
        if self.avoid_ledges and enemy.on_ground:
            ts = level.tile_map.tile_size
            probe_x = (
                enemy.aabb.right + 4.0 if enemy.facing == Direction.RIGHT else enemy.aabb.left - 4.0
            )
            probe_tx = int(probe_x // ts)
            probe_ty = int((enemy.aabb.bottom + 4.0) // ts)
            if not level.tile_map.is_solid(probe_tx, probe_ty):
                enemy.reverse_direction()
        enemy.velocity = enemy.velocity.with_x(float(enemy.facing.value) * self.speed)


class AmbushStrategy(IAIStrategy):
    """Pipe-dwelling Piranha Plant behavior: emerges periodically unless player is right on top."""

    def __init__(
        self,
        emerge_height: float = 36.0,
        cycle_speed: float = 38.0,
        safe_distance: float = 52.0,
        pause_duration: float = 1.2,
        timer_offset: float = 0.0,
    ) -> None:
        self.emerge_height = emerge_height
        self.cycle_speed = cycle_speed
        self.safe_distance = safe_distance
        self.pause_duration = pause_duration
        self._offset: float = 0.0
        self._phase: int = 1  # 1 = emerging, 0 = holding, -1 = retracting
        self._timer: float = 0.0
        self._base_y: float | None = None
        if timer_offset > 0.0:
            self._advance_cycle(timer_offset)

    def _advance_cycle(self, elapsed: float) -> None:
        emerge_t = self.emerge_height / self.cycle_speed
        total_cycle = 2.0 * emerge_t + 2.0 * self.pause_duration
        rem = elapsed % total_cycle if total_cycle > 0.0 else 0.0
        if rem < emerge_t:
            self._phase = 1
            self._offset = rem * self.cycle_speed
        elif rem < emerge_t + self.pause_duration:
            self._phase = 0
            self._offset = self.emerge_height
            self._timer = (emerge_t + self.pause_duration) - rem
        elif rem < 2.0 * emerge_t + self.pause_duration:
            self._phase = -1
            self._offset = max(
                0.0, self.emerge_height - (rem - emerge_t - self.pause_duration) * self.cycle_speed
            )
        else:
            self._phase = 1
            self._offset = 0.0
            self._timer = max(0.0, total_cycle - rem)

    def think(
        self,
        enemy: EnemyEntity,
        player: PlayerEntity,
        level: LevelData,
        dt: float,
    ) -> None:
        if enemy.state != EnemyState.PATROL:
            return
        if self._base_y is None:
            self._base_y = enemy.position.y

        enemy.velocity = Vector2D(0.0, 0.0)
        dist_x = abs(player.aabb.center_x - enemy.aabb.center_x)

        if self._phase == 1:
            # Do not begin emerging if player stands close to the pipe
            if self._offset <= 1.0 and dist_x < self.safe_distance:
                return
            self._offset = min(self.emerge_height, self._offset + self.cycle_speed * dt)
            if self._offset >= self.emerge_height:
                self._phase = 0
                self._timer = self.pause_duration
        elif self._phase == 0:
            self._timer -= dt
            if self._timer <= 0.0:
                self._phase = -1
        else:
            self._offset = max(0.0, self._offset - self.cycle_speed * dt)
            if self._offset <= 0.0:
                self._phase = 1
                self._timer = self.pause_duration

        enemy.position = enemy.position.with_y(self._base_y - self._offset)


class ChaseStrategy(IAIStrategy):
    """Tracks player horizontally; optionally hovers sinusoidally or fires projectiles."""

    def __init__(
        self,
        speed: float = 95.0,
        hover_amplitude: float = 0.0,
        hover_frequency: float = 2.5,
        fire_interval: float = 0.0,
    ) -> None:
        self.speed = speed
        self.hover_amplitude = hover_amplitude
        self.hover_frequency = hover_frequency
        self.fire_interval = fire_interval
        self._elapsed: float = 0.0
        self._fire_timer: float = fire_interval * 0.5 if fire_interval > 0.0 else 0.0

    def think(
        self,
        enemy: EnemyEntity,
        player: PlayerEntity,
        level: LevelData,
        dt: float,
    ) -> None:
        if enemy.state != EnemyState.PATROL:
            return
        self._elapsed += dt
        if player.aabb.center_x < enemy.aabb.center_x - 8.0:
            enemy.facing = Direction.LEFT
        elif player.aabb.center_x > enemy.aabb.center_x + 8.0:
            enemy.facing = Direction.RIGHT

        vx = float(enemy.facing.value) * self.speed
        vy = enemy.velocity.y
        if self.hover_amplitude > 0.0:
            vy = math.cos(self._elapsed * self.hover_frequency) * self.hover_amplitude
        enemy.velocity = Vector2D(vx, vy)

        if self.fire_interval > 0.0:
            self._fire_timer -= dt
            if self._fire_timer <= 0.0:
                self._fire_timer = self.fire_interval
                enemy.request_attack("fireball")


class HammerBroStrategy(IAIStrategy):
    """Paces near spawn, hops between platform tiers, and throws parabolic hammers."""

    def __init__(
        self,
        speed: float = 55.0,
        jump_interval: float = 2.2,
        throw_interval: float = 1.6,
        patrol_span: float = 64.0,
    ) -> None:
        self.speed = speed
        self.jump_interval = jump_interval
        self.throw_interval = throw_interval
        self.patrol_span = patrol_span
        self._origin_x: float | None = None
        self._jump_timer: float = jump_interval * 0.6
        self._throw_timer: float = throw_interval * 0.5
        self._dir: int = -1

    def think(
        self,
        enemy: EnemyEntity,
        player: PlayerEntity,
        level: LevelData,
        dt: float,
    ) -> None:
        if enemy.state != EnemyState.PATROL:
            return
        if self._origin_x is None:
            self._origin_x = enemy.position.x

        # Always face player for throwing
        enemy.facing = (
            Direction.LEFT if player.aabb.center_x < enemy.aabb.center_x else Direction.RIGHT
        )

        # Oscillate horizontally around origin
        if enemy.position.x <= self._origin_x - self.patrol_span:
            self._dir = 1
        elif enemy.position.x >= self._origin_x + self.patrol_span:
            self._dir = -1
        enemy.velocity = enemy.velocity.with_x(self._dir * self.speed)

        self._jump_timer -= dt
        if self._jump_timer <= 0.0 and enemy.on_ground:
            self._jump_timer = self.jump_interval
            enemy.velocity = enemy.velocity.with_y(-420.0)
            enemy.on_ground = False

        self._throw_timer -= dt
        if self._throw_timer <= 0.0:
            self._throw_timer = self.throw_interval
            enemy.request_attack("hammer")


class BossPhaseStrategy(IAIStrategy):
    """3-phase AI for Bowser based on HP ratio thresholds."""

    def __init__(self, enrage_ratio: float = 0.30, speed_scale: float = 1.0) -> None:
        self.enrage_ratio = enrage_ratio
        self.speed_scale = speed_scale
        self._jump_timer: float = 2.0
        self._fire_timer: float = 1.8
        self._patrol_dir: int = -1
        self._origin_x: float | None = None

    def current_phase(self, hp: int, max_hp: int) -> int:
        if max_hp <= 0:
            return 3
        ratio = hp / float(max_hp)
        if ratio <= self.enrage_ratio:
            return 3
        if ratio <= 0.65:
            return 2
        return 1

    def think(
        self,
        enemy: EnemyEntity,
        player: PlayerEntity,
        level: LevelData,
        dt: float,
    ) -> None:
        if enemy.state not in (EnemyState.PATROL, EnemyState.FROZEN):
            return
        if enemy.state == EnemyState.FROZEN:
            # Bowser is slowed rather than permanently locked
            enemy.velocity = enemy.velocity.with_x(enemy.velocity.x * 0.4)
            return

        if self._origin_x is None:
            self._origin_x = enemy.position.x

        phase = self.current_phase(enemy.hp, enemy.max_hp)
        enemy.facing = (
            Direction.LEFT if player.aabb.center_x < enemy.aabb.center_x else Direction.RIGHT
        )

        base_speed = {1: 65.0, 2: 95.0, 3: 135.0}[phase] * self.speed_scale
        if enemy.position.x < self._origin_x - 110.0:
            self._patrol_dir = 1
        elif enemy.position.x > self._origin_x + 70.0:
            self._patrol_dir = -1
        enemy.velocity = enemy.velocity.with_x(self._patrol_dir * base_speed)

        self._jump_timer -= dt
        jump_cd = {1: 2.4, 2: 1.9, 3: 1.2}[phase] / max(0.5, self.speed_scale)
        if self._jump_timer <= 0.0 and enemy.on_ground:
            self._jump_timer = jump_cd
            enemy.velocity = enemy.velocity.with_y(-390.0 if phase < 3 else -430.0)
            enemy.on_ground = False
            enemy.request_attack("shockwave")

        if phase >= 2:
            self._fire_timer -= dt
            fire_cd = (1.7 if phase == 2 else 0.95) / max(0.5, self.speed_scale)
            if self._fire_timer <= 0.0:
                self._fire_timer = fire_cd
                enemy.request_attack("boss_barrage" if phase == 3 else "boss_fire")
