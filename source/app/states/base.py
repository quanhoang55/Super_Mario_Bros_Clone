"""Base UI Screen State and shared AppContext."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import pygame

from source.app.pygame_input import PygameInputProvider
from source.app.views.sprites import SpriteLibrary
from source.app.views.world_views import EnemyView, HudView, LevelView, PlayerView
from source.core.auth import UserProfile
from source.core.exceptions import SaveCorruptedError, SaveVersionMismatchError
from source.core.level import LevelSummary, ModeConfig
from source.core.ports import IAccountRepository
from source.core.rules.session import GameSession
from source.infra.highscore_repository import HighScoreRepository
from source.infra.settings_repository import GameSettings, SettingsRepository


@dataclass(slots=True)
class AppContext:
    """Shared presentation context passed across UI screen states."""

    session: GameSession
    input_provider: PygameInputProvider
    highscore_repo: HighScoreRepository
    settings_repo: SettingsRepository
    settings: GameSettings
    sprites: SpriteLibrary
    level_view: LevelView
    player_view: PlayerView
    enemy_view: EnemyView
    hud_view: HudView
    screen: pygame.Surface
    account_repo: IAccountRepository | None = None
    active_state: UIScreenState | None = None
    running: bool = True
    toast_message: str = ""
    toast_timer: float = 0.0
    levels_cache: list[LevelSummary] = field(default_factory=list)
    modes_cache: list[ModeConfig] = field(default_factory=list)
    current_mode_id: str = "campaign"
    current_level_index: int = 0
    boss_rush_stage: int = 0
    current_user: UserProfile | None = None

    @property
    def is_guest(self) -> bool:
        return self.current_user is None

    @property
    def current_username(self) -> str:
        return self.current_user.username if self.current_user is not None else "Guest"

    @property
    def current_total_score(self) -> int:
        return self.current_user.total_score if self.current_user is not None else 0

    def sign_up(self, username: str, password: str) -> UserProfile:
        if self.account_repo is None:
            raise RuntimeError("Account repository is not configured")
        profile = self.account_repo.register(username, password)
        self.current_user = profile
        self.session.player_label = profile.username
        self.show_toast(f"Account created & signed in as {profile.username}")
        return profile

    def sign_in(self, username: str, password: str) -> UserProfile:
        if self.account_repo is None:
            raise RuntimeError("Account repository is not configured")
        profile = self.account_repo.authenticate(username, password)
        self.current_user = profile
        self.session.player_label = profile.username
        self.show_toast(f"Signed in as {profile.username}")
        return profile

    def sign_out(self) -> None:
        self.current_user = None
        self.session.player_label = "GUEST"
        self.show_toast("Signed out — Playing in Guest Mode")

    def record_current_run_to_leaderboard(
        self,
        mode_id: str,
        level_id: str,
        level_score: int,
        clear_time: float,
        enemies_defeated: int,
        medal: str = "NONE",
        persist_mode_board: bool = True,
    ) -> tuple[bool, bool, int]:
        """Auto-save score to user leaderboard when signed in; no-op in Guest Mode.

        Returns (saved_to_leaderboard, is_new_level_best, updated_total_score).
        """
        if self.current_user is None or self.account_repo is None:
            return (False, False, 0)

        updated, is_new_best = self.account_repo.record_level_score(
            self.current_user.username,
            level_id,
            max(0, int(level_score)),
        )
        self.current_user = updated
        if persist_mode_board:
            self.highscore_repo.record_score(
                mode_id=mode_id,
                level_id=level_id,
                score=max(0, int(level_score)),
                clear_time=clear_time,
                enemies_defeated=enemies_defeated,
                medal=medal,
                player_name=updated.username,
            )
        return (True, is_new_best, updated.total_score)

    def show_toast(self, message: str, duration: float = 3.0) -> None:
        self.toast_message = message
        self.toast_timer = duration

    def update_toast(self, dt: float) -> None:
        if self.toast_timer > 0.0:
            self.toast_timer = max(0.0, self.toast_timer - dt)
            if self.toast_timer == 0.0:
                self.toast_message = ""

    def render_toast(self, surface: pygame.Surface) -> None:
        if not self.toast_message:
            return
        font = pygame.font.SysFont("monospace", 16, bold=True)
        txt = font.render(self.toast_message, True, (255, 255, 255))
        pad = 12
        box_w = txt.get_width() + pad * 2
        box_h = txt.get_height() + pad
        x = (surface.get_width() - box_w) // 2
        y = surface.get_height() - box_h - 18
        pygame.draw.rect(surface, (180, 42, 42), (x, y, box_w, box_h), border_radius=6)
        pygame.draw.rect(
            surface, (255, 210, 120), (x, y, box_w, box_h), 2, border_radius=6
        )
        surface.blit(txt, (x + pad, y + pad // 2))

    def try_save_slot(self, slot: int = 1) -> bool:
        try:
            self.session.save_to_slot(slot)
            self.show_toast(f"Game saved to slot {slot}")
            return True
        except SaveCorruptedError as exc:
            self.show_toast(f"Save failed: {exc}")
            return False

    def try_load_slot(self, slot: int = 1) -> bool:
        try:
            self.hud_view.reset_pools()
            self.session.load_from_slot(slot)
            self.session.player_label = (
                self.current_username if not self.is_guest else "GUEST"
            )
            self.hud_view.attach(self.session)
            self.show_toast(f"Loaded slot {slot}")
            return True
        except (SaveCorruptedError, SaveVersionMismatchError) as exc:
            self.show_toast(f"Load failed: {exc}")
            return False

    def set_state(self, new_state: UIScreenState) -> None:
        if self.active_state is not None:
            self.active_state.on_exit(self)
        self.active_state = new_state
        new_state.on_enter(self)


class UIScreenState(ABC):
    """Abstract UI Screen State."""

    def on_enter(self, ctx: AppContext) -> None:
        return

    def on_exit(self, ctx: AppContext) -> None:
        return

    @abstractmethod
    def handle_event(self, ctx: AppContext, event: pygame.event.Event) -> None:
        """Process a Pygame input event."""

    @abstractmethod
    def update(self, ctx: AppContext, dt: float) -> None:
        """Update screen or simulation logic."""

    @abstractmethod
    def render(self, ctx: AppContext, surface: pygame.Surface) -> None:
        """Draw screen contents onto the target Pygame surface."""
