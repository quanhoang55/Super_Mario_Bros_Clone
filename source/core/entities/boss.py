"""BowserEntity boss with 3 phases, enrage at <=30% HP, ice resistance, and Axe drop."""

from __future__ import annotations

from typing import TYPE_CHECKING

from source.core.ai.strategies import BossPhaseStrategy
from source.core.entities.base import Direction, EnemyState
from source.core.entities.enemy import EnemyEntity
from source.core.entities.projectiles import EnemyFireBall, ProjectileEntity
from source.core.entities.registry import register_enemy
from source.core.math2d import ZERO_VECTOR, Vector2D

if TYPE_CHECKING:
    from source.core.entities.player import PlayerEntity
    from source.core.rules.session import GameSession


@register_enemy("bowser")
class BowserEntity(EnemyEntity):
    """3-phase final boss with 5 HP, enrage <= 30% HP, and Axe bridge collapse."""

    enemy_type = "bowser"

    def __init__(
        self,
        position: Vector2D,
        hp: int = 5,
        enrage_ratio: float = 0.30,
        speed_scale: float = 1.0,
        facing: Direction = Direction.LEFT,
    ) -> None:
        boss_strategy = BossPhaseStrategy(enrage_ratio=enrage_ratio, speed_scale=speed_scale)
        super().__init__(
            position=position,
            width=48.0,
            height=54.0,
            hp=hp,
            score_value=5000,
            strategy=boss_strategy,
            facing=facing,
        )
        self.boss_strategy = boss_strategy
        self.enrage_ratio = enrage_ratio
        self.max_freezes = 2
        self._did_roar_enrage = False

    @property
    def phase(self) -> int:
        return self.boss_strategy.current_phase(self.hp, self.max_hp)

    @property
    def is_enraged(self) -> bool:
        return self.hp > 0 and (self.hp / float(max(1, self.max_hp))) <= self.enrage_ratio

    def can_be_stomped(self) -> bool:
        # Bowser spikes hurt Mario if stomped without Star
        return False

    def hurts_player_on_top(self) -> bool:
        return self.state == EnemyState.PATROL

    def on_stomp(self, player: PlayerEntity, session: GameSession) -> int:
        return 0

    def on_hit_by_fireball(self, direction: Direction, session: GameSession) -> int:
        return self._take_boss_damage(1, session)

    def on_hit_by_ice(self, session: GameSession) -> int:
        if self.state in (EnemyState.DYING, EnemyState.DEAD):
            return 0
        # Bowser takes 1 HP damage from ice and is briefly slowed, immune to freeze after 2 freezes
        if self.freeze_count < self.max_freezes:
            self.freeze_count += 1
            self.state = EnemyState.FROZEN
            self.frozen_timer = 1.2
        return self._take_boss_damage(1, session)

    def on_hit_by_sliding_object(
        self,
        other: EnemyEntity | ProjectileEntity,
        session: GameSession,
    ) -> int:
        other.active = False
        return self._take_boss_damage(1, session)

    def on_star_touch(self, player: PlayerEntity, session: GameSession) -> int:
        return self._take_boss_damage(self.hp, session)

    def drop_into_lava(self, session: GameSession) -> int:
        """Called when the Axe Switch collapses the bridge beneath Bowser."""
        if self.state == EnemyState.DEAD:
            return 0
        self.hp = 0
        self.state = EnemyState.DYING
        self.dying_timer = 0.6
        self.velocity = Vector2D(0.0, 260.0)
        self.has_gravity = True
        session.audio.play_sfx("bowser_roar")
        session.emit_event("camera_shake", {"duration": 0.5, "intensity": 8.0})
        return self.score_value

    def _take_boss_damage(self, amount: int, session: GameSession) -> int:
        if self.state == EnemyState.DEAD:
            return 0
        self.take_damage(amount)
        session.emit_event("boss_damaged", {"hp": self.hp, "max_hp": self.max_hp})
        if self.is_enraged and not self._did_roar_enrage:
            self._did_roar_enrage = True
            session.audio.play_sfx("bowser_roar")
            session.emit_event("boss_enraged", {"hp": self.hp})
        if self.hp <= 0:
            self.state = EnemyState.DEAD
            self.active = False
            self.velocity = ZERO_VECTOR
            session.audio.play_sfx("bowser_roar")
            return self.score_value
        return 100

    def consume_pending_projectiles(self, player: PlayerEntity) -> list[ProjectileEntity]:
        attacks = self._pending_attacks[:]
        self._pending_attacks.clear()
        spawned: list[ProjectileEntity] = []
        for attack in attacks:
            spawn_x = (
                self.aabb.right + 4.0 if self.facing == Direction.RIGHT else self.aabb.left - 20.0
            )
            if attack == "boss_fire":
                spawned.append(
                    EnemyFireBall(
                        position=Vector2D(spawn_x, self.aabb.center_y - 4.0),
                        direction=self.facing,
                        speed=220.0,
                    )
                )
            elif attack == "boss_barrage":
                spawned.append(
                    EnemyFireBall(
                        position=Vector2D(spawn_x, self.aabb.top + 12.0),
                        direction=self.facing,
                        speed=255.0,
                    )
                )
                spawned.append(
                    EnemyFireBall(
                        position=Vector2D(spawn_x, self.aabb.bottom - 18.0),
                        direction=self.facing,
                        speed=210.0,
                    )
                )
        return spawned

    def has_shockwave_event(self) -> bool:
        if "shockwave" in self._pending_attacks:
            self._pending_attacks = [a for a in self._pending_attacks if a != "shockwave"]
            return True
        return False
