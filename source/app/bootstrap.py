"""SOLE Composition Root wiring infra, core, and Pygame app adapters."""

from __future__ import annotations

import pygame

from source.app.audio import PygameAudioService
from source.app.pool import BrickPiece, FireBallEffect, GenericPool, ScorePopUp
from source.app.pygame_input import PygameInputProvider
from source.app.states.base import AppContext
from source.app.states.screens import PlayingState, TitleMenuState
from source.app.views.sprites import SpriteLibrary
from source.app.views.world_views import EnemyView, HudView, LevelView, PlayerView
from source.core.rules.session import GameSession
from source.infra.account_repository import JsonAccountRepository
from source.infra.highscore_repository import HighScoreRepository
from source.infra.json_save_storage import JsonSaveStorage
from source.infra.level_loader import JsonLevelLoader
from source.infra.settings_repository import SettingsRepository


class GameApp:
    """Runnable application controller built by the Composition Root."""

    def __init__(self, ctx: AppContext) -> None:
        self.ctx = ctx
        self.clock = pygame.time.Clock()

    def step(self, dt: float) -> None:
        """Advance one frame (used both by main loop and headless smoke tests)."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.ctx.running = False
                return
            if self.ctx.active_state is not None:
                self.ctx.active_state.handle_event(self.ctx, event)

        if self.ctx.active_state is not None:
            self.ctx.active_state.update(self.ctx, dt)
        self.ctx.update_toast(dt)
        if self.ctx.active_state is not None:
            self.ctx.active_state.render(self.ctx, self.ctx.screen)
        self.ctx.render_toast(self.ctx.screen)
        pygame.display.flip()

    def run_loop(self, max_frames: int | None = None) -> int:
        frames = 0
        fixed_dt = 1.0 / 60.0
        while self.ctx.running:
            self.clock.tick(60)
            self.step(fixed_dt)
            frames += 1
            if max_frames is not None and frames >= max_frames:
                break
        pygame.quit()
        return frames


def create_app(start_playing: bool = False) -> GameApp:
    """Compose all dependencies and return a ready GameApp."""
    pygame.init()

    settings_repo = SettingsRepository()
    settings = settings_repo.load()
    flags = pygame.FULLSCREEN if settings.fullscreen else 0
    screen = pygame.display.set_mode((800, 480), flags)
    pygame.display.set_caption("Super Mario Bros. - Clean Architecture")

    input_provider = PygameInputProvider()
    save_storage = JsonSaveStorage()
    level_loader = JsonLevelLoader()
    audio_service = PygameAudioService(
        music_volume=settings.musicVolume,
        sfx_volume=settings.sfxVolume,
    )
    highscore_repo = HighScoreRepository()
    account_repo = JsonAccountRepository()

    score_pool: GenericPool[ScorePopUp] = GenericPool(
        ScorePopUp, reset_fn=lambda p: p.reset(), warm_up_count=32
    )
    brick_pool: GenericPool[BrickPiece] = GenericPool(
        BrickPiece, reset_fn=lambda p: p.reset(), warm_up_count=32
    )
    spark_pool: GenericPool[FireBallEffect] = GenericPool(
        FireBallEffect, reset_fn=lambda p: p.reset(), warm_up_count=32
    )

    sprites = SpriteLibrary()
    hud_view = HudView(
        score_pool=score_pool,
        brick_pool=brick_pool,
        spark_pool=spark_pool,
        sprites=sprites,
    )
    session = GameSession(
        input_provider=input_provider,
        save_storage=save_storage,
        level_loader=level_loader,
        audio_service=audio_service,
        observers=[hud_view],
    )
    hud_view.attach(session)

    ctx = AppContext(
        session=session,
        input_provider=input_provider,
        highscore_repo=highscore_repo,
        settings_repo=settings_repo,
        settings=settings,
        sprites=sprites,
        level_view=LevelView(sprites),
        player_view=PlayerView(sprites),
        enemy_view=EnemyView(sprites),
        hud_view=hud_view,
        screen=screen,
        account_repo=account_repo,
        levels_cache=level_loader.list_levels(),
        modes_cache=level_loader.load_modes(),
    )
    ctx.set_state(PlayingState() if start_playing else TitleMenuState())
    return GameApp(ctx)


def run() -> None:
    """Entry point invoked by main.py."""
    app = create_app(start_playing=False)
    app.run_loop()
