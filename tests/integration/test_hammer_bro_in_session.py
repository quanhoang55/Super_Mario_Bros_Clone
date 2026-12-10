"""Integration test: HammerBro registered via @register_enemy executes in GameSession.tick()."""

from __future__ import annotations

from source.core.entities.registry import create_enemy
from source.core.math2d import Vector2D
from source.core.rules.session import GameSession


def test_hammer_bro_registered_and_throws_hammers_in_session(session: GameSession) -> None:
    session.start_level("level_4", "campaign")
    hammer_bro = create_enemy(
        "hammer_bro",
        Vector2D(session.player.position.x + 120.0, session.player.position.y),
    )
    session.spawn_enemy(hammer_bro)

    spawned_hammer = False
    for _ in range(140):
        session.tick(1.0 / 60.0)
        if any("HammerProjectile" in p.__class__.__name__ for p in session.projectiles):
            spawned_hammer = True
            break

    assert spawned_hammer is True
