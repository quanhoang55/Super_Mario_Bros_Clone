"""Integration test: mid-level gameplay -> Save -> fresh GameSession -> Load -> 100% parity."""

from __future__ import annotations

from pathlib import Path

from source.core.entities.base import PlayerForm
from source.core.ports import InputState
from source.core.rules.session import GameSession
from source.infra.json_save_storage import JsonSaveStorage
from source.infra.level_loader import JsonLevelLoader
from tests.conftest import SpyHudObserver, StubAudioService, StubInputProvider


def test_save_load_roundtrip_preserves_full_session_state(tmp_path: Path) -> None:
    storage = JsonSaveStorage(saves_dir=tmp_path)
    loader = JsonLevelLoader()
    inp1 = StubInputProvider(InputState(right=True))
    session1 = GameSession(
        input_provider=inp1,
        save_storage=storage,
        level_loader=loader,
        audio_service=StubAudioService(),
        observers=[SpyHudObserver()],
    )
    session1.start_level("level_1", "campaign")
    session1.player.upgrade_to(PlayerForm.BIG)
    session1.player.upgrade_to(PlayerForm.FIRE)
    session1.player.collect_coin(7)
    session1.player.add_score(2450)
    session1.level.tile_map.mark_triggered((13, 9))

    for _ in range(30):
        session1.tick(1.0 / 60.0)

    session1.save_to_slot(1)

    # Fresh session
    session2 = GameSession(
        input_provider=StubInputProvider(),
        save_storage=storage,
        level_loader=loader,
        audio_service=StubAudioService(),
        observers=[SpyHudObserver()],
    )
    session2.start_level("level_2", "campaign")
    session2.load_from_slot(1)

    assert session2.level.level_id == session1.level.level_id
    assert session2.player.score == session1.player.score
    assert session2.player.coins == session1.player.coins
    assert session2.player.lives == session1.player.lives
    assert session2.player.form == session1.player.form
    assert session2.player.position == session1.player.position
    assert session2.remaining_time == session1.remaining_time
    assert session2.camera.x == session1.camera.x
    assert (13, 9) in session2.level.tile_map.triggered_blocks
    assert len(session2.enemies) == len(session1.enemies)
