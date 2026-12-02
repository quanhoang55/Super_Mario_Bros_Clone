"""Enemy entities registered via @register_enemy with polymorphic rule dispatch."""

from __future__ import annotations

from typing import TYPE_CHECKING

from source.core.ai.strategies import (
    AmbushStrategy,
    ChaseStrategy,
    HammerBroStrategy,
    IAIStrategy,
    PatrolStrategy,
)
from source.core.entities.base import CharacterEntity, Direction, EnemyState
from source.core.entities.projectiles import (
    EnemyFireBall,
    HammerProjectile,
    ProjectileEntity,
    SlidingIceBlock,
)
from source.core.entities.registry import register_enemy
from source.core.math2d import ZERO_VECTOR, Vector2D
from source.core.save import EnemySnapshot

if TYPE_CHECKING:
    from source.core.entities.player import PlayerEntity
    from source.core.level import LevelData
    from source.core.rules.session import GameSession


class EnemyEntity(CharacterEntity):
    """Base enemy entity with polymorphic combat and state transitions."""

    enemy_type: str = "enemy"

    def __init__(
        self,
        position: Vector2D,
        width: float = 28.0,
        height: float = 28.0,
        hp: int = 1,
        score_value: int = 100,
        strategy: IAIStrategy | None = None,
        facing: Direction = Direction.LEFT,
        has_gravity: bool = True,
    ) -> None:
        super().__init__(
            position=position,
            width=width,
            height=height,
            hp=hp,
            max_hp=hp,
            velocity=ZERO_VECTOR,
            facing=facing,
        )
        self.score_value = score_value
        self.strategy: IAIStrategy = strategy or PatrolStrategy()
        self.state: EnemyState = EnemyState.PATROL
        self.has_gravity = has_gravity
        self.frozen_timer: float = 0.0
        self.freeze_count: int = 0
        self.dying_timer: float = 0.0
        self._pending_attacks: list[str] = []

    def reverse_direction(self) -> None:
        self.facing = Direction.RIGHT if self.facing == Direction.LEFT else Direction.LEFT
        self.velocity = self.velocity.with_x(-self.velocity.x)

    def request_attack(self, kind: str) -> None:
        self._pending_attacks.append(kind)

    def think(self, player: PlayerEntity, level: LevelData, dt: float) -> None:
        if self.state == EnemyState.PATROL:
            self.strategy.think(self, player, level, dt)
        elif self.state in (EnemyState.SHELL_IDLE, EnemyState.FROZEN):
            self.velocity = self.velocity.with_x(0.0)

    def update(self, dt: float) -> None:
        if self.state == EnemyState.FROZEN:
            self.frozen_timer -= dt
            if self.frozen_timer <= 0.0:
                self.frozen_timer = 0.0
                self.state = EnemyState.PATROL
        elif self.state == EnemyState.DYING:
            self.dying_timer -= dt
            if self.dying_timer <= 0.0:
                self.state = EnemyState.DEAD
                self.active = False

    def consume_pending_projectiles(self, player: PlayerEntity) -> list[ProjectileEntity]:
        attacks = self._pending_attacks[:]
        self._pending_attacks.clear()
        spawned: list[ProjectileEntity] = []
        for attack in attacks:
            if attack == "fireball":
                spawn_x = (
                    self.aabb.right + 2.0
                    if self.facing == Direction.RIGHT
                    else self.aabb.left - 18.0
                )
                spawned.append(
                    EnemyFireBall(
                        position=Vector2D(spawn_x, self.aabb.center_y - 6.0),
                        direction=self.facing,
                    )
                )
            elif attack == "hammer":
                spawned.append(
                    HammerProjectile(
                        position=Vector2D(self.aabb.center_x - 7.0, self.aabb.top - 10.0),
                        direction=self.facing,
                    )
                )
        return spawned

    # --- Polymorphic Rule Hooks (Zero isinstance needed in rule_engine) ---

    def can_be_stomped(self) -> bool:
        return self.state in (EnemyState.PATROL, EnemyState.SHELL_IDLE, EnemyState.SHELL_SLIDING)

    def hurts_player_on_side(self) -> bool:
        return self.state in (EnemyState.PATROL, EnemyState.SHELL_SLIDING)

    def hurts_player_on_top(self) -> bool:
        return False

    def is_kickable(self) -> bool:
        return self.state in (EnemyState.SHELL_IDLE, EnemyState.FROZEN)

    def is_frozen_block(self) -> bool:
        return self.state == EnemyState.FROZEN

    def is_sliding_hazard(self) -> bool:
        return self.state == EnemyState.SHELL_SLIDING

    def is_shell(self) -> bool:
        return self.state in (EnemyState.SHELL_IDLE, EnemyState.SHELL_SLIDING)

    def on_stomp(self, player: PlayerEntity, session: GameSession) -> int:
        """Default stomp flattens enemy into DYING state."""
        if self.state != EnemyState.PATROL:
            return 0
        self.state = EnemyState.DYING
        self.dying_timer = 0.25
        self.velocity = ZERO_VECTOR
        pts = session.award_combo_points(self.score_value)
        session.audio.play_sfx("stomp")
        return pts

    def on_kick(self, player: PlayerEntity, direction: Direction, session: GameSession) -> int:
        """Kick a frozen enemy into a SlidingIceBlock projectile."""
        if self.state == EnemyState.FROZEN:
            self.active = False
            self.state = EnemyState.DEAD
            block = SlidingIceBlock(
                position=self.position,
                direction=direction,
                width=self.width,
                height=self.height,
            )
            session.spawn_projectile(block)
            session.audio.play_sfx("stomp")
            return 100
        return 0

    def on_hit_by_fireball(self, direction: Direction, session: GameSession) -> int:
        return self._defeat_immediately(session, self.score_value)

    def on_hit_by_ice(self, session: GameSession) -> int:
        if self.state in (EnemyState.DYING, EnemyState.DEAD):
            return 0
        self.state = EnemyState.FROZEN
        self.frozen_timer = session.balance.freeze_duration
        self.freeze_count += 1
        self.velocity = ZERO_VECTOR
        session.emit_event("enemy_frozen", {"x": self.position.x, "y": self.position.y})
        return 50

    def on_hit_by_sliding_object(
        self,
        other: EnemyEntity | ProjectileEntity,
        session: GameSession,
    ) -> int:
        if self.state == EnemyState.FROZEN:
            # Shell + Ice Chain Combo!
            self.state = EnemyState.DEAD
            self.active = False
            pts = session.award_combo_points(400, multiplier=2)
            session.emit_event(
                "ice_shell_chain",
                {"x": self.position.x, "y": self.position.y, "score": pts},
            )
            return pts
        return self._defeat_immediately(session, self.score_value * 2)

    def on_star_touch(self, player: PlayerEntity, session: GameSession) -> int:
        return self._defeat_immediately(session, self.score_value * 2)

    def on_wall_hit(self) -> None:
        self.reverse_direction()

    def _defeat_immediately(self, session: GameSession, base_points: int) -> int:
        if self.state == EnemyState.DEAD:
            return 0
        self.state = EnemyState.DEAD
        self.active = False
        pts = session.award_combo_points(base_points)
        session.audio.play_sfx("stomp")
        return pts

    def to_snapshot(self) -> EnemySnapshot:
        return EnemySnapshot(
            enemy_type=self.enemy_type,
            x=self.position.x,
            y=self.position.y,
            vx=self.velocity.x,
            vy=self.velocity.y,
            state=self.state.value,
            hp=self.hp,
            frozen_timer=self.frozen_timer,
            freeze_count=self.freeze_count,
            facing=self.facing.value,
        )

    def restore_from_snapshot(self, snap: EnemySnapshot) -> None:
        self.position = Vector2D(snap.x, snap.y)
        self.velocity = Vector2D(snap.vx, snap.vy)
        self.state = EnemyState(snap.state)
        self.hp = snap.hp
        self.frozen_timer = snap.frozen_timer
        self.freeze_count = snap.freeze_count
        self.facing = Direction(snap.facing)


@register_enemy("goomba")
class Goomba(EnemyEntity):
    """Classic patrolling Goomba flattened on stomp."""

    enemy_type = "goomba"

    def __init__(self, position: Vector2D, facing: Direction = Direction.LEFT) -> None:
        super().__init__(
            position=position,
            width=28.0,
            height=28.0,
            hp=1,
            score_value=100,
            strategy=PatrolStrategy(speed=72.0),
            facing=facing,
        )


@register_enemy("koopa")
class Koopa(EnemyEntity):
    """Koopa Troopa: retracts into kickable sliding shell when stomped."""

    enemy_type = "koopa"

    def __init__(self, position: Vector2D, facing: Direction = Direction.LEFT) -> None:
        super().__init__(
            position=position,
            width=28.0,
            height=34.0,
            hp=1,
            score_value=150,
            strategy=PatrolStrategy(speed=75.0, avoid_ledges=True),
            facing=facing,
        )
        self.shell_speed = 340.0

    def on_stomp(self, player: PlayerEntity, session: GameSession) -> int:
        if self.state == EnemyState.PATROL:
            self.state = EnemyState.SHELL_IDLE
            self.height = 24.0
            self.position = self.position.with_y(self.position.y + 10.0)
            self.velocity = ZERO_VECTOR
            session.audio.play_sfx("stomp")
            return session.award_combo_points(100)
        if self.state == EnemyState.SHELL_SLIDING:
            self.state = EnemyState.SHELL_IDLE
            self.velocity = ZERO_VECTOR
            session.audio.play_sfx("stomp")
            return 50
        if self.state == EnemyState.SHELL_IDLE:
            direction = (
                Direction.RIGHT if player.aabb.center_x < self.aabb.center_x else Direction.LEFT
            )
            return self.on_kick(player, direction, session)
        return 0

    def on_kick(self, player: PlayerEntity, direction: Direction, session: GameSession) -> int:
        if self.state == EnemyState.FROZEN:
            return super().on_kick(player, direction, session)
        if self.state == EnemyState.SHELL_IDLE:
            self.state = EnemyState.SHELL_SLIDING
            self.facing = direction
            self.velocity = Vector2D(float(direction.value) * self.shell_speed, 0.0)
            session.audio.play_sfx("stomp")
            return 100
        return 0

    def on_wall_hit(self) -> None:
        if self.state == EnemyState.SHELL_SLIDING:
            self.facing = Direction.RIGHT if self.facing == Direction.LEFT else Direction.LEFT
            self.velocity = self.velocity.with_x(float(self.facing.value) * self.shell_speed)
        else:
            super().on_wall_hit()


@register_enemy("fly_koopa")
class FlyKoopa(Koopa):
    """Winged Koopa that hovers/bounces; losing wings on first stomp turns it into Koopa."""

    enemy_type = "fly_koopa"

    def __init__(self, position: Vector2D, facing: Direction = Direction.LEFT) -> None:
        super().__init__(position=position, facing=facing)
        self.winged: bool = True
        self.has_gravity = False
        self.strategy = ChaseStrategy(speed=75.0, hover_amplitude=65.0, hover_frequency=2.8)
        self.score_value = 250

    def on_stomp(self, player: PlayerEntity, session: GameSession) -> int:
        if self.winged and self.state == EnemyState.PATROL:
            self.winged = False
            self.has_gravity = True
            self.strategy = PatrolStrategy(speed=75.0, avoid_ledges=False)
            self.velocity = Vector2D(float(self.facing.value) * 75.0, 0.0)
            session.audio.play_sfx("stomp")
            return session.award_combo_points(150)
        return super().on_stomp(player, session)


@register_enemy("fire_koopa")
class FireKoopa(EnemyEntity):
    """Castle Koopa variant that tracks player and shoots horizontal EnemyFireBalls."""

    enemy_type = "fire_koopa"

    def __init__(self, position: Vector2D, facing: Direction = Direction.LEFT) -> None:
        super().__init__(
            position=position,
            width=28.0,
            height=34.0,
            hp=1,
            score_value=250,
            strategy=ChaseStrategy(speed=55.0, fire_interval=2.4),
            facing=facing,
        )


@register_enemy("piranha")
class Piranha(EnemyEntity):
    """Pipe-ambushing Piranha Plant immune to stomping."""

    enemy_type = "piranha"

    def __init__(
        self,
        position: Vector2D,
        facing: Direction = Direction.LEFT,
        timer_offset: float = 0.0,
    ) -> None:
        super().__init__(
            position=position,
            width=26.0,
            height=34.0,
            hp=1,
            score_value=200,
            strategy=AmbushStrategy(timer_offset=timer_offset),
            facing=facing,
            has_gravity=False,
        )

    def can_be_stomped(self) -> bool:
        return False

    def hurts_player_on_top(self) -> bool:
        return self.state == EnemyState.PATROL


@register_enemy("hammer_bro")
class HammerBro(EnemyEntity):
    """Tier-hopping enemy that hurls parabolic HammerProjectiles."""

    enemy_type = "hammer_bro"

    def __init__(self, position: Vector2D, facing: Direction = Direction.LEFT) -> None:
        super().__init__(
            position=position,
            width=28.0,
            height=36.0,
            hp=1,
            score_value=500,
            strategy=HammerBroStrategy(),
            facing=facing,
        )
