"""Unit tests for authentication, scrypt password hashing, and total-score leaderboard."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from source.core.exceptions import AuthenticationError
from source.core.rules.session import GameSession
from source.infra.account_repository import JsonAccountRepository
from source.infra.level_loader import JsonLevelLoader
from tests.conftest import FakeSaveStorage, SpyHudObserver, StubAudioService, StubInputProvider


def test_register_and_authenticate_hashes_password_and_rejects_duplicates(
    tmp_path: Path,
) -> None:
    users_file = tmp_path / "users.json"
    repo = JsonAccountRepository(file_path=users_file)

    created = repo.register("MarioHero", "super1234")
    assert created.username == "MarioHero"
    assert created.total_score == 0
    assert created.levels_completed == 0

    raw_text = users_file.read_text(encoding="utf-8")
    assert "super1234" not in raw_text
    stored = json.loads(raw_text)
    assert stored["users"]["mariohero"]["password_hash"].startswith("scrypt$")

    # Authenticate succeeds and preserves original display username
    signed_in = repo.authenticate("  mariohero ", "super1234")
    assert signed_in.username == "MarioHero"

    # Case-insensitive duplicate rejected
    with pytest.raises(AuthenticationError):
        repo.register("mariohero", "anotherpass")

    # Wrong password rejected
    with pytest.raises(AuthenticationError):
        repo.authenticate("MarioHero", "wrongpass")

    # Unknown user rejected
    with pytest.raises(AuthenticationError):
        repo.authenticate("nobody", "super1234")


def test_validation_rejects_bad_usernames_and_short_passwords(tmp_path: Path) -> None:
    repo = JsonAccountRepository(file_path=tmp_path / "users.json")

    for bad_user in ("", "ab", "bad user", "user!name", "x" * 19):
        with pytest.raises(AuthenticationError):
            repo.register(bad_user, "validpass")

    for bad_pass in ("", "123", "    "):
        with pytest.raises(AuthenticationError):
            repo.register("luigi_01", bad_pass)


def test_record_level_score_keeps_best_per_level_and_sums_all_users_leaderboard(
    tmp_path: Path,
) -> None:
    repo = JsonAccountRepository(file_path=tmp_path / "users.json")
    repo.register("Alice", "pass1234")
    repo.register("Bob", "pass1234")
    repo.register("Charlie", "pass1234")

    # Alice scores across multiple levels; lower replay score must NOT overwrite best
    p1, new1 = repo.record_level_score("Alice", "level_1", 1500)
    assert new1 is True
    assert p1.total_score == 1500

    p2, new2 = repo.record_level_score("Alice", "level_1", 900)
    assert new2 is False
    assert p2.total_score == 1500

    p3, new3 = repo.record_level_score("Alice", "level_2", 2400)
    assert new3 is True
    assert p3.total_score == 3900
    assert p3.levels_completed == 2

    # Bob scores higher overall
    repo.record_level_score("Bob", "level_1", 2000)
    repo.record_level_score("Bob", "level_3", 2500)

    # Charlie has 0 score yet, but MUST appear in all-users leaderboard
    board = repo.get_leaderboard()
    assert [entry.username for entry in board] == ["Bob", "Alice", "Charlie"]
    assert [entry.rank for entry in board] == [1, 2, 3]
    assert [entry.total_score for entry in board] == [4500, 3900, 0]


def test_session_level_score_isolates_points_across_preserved_campaign_stages(
    tmp_path: Path,
) -> None:
    storage = FakeSaveStorage()
    session = GameSession(
        input_provider=StubInputProvider(),
        save_storage=storage,
        level_loader=JsonLevelLoader(),
        audio_service=StubAudioService(),
        observers=[SpyHudObserver()],
    )
    session.start_level("level_1", "campaign")
    session.player.add_score(1200)
    assert session.level_score == 1200

    # Advancing to level_2 with preserve_player_stats=True carries player.score (1200)
    # while session.level_score tracks only level_2 earnings.
    session.start_level("level_2", "campaign", preserve_player_stats=True)
    assert session.player.score == 1200
    assert session.level_score == 0

    session.player.add_score(850)
    assert session.player.score == 2050
    assert session.level_score == 850

    # Save / load preserves _level_start_score accurately
    session.save_to_slot(1)
    session.start_level("level_3", "campaign")
    session.load_from_slot(1)
    assert session.player.score == 2050
    assert session.level_score == 850
