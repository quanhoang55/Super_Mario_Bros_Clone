"""Concrete UI Screen States for menus, gameplay, pause, settings, scores, and outcomes."""

from __future__ import annotations

import pygame

from source.app.states.base import AppContext, UIScreenState
from source.app.views.sprites import SpriteLibrary
from source.app.views.world_views import render_world
from source.core.entities.base import GameState


def _draw_shadow_text(
    surface: pygame.Surface,
    font: pygame.font.Font,
    text: str,
    color: tuple[int, int, int],
    pos: tuple[int, int],
    shadow: tuple[int, int, int] = (12, 12, 20),
) -> pygame.Surface:
    sh = font.render(text, True, shadow)
    fg = font.render(text, True, color)
    surface.blit(sh, (pos[0] + 2, pos[1] + 2))
    surface.blit(fg, pos)
    return fg


def _draw_scenic_overworld(surface: pygame.Surface, sprites: SpriteLibrary) -> None:
    w, h = surface.get_size()
    surface.fill((107, 140, 255))

    cloud_w = sprites.get_scenery("cloud_wide", scale=2)
    cloud_s = sprites.get_scenery("cloud_small", scale=2)
    if cloud_s is not None:
        surface.blit(cloud_s, (56, 56))
        surface.blit(cloud_s, (650, 74))
    if cloud_w is not None:
        surface.blit(cloud_w, (520, 38))

    ground_top = h - 64
    hill_big = sprites.get_scenery("hill_big", scale=2)
    hill_small = sprites.get_scenery("hill_small", scale=2)
    bush_wide = sprites.get_scenery("bush_wide", scale=2)
    castle = sprites.get_scenery("castle", scale=2)
    if hill_big is not None:
        surface.blit(hill_big, (18, ground_top - hill_big.get_height()))
    if hill_small is not None:
        surface.blit(hill_small, (560, ground_top - hill_small.get_height()))
    if bush_wide is not None:
        surface.blit(bush_wide, (190, ground_top - bush_wide.get_height()))
    if castle is not None:
        surface.blit(
            castle, (w - castle.get_width() - 28, ground_top - castle.get_height())
        )

    ground_tile = sprites.get_tile_surface("GROUND", "overworld", 0, 32)
    for gx in range(0, w, 32):
        for gy in (ground_top, ground_top + 32):
            if ground_tile is not None:
                surface.blit(ground_tile, (gx, gy))
            else:
                pygame.draw.rect(surface, (168, 92, 42), (gx, gy, 32, 32))

    # Decorative showcase actors standing on title horizon
    t_sec = pygame.time.get_ticks() / 1000.0
    mario = sprites.get_player_frame("BIG", "idle", 0, 30, 48)
    surface.blit(mario, (78, ground_top - 48))

    q_frame = int(t_sec * 6.0) % 4
    q_tile = sprites.get_tile_surface("QUESTION", "overworld", q_frame, 32)
    if q_tile is not None:
        surface.blit(q_tile, (128, ground_top - 128))
    brick_tile = sprites.get_tile_surface("BRICK", "overworld", 0, 32)
    if brick_tile is not None:
        surface.blit(brick_tile, (96, ground_top - 128))
        surface.blit(brick_tile, (160, ground_top - 128))

    goomba = sprites.get_enemy_frame(
        "goomba", "PATROL", int(t_sec * 5.0) % 2, "overworld", 30, 30
    )
    surface.blit(goomba, (630, ground_top - 30))


def _draw_arcade_backdrop(surface: pygame.Surface, sprites: SpriteLibrary) -> None:
    w, h = surface.get_size()
    surface.fill((16, 20, 36))
    ground_tile = sprites.get_tile_surface("GROUND", "underground", 0, 32)
    brick_tile = sprites.get_tile_surface("BRICK", "underground", 0, 32)
    for gx in range(0, w, 32):
        if brick_tile is not None:
            surface.blit(brick_tile, (gx, 0))
        if ground_tile is not None:
            surface.blit(ground_tile, (gx, h - 32))


def _draw_panel(
    surface: pygame.Surface,
    rect: pygame.Rect,
    bg_alpha: int = 210,
    border_col: tuple[int, int, int] = (242, 198, 72),
) -> None:
    panel = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
    panel.fill((14, 18, 32, bg_alpha))
    surface.blit(panel, rect.topleft)
    pygame.draw.rect(surface, (8, 10, 18), rect.inflate(4, 4), 2, border_radius=6)
    pygame.draw.rect(surface, border_col, rect, 2, border_radius=6)


def _draw_menu_list(
    surface: pygame.Surface,
    sprites: SpriteLibrary,
    title: str,
    options: list[str],
    selected: int,
    subtitle: str = "",
    compact: bool = False,
    accent: tuple[int, int, int] = (255, 215, 70),
) -> None:
    _draw_arcade_backdrop(surface, sprites)
    w, h = surface.get_size()
    title_font = pygame.font.SysFont("monospace", 28, bold=True)
    sub_font = pygame.font.SysFont("monospace", 15, bold=True)
    opt_font = pygame.font.SysFont("monospace", 19 if compact else 21, bold=True)

    panel = pygame.Rect(68, 48, w - 136, h - 96)
    _draw_panel(surface, panel, border_col=accent)

    t_surf = title_font.render(title, True, accent)
    _draw_shadow_text(
        surface, title_font, title, accent, ((w - t_surf.get_width()) // 2, 68)
    )

    if subtitle:
        s_surf = sub_font.render(subtitle, True, (185, 208, 240))
        _draw_shadow_text(
            surface,
            sub_font,
            subtitle,
            (185, 208, 240),
            ((w - s_surf.get_width()) // 2, 108),
        )

    step = 32 if compact else 40
    start_y = 148 if subtitle else 128
    cursor = sprites.get_cursor_icon(18)

    for idx, label in enumerate(options):
        is_sel = idx == selected
        color = (255, 244, 128) if is_sel else (218, 226, 242)
        surf = opt_font.render(label, True, color)
        lx = (w - surf.get_width()) // 2
        ly = start_y + idx * step
        if is_sel:
            hl = pygame.Surface((panel.width - 64, step - 4), pygame.SRCALPHA)
            hl.fill((255, 225, 95, 36))
            surface.blit(hl, (panel.x + 32, ly - 2))
            if cursor is not None:
                surface.blit(
                    cursor,
                    (lx - 28, ly + (surf.get_height() - cursor.get_height()) // 2),
                )
        _draw_shadow_text(surface, opt_font, label, color, (lx, ly))


def _start_game(
    ctx: AppContext,
    level_id: str,
    mode_id: str,
    boss_rush_stage: int = 0,
    preserve_player_stats: bool = False,
) -> None:
    ctx.hud_view.reset_pools()
    ctx.current_mode_id = mode_id
    ctx.boss_rush_stage = boss_rush_stage
    ctx.session.start_level(
        level_id=level_id,
        mode_id=mode_id,
        boss_rush_stage=boss_rush_stage,
        preserve_player_stats=preserve_player_stats,
    )
    ctx.hud_view.attach(ctx.session)
    ctx.set_state(PlayingState())


class TitleMenuState(UIScreenState):
    """Main title menu screen featuring authentic SMB brick logo plaque and scenic Overworld."""

    def __init__(self) -> None:
        self.selected = 0
        self.options = [
            "Start Campaign (1-1)",
            "Level & Mode Select",
            "Load Saved Game",
            "High Scores",
            "Settings",
            "Quit",
        ]

    def handle_event(self, ctx: AppContext, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if event.key in (pygame.K_UP, pygame.K_w):
            self.selected = (self.selected - 1) % len(self.options)
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self.selected = (self.selected + 1) % len(self.options)
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            if self.selected == 0:
                ctx.current_level_index = 0
                _start_game(ctx, "level_1", "campaign")
            elif self.selected == 1:
                ctx.set_state(LevelSelectState())
            elif self.selected == 2:
                if ctx.try_load_slot(1):
                    ctx.set_state(PlayingState())
            elif self.selected == 3:
                ctx.set_state(HighScoreState())
            elif self.selected == 4:
                ctx.set_state(SettingsState(return_to_pause=False))
            elif self.selected == 5:
                ctx.running = False

    def update(self, ctx: AppContext, dt: float) -> None:
        return

    def render(self, ctx: AppContext, surface: pygame.Surface) -> None:
        _draw_scenic_overworld(surface, ctx.sprites)
        w, h = surface.get_size()

        logo = ctx.sprites.get_title_logo(340)
        if logo is not None:
            lx = (w - logo.get_width()) // 2
            ly = 22
            shadow = pygame.Surface(
                (logo.get_width(), logo.get_height()), pygame.SRCALPHA
            )
            shadow.fill((0, 0, 0, 90))
            surface.blit(shadow, (lx + 5, ly + 5))
            surface.blit(logo, (lx, ly))
            menu_top = ly + logo.get_height() + 14
        else:
            title_font = pygame.font.SysFont("monospace", 34, bold=True)
            t_surf = title_font.render("SUPER MARIO BROS.", True, (255, 220, 75))
            _draw_shadow_text(
                surface,
                title_font,
                "SUPER MARIO BROS.",
                (255, 220, 75),
                ((w - t_surf.get_width()) // 2, 48),
            )
            menu_top = 132

        panel_h = len(self.options) * 30 + 22
        panel = pygame.Rect(w // 2 - 175, menu_top, 350, panel_h)
        _draw_panel(surface, panel, bg_alpha=205, border_col=(246, 200, 78))

        opt_font = pygame.font.SysFont("monospace", 18, bold=True)
        cursor = ctx.sprites.get_cursor_icon(18)

        for idx, label in enumerate(self.options):
            is_sel = idx == self.selected
            col = (255, 245, 130) if is_sel else (232, 238, 250)
            ly = panel.y + 12 + idx * 30
            if is_sel:
                hl = pygame.Surface((panel.width - 24, 26), pygame.SRCALPHA)
                hl.fill((255, 220, 90, 42))
                surface.blit(hl, (panel.x + 12, ly - 2))
                if cursor is not None:
                    surface.blit(cursor, (panel.x + 26, ly + 2))
            _draw_shadow_text(surface, opt_font, label, col, (panel.x + 56, ly))

        footer = pygame.Surface((w, 26), pygame.SRCALPHA)
        footer.fill((10, 12, 22, 205))
        surface.blit(footer, (0, h - 26))
        sub_font = pygame.font.SysFont("monospace", 13, bold=True)
        hint = "Arrows/WASD: Move  |  Space/W/Up: Jump  |  X: Fire/Ice  |  ESC: Pause"
        h_surf = sub_font.render(hint, True, (255, 245, 200))
        _draw_shadow_text(
            surface,
            sub_font,
            hint,
            (255, 245, 200),
            ((w - h_surf.get_width()) // 2, h - 21),
        )


class LevelSelectState(UIScreenState):
    """Dynamically populated from levels/*.json and modes.json with smooth viewport scroll."""

    MAX_VISIBLE = 8

    def __init__(self) -> None:
        self.selected = 0
        self.scroll_offset = 0

    def _build_entries(self, ctx: AppContext) -> list[tuple[str, str, str]]:
        entries: list[tuple[str, str, str]] = []
        for lv in ctx.levels_cache:
            entries.append((f"Campaign: {lv.name}", lv.level_id, "campaign"))
        for mode in ctx.modes_cache:
            if mode.mode_id != "campaign" and mode.level_ids:
                for lid in mode.level_ids:
                    entries.append((f"{mode.name}: {lid}", lid, mode.mode_id))
        entries.append(("Back to Menu", "__back__", ""))
        return entries

    def _sync_scroll(self, total: int) -> None:
        if self.selected < self.scroll_offset:
            self.scroll_offset = self.selected
        elif self.selected >= self.scroll_offset + self.MAX_VISIBLE:
            self.scroll_offset = self.selected - self.MAX_VISIBLE + 1
        max_offset = max(0, total - self.MAX_VISIBLE)
        self.scroll_offset = max(0, min(self.scroll_offset, max_offset))

    def handle_event(self, ctx: AppContext, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        entries = self._build_entries(ctx)
        if event.key in (pygame.K_UP, pygame.K_w):
            self.selected = (self.selected - 1) % len(entries)
            self._sync_scroll(len(entries))
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self.selected = (self.selected + 1) % len(entries)
            self._sync_scroll(len(entries))
        elif event.key == pygame.K_ESCAPE:
            ctx.set_state(TitleMenuState())
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            _, lid, mid = entries[self.selected]
            if lid == "__back__":
                ctx.set_state(TitleMenuState())
            else:
                _start_game(ctx, lid, mid)

    def update(self, ctx: AppContext, dt: float) -> None:
        return

    def render(self, ctx: AppContext, surface: pygame.Surface) -> None:
        entries = self._build_entries(ctx)
        self._sync_scroll(len(entries))
        visible = entries[self.scroll_offset : self.scroll_offset + self.MAX_VISIBLE]
        local_sel = self.selected - self.scroll_offset
        subtitle = "Choose a stage or challenge mode"
        if len(entries) > self.MAX_VISIBLE:
            subtitle = (
                f"Stages {self.scroll_offset + 1}-"
                f"{min(len(entries), self.scroll_offset + self.MAX_VISIBLE)} of {len(entries)}"
                "  |  Up/Down to scroll"
            )
        _draw_menu_list(
            surface,
            ctx.sprites,
            "LEVEL & MODE SELECT",
            [label for label, _, _ in visible],
            local_sel,
            subtitle,
            compact=True,
        )


class PlayingState(UIScreenState):
    """Active gameplay state running GameSession ticks."""

    def handle_event(self, ctx: AppContext, event: pygame.event.Event) -> None:
        ctx.input_provider.notify_event(event)

    def update(self, ctx: AppContext, dt: float) -> None:
        ctx.session.tick(dt)
        ctx.hud_view.update_particles(dt)

        if ctx.session.state == GameState.PAUSED:
            ctx.set_state(PauseState())
        elif ctx.session.state == GameState.WON:
            ctx.set_state(VictoryState())
        elif ctx.session.state in (GameState.GAME_OVER, GameState.TIME_OUT):
            ctx.set_state(GameOverState())

    def render(self, ctx: AppContext, surface: pygame.Surface) -> None:
        render_world(
            surface,
            ctx.session,
            ctx.level_view,
            ctx.player_view,
            ctx.enemy_view,
            ctx.hud_view,
            ctx.sprites,
        )


class PauseState(UIScreenState):
    """In-game pause overlay supporting Resume, Save, Load, Settings, and Quit."""

    def __init__(self) -> None:
        self.selected = 0
        self.options = ["Resume", "Save Game", "Load Game", "Settings", "Quit to Menu"]

    def handle_event(self, ctx: AppContext, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if event.key in (pygame.K_ESCAPE, pygame.K_p):
            if ctx.session.state == GameState.PAUSED:
                ctx.session.toggle_pause()
            ctx.set_state(PlayingState())
            return
        if event.key in (pygame.K_UP, pygame.K_w):
            self.selected = (self.selected - 1) % len(self.options)
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self.selected = (self.selected + 1) % len(self.options)
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            self._activate_option(ctx, self.selected)

    def _activate_option(self, ctx: AppContext, index: int) -> None:
        if index == 0:
            if ctx.session.state == GameState.PAUSED:
                ctx.session.toggle_pause()
            ctx.set_state(PlayingState())
        elif index == 1:
            ctx.try_save_slot(1)
        elif index == 2:
            if ctx.try_load_slot(1):
                ctx.set_state(PlayingState())
        elif index == 3:
            ctx.set_state(SettingsState(return_to_pause=True))
        elif index == 4:
            ctx.session.audio.stop_bgm()
            ctx.hud_view.reset_pools()
            ctx.set_state(TitleMenuState())

    def update(self, ctx: AppContext, dt: float) -> None:
        return

    def render(self, ctx: AppContext, surface: pygame.Surface) -> None:
        render_world(
            surface,
            ctx.session,
            ctx.level_view,
            ctx.player_view,
            ctx.enemy_view,
            ctx.hud_view,
            ctx.sprites,
        )
        overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        overlay.fill((8, 10, 20, 155))
        surface.blit(overlay, (0, 0))

        w = surface.get_width()
        panel = pygame.Rect(w // 2 - 190, 90, 380, 300)
        _draw_panel(surface, panel, bg_alpha=225)

        title_font = pygame.font.SysFont("monospace", 28, bold=True)
        opt_font = pygame.font.SysFont("monospace", 21, bold=True)
        t_surf = title_font.render("PAUSED", True, (255, 220, 80))
        _draw_shadow_text(
            surface,
            title_font,
            "PAUSED",
            (255, 220, 80),
            ((w - t_surf.get_width()) // 2, 110),
        )

        cursor = ctx.sprites.get_cursor_icon(18)
        for idx, label in enumerate(self.options):
            is_sel = idx == self.selected
            col = (255, 245, 130) if is_sel else (225, 232, 245)
            surf = opt_font.render(label, True, col)
            lx = (w - surf.get_width()) // 2
            ly = 168 + idx * 40
            if is_sel and cursor is not None:
                surface.blit(cursor, (lx - 28, ly + 4))
            _draw_shadow_text(surface, opt_font, label, col, (lx, ly))


class SettingsState(UIScreenState):
    """Audio volume and fullscreen configuration screen."""

    def __init__(self, return_to_pause: bool = False) -> None:
        self.return_to_pause = return_to_pause
        self.selected = 0

    def handle_event(self, ctx: AppContext, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if event.key in (pygame.K_UP, pygame.K_w):
            self.selected = (self.selected - 1) % 4
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self.selected = (self.selected + 1) % 4
        elif event.key in (pygame.K_LEFT, pygame.K_a):
            self._adjust(ctx, -0.1)
        elif event.key in (pygame.K_RIGHT, pygame.K_d):
            self._adjust(ctx, 0.1)
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            if self.selected == 2:
                ctx.settings.fullscreen = not ctx.settings.fullscreen
                ctx.settings_repo.save(ctx.settings)
            elif self.selected == 3:
                self._go_back(ctx)
        elif event.key == pygame.K_ESCAPE:
            self._go_back(ctx)

    def _adjust(self, ctx: AppContext, delta: float) -> None:
        if self.selected == 0:
            vol = max(0.0, min(1.0, round(ctx.settings.musicVolume + delta, 2)))
            ctx.settings.musicVolume = vol
            ctx.session.audio.set_music_volume(vol)
            ctx.settings_repo.save(ctx.settings)
        elif self.selected == 1:
            vol = max(0.0, min(1.0, round(ctx.settings.sfxVolume + delta, 2)))
            ctx.settings.sfxVolume = vol
            ctx.session.audio.set_sfx_volume(vol)
            ctx.settings_repo.save(ctx.settings)

    def _go_back(self, ctx: AppContext) -> None:
        if self.return_to_pause:
            ctx.set_state(PauseState())
        else:
            ctx.set_state(TitleMenuState())

    def update(self, ctx: AppContext, dt: float) -> None:
        return

    def render(self, ctx: AppContext, surface: pygame.Surface) -> None:
        options = [
            f"Music Volume: {int(ctx.settings.musicVolume * 100)}%",
            f"SFX Volume:   {int(ctx.settings.sfxVolume * 100)}%",
            f"Fullscreen:   {'ON' if ctx.settings.fullscreen else 'OFF'}",
            "Back",
        ]
        _draw_menu_list(
            surface,
            ctx.sprites,
            "SETTINGS",
            options,
            self.selected,
            "Left/Right: Adjust Volume  |  Enter: Toggle/Confirm",
        )


class HighScoreState(UIScreenState):
    """Top-10 HighScore leaderboard per game mode."""

    _MEDAL_COLORS = {
        "GOLD": (255, 215, 64),
        "SILVER": (210, 222, 235),
        "BRONZE": (218, 138, 72),
    }

    def __init__(self) -> None:
        self.mode_idx = 0
        self.modes = ["campaign", "boss_rush", "time_attack"]

    def handle_event(self, ctx: AppContext, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if event.key in (pygame.K_LEFT, pygame.K_a):
            self.mode_idx = (self.mode_idx - 1) % len(self.modes)
        elif event.key in (pygame.K_RIGHT, pygame.K_d):
            self.mode_idx = (self.mode_idx + 1) % len(self.modes)
        elif event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE):
            ctx.set_state(TitleMenuState())

    def update(self, ctx: AppContext, dt: float) -> None:
        return

    def render(self, ctx: AppContext, surface: pygame.Surface) -> None:
        _draw_arcade_backdrop(surface, ctx.sprites)
        w, h = surface.get_size()
        panel = pygame.Rect(48, 42, w - 96, h - 84)
        _draw_panel(surface, panel)

        title_font = pygame.font.SysFont("monospace", 26, bold=True)
        row_font = pygame.font.SysFont("monospace", 15, bold=True)
        mode = self.modes[self.mode_idx]
        heading = f"HIGH SCORES [{mode.upper()}]"
        t_surf = title_font.render(heading, True, (255, 215, 70))
        _draw_shadow_text(
            surface,
            title_font,
            heading,
            (255, 215, 70),
            ((w - t_surf.get_width()) // 2, 58),
        )

        sub_txt = "Left/Right: Switch Mode   |   ESC/Enter: Back"
        sub = row_font.render(sub_txt, True, (180, 200, 230))
        _draw_shadow_text(
            surface,
            row_font,
            sub_txt,
            (180, 200, 230),
            ((w - sub.get_width()) // 2, 92),
        )

        entries = ctx.highscore_repo.get_top_scores(mode)
        if not entries:
            msg = "No records yet. Clear a stage to post a score!"
            empty = row_font.render(msg, True, (220, 225, 238))
            _draw_shadow_text(
                surface,
                row_font,
                msg,
                (220, 225, 238),
                ((w - empty.get_width()) // 2, 200),
            )
            return

        for idx, entry in enumerate(entries[:10]):
            line = (
                f"{idx + 1:2d}. {entry.score:07d}  {entry.level_id:<13} "
                f"{entry.clear_time:5.1f}s  MEDAL:{entry.medal:<6} KOs:{entry.enemies_defeated}"
            )
            row_col = self._MEDAL_COLORS.get(entry.medal, (238, 240, 250))
            _draw_shadow_text(surface, row_font, line, row_col, (76, 128 + idx * 28))


class GameOverState(UIScreenState):
    """Game Over / Time Out screen with clean Replay support."""

    def __init__(self) -> None:
        self.selected = 0
        self.options = ["Replay Level", "Back to Menu"]

    def handle_event(self, ctx: AppContext, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if event.key in (pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s):
            self.selected = (self.selected + 1) % 2
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            if self.selected == 0:
                _start_game(ctx, ctx.session.level.level_id, ctx.current_mode_id)
            else:
                ctx.session.audio.stop_bgm()
                ctx.set_state(TitleMenuState())

    def update(self, ctx: AppContext, dt: float) -> None:
        return

    def render(self, ctx: AppContext, surface: pygame.Surface) -> None:
        title = "TIME UP!" if ctx.session.state == GameState.TIME_OUT else "GAME OVER"
        _draw_menu_list(
            surface,
            ctx.sprites,
            title,
            self.options,
            self.selected,
            f"Final Score: {ctx.session.player.score}",
            accent=(248, 86, 72),
        )


class VictoryState(UIScreenState):
    """Victory screen recording Top-10 HighScore, Time Attack medals, and Boss Rush stage flow."""

    def __init__(self) -> None:
        self.selected = 0
        self.medal = "NONE"
        self.options: list[str] = []

    def on_enter(self, ctx: AppContext) -> None:
        mode = next(
            (m for m in ctx.modes_cache if m.mode_id == ctx.current_mode_id), None
        )
        elapsed = ctx.session.elapsed_time
        self.medal = "NONE"
        if mode is not None and mode.medal_thresholds:
            if elapsed <= mode.medal_thresholds.get("GOLD", 0.0):
                self.medal = "GOLD"
            elif elapsed <= mode.medal_thresholds.get("SILVER", 0.0):
                self.medal = "SILVER"
            elif elapsed <= mode.medal_thresholds.get("BRONZE", 0.0):
                self.medal = "BRONZE"

        ctx.highscore_repo.record_score(
            mode_id=ctx.current_mode_id,
            level_id=ctx.session.level.level_id,
            score=ctx.session.player.score,
            clear_time=elapsed,
            enemies_defeated=ctx.session.enemies_defeated,
            medal=self.medal,
        )

        self.options = []
        if self._has_next_stage(ctx, mode):
            self.options.append("Next Stage")
        self.options.extend(["Replay Stage", "High Scores", "Back to Menu"])

    def _has_next_stage(self, ctx: AppContext, mode: object) -> bool:
        if ctx.current_mode_id == "boss_rush":
            max_stages = getattr(mode, "boss_rush_stages", 4)
            return ctx.boss_rush_stage + 1 < max_stages
        if mode is not None:
            level_ids = getattr(mode, "level_ids", [])
            curr = ctx.session.level.level_id
            if curr in level_ids:
                return level_ids.index(curr) + 1 < len(level_ids)
        return False

    def handle_event(self, ctx: AppContext, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if event.key in (pygame.K_UP, pygame.K_w):
            self.selected = (self.selected - 1) % len(self.options)
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self.selected = (self.selected + 1) % len(self.options)
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            choice = self.options[self.selected]
            if choice == "Next Stage":
                if ctx.current_mode_id == "boss_rush":
                    mode = next(
                        (m for m in ctx.modes_cache if m.mode_id == "boss_rush"), None
                    )
                    boss_levels = (
                        mode.level_ids
                        if mode is not None and mode.level_ids
                        else ["level_5_boss"]
                    )
                    next_stage = ctx.boss_rush_stage + 1
                    _start_game(
                        ctx,
                        boss_levels[next_stage % len(boss_levels)],
                        "boss_rush",
                        boss_rush_stage=next_stage,
                        preserve_player_stats=True,
                    )
                else:
                    mode = next(
                        (
                            m
                            for m in ctx.modes_cache
                            if m.mode_id == ctx.current_mode_id
                        ),
                        None,
                    )
                    if mode is not None:
                        idx = mode.level_ids.index(ctx.session.level.level_id)
                        _start_game(
                            ctx,
                            mode.level_ids[idx + 1],
                            ctx.current_mode_id,
                            preserve_player_stats=True,
                        )
            elif choice == "Replay Stage":
                _start_game(ctx, ctx.session.level.level_id, ctx.current_mode_id)
            elif choice == "High Scores":
                ctx.set_state(HighScoreState())
            else:
                ctx.session.audio.stop_bgm()
                ctx.set_state(TitleMenuState())

    def update(self, ctx: AppContext, dt: float) -> None:
        return

    def render(self, ctx: AppContext, surface: pygame.Surface) -> None:
        subtitle = f"Score: {ctx.session.player.score}  |  Time: {ctx.session.elapsed_time:.1f}s"
        if self.medal != "NONE":
            subtitle += f"  |  Medal: {self.medal}"
        _draw_menu_list(
            surface,
            ctx.sprites,
            "STAGE CLEAR!",
            self.options,
            self.selected,
            subtitle,
            accent=(84, 232, 130),
        )
