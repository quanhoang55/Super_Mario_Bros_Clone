"""Immutable 2D vector, AABB primitives, and swept AABB collision math."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Vector2D:
    """Immutable 2D vector."""

    x: float = 0.0
    y: float = 0.0

    def __add__(self, other: Vector2D) -> Vector2D:
        return Vector2D(self.x + other.x, self.y + other.y)

    def __sub__(self, other: Vector2D) -> Vector2D:
        return Vector2D(self.x - other.x, self.gy - other.y)

    def __mul__(self, scalar: float) -> Vector2D:
        return Vector2D(self.x * scalar, self.y * scalar)

    def __rmul__(self, scalar: float) -> Vector2D:
        return self.__mul__(scalar)

    def __neg__(self) -> Vector2D:
        return Vector2D(-self.x, -self.y)

    def length(self) -> float:
        return math.hypot(self.x, self.y)

    def length_squared(self) -> float:
        return self.x * self.x + self.y * self.y

    def normalized(self) -> Vector2D:
        mag = self.length()
        if mag <= 1e-9:
            return Vector2D(0.0, 0.0)
        return Vector2D(self.x / mag, self.y / mag)

    def dot(self, other: Vector2D) -> float:
        return self.x * other.x + self.y * other.y

    def with_x(self, x: float) -> Vector2D:
        return Vector2D(x, self.y)

    def with_y(self, y: float) -> Vector2D:
        return Vector2D(self.x, y)


ZERO_VECTOR = Vector2D(0.0, 0.0)


@dataclass(frozen=True, slots=True)
class AABB:
    """Axis-Aligned Bounding Box."""

    x: float
    y: float
    width: float
    height: float

    @property
    def left(self) -> float:
        return self.x

    @property
    def right(self) -> float:
        return self.x + self.width

    @property
    def top(self) -> float:
        return self.y

    @property
    def bottom(self) -> float:
        return self.y + self.height

    @property
    def center_x(self) -> float:
        return self.x + self.width * 0.5

    @property
    def center_y(self) -> float:
        return self.y + self.height * 0.5

    def intersects(self, other: AABB) -> bool:
        """Return True if boxes strictly overlap (edge touch is False)."""
        return (
            self.left < other.right
            and self.right > other.left
            and self.top < other.bottom
            and self.bottom > other.top
        )

    def touches_or_intersects(self, other: AABB) -> bool:
        """Return True if boxes touch or overlap."""
        return (
            self.left <= other.right
            and self.right >= other.left
            and self.top <= other.bottom
            and self.bottom >= other.top
        )

    def translated(self, dx: float, dy: float) -> AABB:
        return AABB(self.x + dx, self.y + dy, self.width, self.height)

    def expanded(self, pad_x: float, pad_y: float | None = None) -> AABB:
        py = pad_x if pad_y is None else pad_y
        return AABB(
            self.x - pad_x,
            self.y - py,
            self.width + 2.0 * pad_x,
            self.height + 2.0 * py,
        )


def swept_intersects(
    moving: AABB,
    velocity: Vector2D,
    static: AABB,
    dt: float,
) -> tuple[bool, float, Vector2D]:
    """Compute continuous swept AABB collision over timestep dt.

    Returns:
        (hit, time_of_impact [0..1], surface_normal)
    """
    if dt <= 0.0:
        return False, 1.0, ZERO_VECTOR

    dx = velocity.x * dt
    dy = velocity.y * dt

    # Broad-phase check
    broad_x = moving.x if dx >= 0.0 else moving.x + dx
    broad_y = moving.y if dy >= 0.0 else moving.y + dy
    broad_w = moving.width + abs(dx)
    broad_h = moving.height + abs(dy)
    broad = AABB(broad_x, broad_y, broad_w, broad_h)
    if not broad.touches_or_intersects(static):
        return False, 1.0, ZERO_VECTOR

    # If already overlapping at t=0, compute shallowest separation normal
    if moving.intersects(static):
        overlap_left = moving.right - static.left
        overlap_right = static.right - moving.left
        overlap_top = moving.bottom - static.top
        overlap_bottom = static.bottom - moving.top
        min_x = min(overlap_left, overlap_right)
        min_y = min(overlap_top, overlap_bottom)
        if min_x < min_y:
            normal = Vector2D(-1.0, 0.0) if overlap_left < overlap_right else Vector2D(1.0, 0.0)
        else:
            normal = Vector2D(0.0, -1.0) if overlap_top < overlap_bottom else Vector2D(0.0, 1.0)
        return True, 0.0, normal

    if abs(dx) <= 1e-12 and abs(dy) <= 1e-12:
        return False, 1.0, ZERO_VECTOR

    if dx > 0.0:
        x_inv_entry = static.left - moving.right
        x_inv_exit = static.right - moving.left
    else:
        x_inv_entry = static.right - moving.left
        x_inv_exit = static.left - moving.right

    if dy > 0.0:
        y_inv_entry = static.top - moving.bottom
        y_inv_exit = static.bottom - moving.top
    else:
        y_inv_entry = static.bottom - moving.top
        y_inv_exit = static.top - moving.bottom

    if abs(dx) <= 1e-12:
        x_entry = -math.inf
        x_exit = math.inf
        if moving.right <= static.left or moving.left >= static.right:
            return False, 1.0, ZERO_VECTOR
    else:
        x_entry = x_inv_entry / dx
        x_exit = x_inv_exit / dx

    if abs(dy) <= 1e-12:
        y_entry = -math.inf
        y_exit = math.inf
        if moving.bottom <= static.top or moving.top >= static.bottom:
            return False, 1.0, ZERO_VECTOR
    else:
        y_entry = y_inv_entry / dy
        y_exit = y_inv_exit / dy

    entry_time = max(x_entry, y_entry)
    exit_time = min(x_exit, y_exit)

    if entry_time > exit_time or (x_entry < 0.0 and y_entry < 0.0) or entry_time > 1.0:
        return False, 1.0, ZERO_VECTOR

    if entry_time < 0.0:
        return False, 1.0, ZERO_VECTOR

    if x_entry > y_entry:
        normal = Vector2D(-1.0, 0.0) if dx > 0.0 else Vector2D(1.0, 0.0)
    else:
        normal = Vector2D(0.0, -1.0) if dy > 0.0 else Vector2D(0.0, 1.0)

    return True, entry_time, normal
