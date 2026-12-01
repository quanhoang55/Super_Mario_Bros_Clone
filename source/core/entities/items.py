"""Power-up items and GoF Strategy/Command ItemEffect implementations."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from source.core.entities.base import Direction, Entity, PlayerForm
from source.core.entities.registry import register_item
from source.core.math2d import ZERO_VECTOR, Vector2D

if TYPE_CHECKING:
    from source.core.entities.player import PlayerEntity
    from source.core.rules.session import GameSession


class ItemEffect(ABC):
    """Polymorphic effect applied when Mario collects an ItemEntity."""

    @abstractmethod
    def apply(self, player: PlayerEntity, session: GameSession) -> None:
        """Mutate player and session upon item pickup."""


class MushroomEffect(ItemEffect):
    """Super Mushroom: upgrades SMALL -> BIG and awards 1000 points."""

    def apply(self, player: PlayerEntity, session: GameSession) -> None:
        if player.form == PlayerForm.SMALL:
            player.upgrade_to(PlayerForm.BIG)
        player.add_score(1000)
        session.audio.play_sfx("powerup")
        session.emit_event(
            "score_popup", {"x": player.position.x, "y": player.position.y, "score": 1000}
        )


class LifeMushroomEffect(ItemEffect):
    """1-Up Mushroom: grants +1 life."""

    def apply(self, player: PlayerEntity, session: GameSession) -> None:
        player.add_life(1)
        player.add_score(1000)
        session.audio.play_sfx("powerup")
        session.emit_event(
            "score_popup", {"x": player.position.x, "y": player.position.y, "score": "1UP"}
        )


class FireFlowerEffect(ItemEffect):
    """Fire Flower: upgrades SMALL -> BIG, or BIG/ICE -> FIRE."""

    def apply(self, player: PlayerEntity, session: GameSession) -> None:
        if player.form == PlayerForm.SMALL:
            player.upgrade_to(PlayerForm.BIG)
        else:
            player.upgrade_to(PlayerForm.FIRE)
        player.add_score(1000)
        session.audio.play_sfx("powerup")
        session.emit_event(
            "score_popup", {"x": player.position.x, "y": player.position.y, "score": 1000}
        )


class IceFlowerEffect(ItemEffect):
    """Ice Flower: upgrades SMALL -> BIG, or BIG/FIRE -> ICE."""

    def apply(self, player: PlayerEntity, session: GameSession) -> None:
        if player.form == PlayerForm.SMALL:
            player.upgrade_to(PlayerForm.BIG)
        else:
            player.upgrade_to(PlayerForm.ICE)
        player.add_score(1000)
        session.audio.play_sfx("powerup")
        session.emit_event(
            "score_popup", {"x": player.position.x, "y": player.position.y, "score": 1000}
        )


class StarEffect(ItemEffect):
    """Starman: grants temporary invincibility."""

    def apply(self, player: PlayerEntity, session: GameSession) -> None:
        player.apply_star_invincibility(session.balance.star_duration)
        player.add_score(1000)
        session.audio.play_sfx("powerup")
        session.emit_event(
            "score_popup", {"x": player.position.x, "y": player.position.y, "score": 1000}
        )


class CoinEffect(ItemEffect):
    """Coin pickup: +1 coin (rollover at 100 -> 1UP) and +200 points."""

    def apply(self, player: PlayerEntity, session: GameSession) -> None:
        rolled = player.collect_coin(1)
        player.add_score(200)
        session.audio.play_sfx("powerup" if rolled else "stomp")
        session.emit_event("coin_collected", {"coins": player.coins, "one_up": rolled})


class ItemEntity(Entity):
    """Collectible world item with polymorphic ItemEffect."""

    item_type: str = "item"

    def __init__(
        self,
        position: Vector2D,
        effect: ItemEffect,
        width: float = 26.0,
        height: float = 26.0,
        move_speed: float = 0.0,
        has_gravity: bool = True,
        bounces: bool = False,
    ) -> None:
        super().__init__(
            position=position,
            width=width,
            height=height,
            velocity=Vector2D(move_speed, 0.0),
            facing=Direction.RIGHT,
        )
        self.effect = effect
        self.move_speed = move_speed
        self.has_gravity = has_gravity
        self.bounces = bounces
        self.on_ground = False

    def update(self, dt: float) -> None:
        if self.move_speed > 0.0:
            self.velocity = self.velocity.with_x(float(self.facing.value) * self.move_speed)
        else:
            self.velocity = ZERO_VECTOR

    def on_wall_hit(self) -> None:
        self.facing = Direction.RIGHT if self.facing == Direction.LEFT else Direction.LEFT
        self.velocity = self.velocity.with_x(float(self.facing.value) * self.move_speed)

    def on_floor_hit(self) -> None:
        if self.bounces:
            self.velocity = self.velocity.with_y(-280.0)
            self.on_ground = False


@register_item("mushroom")
class Mushroom(ItemEntity):
    item_type = "mushroom"

    def __init__(self, position: Vector2D) -> None:
        super().__init__(position=position, effect=MushroomEffect(), move_speed=85.0)


@register_item("life_mushroom")
class LifeMushroom(ItemEntity):
    item_type = "life_mushroom"

    def __init__(self, position: Vector2D) -> None:
        super().__init__(position=position, effect=LifeMushroomEffect(), move_speed=85.0)


@register_item("fire_flower")
class FireFlower(ItemEntity):
    item_type = "fire_flower"

    def __init__(self, position: Vector2D) -> None:
        super().__init__(position=position, effect=FireFlowerEffect(), move_speed=0.0)


@register_item("ice_flower")
class IceFlower(ItemEntity):
    item_type = "ice_flower"

    def __init__(self, position: Vector2D) -> None:
        super().__init__(position=position, effect=IceFlowerEffect(), move_speed=0.0)


@register_item("star")
class Star(ItemEntity):
    item_type = "star"

    def __init__(self, position: Vector2D) -> None:
        super().__init__(position=position, effect=StarEffect(), move_speed=110.0, bounces=True)


@register_item("coin")
class CoinItem(ItemEntity):
    item_type = "coin"

    def __init__(self, position: Vector2D) -> None:
        super().__init__(
            position=position,
            effect=CoinEffect(),
            width=20.0,
            height=24.0,
            move_speed=0.0,
            has_gravity=False,
        )
