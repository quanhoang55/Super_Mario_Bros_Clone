"""GoF Factory / Registry pattern for data-driven enemy and item instantiation."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from source.core.exceptions import EntityRegistryError
from source.core.math2d import Vector2D

if TYPE_CHECKING:
    from source.core.entities.enemy import EnemyEntity
    from source.core.entities.items import ItemEntity

EnemyFactory = Callable[..., "EnemyEntity"]
ItemFactory = Callable[..., "ItemEntity"]

_ENEMY_REGISTRY: dict[str, EnemyFactory] = {}
_ITEM_REGISTRY: dict[str, ItemFactory] = {}


def register_enemy(enemy_type: str) -> Callable[[type[EnemyEntity]], type[EnemyEntity]]:
    """Decorator registering an EnemyEntity subclass under a logical string key."""

    key = enemy_type.strip().lower()

    def decorator(cls: type[EnemyEntity]) -> type[EnemyEntity]:
        if not key:
            raise EntityRegistryError("Enemy registry key cannot be empty")
        if key in _ENEMY_REGISTRY and _ENEMY_REGISTRY[key] is not cls:
            raise EntityRegistryError(f"Duplicate enemy registration for '{key}'")
        _ENEMY_REGISTRY[key] = cls
        return cls

    return decorator


def register_item(item_type: str) -> Callable[[type[ItemEntity]], type[ItemEntity]]:
    """Decorator registering an ItemEntity subclass under a logical string key."""

    key = item_type.strip().lower()

    def decorator(cls: type[ItemEntity]) -> type[ItemEntity]:
        if not key:
            raise EntityRegistryError("Item registry key cannot be empty")
        if key in _ITEM_REGISTRY and _ITEM_REGISTRY[key] is not cls:
            raise EntityRegistryError(f"Duplicate item registration for '{key}'")
        _ITEM_REGISTRY[key] = cls
        return cls

    return decorator


def create_enemy(enemy_type: str, position: Vector2D, **kwargs: Any) -> EnemyEntity:
    """Instantiate a registered EnemyEntity by type key."""
    key = enemy_type.strip().lower()
    factory = _ENEMY_REGISTRY.get(key)
    if factory is None:
        raise EntityRegistryError(f"Unknown enemy type: '{enemy_type}'")
    return factory(position=position, **kwargs)


def create_item(item_type: str, position: Vector2D, **kwargs: Any) -> ItemEntity:
    """Instantiate a registered ItemEntity by type key."""
    key = item_type.strip().lower()
    factory = _ITEM_REGISTRY.get(key)
    if factory is None:
        raise EntityRegistryError(f"Unknown item type: '{item_type}'")
    return factory(position=position, **kwargs)


def list_registered_enemies() -> tuple[str, ...]:
    """Return sorted tuple of all registered enemy keys."""
    return tuple(sorted(_ENEMY_REGISTRY.keys()))


def list_registered_items() -> tuple[str, ...]:
    """Return sorted tuple of all registered item keys."""
    return tuple(sorted(_ITEM_REGISTRY.keys()))
