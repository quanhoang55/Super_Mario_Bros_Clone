"""Generic object pool for high-churn visual particles, score popups, and brick debris."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(slots=True)
class ScorePopUp:
    """Pooled floating score popup particle."""

    x: float = 0.0
    y: float = 0.0
    vy: float = -48.0
    text: str = ""
    lifetime: float = 0.0

    def reset(self) -> None:
        self.x = 0.0
        self.y = 0.0
        self.vy = -48.0
        self.text = ""
        self.lifetime = 0.0


@dataclass(slots=True)
class BrickPiece:
    """Pooled shattered brick debris particle."""

    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    lifetime: float = 0.0

    def reset(self) -> None:
        self.x = 0.0
        self.y = 0.0
        self.vx = 0.0
        self.vy = 0.0
        self.lifetime = 0.0


@dataclass(slots=True)
class FireBallEffect:
    """Pooled fireball/iceball spark particle."""

    x: float = 0.0
    y: float = 0.0
    radius: float = 6.0
    color: tuple[int, int, int] = (255, 140, 0)
    lifetime: float = 0.0

    def reset(self) -> None:
        self.x = 0.0
        self.y = 0.0
        self.radius = 6.0
        self.color = (255, 140, 0)
        self.lifetime = 0.0


class GenericPool[T]:
    """Reusable GenericPool[T] with warm-up allocation and zero-leak reset."""

    def __init__(
        self,
        factory: Callable[[], T],
        reset_fn: Callable[[T], None] | None = None,
        warm_up_count: int = 32,
    ) -> None:
        self._factory = factory
        self._reset_fn = reset_fn
        self._available: list[T] = []
        self._active: list[T] = []
        if warm_up_count > 0:
            self.warm_up(warm_up_count)

    def warm_up(self, count: int = 32) -> None:
        for _ in range(max(0, count)):
            self._available.append(self._factory())

    @property
    def available_count(self) -> int:
        return len(self._available)

    @property
    def active_count(self) -> int:
        return len(self._active)

    @property
    def total_capacity(self) -> int:
        return len(self._available) + len(self._active)

    def active_items(self) -> tuple[T, ...]:
        return tuple(self._active)

    def acquire(self) -> T:
        item = self._available.pop() if self._available else self._factory()
        if self._reset_fn is not None:
            self._reset_fn(item)
        self._active.append(item)
        return item

    def release(self, item: T) -> None:
        if item in self._active:
            self._active.remove(item)
            if self._reset_fn is not None:
                self._reset_fn(item)
            self._available.append(item)

    def release_all(self) -> None:
        while self._active:
            item = self._active.pop()
            if self._reset_fn is not None:
                self._reset_fn(item)
            self._available.append(item)
