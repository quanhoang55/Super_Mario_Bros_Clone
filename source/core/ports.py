"""Dependency Inversion ports (interfaces) for input, storage, HUD observers, audio, and levels."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from source.core.auth import LeaderboardEntry, UserProfile
from source.core.level import BalanceConfig, LevelData, LevelSummary, ModeConfig
from source.core.save import SaveGame


@dataclass(frozen=True, slots=True)
class InputState:
    """Framework-agnostic player input snapshot for one tick."""

    left: bool = False
    right: bool = False
    up: bool = False
    down: bool = False
    jump_held: bool = False
    jump_pressed: bool = False
    run_held: bool = False
    action_pressed: bool = False
    pause_pressed: bool = False


@dataclass(frozen=True, slots=True)
class HudSnapshot:
    """Read-only HUD telemetry pushed to observers."""

    score: int
    coins: int
    lives: int
    time_left: float
    level_id: str
    mode_id: str
    player_form: str
    game_state: str
    boss_hp: int | None = None
    boss_max_hp: int | None = None
    boss_enraged: bool = False
    combo_multiplier: int = 1
    events: tuple[str, ...] = field(default_factory=tuple)
    player_name: str = "GUEST"


class IInputProvider(ABC):
    """Port providing framework-agnostic input state."""

    @abstractmethod
    def get_input(self) -> InputState:
        """Return the current tick input state."""


class ISaveStorage(ABC):
    """Port for persisting and loading SaveGame snapshots."""

    @abstractmethod
    def save(self, slot: int, data: SaveGame) -> None:
        """Atomically persist SaveGame to the specified slot."""

    @abstractmethod
    def load(self, slot: int) -> SaveGame:
        """Load and validate SaveGame from the specified slot."""

    @abstractmethod
    def exists(self, slot: int) -> bool:
        """Return True if a save exists in the specified slot."""

    @abstractmethod
    def delete(self, slot: int) -> None:
        """Delete the specified save slot if it exists."""


class IHudObserver(ABC):
    """GoF Observer port notified on HUD updates and domain events."""

    @abstractmethod
    def on_hud_updated(self, snapshot: HudSnapshot) -> None:
        """Receive updated HUD snapshot."""

    @abstractmethod
    def on_event(self, event_type: str, payload: dict[str, Any]) -> None:
        """Receive a discrete domain event (e.g., score_popup, camera_shake, coin)."""


class IAudioService(ABC):
    """Port for music and sound-effect playback."""

    @abstractmethod
    def play_bgm(self, track: str) -> None:
        """Start looping background music track."""

    @abstractmethod
    def stop_bgm(self) -> None:
        """Stop active background music."""

    @abstractmethod
    def play_sfx(self, name: str) -> None:
        """Play a sound effect by logical name."""

    @abstractmethod
    def set_music_volume(self, volume: float) -> None:
        """Set music volume in [0.0, 1.0]."""

    @abstractmethod
    def set_sfx_volume(self, volume: float) -> None:
        """Set SFX volume in [0.0, 1.0]."""


class ILevelLoader(ABC):
    """Port for loading level definitions, balancing, and game modes."""

    @abstractmethod
    def load_level(self, level_id: str) -> LevelData:
        """Load and validate a LevelData by level_id."""

    @abstractmethod
    def list_levels(self) -> list[LevelSummary]:
        """List available campaign levels."""

    @abstractmethod
    def load_balance(self) -> BalanceConfig:
        """Load physics and scoring balance parameters."""

    @abstractmethod
    def load_modes(self) -> list[ModeConfig]:
        """Load game mode definitions."""


class IAccountRepository(ABC):
    """Port for player account authentication and total-score leaderboard persistence."""

    @abstractmethod
    def register(self, username: str, password: str) -> UserProfile:
        """Create a new user account or raise AuthenticationError."""

    @abstractmethod
    def authenticate(self, username: str, password: str) -> UserProfile:
        """Verify credentials and return UserProfile or raise AuthenticationError."""

    @abstractmethod
    def get_user(self, username: str) -> UserProfile | None:
        """Fetch public UserProfile by username, or None if not found."""

    @abstractmethod
    def record_level_score(
        self, username: str, level_id: str, score: int
    ) -> tuple[UserProfile, bool]:
        """Update user's best score for level_id if improved; returns (profile, is_new_best)."""

    @abstractmethod
    def get_leaderboard(self) -> list[LeaderboardEntry]:
        """Return all registered users ranked by total score across all levels."""

