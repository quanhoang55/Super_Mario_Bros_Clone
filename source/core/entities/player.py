"""PlayerEntity with domain invariants and GoF State delegation."""

from __future__ import annotations

from source.core.entities.base import CharacterEntity, Direction, PlayerForm
from source.core.entities.player_state import (
    DeadState,
    PlayerState,
    SmallMarioState,
    StarInvincibleState,
    state_for_form,
)
from source.core.exceptions import DomainInvariantError
from source.core.math2d import ZERO_VECTOR, Vector2D
from source.core.ports import InputState
from source.core.save import PlayerSnapshot

MAX_LIVES = 99
MAX_COINS = 99


class PlayerEntity(CharacterEntity):
    """Mario player domain entity enforcing strict invariants."""

    def __init__(
        self,
        position: Vector2D,
        lives: int = 3,
        coins: int = 0,
        score: int = 0,
        walk_speed: float = 205.0,
        run_speed: float = 305.0,
        accel: float = 1400.0,
        friction: float = 1150.0,
        jump_velocity: float = 735.0,
        stomp_bounce: float = 385.0,
        gravity: float = 1550.0,
        max_fall_speed: float = 740.0,
        default_invincible_duration: float = 2.0,
        star_duration: float = 10.0,
    ) -> None:
        super().__init__(
            position=position,
            width=26.0,
            height=32.0,
            hp=1,
            max_hp=1,
            velocity=ZERO_VECTOR,
            facing=Direction.RIGHT,
        )
        self._lives: int = max(0, min(MAX_LIVES, int(lives)))
        self._coins: int = max(0, min(MAX_COINS, int(coins)))
        self.score: int = max(0, int(score))
        self.walk_speed = walk_speed
        self.run_speed = run_speed
        self.accel = accel
        self.friction = friction
        self.jump_velocity = jump_velocity
        self.stomp_bounce = stomp_bounce
        self.gravity = gravity
        self.max_fall_speed = max_fall_speed
        self.default_invincible_duration = default_invincible_duration
        self.star_duration = star_duration

        self._state: PlayerState = SmallMarioState()
        self.invincible_timer: float = 0.0
        self.shoot_cooldown: float = 0.0
        self.coyote_timer: float = 0.0
        self.jump_buffer_timer: float = 0.0
        self.combo_count: int = 0
        self._pending_sfx: list[str] = []

    @property
    def state(self) -> PlayerState:
        return self._state

    @property
    def form(self) -> PlayerForm:
        return self._state.form

    @property
    def lives(self) -> int:
        return self._lives

    @property
    def coins(self) -> int:
        return self._coins

    @property
    def is_dead(self) -> bool:
        return self._state.is_dead

    @property
    def is_invincible(self) -> bool:
        return self.invincible_timer > 0.0 or self._state.is_star_invincible

    @property
    def is_star_invincible(self) -> bool:
        return self._state.is_star_invincible

    def add_life(self, amount: int = 1) -> None:
        if amount < 0:
            raise DomainInvariantError("add_life amount must be non-negative")
        self._lives = min(MAX_LIVES, self._lives + amount)

    def lose_life(self, amount: int = 1) -> None:
        if amount < 0:
            raise DomainInvariantError("lose_life amount must be non-negative")
        self._lives = max(0, self._lives - amount)

    def collect_coin(self, amount: int = 1) -> bool:
        """Increment coins; rolls over at 100 -> 0 and grants +1 life.

        Returns True if a 1-Up rollover occurred.
        """
        if amount < 0:
            raise DomainInvariantError("collect_coin amount must be non-negative")
        total = self._coins + amount
        rolled_over = False
        while total >= 100:
            total -= 100
            self.add_life(1)
            rolled_over = True
        self._coins = total
        return rolled_over

    def add_score(self, points: int) -> None:
        if points > 0:
            self.score += points

    def upgrade_to(self, target_form: PlayerForm) -> None:
        """Transition to target_form while enforcing state guard invariants."""
        if self._state.is_dead:
            raise DomainInvariantError("Dead Mario cannot upgrade forms")
        if not self._state.can_transition_to(target_form):
            raise DomainInvariantError(
                f"Illegal form transition from {self.form.value} to {target_form.value}; "
                "FIRE/ICE can only be entered from BIG"
            )
        new_state = state_for_form(target_form)
        if isinstance(self._state, StarInvincibleState):
            self._apply_height_change(new_state.height)
            self._state = StarInvincibleState(new_state, self._state.timer)
        else:
            self._apply_height_change(new_state.height)
            self._state = new_state

    def apply_star_invincibility(self, duration: float | None = None) -> None:
        if self._state.is_dead:
            raise DomainInvariantError("Dead Mario cannot activate Star invincibility")
        dur = self.star_duration if duration is None else duration
        self._state = StarInvincibleState(self._state, dur)

    def restore_state(self, new_state: PlayerState) -> None:
        self._apply_height_change(new_state.height)
        self._state = new_state

    def _apply_height_change(self, new_height: float) -> None:
        old_height = self.height
        if abs(new_height - old_height) > 1e-6:
            # Keep feet planted when growing or shrinking
            self.position = self.position.with_y(self.position.y - (new_height - old_height))
            self.height = new_height

    def effective_gravity(self, jump_held: bool) -> float:
        """Compute responsive platforming gravity (apex hang, fast fall, tight short-hop)."""
        vy = self.velocity.y
        if not self.on_ground and jump_held and abs(vy) < 110.0:
            return self.gravity * 0.80
        if vy > 0.0:
            return self.gravity * 1.28
        if vy < 0.0 and not jump_held:
            return self.gravity * 1.45
        return self.gravity

    def apply_gravity(self, dt: float, jump_held: bool) -> None:
        """Integrate vertical velocity using responsive platforming gravity."""
        vy = min(
            self.max_fall_speed,
            self.velocity.y + self.effective_gravity(jump_held) * dt,
        )
        self.velocity = self.velocity.with_y(vy)

    def handle_input(self, inp: InputState, dt: float) -> None:
        self._state.handle_input(self, inp, dt)

    def update(self, dt: float) -> None:
        self._state.update(self, dt)
        if self.on_ground:
            self.combo_count = 0
            self.coyote_timer = 0.10
        else:
            self.coyote_timer = max(0.0, self.coyote_timer - dt)
        if self.jump_buffer_timer > 0.0:
            self.jump_buffer_timer = max(0.0, self.jump_buffer_timer - dt)

    def can_shoot_projectile(self) -> bool:
        return self._state.can_shoot_projectile() and self.shoot_cooldown <= 0.0

    def can_collect_items(self) -> bool:
        return self._state.can_collect_items()

    def can_break_bricks(self) -> bool:
        return self._state.can_break_bricks()

    def take_hit(self) -> bool:
        """Apply enemy/hazard damage respecting i-frames and state transitions.

        Returns True if damage actually occurred (or caused death), False if ignored.
        """
        if self.is_dead or self.is_invincible:
            return False
        next_state = self._state.on_damage(self)
        self._apply_height_change(next_state.height)
        self._state = next_state
        if next_state.is_dead:
            self.lose_life(1)
            self.request_sfx("powerdown")
        else:
            self.request_sfx("powerdown")
        return True

    def kill_instantly(self) -> None:
        """Force death (e.g., falling into pit or lava or timeout)."""
        if self.is_dead:
            return
        self._state = DeadState()
        self._apply_height_change(self._state.height)
        self.velocity = Vector2D(0.0, -340.0)
        self.on_ground = False
        self.lose_life(1)

    def reset_for_respawn(self, spawn_pos: Vector2D, keep_form: bool = False) -> None:
        """Reset player position and state for level respawn or replay."""
        if not keep_form or self.is_dead:
            self._state = SmallMarioState()
            self.height = self._state.height
        self.position = spawn_pos
        self.velocity = ZERO_VECTOR
        self.facing = Direction.RIGHT
        self.on_ground = False
        self.invincible_timer = 0.0
        self.shoot_cooldown = 0.0
        self.coyote_timer = 0.0
        self.jump_buffer_timer = 0.0
        self.combo_count = 0

    def request_sfx(self, name: str) -> None:
        self._pending_sfx.append(name)

    def consume_sfx(self) -> list[str]:
        sfx = self._pending_sfx[:]
        self._pending_sfx.clear()
        return sfx

    def to_snapshot(self) -> PlayerSnapshot:
        star_timer = self._state.timer if isinstance(self._state, StarInvincibleState) else 0.0
        return PlayerSnapshot(
            x=self.position.x,
            y=self.position.y,
            vx=self.velocity.x,
            vy=self.velocity.y,
            form=self.form.value,
            facing=self.facing.value,
            invincible_timer=self.invincible_timer,
            star_timer=star_timer,
        )

    def restore_from_snapshot(self, snap: PlayerSnapshot) -> None:
        form_enum = PlayerForm(snap.form)
        base_state = state_for_form(form_enum)
        self._state = (
            StarInvincibleState(base_state, snap.star_timer)
            if snap.star_timer > 0.0
            else base_state
        )
        self.height = self._state.height
        self.position = Vector2D(snap.x, snap.y)
        self.velocity = Vector2D(snap.vx, snap.vy)
        self.facing = Direction(snap.facing)
        self.invincible_timer = snap.invincible_timer
