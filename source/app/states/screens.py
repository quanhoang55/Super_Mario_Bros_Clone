"""Concrete UI Screen States for menus, auth, leaderboard, gameplay, pause, settings, outcomes."""

from __future__ import annotations

import pygame

from source.app.states.base import AppContext, UIScreenState
from source.app.views.sprites import SpriteLibrary
from source.app.views.world_views import render_world
from source.core.entities.base import GameState
from source.core.exceptions import AuthenticationError


def _short_level_label(level_id: str) -> str:
    stage_num = (
        level_id.replace("level_", "").replace("_final_boss", "").replace("_boss", "")
    )
    return f"1-{stage_num}" if stage_num.isdigit() else level_id.upper()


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
    list_x = panel.x + 78
    cursor_x = panel.x + 50

    for idx, label in enumerate(options):
        is_sel = idx == selected
        color = (255, 244, 128) if is_sel else (218, 226, 242)
        surf = opt_font.render(label, True, color)
        ly = start_y + idx * step
        if is_sel:
            hl = pygame.Surface((panel.width - 72, step - 4), pygame.SRCALPHA)
            hl.fill((255, 225, 95, 36))
            surface.blit(hl, (panel.x + 36, ly - 2))
            if cursor is not None:
                surface.blit(
                    cursor,
                    (cursor_x, ly + (surf.get_height() - cursor.get_height()) // 2),
                )
        _draw_shadow_text(surface, opt_font, label, color, (list_x, ly))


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
    ctx.session.player_label = ctx.current_username if not ctx.is_guest else "GUEST"
    ctx.session.start_level(
        level_id=level_id,
        mode_id=mode_id,
        boss_rush_stage=boss_rush_stage,
        preserve_player_stats=preserve_player_stats,
    )
    ctx.hud_view.attach(ctx.session)
    ctx.set_state(PlayingState())


class TitleMenuState(UIScreenState):
    """Main title menu with Sign In/Sign Up, Guest Mode banner, and Leaderboard access."""

    def __init__(self) -> None:
        self.selected = 0

    def _get_options(self, ctx: AppContext) -> list[str]:
        if ctx.is_guest:
            return [
                "Start Campaign (1-1)",
                "Level & Mode Select",
                "Load Saved Game",
                "Sign In / Sign Up",
                "Leaderboard",
                "Settings",
                "Quit",
            ]
        return [
            "Start Campaign (1-1)",
            "Level & Mode Select",
            "Load Saved Game",
            "Leaderboard",
            f"Sign Out ({ctx.current_username})",
            "Settings",
            "Quit",
        ]

    def handle_event(self, ctx: AppContext, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        options = self._get_options(ctx)
        self.selected %= len(options)
        if event.key in (pygame.K_UP, pygame.K_w):
            self.selected = (self.selected - 1) % len(options)
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self.selected = (self.selected + 1) % len(options)
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            choice = options[self.selected]
            if choice == "Start Campaign (1-1)":
                ctx.current_level_index = 0
                _start_game(ctx, "level_1", "campaign")
            elif choice == "Level & Mode Select":
                ctx.set_state(LevelSelectState())
            elif choice == "Load Saved Game":
                if ctx.try_load_slot(1):
                    ctx.set_state(PlayingState())
            elif choice == "Sign In / Sign Up":
                ctx.set_state(AuthState())
            elif choice == "Leaderboard":
                ctx.set_state(LeaderboardState())
            elif choice.startswith("Sign Out"):
                ctx.sign_out()
                self.selected = 3
            elif choice == "Settings":
                ctx.set_state(SettingsState(return_to_pause=False))
            elif choice == "Quit":
                ctx.running = False

    def update(self, ctx: AppContext, dt: float) -> None:
        return

    def render(self, ctx: AppContext, surface: pygame.Surface) -> None:
        _draw_scenic_overworld(surface, ctx.sprites)
        w, h = surface.get_size()

        logo = ctx.sprites.get_title_logo(280)
        if logo is not None:
            lx = (w - logo.get_width()) // 2
            ly = 12
            shadow = pygame.Surface(
                (logo.get_width(), logo.get_height()), pygame.SRCALPHA
            )
            shadow.fill((0, 0, 0, 90))
            surface.blit(shadow, (lx + 5, ly + 5))
            surface.blit(logo, (lx, ly))
            banner_y = ly + logo.get_height() + 8
        else:
            title_font = pygame.font.SysFont("monospace", 32, bold=True)
            t_surf = title_font.render("SUPER MARIO BROS.", True, (255, 220, 75))
            _draw_shadow_text(
                surface,
                title_font,
                "SUPER MARIO BROS.",
                (255, 220, 75),
                ((w - t_surf.get_width()) // 2, 34),
            )
            banner_y = 92

        # Account / Guest Mode status banner
        banner_rect = pygame.Rect(w // 2 - 265, banner_y, 530, 28)
        if ctx.is_guest:
            banner_border = (242, 166, 72)
            banner_col = (255, 214, 148)
            banner_text = "GUEST MODE  |  Sign In to save high scores to Leaderboard"
        else:
            banner_border = (86, 226, 138)
            banner_col = (146, 255, 186)
            banner_text = f"PLAYER: {ctx.current_username}  |  TOTAL HIGH SCORE: {ctx.current_total_score}"
        _draw_panel(surface, banner_rect, bg_alpha=215, border_col=banner_border)
        banner_font = pygame.font.SysFont("monospace", 13, bold=True)
        b_surf = banner_font.render(banner_text, True, banner_col)
        _draw_shadow_text(
            surface,
            banner_font,
            banner_text,
            banner_col,
            ((w - b_surf.get_width()) // 2, banner_rect.y + 6),
        )

        options = self._get_options(ctx)
        self.selected %= len(options)
        menu_top = banner_rect.bottom + 8
        panel_h = len(options) * 28 + 18
        panel = pygame.Rect(w // 2 - 190, menu_top, 380, panel_h)
        _draw_panel(surface, panel, bg_alpha=205, border_col=(246, 200, 78))

        opt_font = pygame.font.SysFont("monospace", 17, bold=True)
        cursor = ctx.sprites.get_cursor_icon(16)

        for idx, label in enumerate(options):
            is_sel = idx == self.selected
            col = (255, 245, 130) if is_sel else (232, 238, 250)
            ly = panel.y + 10 + idx * 28
            if is_sel:
                hl = pygame.Surface((panel.width - 24, 24), pygame.SRCALPHA)
                hl.fill((255, 220, 90, 42))
                surface.blit(hl, (panel.x + 12, ly - 2))
                if cursor is not None:
                    surface.blit(cursor, (panel.x + 26, ly + 2))
            _draw_shadow_text(surface, opt_font, label, col, (panel.x + 54, ly))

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


class AuthState(UIScreenState):
    """Interactive Sign In / Sign Up / Guest Mode screen with keyboard and mouse input."""

    def __init__(self, initial_mode: str = "signin") -> None:
        self.mode: str = "signup" if initial_mode == "signup" else "signin"
        self.username: str = ""
        self.password: str = ""
        self.confirm_password: str = ""
        self.focus_idx: int = 1  # 0=Mode Tabs, 1=Username, 2=Password, ...
        self.error_message: str = ""
        self._hitboxes: list[tuple[pygame.Rect, int]] = []
        self._tab_rects: tuple[pygame.Rect, pygame.Rect] | None = None

    def _row_keys(self) -> list[str]:
        if self.mode == "signup":
            return [
                "tabs",
                "username",
                "password",
                "confirm",
                "submit",
                "guest",
                "back",
            ]
        return ["tabs", "username", "password", "submit", "guest", "back"]

    def _switch_mode(self, new_mode: str) -> None:
        if new_mode not in ("signin", "signup") or new_mode == self.mode:
            return
        self.mode = new_mode
        self.password = ""
        self.confirm_password = ""
        self.error_message = ""
        rows = self._row_keys()
        if self.focus_idx >= len(rows):
            self.focus_idx = 1

    def _submit(self, ctx: AppContext) -> None:
        self.error_message = ""
        try:
            if self.mode == "signup":
                if self.password != self.confirm_password:
                    self.error_message = "Passwords do not match."
                    return
                ctx.sign_up(self.username, self.password)
            else:
                ctx.sign_in(self.username, self.password)
            ctx.set_state(TitleMenuState())
        except AuthenticationError as exc:
            self.error_message = str(exc)

    def _activate_row(self, ctx: AppContext, row_key: str) -> None:
        rows = self._row_keys()
        if row_key == "tabs":
            self._switch_mode("signup" if self.mode == "signin" else "signin")
        elif row_key in ("username", "password"):
            self.focus_idx = min(self.focus_idx + 1, len(rows) - 1)
        elif row_key == "confirm":
            self._submit(ctx)
        elif row_key == "submit":
            self._submit(ctx)
        elif row_key == "guest":
            if not ctx.is_guest:
                ctx.sign_out()
            else:
                ctx.show_toast("Continuing in Guest Mode (scores not saved)")
            ctx.set_state(TitleMenuState())
        elif row_key == "back":
            ctx.set_state(TitleMenuState())

    def handle_event(self, ctx: AppContext, event: pygame.event.Event) -> None:
        rows = self._row_keys()
        self.focus_idx = max(0, min(self.focus_idx, len(rows) - 1))
        active_key = rows[self.focus_idx]

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            if self._tab_rects is not None:
                if self._tab_rects[0].collidepoint(pos):
                    self._switch_mode("signin")
                    self.focus_idx = 1
                    return
                if self._tab_rects[1].collidepoint(pos):
                    self._switch_mode("signup")
                    self.focus_idx = 1
                    return
            for rect, idx in self._hitboxes:
                if rect.collidepoint(pos):
                    self.focus_idx = idx
                    clicked_key = rows[idx]
                    if clicked_key in ("submit", "guest", "back"):
                        self._activate_row(ctx, clicked_key)
                    return
            return

        if event.type != pygame.KEYDOWN:
            return

        if event.key == pygame.K_ESCAPE:
            ctx.set_state(TitleMenuState())
            return
        if event.key == pygame.K_TAB:
            self._switch_mode("signup" if self.mode == "signin" else "signin")
            return
        if event.key == pygame.K_UP:
            self.focus_idx = (self.focus_idx - 1) % len(rows)
            return
        if event.key == pygame.K_DOWN:
            self.focus_idx = (self.focus_idx + 1) % len(rows)
            return
        if event.key in (pygame.K_LEFT, pygame.K_RIGHT) and active_key == "tabs":
            self._switch_mode("signup" if self.mode == "signin" else "signin")
            return
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            if active_key == "password" and self.mode == "signin":
                self._submit(ctx)
            else:
                self._activate_row(ctx, active_key)
            return

        # Text input handling only when focused on a field (never steals W/A/S/D)
        if active_key in ("username", "password", "confirm"):
            if event.key == pygame.K_BACKSPACE:
                self.error_message = ""
                if active_key == "username":
                    self.username = self.username[:-1]
                elif active_key == "password":
                    self.password = self.password[:-1]
                else:
                    self.confirm_password = self.confirm_password[:-1]
                return
            ch = getattr(event, "unicode", "")
            if len(ch) == 1 and 32 <= ord(ch) <= 126:
                self.error_message = ""
                if active_key == "username" and len(self.username) < 18 and ch != " ":
                    self.username += ch
                elif active_key == "password" and len(self.password) < 64:
                    self.password += ch
                elif active_key == "confirm" and len(self.confirm_password) < 64:
                    self.confirm_password += ch

    def update(self, ctx: AppContext, dt: float) -> None:
        return

    def render(self, ctx: AppContext, surface: pygame.Surface) -> None:
        _draw_arcade_backdrop(surface, ctx.sprites)
        w, h = surface.get_size()
        panel = pygame.Rect(108, 36, w - 216, h - 72)
        _draw_panel(surface, panel, bg_alpha=225, border_col=(246, 200, 78))

        title_font = pygame.font.SysFont("monospace", 24, bold=True)
        label_font = pygame.font.SysFont("monospace", 15, bold=True)
        input_font = pygame.font.SysFont("monospace", 17, bold=True)
        small_font = pygame.font.SysFont("monospace", 13, bold=True)

        heading = "PLAYER ACCOUNT"
        t_surf = title_font.render(heading, True, (255, 220, 75))
        _draw_shadow_text(
            surface,
            title_font,
            heading,
            (255, 220, 75),
            ((w - t_surf.get_width()) // 2, 50),
        )

        # Mode Tabs
        tab_y = 88
        tab_w = 175
        tab_gap = 18
        tabs_x = (w - (tab_w * 2 + tab_gap)) // 2
        signin_rect = pygame.Rect(tabs_x, tab_y, tab_w, 30)
        signup_rect = pygame.Rect(tabs_x + tab_w + tab_gap, tab_y, tab_w, 30)
        self._tab_rects = (signin_rect, signup_rect)

        rows = self._row_keys()
        active_key = rows[self.focus_idx]
        self._hitboxes = [(pygame.Rect(tabs_x, tab_y, tab_w * 2 + tab_gap, 30), 0)]

        for rect, mode_name, text in (
            (signin_rect, "signin", "SIGN IN"),
            (signup_rect, "signup", "SIGN UP"),
        ):
            is_active = self.mode == mode_name
            bg = (42, 68, 120) if is_active else (22, 26, 44)
            border = (
                (255, 222, 88)
                if active_key == "tabs" and is_active
                else ((118, 226, 255) if is_active else (90, 102, 132))
            )
            pygame.draw.rect(surface, bg, rect, border_radius=5)
            pygame.draw.rect(surface, border, rect, 2, border_radius=5)
            lbl = label_font.render(
                text, True, (255, 255, 255) if is_active else (170, 182, 206)
            )
            _draw_shadow_text(
                surface,
                label_font,
                text,
                (255, 255, 255) if is_active else (170, 182, 206),
                (rect.x + (rect.width - lbl.get_width()) // 2, rect.y + 6),
            )

        # Input fields
        blink = (pygame.time.get_ticks() // 450) % 2 == 0
        fields: list[tuple[str, str, str, int]] = [
            ("username", "Username:", self.username, 1),
            ("password", "Password:", "*" * len(self.password), 2),
        ]
        if self.mode == "signup":
            fields.append(("confirm", "Confirm:", "*" * len(self.confirm_password), 3))

        field_x = panel.x + 150
        field_w = panel.width - 186
        y_pos = 138
        for fkey, flabel, fval, fidx in fields:
            is_focus = active_key == fkey
            l_col = (255, 242, 128) if is_focus else (208, 218, 238)
            _draw_shadow_text(
                surface, label_font, flabel, l_col, (panel.x + 34, y_pos + 7)
            )

            box = pygame.Rect(field_x, y_pos, field_w, 32)
            self._hitboxes.append((box, fidx))
            pygame.draw.rect(surface, (10, 14, 28), box, border_radius=4)
            pygame.draw.rect(
                surface,
                (255, 220, 80) if is_focus else (95, 112, 148),
                box,
                2,
                border_radius=4,
            )
            shown = fval + ("_" if is_focus and blink else "")
            if not fval and not is_focus:
                placeholder = "3-18 chars" if fkey == "username" else "min 4 chars"
                _draw_shadow_text(
                    surface,
                    small_font,
                    placeholder,
                    (105, 118, 142),
                    (box.x + 10, box.y + 8),
                )
            else:
                _draw_shadow_text(
                    surface,
                    input_font,
                    shown[-28:],
                    (248, 250, 255),
                    (box.x + 10, box.y + 6),
                )
            y_pos += 44

        # Inline error or instruction strip
        msg_y = y_pos + 2
        if self.error_message:
            err_surf = small_font.render(self.error_message, True, (255, 118, 118))
            _draw_shadow_text(
                surface,
                small_font,
                self.error_message,
                (255, 118, 118),
                ((w - err_surf.get_width()) // 2, msg_y),
            )
        else:
            info = (
                "Signed-in players auto-save all level high scores to the Leaderboard."
            )
            inf_surf = small_font.render(info, True, (165, 210, 235))
            _draw_shadow_text(
                surface,
                small_font,
                info,
                (165, 210, 235),
                ((w - inf_surf.get_width()) // 2, msg_y),
            )

        # Action buttons
        btn_y = msg_y + 26
        submit_label = "CREATE ACCOUNT" if self.mode == "signup" else "SIGN IN"
        btn_defs = [
            ("submit", submit_label, (52, 146, 86)),
            ("guest", "Play as Guest (No Save)", (76, 84, 110)),
            ("back", "Back to Menu", (64, 52, 72)),
        ]
        for bkey, blabel, bbg in btn_defs:
            bidx = rows.index(bkey)
            is_focus = active_key == bkey
            brect = pygame.Rect((w - 290) // 2, btn_y, 290, 30)
            self._hitboxes.append((brect, bidx))
            pygame.draw.rect(
                surface, bbg if is_focus else (26, 30, 48), brect, border_radius=5
            )
            pygame.draw.rect(
                surface,
                (255, 235, 100) if is_focus else (112, 124, 156),
                brect,
                2,
                border_radius=5,
            )
            bs = label_font.render(blabel, True, (255, 255, 255))
            _draw_shadow_text(
                surface,
                label_font,
                blabel,
                (255, 248, 165) if is_focus else (220, 228, 242),
                (brect.x + (brect.width - bs.get_width()) // 2, brect.y + 6),
            )
            btn_y += 38

        hint = "Up/Down: Focus  |  TAB: Switch Sign In / Sign Up  |  Enter: Confirm  |  ESC: Back"
        hs = small_font.render(hint, True, (186, 202, 232))
        _draw_shadow_text(
            surface,
            small_font,
            hint,
            (186, 202, 232),
            ((w - hs.get_width()) // 2, panel.bottom - 24),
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
                for idx, lid in enumerate(mode.level_ids, start=1):
                    entries.append((f"{mode.name}: Level {idx}", lid, mode.mode_id))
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
            if not ctx.is_guest and ctx.session.level_score > 0:
                saved, _, total = ctx.record_current_run_to_leaderboard(
                    mode_id=ctx.current_mode_id,
                    level_id=ctx.session.level.level_id,
                    level_score=ctx.session.level_score,
                    clear_time=ctx.session.elapsed_time,
                    enemies_defeated=ctx.session.enemies_defeated,
                    persist_mode_board=False,
                )
                if saved:
                    ctx.show_toast(f"Saved progress! Total Score: {total}")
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
        panel = pygame.Rect(w // 2 - 200, 78, 400, 326)
        _draw_panel(surface, panel, bg_alpha=225)

        title_font = pygame.font.SysFont("monospace", 28, bold=True)
        sub_font = pygame.font.SysFont("monospace", 13, bold=True)
        opt_font = pygame.font.SysFont("monospace", 21, bold=True)
        t_surf = title_font.render("PAUSED", True, (255, 220, 80))
        _draw_shadow_text(
            surface,
            title_font,
            "PAUSED",
            (255, 220, 80),
            ((w - t_surf.get_width()) // 2, 94),
        )

        acct_txt = (
            "Guest Mode (scores not saved)"
            if ctx.is_guest
            else f"Signed in: {ctx.current_username}"
        )
        acct_col = (242, 186, 118) if ctx.is_guest else (130, 245, 175)
        asurf = sub_font.render(acct_txt, True, acct_col)
        _draw_shadow_text(
            surface, sub_font, acct_txt, acct_col, ((w - asurf.get_width()) // 2, 130)
        )

        cursor = ctx.sprites.get_cursor_icon(18)
        list_x = panel.x + 86
        cursor_x = panel.x + 56
        for idx, label in enumerate(self.options):
            is_sel = idx == self.selected
            col = (255, 245, 130) if is_sel else (225, 232, 245)
            ly = 166 + idx * 42
            if is_sel:
                hl = pygame.Surface((panel.width - 64, 34), pygame.SRCALPHA)
                hl.fill((255, 225, 95, 36))
                surface.blit(hl, (panel.x + 32, ly - 4))
                if cursor is not None:
                    surface.blit(cursor, (cursor_x, ly + 4))
            _draw_shadow_text(surface, opt_font, label, col, (list_x, ly))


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


class LeaderboardState(UIScreenState):
    """Global User Leaderboard (all users' summed level high scores) + per-mode Top 10."""

    _MEDAL_COLORS = {
        "GOLD": (255, 215, 64),
        "SILVER": (210, 222, 235),
        "BRONZE": (218, 138, 72),
    }
    MAX_VISIBLE_USERS = 7

    def __init__(self) -> None:
        self.tab_idx = 0
        self.tabs = ["users", "campaign", "boss_rush", "time_attack"]
        self.selected_user = 0
        self.scroll_offset = 0

    def _sync_scroll(self, total: int) -> None:
        if total <= 0:
            self.selected_user = 0
            self.scroll_offset = 0
            return
        self.selected_user = max(0, min(self.selected_user, total - 1))
        if self.selected_user < self.scroll_offset:
            self.scroll_offset = self.selected_user
        elif self.selected_user >= self.scroll_offset + self.MAX_VISIBLE_USERS:
            self.scroll_offset = self.selected_user - self.MAX_VISIBLE_USERS + 1
        max_offset = max(0, total - self.MAX_VISIBLE_USERS)
        self.scroll_offset = max(0, min(self.scroll_offset, max_offset))

    def handle_event(self, ctx: AppContext, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if event.key in (pygame.K_LEFT, pygame.K_a):
            self.tab_idx = (self.tab_idx - 1) % len(self.tabs)
        elif event.key in (pygame.K_RIGHT, pygame.K_d):
            self.tab_idx = (self.tab_idx + 1) % len(self.tabs)
        elif self.tabs[self.tab_idx] == "users" and event.key in (
            pygame.K_UP,
            pygame.K_w,
        ):
            total = (
                len(ctx.account_repo.get_leaderboard())
                if ctx.account_repo is not None
                else 0
            )
            if total > 0:
                self.selected_user = (self.selected_user - 1) % total
                self._sync_scroll(total)
        elif self.tabs[self.tab_idx] == "users" and event.key in (
            pygame.K_DOWN,
            pygame.K_s,
        ):
            total = (
                len(ctx.account_repo.get_leaderboard())
                if ctx.account_repo is not None
                else 0
            )
            if total > 0:
                self.selected_user = (self.selected_user + 1) % total
                self._sync_scroll(total)
        elif event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE):
            ctx.set_state(TitleMenuState())

    def update(self, ctx: AppContext, dt: float) -> None:
        return

    def render(self, ctx: AppContext, surface: pygame.Surface) -> None:
        _draw_arcade_backdrop(surface, ctx.sprites)
        w, h = surface.get_size()
        panel = pygame.Rect(40, 28, w - 80, h - 56)
        _draw_panel(surface, panel)

        title_font = pygame.font.SysFont("monospace", 22, bold=True)
        row_font = pygame.font.SysFont("monospace", 15, bold=True)
        small_font = pygame.font.SysFont("monospace", 13, bold=True)

        tab = self.tabs[self.tab_idx]
        left_x = panel.x + 24
        heading = "LEADERBOARD & HIGH SCORES"
        _draw_shadow_text(
            surface, title_font, heading, (255, 215, 70), (left_x, panel.y + 14)
        )

        tab_labels = [
            ("users", "ALL PLAYERS"),
            ("campaign", "CAMPAIGN"),
            ("boss_rush", "BOSS RUSH"),
            ("time_attack", "TIME ATTACK"),
        ]
        tab_x = left_x
        tab_y = panel.y + 44
        for tab_key, tab_text in tab_labels:
            is_active = tab_key == tab
            lbl_surf = small_font.render(tab_text, True, (255, 255, 255))
            tw = lbl_surf.get_width() + 20
            trect = pygame.Rect(tab_x, tab_y, tw, 24)
            pygame.draw.rect(
                surface,
                (46, 74, 128) if is_active else (24, 28, 46),
                trect,
                border_radius=4,
            )
            pygame.draw.rect(
                surface,
                (255, 222, 88) if is_active else (92, 108, 140),
                trect,
                2 if is_active else 1,
                border_radius=4,
            )
            _draw_shadow_text(
                surface,
                small_font,
                tab_text,
                (255, 245, 145) if is_active else (184, 198, 224),
                (tab_x + 10, tab_y + 4),
            )
            tab_x += tw + 10

        sub_txt = (
            "Left/Right: Switch Tab  |  Up/Down: Inspect Player  |  ESC: Back"
            if tab == "users"
            else "Left/Right: Switch Tab  |  ESC/Enter: Back"
        )
        _draw_shadow_text(
            surface, small_font, sub_txt, (180, 200, 230), (left_x, panel.y + 76)
        )

        if tab == "users":
            self._render_user_leaderboard(ctx, surface, panel, row_font, small_font)
            return

        self._render_mode_highscores(ctx, surface, panel, tab, row_font, small_font)

    def _render_mode_highscores(
        self,
        ctx: AppContext,
        surface: pygame.Surface,
        panel: pygame.Rect,
        mode: str,
        row_font: pygame.font.Font,
        small_font: pygame.font.Font,
    ) -> None:
        left_x = panel.x + 24
        col_rank = left_x
        col_player = left_x + 54
        col_score = left_x + 230
        col_stage = left_x + 344
        col_time = left_x + 432
        col_medal = left_x + 528

        hdr_y = panel.y + 100
        _draw_shadow_text(
            surface, small_font, "RANK", (152, 205, 255), (col_rank, hdr_y)
        )
        _draw_shadow_text(
            surface, small_font, "PLAYER", (152, 205, 255), (col_player, hdr_y)
        )
        _draw_shadow_text(
            surface, small_font, "SCORE", (152, 205, 255), (col_score, hdr_y)
        )
        _draw_shadow_text(
            surface, small_font, "STAGE", (152, 205, 255), (col_stage, hdr_y)
        )
        _draw_shadow_text(
            surface, small_font, "TIME", (152, 205, 255), (col_time, hdr_y)
        )
        _draw_shadow_text(
            surface, small_font, "MEDAL", (152, 205, 255), (col_medal, hdr_y)
        )
        pygame.draw.line(
            surface,
            (86, 104, 146),
            (left_x, hdr_y + 18),
            (panel.right - 24, hdr_y + 18),
            1,
        )

        entries = ctx.highscore_repo.get_top_scores(mode)
        if not entries:
            msg = "No signed-in stage clear records yet."
            _draw_shadow_text(
                surface, row_font, msg, (220, 225, 238), (left_x, hdr_y + 42)
            )
            return

        for idx, entry in enumerate(entries[:10]):
            y_pos = hdr_y + 26 + idx * 26
            lvl_short = _short_level_label(entry.level_id)
            row_col = self._MEDAL_COLORS.get(entry.medal, (238, 240, 250))
            _draw_shadow_text(
                surface, row_font, f"{idx + 1}.", row_col, (col_rank, y_pos)
            )
            _draw_shadow_text(
                surface, row_font, entry.player_name[:15], row_col, (col_player, y_pos)
            )
            _draw_shadow_text(
                surface, row_font, f"{entry.score:07d}", row_col, (col_score, y_pos)
            )
            _draw_shadow_text(surface, row_font, lvl_short, row_col, (col_stage, y_pos))
            _draw_shadow_text(
                surface,
                row_font,
                f"{entry.clear_time:5.1f}s",
                row_col,
                (col_time, y_pos),
            )
            _draw_shadow_text(
                surface, row_font, entry.medal, row_col, (col_medal, y_pos)
            )

    def _render_user_leaderboard(
        self,
        ctx: AppContext,
        surface: pygame.Surface,
        panel: pygame.Rect,
        row_font: pygame.font.Font,
        small_font: pygame.font.Font,
    ) -> None:
        left_x = panel.x + 24
        entries = (
            ctx.account_repo.get_leaderboard() if ctx.account_repo is not None else []
        )
        if not entries:
            msg = "No accounts registered yet. Sign up to record your score!"
            _draw_shadow_text(
                surface, row_font, msg, (220, 225, 238), (left_x, panel.y + 130)
            )
            return

        self._sync_scroll(len(entries))
        col_rank = left_x
        col_player = left_x + 68
        col_levels = left_x + 344
        col_total = left_x + 452

        hdr_y = panel.y + 100
        _draw_shadow_text(
            surface, small_font, "RANK", (152, 205, 255), (col_rank, hdr_y)
        )
        _draw_shadow_text(
            surface, small_font, "PLAYER", (152, 205, 255), (col_player, hdr_y)
        )
        _draw_shadow_text(
            surface, small_font, "LEVELS", (152, 205, 255), (col_levels, hdr_y)
        )
        _draw_shadow_text(
            surface, small_font, "TOTAL SCORE", (152, 205, 255), (col_total, hdr_y)
        )
        pygame.draw.line(
            surface,
            (86, 104, 146),
            (left_x, hdr_y + 18),
            (panel.right - 24, hdr_y + 18),
            1,
        )

        visible = entries[
            self.scroll_offset : self.scroll_offset + self.MAX_VISIBLE_USERS
        ]
        active_username = ctx.current_user.username.lower() if ctx.current_user else ""
        for idx, entry in enumerate(visible):
            abs_idx = self.scroll_offset + idx
            y_pos = hdr_y + 26 + idx * 25
            is_selected = abs_idx == self.selected_user
            is_self = bool(
                active_username and entry.username.lower() == active_username
            )

            if is_selected:
                hl = pygame.Surface((panel.width - 44, 22), pygame.SRCALPHA)
                hl.fill((255, 222, 95, 38))
                surface.blit(hl, (panel.x + 22, y_pos - 2))

            if entry.rank == 1:
                col = (255, 220, 74)
            elif entry.rank == 2:
                col = (212, 224, 240)
            elif entry.rank == 3:
                col = (224, 152, 88)
            else:
                col = (228, 234, 246)
            if is_self:
                col = (126, 250, 178)

            player_txt = f"{entry.username} [YOU]" if is_self else entry.username
            _draw_shadow_text(
                surface, row_font, f"#{entry.rank}", col, (col_rank, y_pos)
            )
            _draw_shadow_text(surface, row_font, player_txt, col, (col_player, y_pos))
            _draw_shadow_text(
                surface,
                row_font,
                f"{entry.levels_completed:2d}",
                col,
                (col_levels, y_pos),
            )
            _draw_shadow_text(
                surface, row_font, f"{entry.total_score:07d}", col, (col_total, y_pos)
            )

        # Per-level breakdown box for selected user
        selected_entry = entries[self.selected_user]
        detail_rect = pygame.Rect(panel.x + 22, panel.bottom - 94, panel.width - 44, 72)
        _draw_panel(surface, detail_rect, bg_alpha=180, border_col=(96, 128, 178))

        title_line = f"{selected_entry.username}'s Level Best Breakdown ({len(entries)} users total):"
        _draw_shadow_text(
            surface,
            small_font,
            title_line,
            (255, 226, 118),
            (detail_rect.x + 12, detail_rect.y + 8),
        )
        if selected_entry.level_scores:
            parts = [
                f"{_short_level_label(lid)}:{sc}"
                for lid, sc in sorted(selected_entry.level_scores.items())
            ]
            breakdown = "  ".join(parts)[:78]
        else:
            breakdown = "No level scores saved yet."
        _draw_shadow_text(
            surface,
            small_font,
            breakdown,
            (220, 232, 248),
            (detail_rect.x + 12, detail_rect.y + 30),
        )
        status_note = (
            "Guest Mode active: Sign in from Title Menu to save your scores."
            if ctx.is_guest
            else f"Signed in as {ctx.current_username} (Total Score: {ctx.current_total_score})"
        )
        note_col = (242, 186, 118) if ctx.is_guest else (130, 245, 175)
        _draw_shadow_text(
            surface,
            small_font,
            status_note,
            note_col,
            (detail_rect.x + 12, detail_rect.y + 50),
        )


HighScoreState = LeaderboardState


class GameOverState(UIScreenState):
    """Game Over / Time Out screen with Guest-safe auto-save on user accounts."""

    def __init__(self) -> None:
        self.selected = 0
        self.options = ["Replay Level", "Back to Menu"]
        self.saved_total: int | None = None

    def on_enter(self, ctx: AppContext) -> None:
        self.saved_total = None
        if not ctx.is_guest and ctx.session.level_score > 0:
            saved, _, total = ctx.record_current_run_to_leaderboard(
                mode_id=ctx.current_mode_id,
                level_id=ctx.session.level.level_id,
                level_score=ctx.session.level_score,
                clear_time=ctx.session.elapsed_time,
                enemies_defeated=ctx.session.enemies_defeated,
                persist_mode_board=False,
            )
            if saved:
                self.saved_total = total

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
        if ctx.is_guest:
            sub = f"Stage Score: {ctx.session.level_score}  |  Guest Mode (Not Saved)"
        else:
            total = (
                self.saved_total
                if self.saved_total is not None
                else ctx.current_total_score
            )
            sub = (
                f"Stage Score: {ctx.session.level_score}  |  "
                f"{ctx.current_username} Total: {total}"
            )
        _draw_menu_list(
            surface,
            ctx.sprites,
            title,
            self.options,
            self.selected,
            sub,
            accent=(248, 86, 72),
        )


class VictoryState(UIScreenState):
    """Victory screen auto-saving signed-in high scores and honoring Guest Mode."""

    def __init__(self) -> None:
        self.selected = 0
        self.medal = "NONE"
        self.options: list[str] = []
        self.saved_to_leaderboard = False
        self.is_new_best = False
        self.updated_total_score = 0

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

        saved, is_new_best, total = ctx.record_current_run_to_leaderboard(
            mode_id=ctx.current_mode_id,
            level_id=ctx.session.level.level_id,
            level_score=ctx.session.level_score,
            clear_time=elapsed,
            enemies_defeated=ctx.session.enemies_defeated,
            medal=self.medal,
            persist_mode_board=True,
        )
        self.saved_to_leaderboard = saved
        self.is_new_best = is_new_best
        self.updated_total_score = total

        self.options = []
        if self._has_next_stage(ctx, mode):
            self.options.append("Next Stage")
        self.options.extend(["Replay Stage", "Leaderboard", "Back to Menu"])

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
            elif choice in ("Leaderboard", "High Scores"):
                ctx.set_state(LeaderboardState())
            else:
                ctx.session.audio.stop_bgm()
                ctx.set_state(TitleMenuState())

    def update(self, ctx: AppContext, dt: float) -> None:
        return

    def render(self, ctx: AppContext, surface: pygame.Surface) -> None:
        subtitle = f"Stage: {ctx.session.level_score}  |  Time: {ctx.session.elapsed_time:.1f}s"
        if self.medal != "NONE":
            subtitle += f"  |  Medal: {self.medal}"
        if self.saved_to_leaderboard:
            tag = "NEW BEST! " if self.is_new_best else ""
            subtitle += f"  |  {tag}Total: {self.updated_total_score}"
        else:
            subtitle += "  |  Guest (Not Saved)"

        _draw_menu_list(
            surface,
            ctx.sprites,
            "STAGE CLEAR!",
            self.options,
            self.selected,
            subtitle,
            accent=(84, 232, 130),
        )
