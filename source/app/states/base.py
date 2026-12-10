"""Base UI Screen State and shared AppContext."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pygame

from source.app.pygame_input import PygameInputProvider
from source.app.views.sprites import SpriteLibrary
from source.app.views.world_views import EnemyView, HudView, LevelView, PlayerView
from source.core.exceptions import SaveCorruptedError, SaveVersionMismatchError
from source.core.level import LevelSummary, ModeConfig
from source.core.rules.session import GameSession
from source.infra.highscore_repository import HighScoreRepository
from source.infra.settings_repository import GameSettings, SettingsRepository

if TYPE_CHECKING:
    pass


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
    active_state: UIScreenState | None = None
    running: bool = True
    toast_message: str = ""
    toast_timer: float = 0.0
    levels_cache: list[LevelSummary] = field(default_factory=list)
    modes_cache: list[ModeConfig] = field(default_factory=list)
    current_mode_id: str = "campaign"
    current_level_index: int = 0
    boss_rush_stage: int = 0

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
