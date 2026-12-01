"""Base entity classes and domain enumerations."""

from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum, StrEnum

from source.core.math2d import AABB, ZERO_VECTOR, Vector2D


class GameState(StrEnum):
    """Lifecycle states of a GameSession."""

    MENU = "MENU"
    PLAYING = "PLAYING"
    PAUSED = "PAUSED"
    WON = "WON"
    GAME_OVER = "GAME_OVER"
    TIME_OUT = "TIME_OUT"


class PlayerForm(StrEnum):
    """Power-up forms for Mario."""

    SMALL = "SMALL"
    BIG = "BIG"
    FIRE = "FIRE"
    ICE = "ICE"


class EnemyState(StrEnum):
    """Lifecycle states for enemies."""

    PATROL = "PATROL"
    SHELL_IDLE = "SHELL_IDLE"
    SHELL_SLIDING = "SHELL_SLIDING"
    FROZEN = "FROZEN"
    DYING = "DYING"
    DEAD = "DEAD"


class Direction(int, Enum):
    """Horizontal facing direction."""

    LEFT = -1
    RIGHT = 1


_NEXT_ENTITY_ID = 1


def next_entity_id() -> int:
    """Return a monotonically increasing entity identifier."""
    global _NEXT_ENTITY_ID
    eid = _NEXT_ENTITY_ID
    _NEXT_ENTITY_ID += 1
    return eid


class Entity(ABC):
    """Abstract base class for all spatial world entities."""

    def __init__(
        self,
        position: Vector2D,
        width: float,
        height: float,
        velocity: Vector2D = ZERO_VECTOR,
        facing: Direction = Direction.RIGHT,
    ) -> None:
        self.entity_id: int = next_entity_id()
        self.position: Vector2D = position
        self.velocity: Vector2D = velocity
        self.width: float = width
        self.height: float = height
        self.facing: Direction = facing
        self.active: bool = True

    @property
    def aabb(self) -> AABB:
        return AABB(self.position.x, self.position.y, self.width, self.height)

    @abstractmethod
    def update(self, dt: float) -> None:
        """Advance entity internal timers or kinematics by dt seconds."""


class CharacterEntity(Entity, ABC):
    """Base class for living actors with HP and ground contact."""

    def __init__(
        self,
        position: Vector2D,
        width: float,
        height: float,
        hp: int = 1,
        max_hp: int = 1,
        velocity: Vector2D = ZERO_VECTOR,
        facing: Direction = Direction.RIGHT,
    ) -> None:
        super().__init__(position, width, height, velocity, facing)
        self.hp: int = hp
        self.max_hp: int = max_hp
        self.on_ground: bool = False

    def take_damage(self, amount: int = 1) -> None:
        self.hp = max(0, self.hp - max(0, amount))
