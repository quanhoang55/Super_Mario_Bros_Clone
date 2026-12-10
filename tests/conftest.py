"""Shared pytest fixtures, headless SDL configuration, and Fakes/Stubs/Spies."""

from __future__ import annotations

import os
from typing import Any

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from source.core.exceptions import SaveCorruptedError
from source.core.ports import (
    HudSnapshot,
    IAudioService,
    IHudObserver,
    IInputProvider,
    InputState,
    ISaveStorage,
)
from source.core.rules.session import GameSession
from source.core.save import SaveGame
from source.infra.level_loader import JsonLevelLoader


class StubInputProvider(IInputProvider):
    """Controllable input stub for deterministic simulation tests."""

    def __init__(self, initial: InputState | None = None) -> None:
        self.state: InputState = initial or InputState()

    def get_input(self) -> InputState:
        return self.state


class FakeSaveStorage(ISaveStorage):
    """In-memory ISaveStorage fake."""

    def __init__(self) -> None:
        self.slots: dict[int, SaveGame] = {}

    def save(self, slot: int, data: SaveGame) -> None:
        data.validate()
        self.slots[slot] = data

    def load(self, slot: int) -> SaveGame:
        if slot not in self.slots:
            raise SaveCorruptedError(f"Empty slot {slot}")
        self.slots[slot].validate()
        return self.slots[slot]

    def exists(self, slot: int) -> bool:
        return slot in self.slots

    def delete(self, slot: int) -> None:
        self.slots.pop(slot, None)


class StubAudioService(IAudioService):
    """Spy/Stub audio service recording played BGM and SFX calls."""

    def __init__(self) -> None:
        self.bgm_history: list[str] = []
        self.sfx_history: list[str] = []
        self.music_volume: float = 1.0
        self.sfx_volume: float = 1.0

    def play_bgm(self, track: str) -> None:
        self.bgm_history.append(track)

    def stop_bgm(self) -> None:
        self.bgm_history.append("__stop__")

    def play_sfx(self, name: str) -> None:
        self.sfx_history.append(name)

    def set_music_volume(self, volume: float) -> None:
        self.music_volume = volume

    def set_sfx_volume(self, volume: float) -> None:
        self.sfx_volume = volume


class SpyHudObserver(IHudObserver):
    """Spy observer capturing HUD snapshots and emitted domain events."""

    def __init__(self) -> None:
        self.snapshots: list[HudSnapshot] = []
        self.events: list[tuple[str, dict[str, Any]]] = []

    def on_hud_updated(self, snapshot: HudSnapshot) -> None:
        self.snapshots.append(snapshot)

    def on_event(self, event_type: str, payload: dict[str, Any]) -> None:
        self.events.append((event_type, payload))


@pytest.fixture
def stub_input() -> StubInputProvider:
    return StubInputProvider()


@pytest.fixture
def fake_storage() -> FakeSaveStorage:
    return FakeSaveStorage()


@pytest.fixture
def stub_audio() -> StubAudioService:
    return StubAudioService()


@pytest.fixture
def spy_hud() -> SpyHudObserver:
    return SpyHudObserver()


@pytest.fixture
def level_loader() -> JsonLevelLoader:
    return JsonLevelLoader()


@pytest.fixture
def session(
    stub_input: StubInputProvider,
    fake_storage: FakeSaveStorage,
    level_loader: JsonLevelLoader,
    stub_audio: StubAudioService,
    spy_hud: SpyHudObserver,
) -> GameSession:
    return GameSession(
        input_provider=stub_input,
        save_storage=fake_storage,
        level_loader=level_loader,
        audio_service=stub_audio,
        observers=[spy_hud],
    )
