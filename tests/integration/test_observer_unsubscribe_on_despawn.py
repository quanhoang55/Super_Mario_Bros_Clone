"""Integration test: despawning/detaching HudView cleanly unsubscribes with 0 dangling callbacks."""

from __future__ import annotations

from source.app.pool import BrickPiece, FireBallEffect, GenericPool, ScorePopUp
from source.app.views.world_views import HudView
from source.core.rules.session import GameSession
from tests.conftest import SpyHudObserver


def test_observer_unsubscribe_on_despawn_leaves_zero_dangling_callbacks(
    session: GameSession,
    spy_hud: SpyHudObserver,
) -> None:
    hud_view = HudView(
        GenericPool(ScorePopUp, warm_up_count=8),
        GenericPool(BrickPiece, warm_up_count=8),
        GenericPool(FireBallEffect, warm_up_count=8),
    )
    hud_view.attach(session)
    assert session.observer_count == 2

    session.tick(1.0 / 60.0)
    assert hud_view.latest_snapshot is not None
    snapshot_before_detach = hud_view.latest_snapshot

    # Detach/despawn view observer
    hud_view.detach()
    assert session.observer_count == 1

    # Further ticks should update spy_hud, NOT detached hud_view
    spy_count_before = len(spy_hud.snapshots)
    session.tick(1.0 / 60.0)
    assert len(spy_hud.snapshots) == spy_count_before + 1
    assert hud_view.latest_snapshot is snapshot_before_detach
