"""Projectiles, sliding hazards, and rotating FireStick castle traps."""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from source.core.entities.base import Direction, Entity
from source.core.math2d import AABB, Vector2D

if TYPE_CHECKING:
    from source.core.entities.enemy import EnemyEntity
    from source.core.entities.player import PlayerEntity
    from source.core.rules.session import GameSession


class ProjectileEntity(Entity, ABC):
    """Abstract projectile with polymorphic collision hooks."""

    def __init__(
        self,
        position: Vector2D,
        width: float,
        height: float,
        velocity: Vector2D,
        is_player_owned: bool,
        gravity_scale: float = 1.0,
        bounces_on_floor: bool = True,
        max_lifetime: float = 6.0,
    ) -> None:
        facing = Direction.RIGHT if velocity.x >= 0.0 else Direction.LEFT
        super().__init__(position, width, height, velocity, facing)
        self.is_player_owned = is_player_owned
        self.gravity_scale = gravity_scale
        self.bounces_on_floor = bounces_on_floor
        self.lifetime = max_lifetime
        self.bounce_velocity = -260.0

    @property
    def is_ice_block(self) -> bool:
        return False

    @property
    def is_shell(self) -> bool:
        return False

    def update(self, dt: float) -> None:
        self.lifetime -= dt
        if self.lifetime <= 0.0:
            self.active = False

    def on_hit_wall(self) -> None:
        self.active = False

    def on_hit_floor(self) -> None:
        if self.bounces_on_floor:
            self.velocity = self.velocity.with_y(self.bounce_velocity)
        else:
            self.velocity = self.velocity.with_y(0.0)

    def on_hit_ceiling(self) -> None:
        self.velocity = self.velocity.with_y(abs(self.velocity.y) * 0.5)

    @abstractmethod
    def apply_to_enemy(self, enemy: EnemyEntity, session: GameSession) -> int:
        """Apply effect when hitting an enemy; return score awarded."""

    def apply_to_player(self, player: PlayerEntity, session: GameSession) -> None:
        """Apply effect when an enemy projectile hits the player."""
        if not self.is_player_owned and self.active:
            player.take_hit()
            self.active = False

    def collide_with_projectile(self, other: ProjectileEntity, session: GameSession) -> None:
        """Polymorphic hook for projectile-vs-projectile interactions (e.g. Shell + IceBlock)."""
        if self.is_ice_block and other.is_shell:
            self._trigger_ice_shell_chain(other, session)
        elif self.is_shell and other.is_ice_block:
            other._trigger_ice_shell_chain(self, session)

    def _trigger_ice_shell_chain(self, shell: ProjectileEntity, session: GameSession) -> None:
        self.active = False
        shell.active = False
        pts = session.award_combo_points(400, multiplier=2)
        session.emit_event(
            "ice_shell_chain",
            {"x": self.position.x, "y": self.position.y, "score": pts},
        )
        session.audio.play_sfx("stomp")


class FireBall(ProjectileEntity):
    """Player Fire Mario fireball bouncing across floors."""

    def __init__(
        self,
        position: Vector2D,
        direction: Direction,
        speed: float = 340.0,
    ) -> None:
        vel = Vector2D(float(direction.value) * speed, 100.0)
        super().__init__(
            position=position,
            width=12.0,
            height=12.0,
            velocity=vel,
            is_player_owned=True,
            gravity_scale=0.85,
            bounces_on_floor=True,
            max_lifetime=4.0,
        )
        self.bounce_velocity = -250.0

    def apply_to_enemy(self, enemy: EnemyEntity, session: GameSession) -> int:
        if not self.active or not enemy.active:
            return 0
        self.active = False
        return enemy.on_hit_by_fireball(self.facing, session)


class IceBall(ProjectileEntity):
    """Player Ice Mario iceball that freezes enemies into IceBlocks."""

    def __init__(
        self,
        position: Vector2D,
        direction: Direction,
        speed: float = 310.0,
    ) -> None:
        vel = Vector2D(float(direction.value) * speed, 80.0)
        super().__init__(
            position=position,
            width=12.0,
            height=12.0,
            velocity=vel,
            is_player_owned=True,
            gravity_scale=0.75,
            bounces_on_floor=True,
            max_lifetime=4.5,
        )
        self.bounce_velocity = -230.0

    def apply_to_enemy(self, enemy: EnemyEntity, session: GameSession) -> int:
        if not self.active or not enemy.active:
            return 0
        self.active = False
        return enemy.on_hit_by_ice(session)


class SlidingIceBlock(ProjectileEntity):
    """Kicked frozen enemy sliding across the ground, shattering foes and damaging Bowser."""

    def __init__(
        self,
        position: Vector2D,
        direction: Direction,
        width: float = 28.0,
        height: float = 28.0,
        speed: float = 320.0,
    ) -> None:
        vel = Vector2D(float(direction.value) * speed, 0.0)
        super().__init__(
            position=position,
            width=width,
            height=height,
            velocity=vel,
            is_player_owned=True,
            gravity_scale=1.0,
            bounces_on_floor=False,
            max_lifetime=6.0,
        )

    @property
    def is_ice_block(self) -> bool:
        return True

    def on_hit_wall(self) -> None:
        self.active = False

    def apply_to_enemy(self, enemy: EnemyEntity, session: GameSession) -> int:
        if not self.active or not enemy.active:
            return 0
        if enemy.is_frozen_block():
            # Ice block + frozen enemy chain reaction!
            enemy.active = False
            self.active = False
            pts = session.award_combo_points(300, multiplier=2)
            session.emit_event(
                "ice_shell_chain",
                {"x": enemy.position.x, "y": enemy.position.y, "score": pts},
            )
            return pts
        return enemy.on_hit_by_sliding_object(self, session)


class KoopaShell(ProjectileEntity):
    """Standalone sliding Koopa shell projectile."""

    def __init__(
        self,
        position: Vector2D,
        direction: Direction,
        speed: float = 340.0,
    ) -> None:
        vel = Vector2D(float(direction.value) * speed, 0.0)
        super().__init__(
            position=position,
            width=28.0,
            height=24.0,
            velocity=vel,
            is_player_owned=True,
            gravity_scale=1.0,
            bounces_on_floor=False,
            max_lifetime=10.0,
        )

    @property
    def is_shell(self) -> bool:
        return True

    def on_hit_wall(self) -> None:
        # Shells rebound off walls
        self.velocity = self.velocity.with_x(-self.velocity.x)
        self.facing = Direction.RIGHT if self.velocity.x >= 0 else Direction.LEFT

    def apply_to_enemy(self, enemy: EnemyEntity, session: GameSession) -> int:
        if not self.active or not enemy.active:
            return 0
        if enemy.is_frozen_block():
            # Shell + Ice Chain Combo!
            enemy.active = False
            self.active = False
            pts = session.award_combo_points(400, multiplier=2)
            session.emit_event(
                "ice_shell_chain",
                {"x": enemy.position.x, "y": enemy.position.y, "score": pts},
            )
            session.audio.play_sfx("stomp")
            return pts
        return enemy.on_hit_by_sliding_object(self, session)


class EnemyFireBall(ProjectileEntity):
    """Horizontal fireball launched by FireKoopa or Bowser."""

    def __init__(
        self,
        position: Vector2D,
        direction: Direction,
        speed: float = 210.0,
    ) -> None:
        vel = Vector2D(float(direction.value) * speed, 0.0)
        super().__init__(
            position=position,
            width=16.0,
            height=12.0,
            velocity=vel,
            is_player_owned=False,
            gravity_scale=0.0,
            bounces_on_floor=False,
            max_lifetime=5.0,
        )

    def apply_to_enemy(self, enemy: EnemyEntity, session: GameSession) -> int:
        return 0


class HammerProjectile(ProjectileEntity):
    """Parabolic hammer thrown by HammerBro."""

    def __init__(
        self,
        position: Vector2D,
        direction: Direction,
        speed_x: float = 140.0,
        launch_vy: float = -330.0,
    ) -> None:
        vel = Vector2D(float(direction.value) * speed_x, launch_vy)
        super().__init__(
            position=position,
            width=14.0,
            height=14.0,
            velocity=vel,
            is_player_owned=False,
            gravity_scale=0.9,
            bounces_on_floor=False,
            max_lifetime=4.5,
        )

    def on_hit_wall(self) -> None:
        return

    def on_hit_floor(self) -> None:
        return

    def apply_to_enemy(self, enemy: EnemyEntity, session: GameSession) -> int:
        return 0


class FireStick:
    """Rotating castle firebar hazard around a fixed pivot."""

    def __init__(
        self,
        pivot_x: float,
        pivot_y: float,
        num_balls: int = 6,
        spacing: float = 14.0,
        angular_speed: float = 1.8,
        ball_radius: float = 6.0,
    ) -> None:
        self.pivot_x = pivot_x
        self.pivot_y = pivot_y
        self.num_balls = max(1, num_balls)
        self.spacing = spacing
        self.angular_speed = angular_speed
        self.ball_radius = ball_radius
        self.angle: float = 0.0

    def update(self, dt: float) -> None:
        self.angle = (self.angle + self.angular_speed * dt) % (2.0 * math.pi)

    def get_ball_aabbs(self) -> list[AABB]:
        size = self.ball_radius * 2.0
        cos_a = math.cos(self.angle)
        sin_a = math.sin(self.angle)
        boxes: list[AABB] = []
        for idx in range(self.num_balls):
            dist = idx * self.spacing
            cx = self.pivot_x + cos_a * dist
            cy = self.pivot_y + sin_a * dist
            boxes.append(AABB(cx - self.ball_radius, cy - self.ball_radius, size, size))
        return boxes

    def intersects_aabb(self, target: AABB) -> bool:
        return any(ball.intersects(target) for ball in self.get_ball_aabbs())
