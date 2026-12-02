"""GoF State Pattern for Mario power-up forms, star invincibility, and death state."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from source.core.entities.base import Direction, PlayerForm
from source.core.exceptions import DomainInvariantError
from source.core.math2d import Vector2D

if TYPE_CHECKING:
    from source.core.entities.player import PlayerEntity
    from source.core.ports import InputState


class PlayerState(ABC):
    """Abstract State in the GoF State Pattern for Mario."""

    @property
    @abstractmethod
    def form(self) -> PlayerForm:
        """Return the underlying PlayerForm."""

    @property
    def height(self) -> float:
        return 32.0 if self.form == PlayerForm.SMALL else 48.0

    @property
    def is_dead(self) -> bool:
        return False

    @property
    def is_star_invincible(self) -> bool:
        return False

    def projectile_kind(self) -> str | None:
        return None

    def can_shoot_projectile(self) -> bool:
        return False

    def can_collect_items(self) -> bool:
        return True

    def can_break_bricks(self) -> bool:
        return self.form != PlayerForm.SMALL

    def can_transition_to(self, target_form: PlayerForm) -> bool:
        """Transition guard enforcing SMALL -> BIG -> FIRE/ICE invariant."""
        return not (
            self.form == PlayerForm.SMALL and target_form in (PlayerForm.FIRE, PlayerForm.ICE)
        )

    def state_name(self) -> str:
        return self.__class__.__name__

    def handle_input(self, player: PlayerEntity, inp: InputState, dt: float) -> None:
        """Apply horizontal acceleration, friction, and jump impulse."""
        accel = player.accel
        max_speed = player.run_speed if inp.run_held else player.walk_speed
        vx = player.velocity.x

        if inp.left and not inp.right:
            player.facing = Direction.LEFT
            step = accel * (1.75 if vx > 0.0 else 1.0) * dt
            vx = max(-max_speed, vx - step)
        elif inp.right and not inp.left:
            player.facing = Direction.RIGHT
            step = accel * (1.75 if vx < 0.0 else 1.0) * dt
            vx = min(max_speed, vx + step)
        else:
            # Apply ground/air friction
            dec = player.friction * dt
            if abs(vx) <= dec:
                vx = 0.0
            elif vx > 0.0:
                vx -= dec
            else:
                vx += dec

        if inp.jump_pressed:
            player.jump_buffer_timer = 0.12

        vy = player.velocity.y
        can_jump = player.on_ground or player.coyote_timer > 0.0
        if player.jump_buffer_timer > 0.0 and can_jump:
            vy = -player.jump_velocity
            player.on_ground = False
            player.coyote_timer = 0.0
            player.jump_buffer_timer = 0.0
            player.request_sfx("jump")
        elif not inp.jump_held and vy < -player.jump_velocity * 0.45:
            # Variable jump height cut
            vy = -player.jump_velocity * 0.45

        player.velocity = Vector2D(vx, vy)

    def update(self, player: PlayerEntity, dt: float) -> None:
        """Advance state-specific timers."""
        if player.invincible_timer > 0.0:
            player.invincible_timer = max(0.0, player.invincible_timer - dt)
        if player.shoot_cooldown > 0.0:
            player.shoot_cooldown = max(0.0, player.shoot_cooldown - dt)

    @abstractmethod
    def on_damage(self, player: PlayerEntity) -> PlayerState:
        """Return the next PlayerState after taking damage."""


class SmallMarioState(PlayerState):
    """Default small Mario state (32px tall, dies on hit)."""

    @property
    def form(self) -> PlayerForm:
        return PlayerForm.SMALL

    def on_damage(self, player: PlayerEntity) -> PlayerState:
        player.velocity = Vector2D(0.0, -340.0)
        player.on_ground = False
        return DeadState()


class SuperMarioState(PlayerState):
    """Big Mario state (48px tall, breaks bricks, downgrades to Small on hit)."""

    @property
    def form(self) -> PlayerForm:
        return PlayerForm.BIG

    def on_damage(self, player: PlayerEntity) -> PlayerState:
        player.invincible_timer = player.default_invincible_duration
        return SmallMarioState()


class FireMarioState(PlayerState):
    """Fire Mario state (48px tall, shoots bouncing FireBalls)."""

    @property
    def form(self) -> PlayerForm:
        return PlayerForm.FIRE

    def can_shoot_projectile(self) -> bool:
        return True

    def projectile_kind(self) -> str | None:
        return "fireball"

    def on_damage(self, player: PlayerEntity) -> PlayerState:
        player.invincible_timer = player.default_invincible_duration
        return SuperMarioState()


class IceMarioState(PlayerState):
    """Ice Mario state (48px tall, shoots bouncing IceBalls)."""

    @property
    def form(self) -> PlayerForm:
        return PlayerForm.ICE

    def can_shoot_projectile(self) -> bool:
        return True

    def projectile_kind(self) -> str | None:
        return "iceball"

    def on_damage(self, player: PlayerEntity) -> PlayerState:
        player.invincible_timer = player.default_invincible_duration
        return SuperMarioState()


class StarInvincibleState(PlayerState):
    """Temporary Starman invincibility wrapping the underlying form state."""

    def __init__(self, previous_state: PlayerState, duration: float = 10.0) -> None:
        if previous_state.is_dead:
            raise DomainInvariantError("DeadState cannot enter StarInvincibleState")
        self.previous_state = (
            previous_state.previous_state
            if isinstance(previous_state, StarInvincibleState)
            else previous_state
        )
        self.timer = max(0.1, duration)

    @property
    def form(self) -> PlayerForm:
        return self.previous_state.form

    @property
    def is_star_invincible(self) -> bool:
        return True

    def can_shoot_projectile(self) -> bool:
        return self.previous_state.can_shoot_projectile()

    def projectile_kind(self) -> str | None:
        return self.previous_state.projectile_kind()

    def can_transition_to(self, target_form: PlayerForm) -> bool:
        return self.previous_state.can_transition_to(target_form)

    def update(self, player: PlayerEntity, dt: float) -> None:
        super().update(player, dt)
        self.timer -= dt
        if self.timer <= 0.0:
            player.restore_state(self.previous_state)

    def on_damage(self, player: PlayerEntity) -> PlayerState:
        # Invincible while Starman is active
        return self


class DeadState(PlayerState):
    """Terminal state for Mario losing a life; blocks movement, shooting, and item pickup."""

    @property
    def form(self) -> PlayerForm:
        return PlayerForm.SMALL

    @property
    def is_dead(self) -> bool:
        return True

    def can_shoot_projectile(self) -> bool:
        return False

    def can_collect_items(self) -> bool:
        return False

    def can_break_bricks(self) -> bool:
        return False

    def can_transition_to(self, target_form: PlayerForm) -> bool:
        return False

    def handle_input(self, player: PlayerEntity, inp: InputState, dt: float) -> None:
        # Dead Mario ignores all player controls
        player.velocity = player.velocity.with_x(0.0)

    def update(self, player: PlayerEntity, dt: float) -> None:
        return

    def on_damage(self, player: PlayerEntity) -> PlayerState:
        return self


def state_for_form(form: PlayerForm) -> PlayerState:
    """Create the concrete PlayerState corresponding to a PlayerForm."""
    mapping: dict[PlayerForm, type[PlayerState]] = {
        PlayerForm.SMALL: SmallMarioState,
        PlayerForm.BIG: SuperMarioState,
        PlayerForm.FIRE: FireMarioState,
        PlayerForm.ICE: IceMarioState,
    }
    return mapping[form]()
