"""Integration test: IceFlowerEffect -> Player shoots IceBall -> freezes Enemy & damages Bowser."""

from __future__ import annotations

from source.core.entities.base import Direction, EnemyState, PlayerForm
from source.core.entities.boss import BowserEntity
from source.core.entities.enemy import Goomba
from source.core.entities.items import IceFlower
from source.core.entities.projectiles import SlidingIceBlock
from source.core.math2d import Vector2D
from source.core.ports import InputState
from source.core.rules.session import GameSession
from tests.conftest import StubInputProvider


def test_ice_flower_freezes_enemy_and_sliding_ice_damages_bowser(
    session: GameSession,
    stub_input: StubInputProvider,
) -> None:
    session.start_level("level_5_boss", "campaign")
    session.player.upgrade_to(PlayerForm.BIG)

    # Apply IceFlowerEffect via item pickup
    flower = IceFlower(position=session.player.position)
    session.spawn_item(flower)
    session.tick(1.0 / 60.0)
    assert session.player.form == PlayerForm.ICE

    # Place a Goomba right in front of Ice Mario and fire an IceBall
    goomba = Goomba(position=Vector2D(session.player.aabb.right + 16.0, session.player.position.y))
    session.spawn_enemy(goomba)
    stub_input.state = InputState(action_pressed=True)
    for _ in range(10):
        session.tick(1.0 / 60.0)
        stub_input.state = InputState()

    assert goomba.state == EnemyState.FROZEN

    # Kick frozen block into Bowser
    bowser = next(e for e in session.enemies if isinstance(e, BowserEntity))
    initial_hp = bowser.hp
    block = SlidingIceBlock(
        position=Vector2D(bowser.position.x - 10.0, bowser.position.y + 10.0),
        direction=Direction.RIGHT,
    )
    session.spawn_projectile(block)
    session.tick(1.0 / 60.0)

    assert bowser.hp == initial_hp - 1
